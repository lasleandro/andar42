"""The team a manager follows (roadmap MR4): the people and agents of their projects, by the names the other tools
accept."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ... import error_codes
from ...core.access import Principal
from ...models import AccessGrant, TenantMembership, User
from ...services import desks
from ...services.projection import visible_projects
from ...services.team import display_name
from ..tool_spec import ToolRefusal, ToolSpec, not_found

INSTRUCTIONS = "list_team gives the names of the people and agents that get_indicator and list_office_work accept."
MAX_PAGE = 50
_KEY = r"^[a-z][a-z0-9_]{0,62}$"


def members(db: Session, principal: Principal) -> list[dict[str, Any]]:
    """Everyone of the projects the person sees: people with their functions, then the agents of the desks."""
    projects = {p.id: p for p in db.scalars(visible_projects(principal))}
    people: dict[int, dict[str, Any]] = {}
    rows = db.execute(select(User.id, User.email, AccessGrant.role, AccessGrant.function_key)
                      .join(TenantMembership, TenantMembership.user_id == User.id)
                      .join(AccessGrant, AccessGrant.membership_id == TenantMembership.id)
                      .where(TenantMembership.tenant_id == principal.tenant_id, TenantMembership.status == "active",
                             AccessGrant.project_id.in_(projects))).all() if projects else []
    for user_id, email, role, function in rows:
        found = people.setdefault(user_id, {"key": f"user:{user_id}", "name": display_name(email, user_id), "kind": "person",
                                            "functions": set()})
        found["functions"].add(function or role)
    agents = {}
    for project in projects.values():
        for desk in desks.layout(project)["desks"]:
            if desk.get("agent"):
                agents.setdefault(desk["key"], {"key": f"agent:{desk['key']}", "name": desk["agent"]["name"], "kind": "agent",
                                                "functions": {desk["title"]}})
    listed = sorted(people.values(), key=lambda m: m["name"].lower()) + sorted(agents.values(), key=lambda m: m["name"].lower())
    return [m | {"functions": sorted(m["functions"])} for m in listed]


def member_key(db: Session, principal: Principal, member: str | None) -> str | None:
    """The member key of `me`, a key, or a display name from `list_team` (None when not given)."""
    if member is None:
        return None
    if member == "me":
        return f"user:{principal.user_id}"
    if member.startswith(("user:", "agent:")):
        return member
    found = [m["key"] for m in members(db, principal) if m["name"].casefold() == member.casefold()]
    if not found:
        raise not_found("Member")
    if len(found) > 1:
        raise ToolRefusal("invalid", error_codes.VALIDATION_FAILED, "Two members share that name.",
                          "Use the key list_team gives for the member.")
    return found[0]


class ListTeam(BaseModel):
    model_config = ConfigDict(extra="forbid")
    function: str | None = Field(None, pattern=_KEY)
    limit: int = Field(MAX_PAGE, ge=1, le=MAX_PAGE)
    cursor: int = Field(0, ge=0, le=10_000)


def list_team(db: Session, principal: Principal, args: ListTeam, now) -> dict[str, Any]:
    found = [m for m in members(db, principal) if args.function is None or args.function in m["functions"]]
    page = found[args.cursor:args.cursor + args.limit]
    following = args.cursor + len(page)
    return {"items": page, "total": len(found), "truncated": following < len(found),
            "next_cursor": following if following < len(found) else None}


TOOLS = (
    ToolSpec("list_team", "1", "The people and agents of the projects you follow, with their functions.",
             "reports.view", ListTeam, list_team),
)
