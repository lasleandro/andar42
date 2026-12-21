"""Platform tables: people, tenants, memberships, invitations and the audit trail.

Extracted from Kirya Core's `models/database.py` and freed from the ontology graph
(docs/COPIED_FROM_KIRYA_2026-12-21.md lists what was cut).
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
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
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    memberships = relationship("TenantMembership", back_populates="user")


class Tenant(Base):
    """An isolated organization: the boundary of every piece of customer data."""

    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True)
    tenant_key = Column(String(128), nullable=False, unique=True, index=True)
    display_name = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    configuration = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), onupdate=_now)

    memberships = relationship("TenantMembership", back_populates="tenant")


class TenantMembership(Base):
    """A person's role inside one tenant."""

    __tablename__ = "tenant_memberships"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", name="uq_tenant_membership"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(32), nullable=False)
    status = Column(String(20), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    tenant = relationship("Tenant", back_populates="memberships")
    user = relationship("User", back_populates="memberships")


class UserInvitation(Base):
    """A single-use, expiring invitation. Only the digest of the bearer token is stored."""

    __tablename__ = "user_invitations"
    __table_args__ = (Index("ix_user_invitations_tenant_user", "tenant_id", "user_id"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(128), nullable=False, unique=True, index=True)
    normalized_recipient = Column(String(255), nullable=True)
    # How the bearer reached the invitee: "email" or "link" (handed over by the administrator). Explicit, never inferred.
    delivery = Column(String(8), nullable=False, default="email", server_default="email")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    redeemed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", foreign_keys=[user_id])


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
    # The AI client a call came from (the OAuth `client_id`); NULL for actions that did not come through MCP.
    client_id = Column(String(512), nullable=True, index=True)
    # Where the change came from; NULL for rows written outside a request (workers, startup tasks).
    client_address = Column(String(64), nullable=True)
    user_agent = Column(String(256), nullable=True)

    tenant = relationship("Tenant")
    actor = relationship("User")
