"""The person's side of the OAuth server, and the tenant's allowed AI assistants (roadmap FC6 step 4).

- `GET /api/v1/oauth/requests/{id}` and `POST .../decision`: the consent page. The person is signed in; the tenant is
  the one of their session. A client the tenant does not allow is refused (403 `AI_CLIENT_NOT_ALLOWED`).
- `GET /api/v1/ai-clients` and `PUT /api/v1/ai-clients/{client_id}`: the tenant admin allows an assistant, or stops
  allowing it, which revokes its tokens in the tenant.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Tenant
from ..services import oauth_server
from .guards import member_write, settings_admin, settings_write

router = APIRouter(prefix="/api/v1", tags=["oauth"])


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approve: bool


class AllowedIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allowed: bool


def _pending(db: Session, request_id: str):
    found = oauth_server.pending_request(db, request_id[:64], datetime.now(timezone.utc))
    if found is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Authorization request not found.")
    return found


@router.get("/oauth/requests/{request_id}")
def authorization_request(request_id: str, principal: Principal = Depends(get_principal),
                          db: Session = Depends(get_db)) -> dict:
    """What the person is asked to allow: the assistant, what it may read, and in which tenant."""
    request, client = _pending(db, request_id)
    tenant = db.get(Tenant, principal.tenant_id)
    return {"data": {"client_name": client.client_name, "scopes": request.scopes.split(),
                     "tenant": tenant.display_name, "allowed": oauth_server.is_allowed(db, client.client_id)}}


@router.post("/oauth/requests/{request_id}/decision")
def decide_authorization(request_id: str, body: DecisionIn, http: Request, principal: Principal = Depends(member_write),
                         db: Session = Depends(get_db)) -> dict:
    """Approve or deny; the answer says where to send the browser back to the assistant."""
    request, _ = _pending(db, request_id)
    try:
        redirect = oauth_server.decide(db, principal, request, body.approve, http.app.state.settings.public_base_url,
                                       datetime.now(timezone.utc))
    except oauth_server.OAuthServerError:
        raise api_error(status.HTTP_403_FORBIDDEN, error_codes.AI_CLIENT_NOT_ALLOWED,
                        "This assistant is not allowed in this tenant.") from None
    db.commit()
    return {"data": {"redirect_to": redirect}}


@router.get("/ai-clients")
def list_ai_clients(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The assistants the platform knows, and which ones the tenant allows."""
    return {"data": oauth_server.clients_of_tenant(db)}


@router.put("/ai-clients/{client_id}")
def set_ai_client(client_id: str, body: AllowedIn, principal: Principal = Depends(settings_write),
                  db: Session = Depends(get_db)) -> dict:
    """Allow an assistant in the tenant, or stop allowing it (its tokens here are revoked at once)."""
    if not oauth_server.set_allowed(db, principal, client_id[:255], body.allowed, datetime.now(timezone.utc)):
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Assistant not found.")
    db.commit()
    principal.bind(db)
    return {"data": oauth_server.clients_of_tenant(db)}
