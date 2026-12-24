"""A project's team, people and agents together (roadmap FC6b step 8): who sits at each desk.

A person sits at a desk when one of their grants on the project can take a task of that desk's nodes: an `operator`
grant whose function is the task's role, or the task's access role itself (for example `external_approver`). Each
desk's agent comes from the template's `office.yaml`. Nothing here is case data.
"""

from __future__ import annotations

from functools import cache
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AccessGrant, Project, TenantMembership, User
from . import avatars, desks
from .templates import TemplateRef, known, template_flows, template_ref


@cache
def _node_roles(template_key: TemplateRef) -> dict[str, str]:
    """The role of every human task in the template's flows, by node id."""
    roles: dict[str, str] = {}
    for text in template_flows(template_key).values():
        for node_id, node in (yaml.safe_load(text).get("nodes") or {}).items():
            if node.get("role"):
                roles[node_id] = node["role"]
    return roles


def display_name(email: str | None, user_id: int) -> str:
    """A name to show from the work address: `ana.lima@...` reads as "Ana Lima"."""
    if not email:
        return f"#{user_id}"
    words = email.split("@", 1)[0].replace("_", ".").replace("-", ".").split(".")
    return " ".join(word.capitalize() for word in words if word) or email


def _members(db: Session, project: Project, viewer_user_id: int | None) -> tuple[dict[int, set[str]], dict[int, dict[str, Any]]]:
    """What each active member of the project can take (functions and access roles), and how they are shown."""
    rows = db.execute(
        select(User.id, User.email, User.avatar, AccessGrant.role, AccessGrant.function_key)
        .join(TenantMembership, TenantMembership.user_id == User.id)
        .join(AccessGrant, AccessGrant.membership_id == TenantMembership.id)
        .where(AccessGrant.tenant_id == project.tenant_id, AccessGrant.project_id == project.id,
               TenantMembership.status == "active", User.is_active.is_(True))
        .order_by(User.email)).all()
    holds: dict[int, set[str]] = {}
    people: dict[int, dict[str, Any]] = {}
    for user_id, email, avatar, role, function_key in rows:
        holds.setdefault(user_id, set()).add(function_key if role == "operator" else role)
        people[user_id] = {"user_id": user_id, "name": display_name(email, user_id), "you": user_id == viewer_user_id,
                           "avatar": dict(avatar) if avatar else avatars.derived(user_id)}
    return holds, people


def team(db: Session, project: Project, viewer_user_id: int) -> list[dict[str, Any]]:
    """Each desk with its agent and the people who can take its tasks, in the layout's order."""
    roles = _node_roles(template_ref(project)) if known(template_ref(project)) else {}
    holds, people = _members(db, project, viewer_user_id)
    shown = []
    for desk in desks.layout(project)["desks"]:
        wanted = {roles[node] for node in desk["nodes"] if node in roles}
        seated = [people[user_id] for user_id, held in holds.items() if held & wanted]
        shown.append({"key": desk["key"], "title": desk["title"], "agent": desk.get("agent"), "people": seated})
    return shown


def functions(db: Session, project: Project) -> dict[int, set[str]]:
    """What each active member of the project can take: their functions and access roles."""
    return _members(db, project, None)[0]


def people_for_role(db: Session, project: Project, role: str, viewer_user_id: int | None = None) -> list[dict[str, Any]]:
    """The project's people who can take a task of `role` (a function or an access role)."""
    holds, people = _members(db, project, viewer_user_id)
    return [people[user_id] for user_id, held in holds.items() if role in held]


def people_by_id(db: Session, user_ids: list[int]) -> list[dict[str, Any]]:
    """How each of these people is shown (name and character), in the order given."""
    rows = {user_id: (email, avatar) for user_id, email, avatar in
            db.execute(select(User.id, User.email, User.avatar).where(User.id.in_(user_ids)))}
    return [{"user_id": user_id, "name": display_name(rows[user_id][0], user_id),
             "avatar": dict(rows[user_id][1]) if rows[user_id][1] else avatars.derived(user_id)}
            for user_id in user_ids if user_id in rows]
