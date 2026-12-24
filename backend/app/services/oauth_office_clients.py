"""An office's own AI client (roadmap MR5 step 1), copied and reduced from Kirya Core's
`services/oauth_dedicated_clients.py`.

Gemini Enterprise connects a custom MCP server with OAuth that the office's Google administrator configures by hand,
and it always sends a client secret. So the office's administrator issues, in the AI clients screen, a confidential
client for their office only. It is accepted in that office only (`ai_client_policy.is_client_allowed`). It is issued
from a host entry (`HOSTS`), whose return address is the only one it gets. The secret is shown once and stored as a
SHA-256 digest; `/token` compares digests in constant time. PKCE stays required.
"""

from __future__ import annotations

import secrets
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import error_codes
from ..config import get_settings
from ..core import crypto
from ..core.access import Principal
from ..models import OAuthClient, OAuthToken, Tenant
from .ai_client_policy import AiClientPolicyError, acknowledge_egress
from .audit import record_event
from .oauth_server import SCOPE, digest

SECRET_PREFIX = "a42cs_"


def hosts() -> dict[str, dict]:
    """The assistants an office issues its own client for: name and return addresses (from `.env`)."""
    return {"gemini-enterprise": {"client_name": "Gemini Enterprise",
                                  "redirect_uris": [get_settings().gemini_enterprise_redirect_uri]}}


def _new_secret() -> tuple[str, str]:
    secret = SECRET_PREFIX + secrets.token_urlsafe(32)
    return secret, digest(secret)


def _payload(row: OAuthClient) -> dict:
    return {"client_id": row.client_id, "client_name": row.client_name, "host": row.host, "status": row.status,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "secret_rotated_at": row.secret_rotated_at.isoformat() if row.secret_rotated_at else None}


def _record(db: Session, principal: Principal, action: str, row: OAuthClient) -> None:
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action=f"oauth.{action}",
                 resource_type="oauth_client", resource_id=row.client_id, details={"host": row.host},
                 client_id=row.client_id)


def office_clients(db: Session, tenant_id: int) -> list[dict]:
    """The office's active clients of its own."""
    rows = db.scalars(select(OAuthClient).where(OAuthClient.tenant_id == tenant_id, OAuthClient.status == "active")
                      .order_by(OAuthClient.id))
    return [_payload(row) for row in rows]


def _owned(db: Session, tenant_id: int, client_id: str) -> OAuthClient:
    row = db.scalars(select(OAuthClient).where(OAuthClient.client_id == client_id, OAuthClient.tenant_id == tenant_id,
                                               OAuthClient.status == "active")).one_or_none()
    if row is None:
        raise AiClientPolicyError(error_codes.NOT_FOUND, "Client not found.")
    return row


def issue(db: Session, principal: Principal, host: str, acknowledged: bool, now: datetime) -> tuple[dict, str]:
    """Issue the office's client for `host`; return it and its secret, which is never shown again."""
    profile = hosts().get(host)
    if profile is None:
        raise AiClientPolicyError(error_codes.NOT_FOUND, "Unknown assistant.")
    if not acknowledged:
        raise AiClientPolicyError(error_codes.AI_CLIENT_EGRESS_ACK_REQUIRED,
                                  "Acknowledge that answers are stored by the AI provider.")
    tenant = db.get(Tenant, principal.tenant_id)
    secret, secret_digest = _new_secret()
    row = OAuthClient(client_id=f"andar42-{tenant.tenant_key}-{host}-{secrets.token_hex(4)}"[:255],
                      client_name=f"{profile['client_name']} ({tenant.display_name})"[:150],
                      redirect_uris=list(profile["redirect_uris"]), status="active", scopes=SCOPE,
                      tenant_id=principal.tenant_id,
                      host=host, secret_digest=secret_digest, created_by=principal.user_id, created_at=now)
    db.add(row)
    acknowledge_egress(db, principal, now)
    db.flush()
    _record(db, principal, "office_client_issued", row)
    return _payload(row), secret


def rotate(db: Session, principal: Principal, client_id: str, now: datetime) -> str:
    """A new secret; the old one stops working at once. Connections made before keep working until revoked."""
    row = _owned(db, principal.tenant_id, client_id)
    secret, row.secret_digest = _new_secret()
    row.secret_rotated_at = now
    _record(db, principal, "office_client_rotated", row)
    return secret


def revoke(db: Session, principal: Principal, client_id: str, now: datetime) -> None:
    """Disable the client and end every connection made with it."""
    row = _owned(db, principal.tenant_id, client_id)
    row.status = "disabled"
    db.execute(update(OAuthToken).where(OAuthToken.client_id == client_id, OAuthToken.revoked_at.is_(None))
               .values(revoked_at=now))
    _record(db, principal, "office_client_revoked", row)


def authenticate(db: Session, client_id: str, secret: str | None) -> bool | None:
    """The `/token` check: True for the right secret, False for a wrong or missing one or a disabled client, None for
    a client without a secret (a public one, held by PKCE alone)."""
    row = db.execute(select(OAuthClient.secret_digest, OAuthClient.status)
                     .where(OAuthClient.client_id == client_id)).one_or_none()
    if row is None or row.secret_digest is None:
        return None
    if row.status != "active" or not secret:
        return False
    return crypto.tokens.equal(digest(secret), row.secret_digest)
