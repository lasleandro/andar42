"""Reading the office's events (roadmap EV3): who sees which, and the words each row is told with.

Visibility comes from the session, never from the request (D-EV5):

- an event of a case is seen by whoever sees the case (`panel.visible_cases`);
- an event before any case (an entry in triage) is seen by the office's administrator and by members whose grant on
  the project has no carteira restriction;
- once the entry is linked, its earlier events reach the case through it: nothing is rewritten.

A row carries ids and keys resolved here, batched per page and scoped to the tenant: names as they are now (a removed
member reads as removed), the template's terms and phrases in the reader's language, the case's code. The sentence
itself is written by the frontend from its message keys, as every other text of the product.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import and_, exists, func, or_
from sqlalchemy.orm import Query, Session

from ..core.access import Principal
from ..models import AccessGrant, Case, Entry, FlowTask, OfficeEvent, Project, User
from ..models.events import VERBS
from . import avatars, desks
from .event_vocabulary import DEFAULT_LOCALE, LOCALES
from .labels import Words
from .stations import template_stations
from .team import display_name

MAX_PAGE = 100


class FilterRefused(ValueError):
    """A filter value the project does not have (an unknown verb, desk or agent)."""


@dataclass(frozen=True)
class Filters:
    case_id: int | None = None
    desk: str | None = None
    role: str | None = None
    member: int | None = None
    agent: str | None = None
    verb: str | None = None
    since: datetime | None = None
    until: datetime | None = None
    mine: bool = False


def _case_of_event():
    """The event's case: its own, or its entry's once linked."""
    return func.coalesce(OfficeEvent.case_id, Entry.case_id)


def _visible(db: Session, principal: Principal, project: Project) -> Query:
    query = (db.query(OfficeEvent, Case.id, Case.code)
             .outerjoin(Entry, and_(Entry.tenant_id == OfficeEvent.tenant_id, Entry.id == OfficeEvent.entry_id))
             .outerjoin(Case, and_(Case.tenant_id == OfficeEvent.tenant_id, Case.id == _case_of_event()))
             .filter(OfficeEvent.tenant_id == principal.tenant_id, OfficeEvent.project_id == project.id))
    if "tenant_admin" in principal.roles:
        return query
    grant = (AccessGrant.membership_id == principal.membership_id, AccessGrant.project_id == project.id)
    project_wide = exists().where(*grant, AccessGrant.carteira_id.is_(None))
    in_carteira = exists().where(*grant, AccessGrant.carteira_id == Case.carteira_id)
    return query.filter(or_(project_wide, and_(Case.id.is_not(None), in_carteira)))


def _filtered(query: Query, project: Project, principal: Principal, filters: Filters) -> Query:
    layout = {desk["key"]: desk for desk in desks.layout(project)["desks"]}
    if filters.verb is not None:
        if filters.verb not in VERBS:
            raise FilterRefused("verb")
        query = query.filter(OfficeEvent.verb == filters.verb)
    if filters.desk is not None:
        if filters.desk not in layout:
            raise FilterRefused("desk")
        query = query.filter(OfficeEvent.node.in_(layout[filters.desk]["nodes"]))
    if filters.agent is not None:
        if not layout.get(filters.agent, {}).get("agent"):
            raise FilterRefused("agent")
        query = query.filter(OfficeEvent.actor_kind == "agent", OfficeEvent.actor_ref == filters.agent)
    if filters.case_id is not None:
        query = query.filter(Case.id == filters.case_id)
    if filters.role is not None:
        query = query.filter(OfficeEvent.to_role == filters.role)
    if filters.member is not None:
        query = query.filter(or_(OfficeEvent.actor_user_id == filters.member, OfficeEvent.to_user_id == filters.member))
    if filters.mine:
        query = query.filter(or_(OfficeEvent.actor_user_id == principal.user_id, OfficeEvent.to_user_id == principal.user_id))
    if filters.since is not None:
        query = query.filter(OfficeEvent.occurred_at >= filters.since)
    if filters.until is not None:
        query = query.filter(OfficeEvent.occurred_at < filters.until)
    return query


def visible_events(db: Session, principal: Principal, project: Project, filters: Filters) -> Query:
    """The project's events the person may see, filtered; rows of (event, case id, case code). The actor network
    counts over it (roadmap RA1), so both views share one visibility rule."""
    return _filtered(_visible(db, principal, project), project, principal, filters)


def feed(db: Session, principal: Principal, project: Project, filters: Filters, *, before: int | None = None,
         after: int | None = None, limit: int = 50, locale: str = DEFAULT_LOCALE) -> tuple[list[dict[str, Any]], str | None]:
    """A page of the project's events the person may see, newest first, with `next_cursor` for the page after it.
    `after` asks for what is new since an id (a refresh); `before` for an older page."""
    query = visible_events(db, principal, project, filters)
    if before is not None:
        query = query.filter(OfficeEvent.id < before)
    if after is not None:
        query = query.filter(OfficeEvent.id > after)
    rows = query.order_by(OfficeEvent.id.desc()).limit(min(limit, MAX_PAGE) + 1).all()
    page = rows[:limit]
    more = len(rows) > limit
    return _resolved(db, project, page, locale if locale in LOCALES else DEFAULT_LOCALE), \
        (str(page[-1][0].id) if more and page else None)


# ── Words ───────────────────────────────────────────────────────────────────


def _people(db: Session, user_ids: set[int]) -> dict[int, dict[str, Any]]:
    rows = db.query(User.id, User.email, User.avatar).filter(User.id.in_(user_ids)).all() if user_ids else []
    return {user_id: {"user_id": user_id, "name": display_name(email, user_id),
                      "avatar": dict(avatar) if avatar else avatars.derived(user_id)} for user_id, email, avatar in rows}


def _removed(user_id: int) -> dict[str, Any]:
    return {"user_id": user_id, "name": None, "removed": True}


def _departments(project: Project) -> dict[str, str]:
    """A function's or access role's label: the title of the station that seats it."""
    return {role: station["title"] for station in template_stations(project) for role in station["roles"]}


def _resolved(db: Session, project: Project, page: list, locale: str) -> list[dict[str, Any]]:
    events = [row[0] for row in page]
    people = _people(db, {e.actor_user_id for e in events if e.actor_user_id} | {e.to_user_id for e in events if e.to_user_id})
    entry_ids = {e.entry_id for e in events if e.actor_kind == "external" and e.entry_id}
    senders = dict(db.query(Entry.id, Entry.sender).filter(Entry.id.in_(entry_ids)).all()) if entry_ids else {}
    task_ids = {e.task_id for e in events if e.task_id}
    titles = dict(db.query(FlowTask.id, FlowTask.title).filter(FlowTask.id.in_(task_ids)).all()) if task_ids else {}
    layout = desks.layout(project)["desks"]
    desk_of = {node: desk for desk in layout for node in desk["nodes"]}
    by_key = {desk["key"]: desk for desk in layout}
    departments = _departments(project)
    words = Words(project, locale)
    out = []
    for event, case_id, case_code in page:
        flow = (event.details or {}).get("flow")
        desk = desk_of.get(event.node or "")
        out.append({
            "id": event.id, "at": event.occurred_at.isoformat(), "verb": event.verb, "object_type": event.object_type,
            "object_id": event.object_id, "outcome": event.outcome, "simulation": bool((event.details or {}).get("simulation")),
            "actor": _actor(event, people, senders, by_key),
            "term": words.term(event.term_key),
            "phrase": (words.decision_phrase(flow, event.node, event.outcome) if event.verb == "decided"
                       else words.phrase(flow, event.node)),
            "decision_label": words.decision(event.outcome) if event.verb == "decided" else None,
            "task_title": titles.get(event.task_id),
            "to": None if event.to_role is None and event.to_user_id is None else {
                "role": event.to_role,
                "label": departments.get(event.to_role or "") or words.function(event.to_role) or event.to_role,
                "person": None if event.to_user_id is None else people.get(event.to_user_id, _removed(event.to_user_id))},
            "desk": {"key": desk["key"], "title": desk["title"]} if desk else None,
            "case": {"id": case_id, "code": case_code} if case_id else None,
        })
    return out


def _actor(event: OfficeEvent, people: dict, senders: dict, desks_by_key: dict) -> dict[str, Any]:
    if event.actor_kind == "member":
        return {"kind": "member", **people.get(event.actor_user_id, _removed(event.actor_user_id))}
    if event.actor_kind == "agent":
        desk = desks_by_key.get(event.actor_ref, {})
        agent = desk.get("agent") or {}
        return {"kind": "agent", "key": event.actor_ref, "name": agent.get("name", event.actor_ref),
                "agent_kind": agent.get("kind", "rules")}
    if event.actor_kind == "external":
        return {"kind": "external", "name": senders.get(event.entry_id)}
    return {"kind": "system"}
