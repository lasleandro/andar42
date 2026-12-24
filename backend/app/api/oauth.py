"""The person's side of the OAuth server, and the office's AI assistants (roadmap FC6 step 4, MR5).

Every member:
- `GET /api/v1/oauth/requests/{id}` and `POST .../decision`: the consent page. The person is signed in; the tenant is
  the one of their session. A client the tenant does not allow is refused (403 `AI_CLIENT_NOT_ALLOWED`); so is a
  request of the template builder (roadmap BM1) that is not a platform operator's, or of an assistant the console has
  not given the builder (roadmap CA1).
- `GET /api/v1/oauth/connected-apps` and `DELETE .../{tenant_id}/{connection_id}`: the assistants connected under the
  person's name, in every office, and ending one at once.
- `GET /api/v1/oauth/chat-clients`: what the person needs to connect their own assistant.

The office's administrator (`assistants.manage`):
- `GET /api/v1/ai-clients`: the policy and one row per assistant, with its people and setup values.
- `PUT /api/v1/ai-client-policy`: assistants on (`allowlist`) or off.
- `PUT /api/v1/ai-clients/{key}`: allow a platform assistant (with the egress acknowledgment) or stop it.
- `DELETE /api/v1/ai-clients/{key}/people/{user_id}`: disconnect a person.
- `POST /api/v1/ai-clients/{key}/office-clients`, `POST /api/v1/office-clients/{client_id}/secret`,
  `DELETE /api/v1/office-clients/{client_id}`: the office's own client (Gemini Enterprise): issued, rotated, revoked.
- `GET /api/v1/mcp-tools` and `PUT /api/v1/mcp-tools/{tool}`: every MCP tool, and one on or off for every assistant.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Path, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..mcp_adapter.tool_registry import SPECS
from ..models import Tenant
from ..services import ai_client_policy, ai_clients, mcp_tool_access, oauth_connections, oauth_office_clients, oauth_server
from ..services.ai_client_policy import AiClientPolicyError
from .guards import member_write, settings_admin, settings_write

router = APIRouter(prefix="/api/v1", tags=["oauth"])
_KEY = r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,254}$"
_REFUSALS = {error_codes.AI_CLIENT_EGRESS_ACK_REQUIRED: status.HTTP_400_BAD_REQUEST,
             error_codes.NOT_FOUND: status.HTTP_404_NOT_FOUND}


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approve: bool


class AllowedIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allowed: bool
    acknowledge_egress: bool = False


class PolicyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["off", "allowlist"]
    acknowledge_egress: bool = False


class ToolIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class IssueIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    acknowledge_egress: bool = False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _refused(refusal: AiClientPolicyError):
    return api_error(_REFUSALS[refusal.code], refusal.code, str(refusal))


def _not_found(what: str):
    return api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, f"{what} not found.")


def _pending(db: Session, request_id: str):
    found = oauth_server.pending_request(db, request_id[:64], _now())
    if found is None:
        raise _not_found("Authorization request")
    return found


# ── Every member ─────────────────────────────────────────────────────────────


@router.get("/oauth/requests/{request_id}")
def authorization_request(request_id: str, principal: Principal = Depends(get_principal),
                          db: Session = Depends(get_db)) -> dict:
    """What the person is asked to allow: the assistant, what it may read (or, for the builder, draft), and in which
    tenant."""
    request, client = _pending(db, request_id)
    tenant = db.get(Tenant, principal.tenant_id)
    allowed = oauth_server.may_approve(db, principal, request)
    return {"data": {"client_name": client.client_name, "scopes": request.scopes.split(), "tenant": tenant.display_name,
                     "builder": oauth_server.builds(request.scopes), "allowed": allowed}}


@router.post("/oauth/requests/{request_id}/decision")
def decide_authorization(request_id: str, body: DecisionIn, http: Request, principal: Principal = Depends(member_write),
                         db: Session = Depends(get_db)) -> dict:
    """Approve or deny; the answer says where to send the browser back to the assistant."""
    request, _ = _pending(db, request_id)
    try:
        redirect = oauth_server.decide(db, principal, request, body.approve, http.app.state.settings.public_base_url, _now())
    except oauth_server.OAuthServerError:
        raise api_error(status.HTTP_403_FORBIDDEN, error_codes.AI_CLIENT_NOT_ALLOWED,
                        "This assistant is not allowed in this tenant.") from None
    db.commit()
    return {"data": {"redirect_to": redirect}}


@router.get("/oauth/connected-apps")
def connected_apps(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The assistants connected under the person's name, in every office they belong to."""
    return {"data": oauth_connections.mine(db, principal, _now())}


@router.delete("/oauth/connected-apps/{tenant_id}/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_connected_app(tenant_id: int = Path(ge=1, le=2_147_483_647),
                         connection_id: str = Path(pattern=r"^[0-9a-f]{32}$"),
                         principal: Principal = Depends(member_write), db: Session = Depends(get_db)) -> None:
    """End one of the person's connections at once: the assistant's next call answers 401."""
    if not oauth_connections.revoke_mine(db, principal, tenant_id, connection_id, _now()):
        raise _not_found("Connection")
    db.commit()


