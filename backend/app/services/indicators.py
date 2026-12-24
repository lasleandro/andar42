"""The office's numbers (roadmap MR1 steps 3 and 4): one indicator, over a period, filtered and grouped, and the list
of what it counts.

`compute_indicator` and `indicator_items` read the same facts (`indicator_facts.read_facts`) under the same filters,
so a number and its list always agree, and `revision` says when either changed. A reader without the managers' view
(`reports.view`) gets only their own numbers: the member filter is set to them here, never taken from the request.
"""

from __future__ import annotations

import statistics
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import error_codes
from ..config import get_settings
from ..core.access import Principal
from ..core.crypto.tokens import content_digest
from ..models import Carteira, Case, Project, User
from . import desks
from .indicator_catalog import Indicator, bindings, catalogue, describe, find
from .indicator_facts import BANDS, MAX_FACTS, Fact, Scope, read_facts
from .projection import visible_projects
from .role_catalog import REPORT_VIEWERS
from .team import display_name
from .templates import template_ref

PERIODS = ("today", "7d", "30d", "this_month", "last_month", "custom")
#: The longest period one question covers.
MAX_DAYS = 366
MAX_ITEMS_PAGE = 200


class ReportRefused(Exception):
    """A question the service will not answer; `code` is one of `error_codes`."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Question:
    """What is asked: the period (one of `PERIODS`; `start` and `end` are inclusive local dates for `custom`), the
    filters and at most one grouping."""

    period: str = "30d"
    start: date | None = None
    end: date | None = None
    project_id: int | None = None
    carteira_id: int | None = None
    function: str | None = None
    member: str | None = None
    group_by: str | None = None


def sees_team(principal: Principal) -> bool:
    return bool(principal.roles & REPORT_VIEWERS)


def _zone() -> ZoneInfo:
    return ZoneInfo(get_settings().reports_timezone)


def resolve_period(question: Question, now: datetime) -> tuple[date, date]:
    """The period's first and last local day; `REPORT_PERIOD_INVALID` for a custom period out of order or too long."""
    today = now.astimezone(_zone()).date()
    if question.period == "custom":
        if question.start is None or question.end is None or question.start > question.end \
                or (question.end - question.start).days >= MAX_DAYS:
            raise ReportRefused(error_codes.REPORT_PERIOD_INVALID)
        return question.start, question.end
    if question.period == "today":
        return today, today
    if question.period in ("7d", "30d"):
        return today - timedelta(days=int(question.period[:-1]) - 1), today
    first = today.replace(day=1)
    if question.period == "this_month":
        return first, today
    last = first - timedelta(days=1)
    return last.replace(day=1), last


def _instant(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), _zone()).astimezone(timezone.utc)


def _own_member(principal: Principal, question: Question, indicator: Indicator) -> str | None:
    """The member filter the reader may use: any for a manager; for anyone else, themselves and per-member numbers."""
    if sees_team(principal):
        return question.member
    me = f"user:{principal.user_id}"
    if indicator.members != "people" or question.member not in (None, me):
        raise ReportRefused(error_codes.ACCESS_DENIED)
    return me


def _projects(db: Session, principal: Principal, project_id: int | None) -> dict[int, Project]:
    query = visible_projects(principal)
    if project_id is not None:
        query = query.where(Project.id == project_id)
    found = {p.id: p for p in db.scalars(query)}
    if project_id is not None and not found:
        raise ReportRefused(error_codes.NOT_FOUND)
    return found


def _indicator(key: str, projects: dict[int, Project]) -> Indicator:
    indicator = find(key, {template_ref(p) for p in projects.values()})
    if indicator is None:
        raise ReportRefused(error_codes.REPORT_UNKNOWN_INDICATOR)
    return indicator


def _bound(indicator: Indicator, projects: dict[int, Project]) -> bool:
    if indicator.binding == "deadlines":
        return any(bindings(template_ref(p)).deadlines for p in projects.values())
    if indicator.binding == "milestone":
        return any(indicator.key in bindings(template_ref(p)).milestones for p in projects.values())
    return True


def _keeps(fact: Fact, question: Question, member: str | None) -> bool:
    return ((question.carteira_id is None or fact.carteira_id == question.carteira_id)
            and (question.function is None or fact.function == question.function)
            and (member is None or fact.member == member))


@dataclass
class Reading:
    """The facts one question counts, with what was asked and left out."""

    indicator: Indicator
    projects: dict[int, Project]
    first: date
    last: date
    facts: list[Fact]
    notes: dict[str, int]
    member: str | None


