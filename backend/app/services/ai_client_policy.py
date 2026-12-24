"""Which AI assistants may connect to an office (roadmap MR5 step 1), copied and reduced from Kirya Core's
`services/tenant_ai_client_policy.py`.

`MCP_ENABLED` is the platform's ceiling; within it the office's administrator chooses, since opening the office's data
to a third party is the office's decision. Two modes:

- ``off`` (also with no policy row): no assistant may connect;
- ``allowlist``: the platform's assistants the office allowed (`tenant_ai_clients`), and the office's own clients.

`is_client_allowed` is the one rule. It is checked at consent, at code exchange and refresh, and on every MCP call, so
a change acts on the next call. Every assistant here is hosted by its vendor, so allowing one asks, every time, for the
acknowledgment that its answers are stored by the AI provider (D-MR15). Kirya's access levels and its
`dedicated_only` mode are not copied.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..models import OAuthClient, OAuthToken, TenantAiClient, TenantAiClientPolicy
from ..models.oauth import CLIENT_SCOPE_SETS
from .audit import record_event

#: The scope sets of an assistant offered to the offices (`oauth_server.SCOPE`, given on the console, roadmap CA1).
_OFFERED = tuple(scopes for scopes in CLIENT_SCOPE_SETS if "andar42:read" in scopes.split())


class AiClientPolicyError(ValueError):
    """A refused change of the policy, with its `error_codes` code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def effective_mode(db: Session, tenant_id: int) -> str:
    policy = db.get(TenantAiClientPolicy, tenant_id)
    return policy.mode if policy is not None else "off"


def office_of(db: Session, client_id: str) -> int | None:
    """The office an active client of its own was issued for; None for a platform client."""
    return db.scalar(select(OAuthClient.tenant_id).where(OAuthClient.client_id == client_id,
                                                         OAuthClient.status == "active"))


def is_client_allowed(db: Session, tenant_id: int, client_id: str) -> bool:
    """Whether `client_id` may consent, exchange, refresh and call in `tenant_id` now. An office's own client is
    accepted in that office only; a platform client where the office allowed it."""
    if effective_mode(db, tenant_id) == "off":
        return False
    owner = office_of(db, client_id)
    if owner is not None:
        return owner == tenant_id
    return db.scalar(select(TenantAiClient.id).where(TenantAiClient.tenant_id == tenant_id,
                                                     TenantAiClient.client_id == client_id)) is not None


def platform_clients(db: Session) -> list[OAuthClient]:
    """The active assistants offered to the offices, which every office can allow (not an office's own)."""
    return list(db.scalars(select(OAuthClient).where(OAuthClient.status == "active", OAuthClient.tenant_id.is_(None),
                                                     OAuthClient.scopes.in_(_OFFERED))
                           .order_by(OAuthClient.client_name)))


def _policy_row(db: Session, tenant_id: int, now: datetime) -> TenantAiClientPolicy:
    policy = db.get(TenantAiClientPolicy, tenant_id)
    if policy is None:
        policy = TenantAiClientPolicy(tenant_id=tenant_id, mode="off", updated_at=now)
        db.add(policy)
    return policy


def acknowledge_egress(db: Session, principal: Principal, now: datetime) -> None:
    """Record the administrator's acknowledgment; the caller commits with what it was given for."""
    policy = _policy_row(db, principal.tenant_id, now)
    policy.egress_acknowledged_by, policy.egress_acknowledged_at = principal.user_id, now


def policy_of(db: Session, tenant_id: int) -> dict:
    policy = db.get(TenantAiClientPolicy, tenant_id)
    acknowledged = policy.egress_acknowledged_at if policy is not None else None
    return {"mode": effective_mode(db, tenant_id),
            "egress_acknowledged_at": acknowledged.isoformat() if acknowledged else None}


def set_mode(db: Session, principal: Principal, mode: str, acknowledged: bool, now: datetime) -> None:
    """Turn assistants on (`allowlist`) or off for the office. Turning them on while one is allowed needs the
    acknowledgment, given now or before."""
    policy = _policy_row(db, principal.tenant_id, now)
    if acknowledged:
        policy.egress_acknowledged_by, policy.egress_acknowledged_at = principal.user_id, now
    any_allowed = db.scalar(select(TenantAiClient.id).limit(1)) is not None
    if mode == "allowlist" and any_allowed and policy.egress_acknowledged_at is None:
        raise AiClientPolicyError(error_codes.AI_CLIENT_EGRESS_ACK_REQUIRED,
                                  "Acknowledge that answers are stored by the AI provider.")
    previous, policy.mode, policy.updated_by, policy.updated_at = policy.mode, mode, principal.user_id, now
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="oauth.policy_updated",
                 resource_type="tenant", resource_id=principal.tenant_id,
                 details={"mode": mode, "previous_mode": previous, "egress_acknowledged": acknowledged})


def set_allowed(db: Session, principal: Principal, client_id: str, allowed: bool, acknowledged: bool,
                now: datetime) -> bool:
    """Allow a platform assistant in the office (with the acknowledgment, every time), or stop allowing it, which
    revokes its tokens here. False: no such assistant."""
    if client_id not in {client.client_id for client in platform_clients(db)}:
        return False
    if allowed and not acknowledged:
        raise AiClientPolicyError(error_codes.AI_CLIENT_EGRESS_ACK_REQUIRED,
                                  "Acknowledge that answers are stored by the AI provider.")
    current = db.scalars(select(TenantAiClient).where(TenantAiClient.client_id == client_id)).one_or_none()
    if allowed == (current is not None):
        return True
    if allowed:
        acknowledge_egress(db, principal, now)
        db.add(TenantAiClient(tenant_id=principal.tenant_id, client_id=client_id, allowed_by=principal.user_id))
    else:
        db.delete(current)
        db.execute(update(OAuthToken).where(OAuthToken.client_id == client_id, OAuthToken.revoked_at.is_(None))
                   .values(revoked_at=now))
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id,
                 action="oauth.client_allowed" if allowed else "oauth.client_disallowed", resource_type="oauth_client",
                 resource_id=client_id, details={"egress_acknowledged": allowed})
    return True


def allowed_clients(db: Session) -> set[str]:
    """The platform assistants the session's office allowed."""
    return set(db.scalars(select(TenantAiClient.client_id)))