@router.get("/oauth/chat-clients")
def chat_clients(http: Request, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The assistants the office allows, with the MCP address and client ID to paste in their connector settings."""
    return {"data": ai_clients.chat_clients(db, principal.tenant_id, http.app.state.settings)}


# ── The office's administrator ───────────────────────────────────────────────


def _screen(db: Session, principal: Principal, http: Request) -> dict:
    return {"data": ai_clients.screen(db, principal.tenant_id, http.app.state.settings, _now())}


def _clients_of(db: Session, principal: Principal, key: str) -> list[str]:
    found = ai_clients.assistant_clients(db, principal.tenant_id, key)
    if found is None:
        raise _not_found("Assistant")
    return found


@router.get("/ai-clients")
def list_ai_clients(http: Request, principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The policy, and every assistant with whether it is allowed, its tools, its people and its setup."""
    return _screen(db, principal, http)


@router.put("/ai-client-policy")
def set_ai_client_policy(body: PolicyIn, http: Request, principal: Principal = Depends(settings_write),
                         db: Session = Depends(get_db)) -> dict:
    """Assistants on for the office (those it allows) or off for all of them, from the next call."""
    try:
        ai_client_policy.set_mode(db, principal, body.mode, body.acknowledge_egress, _now())
    except AiClientPolicyError as refusal:
        raise _refused(refusal) from None
    db.commit()
    principal.bind(db)
    return _screen(db, principal, http)


@router.put("/ai-clients/{key}")
def set_ai_client(body: AllowedIn, http: Request, key: str = Path(pattern=_KEY),
                  principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> dict:
    """Allow a platform assistant (its answers leave the platform: acknowledged every time), or stop allowing it,
    which revokes its tokens here at once."""
    try:
        found = ai_client_policy.set_allowed(db, principal, key, body.allowed, body.acknowledge_egress, _now())
    except AiClientPolicyError as refusal:
        raise _refused(refusal) from None
    if not found:
        raise _not_found("Assistant")
    db.commit()
    principal.bind(db)
    return _screen(db, principal, http)


@router.get("/mcp-tools")
def mcp_tools(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """Every tool the assistants can call, by family, with who may call it and whether the office has it on."""
    return {"data": mcp_tool_access.catalogue(db)}


@router.put("/mcp-tools/{tool}")
def set_mcp_tool(body: ToolIn, tool: str = Path(pattern=r"^[a-z][a-z0-9_]{0,99}$"),
                 principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> dict:
    """Switch one tool on or off for every assistant: off, it leaves every list and answers as unknown."""
    if tool not in SPECS:
        raise _not_found("Tool")
    mcp_tool_access.set_tool(db, principal, tool, body.enabled)
    db.commit()
    principal.bind(db)
    return {"data": mcp_tool_access.catalogue(db)}


@router.delete("/ai-clients/{key}/people/{user_id}")
def disconnect_person(http: Request, key: str = Path(pattern=_KEY), user_id: int = Path(ge=1, le=2_147_483_647),
                      principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> dict:
    """End a person's connections with an assistant in the office."""
    clients = _clients_of(db, principal, key)
    if not clients or not oauth_connections.disconnect(db, principal, key, clients, user_id, _now()):
        raise _not_found("Connection")
    db.commit()
    principal.bind(db)
    return _screen(db, principal, http)


@router.post("/ai-clients/{key}/office-clients", status_code=status.HTTP_201_CREATED)
def issue_office_client(body: IssueIn, key: str = Path(pattern=_KEY), principal: Principal = Depends(settings_write),
                        db: Session = Depends(get_db)) -> dict:
    """Issue the office's own client for the assistant; its secret is in this answer only."""
    try:
        client, secret = oauth_office_clients.issue(db, principal, key, body.acknowledge_egress, _now())
    except AiClientPolicyError as refusal:
        raise _refused(refusal) from None
    db.commit()
    return {"data": client | {"client_secret": secret}}


@router.post("/office-clients/{client_id}/secret")
def rotate_office_client(client_id: str = Path(pattern=_KEY), principal: Principal = Depends(settings_write),
                         db: Session = Depends(get_db)) -> dict:
    """A new secret, in this answer only; the old one stops working at once."""
    try:
        secret = oauth_office_clients.rotate(db, principal, client_id, _now())
    except AiClientPolicyError as refusal:
        raise _refused(refusal) from None
    db.commit()
    return {"data": {"client_id": client_id, "client_secret": secret}}


@router.delete("/office-clients/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_office_client(client_id: str = Path(pattern=_KEY), principal: Principal = Depends(settings_write),
                         db: Session = Depends(get_db)) -> None:
    """Disable the office's client and end every connection made with it."""
    try:
        oauth_office_clients.revoke(db, principal, client_id, _now())
    except AiClientPolicyError as refusal:
        raise _refused(refusal) from None
    db.commit()
