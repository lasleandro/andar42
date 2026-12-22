"""The office's numbers as files (roadmap MR3): CSV and XLSX of a number, its list and the team, and the monthly report.

Every export reads through `indicators`, so it has the page's visibility, filters and allowlist of columns, and is
capped at `MAX_ROWS`. A cell that a spreadsheet would read as a formula is escaped (OWASP CSV injection), in both
formats. Each export is recorded as `reports.exported`, with its filters and row count.
"""

from __future__ import annotations

import csv
import io
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal

from openpyxl import Workbook
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from . import indicators
from .audit import record_event
from .indicator_facts import BANDS
from .indicators import Question, ReportRefused

Format = Literal["csv", "xlsx"]
MAX_ROWS = 10_000
MEDIA_TYPES = {"csv": "text/csv; charset=utf-8", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
#: What a spreadsheet reads as the start of a formula.
_FORMULA = ("=", "+", "-", "@", "\t", "\r")
#: The team's numbers, in the order of the page's "Equipe" table.
TEAM_KEYS = ("tasks_decided", "tasks_on_time_rate", "time_to_decide", "open_load_by_age", "tasks_reassigned_away",
             "agent_steps", "agent_failures")

_HEADERS = {
    "pt-BR": {"case_code": "Caso", "project": "Projeto", "carteira": "Carteira", "function": "Função", "desk": "Mesa",
              "member_name": "Com quem", "at": "Quando", "value": "Valor", "reason": "Como chegou", "group": "Grupo",
              "member": "Quem", "indicator": "Indicador", "code": "O que ficou de fora", "count": "Quantidade",
              "period": "Período"},
    "en-US": {"case_code": "Case", "project": "Project", "carteira": "Portfolio", "function": "Function", "desk": "Desk",
              "member_name": "With whom", "at": "When", "value": "Value", "reason": "How it arrived", "group": "Group",
              "member": "Who", "indicator": "Indicator", "code": "Left out", "count": "Count", "period": "Period"},
}
ITEM_COLUMNS = ("case_code", "project", "carteira", "function", "desk", "member_name", "at", "value", "reason")


@dataclass
class Sheet:
    title: str
    header: list[str]
    rows: list[list[Any]]


def safe(value: Any) -> Any:
    """A cell as written: text a spreadsheet would run as a formula gets a leading `'`; numbers stay numbers."""
    if isinstance(value, (list, tuple)):
        value = " ".join(str(v) for v in value)
    if isinstance(value, str) and value.startswith(_FORMULA):
        return f"'{value}"
    return value


def to_csv(sheet: Sheet) -> bytes:
    """UTF-8 with a byte-order mark, so a spreadsheet opens the accents right."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([safe(h) for h in sheet.header])
    writer.writerows([[safe(v) for v in row] for row in sheet.rows])
    return out.getvalue().encode("utf-8-sig")


def to_xlsx(sheets: list[Sheet]) -> bytes:
    book = Workbook(write_only=True)
    for sheet in sheets:
        page = book.create_sheet(sheet.title[:31])
        page.append([safe(h) for h in sheet.header])
        for row in sheet.rows:
            page.append([safe(v) for v in row])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def encode(sheets: list[Sheet], form: Format) -> bytes:
    return to_csv(sheets[0]) if form == "csv" else to_xlsx(sheets)


def _words(locale: str) -> dict[str, str]:
    return _HEADERS.get(locale, _HEADERS["pt-BR"])


def items_sheet(db: Session, principal: Principal, key: str, question: Question, now: datetime, locale: str) -> Sheet:
    """The list behind a number, in the page's allowlist of columns."""
    rows = indicators.every_item(db, principal, key, question, now, MAX_ROWS)
    words = _words(locale)
    return Sheet(key, [words[c] for c in ITEM_COLUMNS], [[row[c] for c in ITEM_COLUMNS] for row in rows])


def _value_cells(unit: str, value: dict[str, Any]) -> list[tuple[str, Any]]:
    """The columns of a number by its unit, as (name, value)."""
    cells: list[tuple[str, Any]] = [("count", value["count"])]
    if unit == "rate":
        cells += [("met", value["met"]), ("rate", value["rate"])]
    elif unit == "hours":
        cells += [("median_hours", value["median"]), ("average_hours", value["average"])]
    elif unit == "bands":
        cells += [(band, value["bands"][band]) for band, _ in BANDS]
    elif unit == "split":
        cells += [(f"{part}_hours", value["split"][part]) for part in ("queue", "person", "machine")]
    elif unit == "per_case":
        cells += [("cases", value["cases"]), ("per_case", value["per_case"]), ("tokens_per_case", value["tokens_per_case"])]
    return cells


def indicator_sheet(answer: dict[str, Any], locale: str) -> Sheet:
    """A number: one row, or one row per group when grouped."""
    unit = answer["indicator"]["unit"]
    names = [name for name, _ in _value_cells(unit, answer["value"])]
    words = _words(locale)
    if answer["series"] is None:
        return Sheet(answer["indicator"]["key"], [words["period"], *names],
                     [[f"{answer['period']['from']} / {answer['period']['to']}",
                       *[v for _, v in _value_cells(unit, answer["value"])]]])
    rows = [[row["label"] if row["label"] is not None else row["key"], *[v for _, v in _value_cells(unit, row["value"])]]
            for row in answer["series"]]
    if len(rows) > MAX_ROWS:
        raise ReportRefused(error_codes.REPORT_EXPORT_TOO_LARGE)
    return Sheet(answer["indicator"]["key"], [words["group"], *names], rows)


def team_sheet(db: Session, principal: Principal, question: Question, now: datetime, locale: str) -> Sheet:
    """The "Equipe" table: one row per person or agent, by name. Only for those who see the team."""
    if not indicators.sees_team(principal):
        raise ReportRefused(error_codes.ACCESS_DENIED)
    known = {i["key"] for i in indicators.indicator_catalogue(db, principal, locale)}
    by_member: dict[str, dict[str, Any]] = {}
    columns: list[str] = []
    for key in (k for k in TEAM_KEYS if k in known):
        answer = indicators.compute_indicator(db, principal, key, Question(**{**asdict(question), "group_by": "member"}),
                                              now, locale)
        names = [f"{key}.{name}" for name, _ in _value_cells(answer["indicator"]["unit"], answer["value"])]
        columns += names
        for row in answer["series"] or []:
            found = by_member.setdefault(row["key"], {"name": row["label"] or row["key"]})
            found.update(zip(names, (v for _, v in _value_cells(answer["indicator"]["unit"], row["value"]))))
    words = _words(locale)
    rows = sorted(by_member.values(), key=lambda r: str(r["name"]).lower())
    return Sheet("team", [words["member"], *columns], [[r["name"], *[r.get(c) for c in columns]] for r in rows])


def month_question(month: date, project_id: int | None) -> Question:
    first = month.replace(day=1)
    return Question("custom", first, (first + timedelta(days=32)).replace(day=1) - timedelta(days=1), project_id)


def monthly_report(db: Session, principal: Principal, question: Question, now: datetime, locale: str) -> list[Sheet]:
    """One month of the office (`month_question`): a sheet per indicator, by week where it can be, and a sheet of what
    was left out."""
    sheets, coverage = [], []
    words = _words(locale)
    for info in indicators.indicator_catalogue(db, principal, locale):
        if info["now"] or not info["bound"]:
            continue
        grouped = "week" if "week" in info["groupings"] else None
        answer = indicators.compute_indicator(db, principal, info["key"], Question(**{**asdict(question), "group_by": grouped}),
                                              now, locale)
        sheets.append(indicator_sheet(answer, locale))
        coverage += [[info["title"], note["code"], note["count"]] for note in answer["coverage"]]
    sheets.append(Sheet("coverage", [words["indicator"], words["code"], words["count"]], coverage))
    return sheets


def record_export(db: Session, principal: Principal, *, kind: str, key: str, question: Question, form: Format,
                  rows: int) -> None:
    """The trail's row of an export: who, what, with which filters, how many rows (where from is stamped)."""
    filters = {name: (value.isoformat() if isinstance(value, date) else value)
               for name, value in asdict(question).items() if value is not None}
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="reports.exported",
                 resource_type="indicator", resource_id=key,
                 details={"kind": kind, "format": form, "rows": rows, "filters": filters})
    db.commit()

