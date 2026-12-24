"""The platform console's API (`/api/v1/platform`, roadmap FC7 step 0), for Kognita's platform operators only.

Anyone else, an office administrator included, gets 404 on every route: the console does not exist for them. The
operator role is held by the person (`User.platform_operator`), not by any tenant membership; the session is the
ordinary one. Operators grant and remove the role of one another (`/operators`, roadmap TP2), and register the AI
assistants the platform knows (`/ai-clients`, roadmap CA). Writes check CSRF and are rate-limited like the settings'
writes; changing an assistant's return addresses also needs a sign-in of the last few minutes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Tenant, User
from ..mcp_adapter.oauth_provider import builder_resource
from ..services import ai_clients, platform_ai_clients, platform_console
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


#: How recent a sign-in must be to change an assistant's return addresses (roadmap CA2, D-CA5).
RECENT_SIGN_IN_MINUTES = 5


def recent_operator_write(principal: Principal = Depends(operator_write)) -> Principal:
    """An operator's write by a person who signed in with Google in the last `RECENT_SIGN_IN_MINUTES`: a session
    taken from their browser cannot sign in again, since that needs their Google account."""
    age = datetime.now(timezone.utc).timestamp() - principal.signed_in_at
    if not 0 <= age <= RECENT_SIGN_IN_MINUTES * 60:
        raise api_error(status.HTTP_403_FORBIDDEN, error_codes.RECENT_SIGN_IN_REQUIRED, "Sign in again to continue.")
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


# ── AI assistants (roadmap CA) ───────────────────────────────────────────────

ClientId = Annotated[str, StringConstraints(min_length=3, max_length=255, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]+$")]
Scope = Literal["andar42:read", "andar42:build"]
RedirectUri = Annotated[str, StringConstraints(min_length=1, max_length=platform_ai_clients.MAX_REDIRECT_LENGTH)]
Name = Annotated[str, StringConstraints(min_length=1, max_length=platform_ai_clients.MAX_NAME)]
ConfirmName = Annotated[str, StringConstraints(max_length=platform_ai_clients.MAX_NAME)]


class AiClientIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: ClientId
    name: Name
    redirect_uris: list[RedirectUri] = Field(min_length=1, max_length=platform_ai_clients.MAX_REDIRECTS)
    scopes: list[Scope] = Field(default_factory=list, max_length=2)


class AiClientChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    scopes: list[Scope] = Field(max_length=2)
    confirm_name: ConfirmName | None = None


class RedirectsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    redirect_uris: list[RedirectUri] = Field(min_length=1, max_length=platform_ai_clients.MAX_REDIRECTS)
    confirm_name: ConfirmName


class AiClientStatusIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["active", "disabled"]
    confirm_name: ConfirmName | None = None


_AI_CLIENT_REFUSED = {
    "invalid": (status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "Check the marked field."),
    "conflict": (status.HTTP_409_CONFLICT, error_codes.CONFLICT, "An assistant with this client ID exists."),
    "confirm": (status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "Type the assistant's name to confirm."),
}


def _ai_client_refused(refused: platform_ai_clients.AiClientRefused) -> HTTPException:
    """The refusal, naming the field at fault so the dialog marks it (`redirect_uris.<line>` for an address)."""
    if refused.reason == "not_found":
        return _not_found()
    code, error, message = _AI_CLIENT_REFUSED[refused.reason]
    return HTTPException(status_code=code, detail={"code": error, "message": message, "field": refused.field})


def _ai_client_body(db: Session, client) -> dict:
    return {"data": platform_ai_clients.body(client, platform_ai_clients.reach(db, client.client_id))}


@router.get("/ai-clients")
def list_ai_clients(http: Request, principal: Principal = Depends(platform_operator),
                    db: Session = Depends(get_db)) -> dict:
    """The platform's assistants (not an office's own), with their uses, status, return addresses and reach, and the
    addresses to paste in an assistant's settings (the builder's only where it is on)."""
    settings = http.app.state.settings
    builder = builder_resource(settings)
    setup = ai_clients.endpoints(settings) | {"builder_url": builder}
    return {"data": {"assistants": platform_ai_clients.list_clients(db), "setup": setup}}


@router.get("/ai-clients/notices")
def ai_client_notices(principal: Principal = Depends(platform_operator), db: Session = Depends(get_db)) -> dict:
    """The return-address changes of the last days, shown to every operator."""
    return {"data": platform_ai_clients.notices(db)}


@router.post("/ai-clients", status_code=status.HTTP_201_CREATED)
def register_ai_client(body: AiClientIn, principal: Principal = Depends(operator_write),
                       db: Session = Depends(get_db)) -> dict:
    try:
        client = platform_ai_clients.register(db, client_id=body.client_id, name=body.name,
                                              redirect_uris=body.redirect_uris, scopes=body.scopes,
                                              actor_user_id=principal.user_id)
    except platform_ai_clients.AiClientRefused as refused:
        raise _ai_client_refused(refused) from None
    db.commit()
    return _ai_client_body(db, client)


@router.put("/ai-clients/{client_id}")
def change_ai_client(client_id: ClientId, body: AiClientChangeIn, principal: Principal = Depends(operator_write),
                     db: Session = Depends(get_db)) -> dict:
    """A new name and uses."""
    try:
        client = platform_ai_clients.change(db, client_id, name=body.name, scopes=body.scopes,
                                            confirm_name=body.confirm_name, actor_user_id=principal.user_id)
    except platform_ai_clients.AiClientRefused as refused:
        raise _ai_client_refused(refused) from None
    db.commit()
    return _ai_client_body(db, client)


@router.put("/ai-clients/{client_id}/redirect-uris")
def change_ai_client_redirects(client_id: ClientId, body: RedirectsIn,
                               principal: Principal = Depends(recent_operator_write),
                               db: Session = Depends(get_db)) -> dict:
    """New return addresses, after a recent sign-in and with the name typed; every operator is told."""
    signed_in_at = datetime.fromtimestamp(principal.signed_in_at, timezone.utc)
    try:
        client = platform_ai_clients.set_redirects(db, client_id, body.redirect_uris, confirm_name=body.confirm_name,
                                                   actor_user_id=principal.user_id, signed_in_at=signed_in_at)
    except platform_ai_clients.AiClientRefused as refused:
        raise _ai_client_refused(refused) from None
    db.commit()
    return _ai_client_body(db, client)


@router.put("/ai-clients/{client_id}/status")
def set_ai_client_status(client_id: ClientId, body: AiClientStatusIn, principal: Principal = Depends(operator_write),
                         db: Session = Depends(get_db)) -> dict:
    """Disable or enable again; disabling an assistant in use asks for its name."""
    try:
        client = platform_ai_clients.set_status(db, client_id, body.status, confirm_name=body.confirm_name,
                                                actor_user_id=principal.user_id)
    except platform_ai_clients.AiClientRefused as refused:
        raise _ai_client_refused(refused) from None
    db.commit()
    return _ai_client_body(db, client)
