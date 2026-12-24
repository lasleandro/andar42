"""A project's stations: the teams of the office room, people and agents seated alike (roadmap OR1).

A station gathers the holders of some functions (an `operator` grant's `function_key`) or access roles (such as
`external_approver`), and the agents of some desks of the template's `office.yaml`. A person with two functions sits
at two stations; each seat carries the grant that puts the person there, so the room can move it (OR3). Members are
listed together, people and agents, by name, each with the profession and seniority the office gave them (roadmap
TP5; descriptive only). Nothing here is case data.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ACCESS_ROLES, AccessGrant, Project, Tenant, TenantMembership, User
from . import avatars, desks, team_profile
from .access_grants import GrantRefused, checked_grants
from .team import display_name
from .templates import known, template_office, template_ref


def template_stations(project: Project) -> list[dict[str, Any]]:
    """The template's stations, or none for a project whose template has no office."""
    if not known(template_ref(project)):
        return []
    return list(template_office(template_ref(project)).get("stations") or [])


def seat_roles(project: Project) -> set[str]:
    """Every function and access role that has a station in the project's room."""
    return {role for station in template_stations(project) for role in station["roles"]}


def _seats(db: Session, project: Project, viewer_user_id: int | None) -> dict[str, list[dict[str, Any]]]:
    """The project's active people by the function or role each grant gives them, with the grant."""
    rows = db.execute(
        select(User.id, User.email, User.avatar, AccessGrant.id, AccessGrant.role, AccessGrant.function_key, AccessGrant.carteira_id,
               TenantMembership.profession, TenantMembership.seniority)
        .join(TenantMembership, TenantMembership.user_id == User.id)
        .join(AccessGrant, AccessGrant.membership_id == TenantMembership.id)
        .where(AccessGrant.tenant_id == project.tenant_id, AccessGrant.project_id == project.id,
               TenantMembership.status == "active", User.is_active.is_(True))
        .order_by(User.email, AccessGrant.id)).all()
    tenant = db.get(Tenant, project.tenant_id)
    seats: dict[str, list[dict[str, Any]]] = {}
    for user_id, email, avatar, grant_id, role, function_key, carteira_id, profession, seniority in rows:
        seats.setdefault(function_key if role == "operator" else role, []).append({
            "kind": "person", "user_id": user_id, "name": display_name(email, user_id), "you": user_id == viewer_user_id,
            "avatar": dict(avatar) if avatar else avatars.derived(user_id), "grant_id": grant_id, "carteira_id": carteira_id,
            **team_profile.shown(tenant, {"profession": profession, "seniority": seniority})})
    return seats


def _separations(declared: list[dict[str, Any]]) -> dict[str, set[str]]:
    """The stations one person should not hold together, both ways."""
    apart: dict[str, set[str]] = {}
    for station in declared:
        for other in station.get("separate_from", []):
            apart.setdefault(station["key"], set()).add(other)
            apart.setdefault(other, set()).add(station["key"])
    return apart


def stations(db: Session, project: Project, viewer_user_id: int) -> list[dict[str, Any]]:
    """Each station with its title and its members, people and agents together by name."""
    seats = _seats(db, project, viewer_user_id)
    tenant = db.get(Tenant, project.tenant_id)
    by_desk = {desk["key"]: desk for desk in desks.layout(project)["desks"]}
    declared = template_stations(project)
    apart = _separations(declared)
    shown = []
    for station in declared:
        people = [seat | {"role": role} for role in station["roles"] for seat in seats.get(role, [])]
        agents = [{"kind": "agent", "key": key, "name": by_desk[key]["agent"]["name"], "agent": by_desk[key]["agent"],
                   "desk": key, "desk_title": by_desk[key]["title"], **team_profile.shown(tenant, team_profile.agent_profile(project, key))}
                  for key in station.get("agents", []) if by_desk.get(key, {}).get("agent")]
        members = sorted(people + agents, key=lambda member: member["name"].casefold())
        shown.append({"key": station["key"], "title": station["title"], "roles": list(station["roles"]), "members": members,
                      "separate_from": sorted(apart.get(station["key"], set()))})
    return shown


def agents_with(project: Project, role: str) -> list[dict[str, Any]]:
    """The agents seated at the station of a function or access role: they work beside its holders (roadmap OR4)."""
    by_desk = {desk["key"]: desk for desk in desks.layout(project)["desks"]}
    return [{"key": key, **by_desk[key]["agent"]} for station in template_stations(project) if role in station["roles"]
            for key in station.get("agents", []) if by_desk.get(key, {}).get("agent")]


class MoveRefused(ValueError):
    """A move the room cannot make. The message is safe to show."""


class AlreadySeated(MoveRefused):
    """The person already sits at that station."""


def seat_role(grant: AccessGrant) -> str:
    """What a grant seats its holder as: the function of an `operator` grant, else the access role."""
    return grant.function_key if grant.role == "operator" and grant.function_key else grant.role


def grant_for(seat: str) -> dict[str, Any]:
    """The grant's role and function that seat a person as `seat`."""
    return {"role": seat, "function_key": None} if seat in ACCESS_ROLES else {"role": "operator", "function_key": seat}


def move_seat(db: Session, project: Project, grant: AccessGrant, to: str) -> dict[str, Any]:
    """Seat the grant's holder as `to` instead (roadmap OR3), in the same project and carteira, by changing the grant
    itself: the move is one row, never half done. Answers what was and what is, for the trail. The caller commits."""
    roles = seat_roles(project)
    before = seat_role(grant)
    if before not in roles:
        raise MoveRefused("This grant has no seat in the room.")
    if to not in roles:
        raise MoveRefused("Unknown station role in this project.")
    if to == before:
        raise AlreadySeated("The member already sits there.")
    target = grant_for(to)
    try:
        checked_grants(db, project.tenant_id, [{**target, "project_id": project.id, "carteira_id": grant.carteira_id}])
    except GrantRefused as refusal:
        raise MoveRefused(str(refusal)) from None
    same = db.query(AccessGrant.id).filter(
        AccessGrant.membership_id == grant.membership_id, AccessGrant.project_id == project.id,
        AccessGrant.role == target["role"], AccessGrant.function_key.is_not_distinct_from(target["function_key"]),
        AccessGrant.carteira_id.is_not_distinct_from(grant.carteira_id)).first()
    if same is not None:
        raise AlreadySeated("The member already sits there.")
    grant.role, grant.function_key = target["role"], target["function_key"]
    db.flush()
    return {"from": before, "to": to, "project_id": project.id, "carteira_id": grant.carteira_id,
            "membership_id": grant.membership_id}
