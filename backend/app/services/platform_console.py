"""The platform console (roadmap FC7 step 0): Kognita's operators list, create, suspend and resume tenants, and grant
the platform role to one another (roadmap TP2).

It shows no tenant's data: no cases, tasks or trail entries, only what identifies a tenant. Every change goes to the
console's own trail (`PlatformEvent`), stamped with who, when and from where. Creating a tenant also writes the
tenant's first two events to its own trail, as `scripts/create_tenant.py` always did; the script calls this module.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core.database import set_tenant_context
from ..models import PlatformEvent, Tenant, User, UserInvitation
from .audit import record_event
from .request_context import current_client_address, current_user_agent

INVITATION_DAYS = 14
TENANT_STATUSES = ("active", "suspended")
_DOMAIN = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_KEY = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")
_USER_AGENT_LENGTH = 255


class ConsoleRefused(ValueError):
    """A request the console refuses: `invalid` input, or a `conflict` with a tenant that exists."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def record(db: Session, action: str, actor_user_id: int | None, tenant_id: int | None = None,
           details: dict[str, Any] | None = None) -> PlatformEvent:
    """One entry of the console's trail, stamped with the request's origin; the caller commits."""
    agent = current_user_agent()
    event = PlatformEvent(action=action, actor_user_id=actor_user_id, tenant_id=tenant_id, details=details or {},
                          client_address=current_client_address(), user_agent=agent[:_USER_AGENT_LENGTH] if agent else None)
    db.add(event)
    db.flush()
    return event


def tenant_body(tenant: Tenant) -> dict[str, Any]:
    return {"id": tenant.id, "key": tenant.tenant_key, "name": tenant.display_name, "status": tenant.status,
            "domain": tenant.google_hosted_domain, "created_at": tenant.created_at.isoformat()}


def list_tenants(db: Session) -> list[dict[str, Any]]:
    """Every customer's tenant; the platform's sandbox (roadmap WB4, D-WB8) is not one."""
    return [tenant_body(t) for t in db.query(Tenant).filter(Tenant.sandbox.is_(False)).order_by(Tenant.display_name)]


def create_tenant(db: Session, *, key: str, name: str, domain: str, admin_email: str, jit: bool = False,
                  actor_user_id: int | None = None) -> tuple[Tenant, UserInvitation]:
    """A tenant mapped to a Workspace domain, with an invitation for its first administrator; the caller commits.
    The administrator joins with `tenant_admin` the first time they sign in with Google with that address."""
    domain, admin_email, name = domain.strip().lower(), admin_email.strip().lower(), name.strip()
    if not _KEY.fullmatch(key) or not name or not _DOMAIN.fullmatch(domain):
        raise ConsoleRefused("invalid")
    if admin_email.rpartition("@")[2] != domain:
        raise ConsoleRefused("invalid")
    if db.query(Tenant.id).filter((Tenant.tenant_key == key) | (func.lower(Tenant.google_hosted_domain) == domain)).first():
        raise ConsoleRefused("conflict")
    tenant = Tenant(tenant_key=key, display_name=name, status="active", google_hosted_domain=domain,
                    google_jit_enabled=jit, configuration={})
    db.add(tenant)
    db.flush()
    set_tenant_context(db, tenant.id)
    invitation = UserInvitation(tenant_id=tenant.id, normalized_recipient=admin_email,
                                initial_grants=[{"role": "tenant_admin"}],
                                expires_at=datetime.now(timezone.utc) + timedelta(days=INVITATION_DAYS))
    db.add(invitation)
    db.flush()
    record_event(db, tenant_id=tenant.id, actor_user_id=actor_user_id, action="tenant.created", resource_type="tenant",
                 resource_id=tenant.id, details={"domain": domain, "jit": jit})
    record_event(db, tenant_id=tenant.id, actor_user_id=actor_user_id, action="invitation.created",
                 resource_type="invitation", resource_id=invitation.id, details={"grants": 1})
    record(db, "tenant.created", actor_user_id, tenant.id, {"key": key, "domain": domain})
    return tenant, invitation


def set_status(db: Session, tenant: Tenant, status: str, actor_user_id: int) -> None:
    """Suspend a tenant (no one of it can use the platform; its sessions stop being accepted) or resume it."""
    if status not in TENANT_STATUSES:
        raise ConsoleRefused("invalid")
    if tenant.status not in TENANT_STATUSES:  # retired: closed for good, not resumed from here
        raise ConsoleRefused("conflict")
    if tenant.status == status:
        return
    record(db, "tenant.suspended" if status == "suspended" else "tenant.resumed", actor_user_id, tenant.id,
           {"from": tenant.status})
    tenant.status = status


def list_operators(db: Session) -> list[dict[str, Any]]:
    """The people holding the platform role, by e-mail."""
    return [{"user_id": user.id, "email": user.email}
            for user in db.query(User).filter(User.platform_operator.is_(True)).order_by(User.email)]


def set_operator(db: Session, email: str, operator: bool, actor_user_id: int | None = None) -> User:
    """Grant or remove the platform operator role of a person who has signed in at least once."""
    user = db.query(User).filter(func.lower(User.email) == email.strip().lower()).one_or_none()
    if user is None:
        raise ConsoleRefused("invalid")
    if user.platform_operator != operator:
        user.platform_operator = operator
        record(db, "operator.granted" if operator else "operator.removed", actor_user_id, None, {"user_id": user.id})
    return user


def events(db: Session, limit: int, before: int | None = None) -> tuple[list[dict[str, Any]], str | None]:
    """The console's trail, newest first, paged by id."""
    query = (db.query(PlatformEvent, User.email, Tenant.display_name)
             .outerjoin(User, User.id == PlatformEvent.actor_user_id).outerjoin(Tenant, Tenant.id == PlatformEvent.tenant_id))
    if before is not None:
        query = query.filter(PlatformEvent.id < before)
    rows = query.order_by(PlatformEvent.id.desc()).limit(limit + 1).all()
    page = [{"id": e.id, "action": e.action, "actor_email": email, "tenant": name, "details": e.details,
             "client_address": e.client_address, "created_at": e.created_at.isoformat()} for e, email, name in rows[:limit]]
    return page, (str(rows[limit - 1][0].id) if len(rows) > limit else None)
