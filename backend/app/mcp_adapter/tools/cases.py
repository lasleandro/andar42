"""The cases and the open work a manager follows (roadmap MR4): lists in an allowlist of fields, never a case's text."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, select

from ...models import Case, Deadline, Project
from ...services import projection
from ...services.panel import SOON, visible_cases
from ..tool_spec import ToolSpec
from .team import member_key

INSTRUCTIONS = ("list_cases and list_office_work list what is within the person's reach, a page at a time; a case "
                "missing from them may exist and be outside it.")
MAX_PAGE = 50
_KEY = r"^[a-z][a-z0-9_]{0,62}$"


class ListCases(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["reserved", "open", "blocked", "closed"] | None = None
    project_id: int | None = Field(None, ge=1, le=2_147_483_647)
    carteira_id: int | None = Field(None, ge=1, le=2_147_483_647)
    deadline_state: Literal["overdue", "due_soon", "none"] | None = Field(
        None, description="overdue: the next active deadline has passed; due_soon: within 4 hours; none: no deadline")
    opened_from: date | None = None
    opened_to: date | None = None
    sort_by: Literal["opened_at", "next_deadline"] = "opened_at"
    limit: int = Field(MAX_PAGE, ge=1, le=MAX_PAGE)
    cursor: int = Field(0, ge=0, le=100_000)


def list_cases(db, principal, args: ListCases, now: datetime) -> dict[str, Any]:
    nearest = (select(Deadline.case_id, func.min(Deadline.due_at).label("due_at"))
               .where(Deadline.tenant_id == principal.tenant_id, Deadline.status == "active")
               .group_by(Deadline.case_id).subquery())
    query = (visible_cases(db, principal).filter(Case.simulated.is_(False))
             .outerjoin(nearest, nearest.c.case_id == Case.id)
             .join(Project, and_(Project.tenant_id == Case.tenant_id, Project.id == Case.project_id))
             .with_entities(Case.code, Case.status, Case.opened_at, Project.name, nearest.c.due_at))
    if args.status is not None:
        query = query.filter(Case.status == args.status)
    if args.project_id is not None:
        query = query.filter(Case.project_id == args.project_id)
    if args.carteira_id is not None:
        query = query.filter(Case.carteira_id == args.carteira_id)
    if args.opened_from is not None:
        query = query.filter(Case.opened_at >= datetime.combine(args.opened_from, time.min, timezone.utc))
    if args.opened_to is not None:
        query = query.filter(Case.opened_at <= datetime.combine(args.opened_to, time.max, timezone.utc))
    if args.deadline_state == "overdue":
        query = query.filter(nearest.c.due_at <= now)
    elif args.deadline_state == "due_soon":
        query = query.filter(nearest.c.due_at > now, nearest.c.due_at <= now + SOON)
    elif args.deadline_state == "none":
        query = query.filter(nearest.c.due_at.is_(None))
    total = query.count()
    order = nearest.c.due_at.asc().nulls_last() if args.sort_by == "next_deadline" else Case.opened_at.desc().nulls_last()
    rows = query.order_by(order, Case.id).offset(args.cursor).limit(args.limit).all()
    items = [{"case": code, "status": status, "project": project, "next_deadline": due.isoformat() if due else None,
              "age_days": (now - opened).days if opened else None} for code, status, opened, project, due in rows]
    following = args.cursor + len(items)
    return {"items": items, "total": total, "truncated": following < total,
            "next_cursor": following if following < total else None}


class ListOfficeWork(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: int | None = Field(None, ge=1, le=2_147_483_647)
    function: str | None = Field(None, pattern=_KEY)
    member: str | None = Field(None, min_length=1, max_length=120, description="a name or key from list_team")
    risk: Literal["late", "soon"] | None = None
    unassigned: bool = False
    limit: int = Field(MAX_PAGE, ge=1, le=MAX_PAGE)
    cursor: int = Field(0, ge=0, le=projection.MAX_ITEMS)


def list_office_work(db, principal, args: ListOfficeWork, now: datetime) -> dict[str, Any]:
    """The office's open tasks, the manager's queue of MR0, with who has each."""
    member = member_key(db, principal, args.member)
    user_id = int(member.split(":", 1)[1]) if member and member.startswith("user:") else None
    found = [i for i in projection.projection(db, principal, now, args.project_id, scope="office")["items"]
             if (args.function is None or i["role"] == args.function) and (args.risk is None or i["risk"] == args.risk)
             and (not args.unassigned or i["assignee_user_id"] is None) and (member is None or i["assignee_user_id"] == user_id)]
    page = found[args.cursor:args.cursor + args.limit]
    following = args.cursor + len(page)
    return {"items": [{"task": i["title"], "case": i["case"]["code"] if i["case"] else None, "function": i["role"],
                       "desk": i["desk_title"], "with": i["assignee"]["name"] if i["assignee"] else None,
                       "due_at": i["due_at"], "risk": i["risk"]} for i in page],
            "total": len(found), "truncated": following < len(found), "next_cursor": following if following < len(found) else None}


TOOLS = (
    ToolSpec("list_cases", "1", "The cases you can see, filtered on an allowlist: code, status, project, the next "
             "deadline and age in days. No case text.", "reports.view", ListCases, list_cases),
    ToolSpec("list_office_work", "1", "The office's open tasks: task, case code, function, desk, with whom, due time "
             "and risk.", "tasks.assign", ListOfficeWork, list_office_work),
)
