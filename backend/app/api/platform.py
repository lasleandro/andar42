"""The platform console's API (`/api/v1/platform`, roadmap FC7 step 0), for Kognita's platform operators only.

Anyone else, an office administrator included, gets 404 on every route: the console does not exist for them. The
operator role is held by the person (`User.platform_operator`), not by any tenant membership; the session is the
ordinary one. Operators grant and remove the role of one another (`/operators`, roadmap TP2). Writes check CSRF and are
rate-limited like the settings' writes.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Tenant, User
from ..services import platform_console
from ..services.csrf import require_csrf_header
from ..services.rate_limit import check_rate_limit

router = APIRouter(prefix="/api/v1/platform", tags=["platform"])

WRITES_PER_MINUTE = 30
_WRITE_BUCKETS: dict = {}
DEFAULT_PAGE = 50
MAX_PAGE = 200


def _not_found():
    return api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Not found.")


def platform_operator(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> Principal:
    """The person holds the platform operator role; anyone else gets 404."""
    user = db.get(User, principal.user_id)
    if user is None or not user.platform_operator:
        raise _not_found()
    return principal


def operator_write(request: Request, principal: Principal = Depends(platform_operator)) -> Principal:
    require_csrf_header(request)
    check_rate_limit(_WRITE_BUCKETS, principal.user_id, max_requests=WRITES_PER_MINUTE, window_seconds=60)
    return principal


class TenantIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Annotated[str, StringConstraints(min_length=2, max_length=63)]
    name: Annotated[str, StringConstraints(min_length=1, max_length=255, strip_whitespace=True)]
    domain: Annotated[str, StringConstraints(min_length=3, max_length=253)]
    admin_email: Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)]
    jit: bool = False


class OperatorIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)]


class StatusIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["active", "suspended"]


_REFUSED = {"invalid": (status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        "Check the key, the domain and that the administrator's address is in the domain."),
            "conflict": (status.HTTP_409_CONFLICT, error_codes.CONFLICT, "A tenant with this key or domain exists.")}


@router.get("/tenants")
def list_tenants(principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    return {"data": platform_console.list_tenants(db)}


@router.post("/tenants", status_code=status.HTTP_201_CREATED)
def create_tenant(body: TenantIn, principal: Principal = Depends(operator_write), db: Session = Depends(get_db)) -> dict:
    try:
        tenant, _ = platform_console.create_tenant(db, key=body.key, name=body.name, domain=body.domain,
                                                   admin_email=body.admin_email, jit=body.jit, actor_user_id=principal.user_id)
    except platform_console.ConsoleRefused as refused:
        code, error, text = _REFUSED[refused.reason]
        raise api_error(code, error, text) from None
    db.commit()
    return {"data": platform_console.tenant_body(tenant)}


@router.put("/tenants/{tenant_id}/status")
def set_tenant_status(tenant_id: int, body: StatusIn, principal: Principal = Depends(operator_write),
                      db: Session = Depends(get_db)) -> dict:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise _not_found()
    if tenant.id == principal.tenant_id and body.status == "suspended":
        raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "The console's own office cannot be suspended from it.")
    try:
        platform_console.set_status(db, tenant, body.status, principal.user_id)
    except platform_console.ConsoleRefused as refused:
        code, error, _ = _REFUSED[refused.reason]
        raise api_error(code, error, "A retired tenant stays retired.") from None
    db.commit()
    return {"data": platform_console.tenant_body(tenant)}


@router.get("/operators")
def list_operators(principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    return {"data": platform_console.list_operators(db)}


@router.put("/operators")
def grant_operator(body: OperatorIn, principal: Principal = Depends(operator_write), db: Session = Depends(get_db)) -> dict:
    """Give the platform role to a person who has signed in once; recorded in the console's trail."""
    try:
        user = platform_console.set_operator(db, body.email, True, principal.user_id)
    except platform_console.ConsoleRefused:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        "No person with this address has signed in yet.") from None
    db.commit()
    return {"data": {"user_id": user.id, "email": user.email}}


@router.delete("/operators/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_operator(user_id: int, principal: Principal = Depends(operator_write), db: Session = Depends(get_db)) -> Response:
    """Take the platform role away; an operator cannot take their own, so the platform is not left without one."""
    if user_id == principal.user_id:
        raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "An operator cannot remove their own platform role.")
    user = db.get(User, user_id)
    if user is None or not user.platform_operator:
        raise _not_found()
    platform_console.set_operator(db, user.email, False, principal.user_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/events")
def list_events(before: int | None = Query(None, gt=0), limit: int = Query(DEFAULT_PAGE, ge=1, le=MAX_PAGE),
                principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    page, cursor = platform_console.events(db, limit, before)
    return {"data": page, "next_cursor": cursor}
