"""The trail of the session's tenant, for its administrators (`/api/v1/audit/events`).

Auditors are scoped to a project, and events do not carry their project yet: project auditors read the trail once they
do (FC3, with cases).

The gestor de configuração reads the setup events only (`SETUP_FAMILIES`, never one tied to a case): who signed
in, who was invited or given a role, which connection, key, project or desk changed.

Newest first, with filters and cursor paging: `next_cursor` is the id to pass as `before` for the next page. Row-level
security scopes every read to the tenant of the token; no filter can name another tenant.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..core.access import Principal, require_access
from ..core.database import get_db
from ..models import AuditEvent, User
from ..services import avatars

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])

DEFAULT_PAGE = 50
MAX_PAGE = 200
#: The trail of setting the office up: what the gestor de configuração may read.
SETUP_FAMILIES = ("auth", "tenant", "membership", "invitation", "access_grant", "project", "carteira", "secret",
                  "connection", "model", "oauth", "user")
#: An action (`family.verb`) or a whole family (`family`).
ACTION_FILTER = r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?$"


def _event(event: AuditEvent, actor: User | None) -> dict:
    return {"id": event.id, "action": event.action, "resource_type": event.resource_type, "resource_id": event.resource_id,
            "actor_user_id": event.actor_user_id, "actor_email": actor.email if actor else None,
            "actor_avatar": avatars.avatar_of(actor) if actor else None, "details": event.details,
            "case_id": event.case_id, "cause": event.cause, "client_id": event.client_id,
            "client_address": event.client_address, "user_agent": event.user_agent,
            "created_at": event.created_at.isoformat()}


@router.get("/events")
def list_events(
    action: str | None = Query(None, pattern=ACTION_FILTER, max_length=128),
    resource_type: str | None = Query(None, pattern=r"^[a-z_]{1,64}$"),
    resource_id: str | None = Query(None, min_length=1, max_length=128),
    actor_user_id: int | None = Query(None, gt=0),
    case_id: int | None = Query(None, gt=0),
    since: datetime | None = None,
    until: datetime | None = None,
    before: int | None = Query(None, gt=0, description="cursor: the next_cursor of the previous page"),
    limit: int = Query(DEFAULT_PAGE, ge=1, le=MAX_PAGE),
    principal: Principal = Depends(require_access("tenant_admin", "settings_admin")),
    db: Session = Depends(get_db),
) -> dict:
    query = (db.query(AuditEvent, User).outerjoin(User, User.id == AuditEvent.actor_user_id)
             .filter(AuditEvent.tenant_id == principal.tenant_id))
    if "tenant_admin" not in principal.roles:
        query = query.filter(AuditEvent.case_id.is_(None),
                             or_(*(AuditEvent.action.startswith(f"{family}.", autoescape=True) for family in SETUP_FAMILIES)))
    if action:
        family = AuditEvent.action.startswith(f"{action}.", autoescape=True)  # `_` is a LIKE wildcard otherwise
        query = query.filter(AuditEvent.action == action if "." in action else family)
    for column, value in ((AuditEvent.resource_type, resource_type), (AuditEvent.resource_id, resource_id),
                          (AuditEvent.actor_user_id, actor_user_id), (AuditEvent.case_id, case_id)):
        if value is not None:
            query = query.filter(column == value)
    if since is not None:
        query = query.filter(AuditEvent.created_at >= since)
    if until is not None:
        query = query.filter(AuditEvent.created_at < until)
    if before is not None:
        query = query.filter(AuditEvent.id < before)
    rows = query.order_by(AuditEvent.id.desc()).limit(limit + 1).all()
    page = rows[:limit]
    return {"data": [_event(event, actor) for event, actor in page],
            "next_cursor": str(page[-1][0].id) if len(rows) > limit else None}