def _read(db: Session, principal: Principal, key: str, question: Question, now: datetime) -> Reading:
    projects = _projects(db, principal, question.project_id)
    indicator = _indicator(key, projects)
    if question.group_by is not None and question.group_by not in indicator.groupings:
        raise ReportRefused(error_codes.REPORT_GROUPING_INVALID)
    member = _own_member(principal, question, indicator)
    first, last = resolve_period(question, now)
    scope = Scope(db, principal, projects, _instant(first), _instant(last + timedelta(days=1)), now)
    facts = [f for f in read_facts(scope, indicator) if _keeps(f, question, member)]
    if len(facts) >= MAX_FACTS:
        scope.note("truncated")
    return Reading(indicator, projects, first, last, sorted(facts, key=_order), scope.notes, member)


def _order(fact: Fact) -> tuple:
    return (-(fact.at.timestamp() if fact.at else 0), fact.id)


# How facts add up, by unit

def _hours(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"median": None, "average": None}
    return {"median": round(statistics.median(values), 2), "average": round(statistics.fmean(values), 2)}


def aggregate(unit: str, facts: list[Fact]) -> dict[str, Any]:
    """The number of a unit; `count` is always the number of facts, which is the list's total."""
    value: dict[str, Any] = {"count": len(facts)}
    if unit == "rate":
        met = sum(1 for f in facts if f.value)
        value |= {"met": met, "rate": round(met / len(facts), 4) if facts else None}
    elif unit == "hours":
        value |= _hours([f.value for f in facts])
    elif unit == "bands":
        counted = Counter(f.value for f in facts)
        value |= {"bands": {name: counted.get(name, 0) for name, _ in BANDS}}
    elif unit == "split":
        value |= {"split": {part: _hours([f.value[1] for f in facts if f.value[0] == part])["average"]
                            for part in ("queue", "person", "machine")}}
    elif unit == "per_case":
        cases = len({f.case_id for f in facts})
        value |= {"cases": cases, "per_case": round(len(facts) / cases, 2) if cases else None,
                  "tokens_per_case": round(sum(f.value for f in facts) / cases) if cases else None}
    return value


# Groupings and their labels

def _group_key(fact: Fact, grouping: str) -> Any:
    if grouping == "day":
        return fact.at.astimezone(_zone()).date().isoformat() if fact.at else None
    if grouping == "week":
        day = fact.at.astimezone(_zone()).date() if fact.at else None
        return (day - timedelta(days=day.weekday())).isoformat() if day else None
    return {"project": fact.project_id, "carteira": fact.carteira_id, "function": fact.function,
            "desk": fact.desk, "member": fact.member}[grouping]


class Labels:
    """The names a reader sees for projects, carteiras, desks and members, read once per answer."""

    def __init__(self, db: Session, projects: dict[int, Project]):
        self.db = db
        self.projects = projects
        self._agents = {f"agent:{d['key']}": (d.get("agent") or {}).get("name") or d["title"]
                        for p in projects.values() for d in desks.layout(p)["desks"]}
        self._desks = {d["key"]: d["title"] for p in projects.values() for d in desks.layout(p)["desks"]}

    def members(self, refs: set[str | None]) -> dict[str, str]:
        ids = [int(r.split(":", 1)[1]) for r in refs if r and r.startswith("user:")]
        users = dict(self.db.execute(select(User.id, User.email).where(User.id.in_(ids))).all()) if ids else {}
        names = {f"user:{uid}": display_name(users.get(uid), uid) for uid in ids}
        return names | {r: self._agents.get(r, r.split(":", 1)[1]) for r in refs if r and r.startswith("agent:")}

    def carteiras(self, ids: set[int | None]) -> dict[int, str]:
        wanted = [i for i in ids if i is not None]
        return dict(self.db.execute(select(Carteira.id, Carteira.name).where(Carteira.id.in_(wanted))).all()) if wanted else {}

    def of(self, grouping: str, keys: set[Any]) -> dict[Any, str]:
        if grouping == "project":
            return {k: self.projects[k].name for k in keys if k in self.projects}
        if grouping == "carteira":
            return self.carteiras(keys)
        if grouping == "desk":
            return {k: self._desks.get(k, k) for k in keys if k}
        if grouping == "member":
            return self.members(keys)
        return {k: k for k in keys if k}


