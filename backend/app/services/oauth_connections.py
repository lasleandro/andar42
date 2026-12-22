"""The assistants connected under a person's name (roadmap MR5 step 1), copied and reduced from Kirya Core's connected
apps (`GET /oauth/connected-apps`, `DELETE /oauth/connected-apps/{grant_id}`).

A connection is a live family of tokens: its current refresh token is neither rotated, revoked nor expired. A person
sees theirs in every office and revokes one at once; an office's administrator sees the people connected with each
assistant and disconnects one. Either way the family is revoked, so the next call answers 401.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..core.database import set_tenant_context
from ..models import OAuthClient, OAuthToken, Tenant, TenantMembership, User
from .audit import record_event
from .team import display_name

MAX_LISTED = 100


def _live(now: datetime):
    return (OAuthToken.kind == "refresh", OAuthToken.revoked_at.is_(None), OAuthToken.rotated_at.is_(None),
            OAuthToken.expires_at > now)


def _connected_at():
    """When a family started: its first token."""
    return (select(OAuthToken.family_id, func.min(OAuthToken.created_at).label("at"))
            .group_by(OAuthToken.family_id).subquery())


def mine(db: Session, principal: Principal, now: datetime) -> list[dict]:
    """The person's connections in each office they belong to. The session is bound back to its tenant after."""
    tenants = db.execute(select(Tenant.id, Tenant.display_name).join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
                         .where(TenantMembership.user_id == principal.user_id, TenantMembership.status == "active")
                         .order_by(Tenant.display_name)).all()
    found: list[dict] = []
    try:
        for tenant_id, tenant_name in tenants:
            set_tenant_context(db, tenant_id)
            started = _connected_at()
            rows = db.execute(select(OAuthToken.family_id, OAuthClient.client_name, started.c.at)
                              .join(OAuthClient, OAuthClient.client_id == OAuthToken.client_id)
                              .join(started, started.c.family_id == OAuthToken.family_id)
                              .where(OAuthToken.user_id == principal.user_id, *_live(now))
                              .order_by(started.c.at.desc()).limit(MAX_LISTED)).all()
            found += [{"tenant_id": tenant_id, "tenant": tenant_name, "connection_id": family, "client_name": name,
                       "connected_at": at.isoformat()} for family, name, at in rows]
    finally:
        principal.bind(db)
    return found


def _revoke(db: Session, principal: Principal, tenant_id: int, where, now: datetime, action: str, details: dict) -> int:
    revoked = db.execute(update(OAuthToken).where(OAuthToken.revoked_at.is_(None), *where).values(revoked_at=now)).rowcount
    if revoked:
        record_event(db, tenant_id=tenant_id, actor_user_id=principal.user_id, action=action,
                     resource_type="oauth_client", resource_id=details.pop("client_id"), details=details)
    return revoked


def revoke_mine(db: Session, principal: Principal, tenant_id: int, family_id: str, now: datetime) -> bool:
    """End one of the person's connections, in an office they belong to. False: no such connection of theirs."""
    member = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == principal.user_id,
                                                         TenantMembership.tenant_id == tenant_id,
                                                         TenantMembership.status == "active"))
    if member is None:
        return False
    try:
        set_tenant_context(db, tenant_id)
        client_id = db.scalar(select(OAuthToken.client_id).where(OAuthToken.family_id == family_id,
                                                                 OAuthToken.user_id == principal.user_id).limit(1))
        if client_id is None:
            return False
        revoked = _revoke(db, principal, tenant_id, (OAuthToken.family_id == family_id,
                                                     OAuthToken.user_id == principal.user_id), now,
                          "oauth.connection_revoked", {"client_id": client_id, "by": "self"})
        db.flush()  # the trail's row belongs to that office: written before the session goes back to its own
        return revoked > 0
    finally:
        principal.bind(db)


def people_of(db: Session, client_ids: list[str], now: datetime) -> dict[str, list[dict]]:
    """Who is connected with each of these clients in the session's office, by client."""
    found: dict[str, list[dict]] = {client_id: [] for client_id in client_ids}
    if not client_ids:
        return found
    rows = db.execute(select(OAuthToken.client_id, User.id, User.email, func.min(OAuthToken.created_at))
                      .join(User, User.id == OAuthToken.user_id)
                      .where(OAuthToken.client_id.in_(client_ids), *_live(now))
                      .group_by(OAuthToken.client_id, User.id, User.email).order_by(User.email).limit(MAX_LISTED)).all()
    for client_id, user_id, email, at in rows:
        found[client_id].append({"user_id": user_id, "name": display_name(email, user_id), "connected_at": at.isoformat()})
    return found


def disconnect(db: Session, principal: Principal, key: str, client_ids: list[str], user_id: int, now: datetime) -> bool:
    """End a person's connections with an assistant (`key`: its platform client, or the host of the office's own
    clients `client_ids`) in the office."""
    return _revoke(db, principal, principal.tenant_id, (OAuthToken.client_id.in_(client_ids), OAuthToken.user_id == user_id),
                   now, "oauth.connection_revoked", {"client_id": key, "by": "admin", "user_id": user_id}) > 0
