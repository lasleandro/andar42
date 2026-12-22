"""Messages left in the office room (roadmap EN1): leave one for a colleague or an agent's desk, read one's own.

Who reads what (D-EN2, D-EN4): a person's message only by that person; a desk's message by the people seated at the
agent's station (a grant whose function or role is one of the station's), and by the office's administrator. Nobody
else, the administrator included, reads a person's message. The trail records that a message was sent or read, to
whom and its length, never its text.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..models import AccessGrant, OfficeMessage, Project, TenantMembership, User
from . import avatars, desks
from .audit import record_event
from .stations import seat_roles, template_stations
from .team import display_name

MAX_PAGE = 100


class MessageRefused(Exception):
    """A message that cannot be left: to oneself, or to someone or a desk not in the project's office."""


def seated_desks(project: Project) -> dict[str, str]:
    """The project's agents seated at a station, by desk key, with the agent's name."""
    by_desk = {desk["key"]: desk for desk in desks.layout(project)["desks"]}
    return {key: by_desk[key]["agent"]["name"] for station in template_stations(project)
            for key in station.get("agents", []) if by_desk.get(key, {}).get("agent")}


def _sits_in(db: Session, project: Project, user_id: int) -> bool:
    """Whether an active member holds a grant that seats them at one of the project's stations."""
    grants = db.execute(
        select(AccessGrant.role, AccessGrant.function_key)
        .join(TenantMembership, TenantMembership.id == AccessGrant.membership_id)
        .join(User, User.id == TenantMembership.user_id)
        .where(AccessGrant.tenant_id == project.tenant_id, AccessGrant.project_id == project.id,
               TenantMembership.user_id == user_id, TenantMembership.status == "active", User.is_active.is_(True))).all()
    seated = seat_roles(project)
    return any((function_key if role == "operator" else role) in seated for role, function_key in grants)


def send(db: Session, principal: Principal, project: Project, *, body: str, user_id: int | None = None,
         desk: str | None = None) -> OfficeMessage:
    """Leave a message for a person or an agent's desk of the project, with its trail event. The caller commits."""
    if user_id == principal.user_id:
        raise MessageRefused("A message cannot be left for oneself.")
    if user_id is not None and not _sits_in(db, project, user_id):
        raise MessageRefused("This person does not sit in this project's office.")
    if desk is not None and desk not in seated_desks(project):
        raise MessageRefused("This project's office has no agent at this desk.")
    sent = OfficeMessage(tenant_id=principal.tenant_id, project_id=project.id, sender_user_id=principal.user_id,
                         recipient_user_id=user_id, recipient_desk=desk, body=body)
    db.add(sent)
    db.flush()
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="message.sent",
                 resource_type="message", resource_id=sent.id,
                 details={"project_id": project.id, "to_user_id": user_id, "to_desk": desk, "length": len(body)})
    return sent


def _desks_read(db: Session, principal: Principal) -> dict[int, set[str]]:
    """The desks whose messages the person reads, by project: the agents of the stations where they sit."""
    grants = db.execute(select(AccessGrant.project_id, AccessGrant.role, AccessGrant.function_key)
                        .where(AccessGrant.membership_id == principal.membership_id,
                               AccessGrant.project_id.is_not(None))).all()
    roles: dict[int, set[str]] = {}
    for project_id, role, function_key in grants:
        roles.setdefault(project_id, set()).add(function_key if role == "operator" else role)
    projects = db.scalars(select(Project).where(Project.id.in_(roles))).all() if roles else []
    return {project.id: {key for station in template_stations(project) if roles[project.id] & set(station["roles"])
                         for key in station.get("agents", [])} for project in projects}


def _readable(db: Session, principal: Principal):
    """The condition on `OfficeMessage` that selects what the person may read."""
    mine = OfficeMessage.recipient_user_id == principal.user_id
    if "tenant_admin" in principal.roles:
        return or_(mine, OfficeMessage.recipient_desk.is_not(None))
    at_desks = [and_(OfficeMessage.project_id == project_id, OfficeMessage.recipient_desk.in_(keys))
                for project_id, keys in _desks_read(db, principal).items() if keys]
    return or_(mine, *at_desks) if at_desks else mine


def inbox(db: Session, principal: Principal, *, before: int | None, limit: int, unread: bool) -> tuple[list[dict[str, Any]], int | None]:
    """The person's messages, newest first, and the cursor of the next page."""
    query = select(OfficeMessage).where(OfficeMessage.tenant_id == principal.tenant_id, _readable(db, principal))
    if unread:
        query = query.where(OfficeMessage.read_at.is_(None))
    if before is not None:
        query = query.where(OfficeMessage.id < before)
    rows = db.scalars(query.order_by(OfficeMessage.id.desc()).limit(limit + 1)).all()
    page = rows[:limit]
    return bodies(db, page), (page[-1].id if len(rows) > limit else None)


def unread_count(db: Session, principal: Principal) -> int:
    return db.scalar(select(func.count(OfficeMessage.id)).where(
        OfficeMessage.tenant_id == principal.tenant_id, _readable(db, principal), OfficeMessage.read_at.is_(None))) or 0


def mark_read(db: Session, principal: Principal, message_id: int) -> OfficeMessage | None:
    """Mark a message read, once, with its trail event; None when the person may not read it. The caller commits."""
    found = db.scalars(select(OfficeMessage).where(OfficeMessage.tenant_id == principal.tenant_id,
                                                  OfficeMessage.id == message_id, _readable(db, principal))
                       .with_for_update()).one_or_none()
    if found is None or found.read_at is not None:
        return found
    found.read_at, found.read_by_user_id = datetime.now(timezone.utc), principal.user_id
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="message.read",
                 resource_type="message", resource_id=found.id,
                 details={"project_id": found.project_id, "to_desk": found.recipient_desk})
    return found


def bodies(db: Session, page: list[OfficeMessage]) -> list[dict[str, Any]]:
    """The messages as the client shows them: who wrote, to whom, in which project, with the current names."""
    if not page:
        return []
    user_ids = {m.sender_user_id for m in page} | {m.recipient_user_id for m in page if m.recipient_user_id}
    users = {user.id: user for user in db.scalars(select(User).where(User.id.in_(user_ids)))}
    projects = {p.id: p for p in db.scalars(select(Project).where(Project.id.in_({m.project_id for m in page})))}
    agents = {pid: seated_desks(project) for pid, project in projects.items()}

    def person(user_id: int) -> dict[str, Any]:
        user = users.get(user_id)
        return {"user_id": user_id, "name": display_name(user.email, user_id) if user else None,
                "avatar": avatars.avatar_of(user) if user else None}

    return [{"id": m.id, "project": {"id": m.project_id, "name": projects[m.project_id].name},
             "sender": person(m.sender_user_id),
             "to": ({"kind": "person", **person(m.recipient_user_id)} if m.recipient_user_id
                    else {"kind": "desk", "desk": m.recipient_desk, "agent_name": agents[m.project_id].get(m.recipient_desk)}),
             "body": m.body, "created_at": m.created_at.isoformat(),
             "read_at": m.read_at.isoformat() if m.read_at else None} for m in page]