def _series(reading: Reading, grouping: str, labels: Labels) -> list[dict[str, Any]]:
    groups: dict[Any, list[Fact]] = {}
    for fact in reading.facts:
        groups.setdefault(_group_key(fact, grouping), []).append(fact)
    names = labels.of(grouping, set(groups))
    rows = []
    for key, facts in groups.items():
        row = {"key": key, "label": names.get(key), "kind": (key or "").split(":", 1)[0] if grouping == "member" else None,
               "value": aggregate(reading.indicator.unit, facts)}
        if grouping == "member":
            row["reasons"] = dict(Counter(f.reason for f in facts if f.reason))
        rows.append(row)
    time = grouping in ("day", "week")
    return sorted(rows, key=lambda r: (r["key"] is None, str(r["key"] if time else (r["label"] or "")).lower()))


def _revision(reading: Reading) -> str:
    return content_digest({"facts": [[f.id, f.value] for f in reading.facts], "notes": reading.notes})


def _period(reading: Reading, question: Question) -> dict[str, Any]:
    return {"name": question.period, "from": reading.first.isoformat(), "to": reading.last.isoformat(),
            "timezone": get_settings().reports_timezone, "now": reading.indicator.now}


def compute_indicator(db: Session, principal: Principal, key: str, question: Question, now: datetime,
                      locale: str = "pt-BR") -> dict[str, Any]:
    """The number, its series when grouped, and what it covers (`coverage`: what was left out, by reason)."""
    reading = _read(db, principal, key, question, now)
    series = _series(reading, question.group_by, Labels(db, reading.projects)) if question.group_by else None
    return {"indicator": describe(reading.indicator, locale, _bound(reading.indicator, reading.projects)),
            "period": _period(reading, question), "computed_at": now.isoformat(), "revision": _revision(reading),
            "member": reading.member, "group_by": question.group_by,
            "value": aggregate(reading.indicator.unit, reading.facts), "series": series,
            "coverage": [{"code": code, "count": count} for code, count in sorted(reading.notes.items())]}


def _item(fact: Fact, reading: Reading, codes: dict[int, str], carteiras: dict[int, str], members: dict[str, str],
          labels: Labels) -> dict[str, Any]:
    """One counted thing, in an allowlist of columns: no subject, party or text."""
    project = reading.projects.get(fact.project_id)
    value = list(fact.value) if isinstance(fact.value, tuple) else fact.value
    return {"id": fact.id, "kind": fact.id.split(":", 1)[0], "case_id": fact.case_id, "case_code": codes.get(fact.case_id),
            "project": project.name if project else None, "carteira": carteiras.get(fact.carteira_id),
            "function": fact.function, "desk": labels.of("desk", {fact.desk}).get(fact.desk),
            "member": fact.member, "member_name": members.get(fact.member), "at": fact.at.isoformat() if fact.at else None,
            "value": value, "reason": fact.reason}


def _rows(db: Session, reading: Reading, facts: list[Fact]) -> list[dict[str, Any]]:
    labels = Labels(db, reading.projects)
    case_ids = {f.case_id for f in facts if f.case_id}
    codes = dict(db.execute(select(Case.id, Case.code).where(Case.id.in_(case_ids))).all()) if case_ids else {}
    carteiras = labels.carteiras({f.carteira_id for f in facts})
    members = labels.members({f.member for f in facts})
    return [_item(f, reading, codes, carteiras, members, labels) for f in facts]


def indicator_items(db: Session, principal: Principal, key: str, question: Question, now: datetime, *,
                    cursor: int = 0, limit: int = 50) -> dict[str, Any]:
    """A page of what the number counts, newest first. `total` is the number's `count`."""
    reading = _read(db, principal, key, question, now)
    page = reading.facts[cursor:cursor + min(limit, MAX_ITEMS_PAGE)]
    following = cursor + len(page)
    return {"data": _rows(db, reading, page), "total": len(reading.facts), "truncated": "truncated" in reading.notes,
            "next_cursor": str(following) if following < len(reading.facts) else None, "revision": _revision(reading)}


def every_item(db: Session, principal: Principal, key: str, question: Question, now: datetime, cap: int) -> list[dict[str, Any]]:
    """The whole list behind a number, for an export; `REPORT_EXPORT_TOO_LARGE` above `cap` rows."""
    reading = _read(db, principal, key, question, now)
    if len(reading.facts) > cap:
        raise ReportRefused(error_codes.REPORT_EXPORT_TOO_LARGE)
    return _rows(db, reading, reading.facts)


def indicator_catalogue(db: Session, principal: Principal, locale: str = "pt-BR") -> list[dict[str, Any]]:
    """The indicators the reader can ask for over the projects they see; a member's own view lists a person's."""
    projects = _projects(db, principal, None)
    found = catalogue({template_ref(p) for p in projects.values()})
    if not sees_team(principal):
        found = [i for i in found if i.members == "people"]
    return [describe(i, locale, _bound(i, projects)) for i in found]

