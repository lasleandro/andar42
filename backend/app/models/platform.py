"""Platform tables: people, tenants, memberships, invitations and the audit trail.

Extracted from Kirya Core's `models/database.py` and freed from the ontology graph
(docs/COPIED_FROM_KIRYA_2026-12-21.md lists what was cut).
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, event
from sqlalchemy.orm import relationship

from .base import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """A person who can sign in. A person belongs to tenants through `TenantMembership`.

    Passwords are stored as bcrypt hashes, never in plain text; a person who signs in only through
    an identity provider has `local_auth_state = 'none'` and no hash.
    """

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "(local_auth_state = 'enabled' AND password_hash IS NOT NULL AND length(password_hash) > 0) OR "
            "(local_auth_state = 'pending') OR "
            "(local_auth_state = 'none' AND password_hash IS NULL)",
            name="ck_users_local_auth_state_hash",
        ),
    )

    id = Column(Integer, primary_key=True)
    username = Column(String(150), nullable=False, unique=True, index=True)
    email = Column(String(255), nullable=True, unique=True, index=True)
    password_hash = Column(String(255), nullable=True)
    local_auth_state = Column(String(20), nullable=False, default="none", server_default="none")
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")
    # Incremented on sign-out or when a credential or identity is lost, so older sessions stop being accepted.
    session_version = Column(Integer, nullable=False, default=0, server_default="0")
    # Why the account is in its state: 'active', 'pending_invitation', ...; `is_active` stays the sign-in gate.
    status = Column(String(20), nullable=False, default="active", server_default="active")
    # The pixel avatar: seven choices from `services.avatars.OPTIONS`, valid in every tenant. Null until the person
    # chooses; a character derived from the id stands in meanwhile. No photo is ever stored.
    avatar = Column(JSON, nullable=True)
    # A Kognita platform operator (FC7 step 0): reaches the platform console. Held by the person, never through a
    # tenant membership, and granted only by `scripts/platform_operator.py`.
    platform_operator = Column(Boolean, nullable=False, default=False, server_default="false")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    memberships = relationship("TenantMembership", back_populates="user")


class PlatformEvent(Base):
    """The platform console's own trail (FC7 step 0): who did what to which tenant, when and from where. It belongs
    to no tenant, so no tenant's trail shows it, and only the console reads it."""

    __tablename__ = "platform_events"

    id = Column(Integer, primary_key=True)
    action = Column(String(64), nullable=False, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    details = Column(JSON, nullable=False, default=dict)
    client_address = Column(String(64), nullable=True)
    user_agent = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now, index=True)


class Tenant(Base):
    """An isolated organization: the boundary of every piece of customer data."""

    __tablename__ = "tenants"
    __table_args__ = (UniqueConstraint("google_hosted_domain", name="uq_tenants_google_hosted_domain"),)

    id = Column(Integer, primary_key=True)
    tenant_key = Column(String(128), nullable=False, unique=True, index=True)
    display_name = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    # The office's Google Workspace domain. The `hd` claim of a signed Google ID token, never a request hint, is
    # matched against it at sign-in. One domain per tenant.
    google_hosted_domain = Column(String(255), nullable=True)
    # Create a membership without any access when a person of the domain signs in without an invitation.
    google_jit_enabled = Column(Boolean, nullable=False, default=False, server_default="false")
    configuration = Column(JSON, nullable=False, default=dict)
    #: The platform's own tenant for simulating template drafts (roadmap WB4, D-WB8): no customer's, left out of the
    #: console's tenant list.
    sandbox = Column(Boolean, nullable=False, default=False, server_default="false")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), onupdate=_now)

    memberships = relationship("TenantMembership", back_populates="tenant")


class TenantMembership(Base):
    """A person's place in one tenant. What the person may do there is in `AccessGrant`."""

    __tablename__ = "tenant_memberships"
    __table_args__ = (
        UniqueConstraint("tenant_id", "user_id", name="uq_tenant_membership"),
        UniqueConstraint("tenant_id", "id", name="uq_tenant_memberships_tenant_id"),  # target of composite keys
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="active")
    # Who the person is in this office (roadmap TP4): keys of the office's lists (`services.team_profile`). They
    # describe the person and never authorize anything (decision D-TP1).
    profession = Column(String(64), nullable=True)
    seniority = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    tenant = relationship("Tenant", back_populates="memberships")
    user = relationship("User", back_populates="memberships")


class UserInvitation(Base):
    """A single-use, expiring invitation to a tenant, for one e-mail address.

    Redeemed when a Google account with that verified address and the tenant's domain signs in: Google proves the
    address, so no bearer token travels. `token_hash` is kept for link invitations (local accounts, D-20)."""

    __tablename__ = "user_invitations"
    __table_args__ = (Index("ix_user_invitations_tenant_user", "tenant_id", "user_id"),
                      Index("ix_user_invitations_normalized_recipient", "normalized_recipient"))

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    token_hash = Column(String(128), nullable=True, unique=True, index=True)
    normalized_recipient = Column(String(255), nullable=False)
    # The access grants the membership receives when the invitation is redeemed: [{"role": ..., "project_id": ...}].
    initial_grants = Column(JSON, nullable=False, default=list)
    # How the bearer reached the invitee: "email" or "link" (handed over by the administrator). Explicit, never inferred.
    delivery = Column(String(8), nullable=False, default="email", server_default="email")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    redeemed_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", foreign_keys=[user_id])


class IdempotencyKey(Base):
    """A creation request already handled, kept so a retry with the same `Idempotency-Key` gets the same answer.

    Scoped to the person and the tenant. The row is written before the work, so a concurrent retry waits on the unique
    index and then replays the first answer instead of creating twice."""

    __tablename__ = "idempotency_keys"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", "key", name="uq_idempotency_keys_scope"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    key = Column(String(128), nullable=False)
    # SHA-256 of the method, the path and the body: the same key with another request is refused.
    request_digest = Column(String(64), nullable=False)
    response_status = Column(Integer, nullable=True)
    response_body = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class AuditEvent(Base):
    """Tenant-scoped evidence of a state change: who, what, when and from where."""

    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_action_created_at", "action", "created_at"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(128), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(128), nullable=False)
    details = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now, index=True)
    # The case the event belongs to, when it belongs to one (cases arrive in FC4), so a case's history is one query.
    case_id = Column(Integer, nullable=True, index=True)
    # What set the change in motion beyond the person: `kind:id`, such as `run:42` or `notification:7`.
    cause = Column(String(128), nullable=True)
    # The AI client a call came from (the OAuth `client_id`); NULL for actions that did not come through MCP.
    client_id = Column(String(512), nullable=True, index=True)
    # Where the change came from; NULL for rows written outside a request (workers, startup tasks).
    client_address = Column(String(64), nullable=True)
    user_agent = Column(String(256), nullable=True)

    tenant = relationship("Tenant")
    actor = relationship("User")


@event.listens_for(AuditEvent, "before_insert")
def _stamp_audit_origin(_mapper, _connection, target: AuditEvent) -> None:
    """Stamp the request origin onto an event that did not set one (ported from Kirya Core).

    `is None` rather than a truth test, so a writer that deliberately recorded an empty origin keeps it."""
    from ..services.request_context import current_client_address, current_user_agent

    if target.client_address is None:
        target.client_address = current_client_address()
    if target.user_agent is None:
        target.user_agent = current_user_agent()
