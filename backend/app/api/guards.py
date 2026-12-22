"""Guards shared by the routes that write: the role, then CSRF and a rate limit on every write."""

from __future__ import annotations

from typing import Literal

from fastapi import Depends, Query, Request, status
from sqlalchemy.orm import Session

from .. import error_codes
from ..config import get_settings
from ..core.access import Principal, get_principal, require_access
from ..error_responses import api_error
from ..services.access_grants import EscalationRefused, refuse_escalation
from ..services.csrf import require_csrf_header
from ..services.rate_limit import check_rate_limit
from ..services.role_catalog import MANAGERS, REPORT_VIEWERS, WORK

ADMIN_WRITES_PER_MINUTE = 60
_ADMIN_WRITE_BUCKETS: dict = {}
MEMBER_WRITES_PER_MINUTE = 60
_MEMBER_WRITE_BUCKETS: dict = {}
_REPORT_READ_BUCKETS: dict = {}

tenant_admin = require_access("tenant_admin")
#: The office's settings (people, connectors, keys, projects, desks): its administrator or its gestor de configuração.
settings_admin = require_access("tenant_admin", "settings_admin")
#: The office's numbers (roadmap MR1): any member of the work; the service narrows a non-manager to their own.
report_reader = require_access(*WORK)
#: The team's numbers as a file and the monthly report (roadmap MR3): the managers and the auditor only.
report_viewer = require_access(*REPORT_VIEWERS)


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


def work_scope(scope: Literal["mine", "office"] = Query("mine"), principal: Principal = Depends(get_principal)) -> str:
    """Whose open tasks a route reads (roadmap MR0): the person's own, or, for a manager, the whole office's."""
    if scope == "office" and not principal.roles & MANAGERS:
        raise api_error(status.HTTP_403_FORBIDDEN, error_codes.ACCESS_DENIED, "Only a manager sees the whole office's tasks.")
    return scope


def report_read(principal: Principal = Depends(report_reader)) -> Principal:
    """A question about the office's numbers: at most `REPORT_READS_PER_MINUTE` per person and tenant, since each one
    counts over a whole period."""
    check_rate_limit(_REPORT_READ_BUCKETS, (principal.tenant_id, principal.user_id),
                     max_requests=get_settings().report_reads_per_minute, window_seconds=60)
    return principal


def _bulk_read(principal: Principal) -> Principal:
    check_rate_limit(_MEMBER_WRITE_BUCKETS, (principal.tenant_id, principal.user_id), max_requests=MEMBER_WRITES_PER_MINUTE,
                     window_seconds=60)
    return principal


def report_export(principal: Principal = Depends(report_reader)) -> Principal:
    """An export of a number or its list: a bulk read, so it counts against the write rate limit."""
    return _bulk_read(principal)


def report_team_export(principal: Principal = Depends(report_viewer)) -> Principal:
    """An export of the team's numbers or the monthly report, by a manager or the auditor."""
    return _bulk_read(principal)


def report_summary_write(request: Request, principal: Principal = Depends(report_viewer)) -> Principal:
    """A manager's or the auditor's choice of the summary by e-mail (roadmap MR6): CSRF and the member rate limit."""
    return member_write(request, principal)
