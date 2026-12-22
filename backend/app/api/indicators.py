"""The office's numbers (`/api/v1/indicators`, roadmap MR1 step 5).

The catalogue, one indicator over a period, and the list behind it. Managers and the auditor read the team's numbers
(`reports.view`); every other member of the work reads only their own (`reports.own`), which the service enforces.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..services import indicators, report_exports, report_summaries
from .guards import report_export, report_read, report_summary_write, report_team_export, report_viewer

router = APIRouter(prefix="/api/v1/indicators", tags=["indicators"])

_KEY = r"^[a-z][a-z0-9_]{0,62}$"
_REFUSALS = {
    error_codes.REPORT_UNKNOWN_INDICATOR: (status.HTTP_404_NOT_FOUND, "There is no such indicator."),
    error_codes.REPORT_PERIOD_INVALID: (status.HTTP_400_BAD_REQUEST,
                                        "A period runs from a day to a later one, within 12 months."),
    error_codes.REPORT_GROUPING_INVALID: (status.HTTP_400_BAD_REQUEST, "This indicator cannot be grouped that way."),
    error_codes.ACCESS_DENIED: (status.HTTP_403_FORBIDDEN, "You see only your own numbers."),
    error_codes.NOT_FOUND: (status.HTTP_404_NOT_FOUND, "Project not found."),
    error_codes.REPORT_EXPORT_TOO_LARGE: (status.HTTP_400_BAD_REQUEST,
                                          f"An export holds at most {report_exports.MAX_ROWS} rows: choose a shorter period."),
}


class IndicatorQuery(BaseModel):
    """What is asked of one indicator. A `custom` period needs `start` and `end` (local days, inclusive)."""

    model_config = ConfigDict(extra="forbid")
    period: Literal["today", "7d", "30d", "this_month", "last_month", "custom"] = "30d"
    start: date | None = None
    end: date | None = None
    project_id: int | None = Field(None, ge=1)
    carteira_id: int | None = Field(None, ge=1)
    function: str | None = Field(None, pattern=_KEY)
    member: str | None = Field(None, pattern=r"^(user:[1-9][0-9]{0,9}|agent:[a-z][a-z0-9_]{0,62})$")
    group_by: Literal["project", "carteira", "function", "desk", "member", "day", "week"] | None = None
    locale: Literal["pt-BR", "en-US"] = "pt-BR"

    def question(self) -> indicators.Question:
        return indicators.Question(self.period, self.start, self.end, self.project_id, self.carteira_id, self.function,
                                   self.member, self.group_by)


class ItemsQuery(IndicatorQuery):
    cursor: int = Field(0, ge=0, le=indicators.MAX_FACTS)
    limit: int = Field(50, ge=1, le=indicators.MAX_ITEMS_PAGE)


class ExportQuery(IndicatorQuery):
    format: Literal["csv", "xlsx"] = "csv"


class MonthlyQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: str = Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")
    project_id: int | None = Field(None, ge=1)
    locale: Literal["pt-BR", "en-US"] = "pt-BR"


def _refused(refusal: indicators.ReportRefused):
    code = refusal.code
    return api_error(_REFUSALS[code][0], code, _REFUSALS[code][1])


def _file(db: Session, principal: Principal, *, kind: str, key: str, question: indicators.Question, form: str,
          sheets: list[report_exports.Sheet], name: str) -> Response:
    report_exports.record_export(db, principal, kind=kind, key=key, question=question, form=form,
                                 rows=sum(len(s.rows) for s in sheets))
    return Response(report_exports.encode(sheets, form), media_type=report_exports.MEDIA_TYPES[form],
                    headers={"Content-Disposition": f'attachment; filename="{name}.{form}"'})


# The exports come before `/{key}`, whose pattern they would otherwise reach.

@router.get("/team/export")
def team_export(query: ExportQuery = Depends(), principal: Principal = Depends(report_team_export),
                db: Session = Depends(get_db)) -> Response:
    """The "Equipe" table as a file (roadmap MR3)."""
    now = datetime.now(timezone.utc)
    try:
        sheet = report_exports.team_sheet(db, principal, query.question(), now, query.locale)
    except indicators.ReportRefused as refusal:
        raise _refused(refusal) from None
    return _file(db, principal, kind="team", key="team", question=query.question(), form=query.format, sheets=[sheet],
                 name=f"equipe-{query.period}")


@router.get("/monthly-report")
def monthly_report(query: MonthlyQuery = Depends(), principal: Principal = Depends(report_team_export),
                   db: Session = Depends(get_db)) -> Response:
    """One month of the office as one XLSX: a sheet per indicator and one of what was left out."""
    question = report_exports.month_question(date.fromisoformat(f"{query.month}-01"), query.project_id)
    try:
        sheets = report_exports.monthly_report(db, principal, question, datetime.now(timezone.utc), query.locale)
    except indicators.ReportRefused as refusal:
        raise _refused(refusal) from None
    return _file(db, principal, kind="monthly", key="monthly", question=question, form="xlsx", sheets=sheets,
                 name=f"relatorio-{query.month}")


@router.get("/{key}/export")
def indicator_export(key: str = Path(pattern=_KEY), query: ExportQuery = Depends(),
                     principal: Principal = Depends(report_export), db: Session = Depends(get_db)) -> Response:
    try:
        answer = indicators.compute_indicator(db, principal, key, query.question(), datetime.now(timezone.utc), query.locale)
        sheet = report_exports.indicator_sheet(answer, query.locale)
    except indicators.ReportRefused as refusal:
        raise _refused(refusal) from None
    return _file(db, principal, kind="indicator", key=key, question=query.question(), form=query.format, sheets=[sheet],
                 name=f"{key}-{query.period}")


@router.get("/{key}/items/export")
def items_export(key: str = Path(pattern=_KEY), query: ExportQuery = Depends(),
                 principal: Principal = Depends(report_export), db: Session = Depends(get_db)) -> Response:
    try:
        sheet = report_exports.items_sheet(db, principal, key, query.question(), datetime.now(timezone.utc), query.locale)
    except indicators.ReportRefused as refusal:
        raise _refused(refusal) from None
    return _file(db, principal, kind="items", key=key, question=query.question(), form=query.format, sheets=[sheet],
                 name=f"{key}-lista-{query.period}")


class SummaryChoice(BaseModel):
    """The summary by e-mail (roadmap MR6): none, daily at 08:00 or weekly on Monday at 08:00."""

    model_config = ConfigDict(extra="forbid")
    frequency: Literal["daily", "weekly"] | None


@router.get("/email-summary")
def email_summary(principal: Principal = Depends(report_viewer), db: Session = Depends(get_db)) -> dict:
    return {"data": {"frequency": report_summaries.choice(db, principal)}}


@router.put("/email-summary")
def choose_email_summary(body: SummaryChoice, principal: Principal = Depends(report_summary_write),
                         db: Session = Depends(get_db)) -> dict:
    report_summaries.choose(db, principal, body.frequency, datetime.now(timezone.utc))
    db.commit()
    return {"data": {"frequency": body.frequency}}


@router.get("")
def indicator_catalogue(locale: Literal["pt-BR", "en-US"] = Query("pt-BR"),
                        principal: Principal = Depends(report_read), db: Session = Depends(get_db)) -> dict:
    """The indicators the reader can ask for, and whether they see the team's numbers or only their own."""
    return {"data": indicators.indicator_catalogue(db, principal, locale), "team": indicators.sees_team(principal)}


@router.get("/{key}")
def indicator(key: str = Path(pattern=_KEY), query: IndicatorQuery = Depends(),
              principal: Principal = Depends(report_read), db: Session = Depends(get_db)) -> dict:
    try:
        return {"data": indicators.compute_indicator(db, principal, key, query.question(), datetime.now(timezone.utc),
                                                     query.locale)}
    except indicators.ReportRefused as refusal:
        raise _refused(refusal) from None


@router.get("/{key}/items")
def indicator_items(key: str = Path(pattern=_KEY), query: ItemsQuery = Depends(), principal: Principal = Depends(report_read),
                    db: Session = Depends(get_db)) -> dict:
    try:
        return indicators.indicator_items(db, principal, key, query.question(), datetime.now(timezone.utc),
                                          cursor=query.cursor, limit=query.limit)
    except indicators.ReportRefused as refusal:
        raise _refused(refusal) from None
