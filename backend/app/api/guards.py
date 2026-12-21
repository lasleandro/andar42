"""Guards shared by the routes that write: the role, then CSRF and a rate limit on every write."""

from __future__ import annotations

from fastapi import Depends, Request, status
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal, require_access
from ..error_responses import api_error
from ..services.access_grants import EscalationRefused, refuse_escalation
from ..services.csrf import require_csrf_header
from ..services.rate_limit import check_rate_limit

ADMIN_WRITES_PER_MINUTE = 60
_ADMIN_WRITE_BUCKETS: dict = {}
MEMBER_WRITES_PER_MINUTE = 60
_MEMBER_WRITE_BUCKETS: dict = {}

tenant_admin = require_access("tenant_admin")
#: The office's settings (people, connectors, keys, projects, desks): its administrator or its gestor de configuração.
settings_admin = require_access("tenant_admin", "settings_admin")


def _admin_write(request: Request, principal: Principal) -> Principal:
    require_csrf_header(request)
    check_rate_limit(_ADMIN_WRITE_BUCKETS, (principal.tenant_id, principal.user_id), max_requests=ADMIN_WRITES_PER_MINUTE,
                     window_seconds=60)
    return principal


def tenant_admin_write(request: Request, principal: Principal = Depends(tenant_admin)) -> Principal:
    """A tenant administrator's write: CSRF checked, and at most `ADMIN_WRITES_PER_MINUTE` per person and tenant."""
    return _admin_write(request, principal)


def settings_write(request: Request, principal: Principal = Depends(settings_admin)) -> Principal:
    """A settings write, by the administrator or the gestor de configuração: CSRF and rate limit as above."""
    return _admin_write(request, principal)


def member_write(request: Request, principal: Principal = Depends(get_principal)) -> Principal:
    """A member's write whose access the service checks per resource (a task's role): CSRF checked, and at most
    `MEMBER_WRITES_PER_MINUTE` per person and tenant."""
    require_csrf_header(request)
    check_rate_limit(_MEMBER_WRITE_BUCKETS, (principal.tenant_id, principal.user_id), max_requests=MEMBER_WRITES_PER_MINUTE,
                     window_seconds=60)
    return principal


def no_escalation(db: Session, principal: Principal, *, target_membership_id: int | None = None,
                  granted_roles: tuple[str, ...] = ()) -> None:
    """403 when a gestor de configuração reaches for what only an administrator may do (`refuse_escalation`)."""
    try:
        refuse_escalation(db, principal.roles, principal.membership_id, target_membership_id=target_membership_id,
                          granted_roles=granted_roles)
    except EscalationRefused as refusal:
        raise api_error(status.HTTP_403_FORBIDDEN, error_codes.ACCESS_DENIED, str(refusal)) from None
