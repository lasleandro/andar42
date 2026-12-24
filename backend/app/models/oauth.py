"""The OAuth server in front of `/mcp/` (roadmap FC6 step 4), reduced from Kirya Core's `models/oauth.py`.

A person connects the office's AI assistant by signing in and consenting; no token is copied by hand. The clients are
registered by the platform (no dynamic registration), or issued by an office for itself (Gemini Enterprise, roadmap
MR5); each tenant has a policy and lists the ones it allows. Every secret (code, access and refresh token, an office's
client secret) is stored as a SHA-256 digest of a random value.

An authorization request has no tenant until the person approves it (they choose by signing in), so its policy also
lets a session read a request with no tenant. Codes and tokens are found by their digest before the tenant is known,
through the SECURITY DEFINER functions `oauth_code_tenant` and `oauth_token_tenant` (as the hooks find a channel's).
"""

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String,
                        UniqueConstraint)

from .base import Base

CLIENT_STATUSES = ("active", "disabled")
#: What an assistant may hold (roadmap CA1): offered to the offices, the template builder, both, or nothing yet. Always
#: written in this order, space-separated.
CLIENT_SCOPE_SETS = ("", "andar42:read", "andar42:build", "andar42:read andar42:build")
POLICY_MODES = ("off", "allowlist")
AUTHORIZATION_STATUSES = ("pending", "approved", "denied", "exchanged")
TOKEN_KINDS = ("access", "refresh")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class OAuthClient(Base):
    """An AI assistant the platform knows, its exact return addresses and its uses (`scopes`): a public client (PKCE,
    no secret), or an office's own confidential client (`tenant_id`, `host` and `secret_digest` set), accepted in that
    office only and holding `andar42:read` only."""

    __tablename__ = "oauth_clients"
    __table_args__ = (
        CheckConstraint(_in("status", CLIENT_STATUSES), name="ck_oauth_clients_status"),
        CheckConstraint("(tenant_id IS NULL) = (secret_digest IS NULL) AND (tenant_id IS NULL) = (host IS NULL)",
                        name="ck_oauth_clients_dedicated"),
        CheckConstraint(_in("scopes", CLIENT_SCOPE_SETS), name="ck_oauth_clients_scopes"),
        CheckConstraint("tenant_id IS NULL OR scopes = 'andar42:read'", name="ck_oauth_clients_office_scopes"),
    )

    id = Column(Integer, primary_key=True)
    client_id = Column(String(255), nullable=False, unique=True)
    client_name = Column(String(150), nullable=False)
    redirect_uris = Column(JSON, nullable=False)
    status = Column(String(16), nullable=False, default="active")
    scopes = Column(String(64), nullable=False, default="", server_default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    host = Column(String(64), nullable=True)
    secret_digest = Column(String(64), nullable=True)
    secret_rotated_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)


class TenantAiClientPolicy(Base):
    """Whether assistants may connect to the tenant at all (`off`, the default with no row) or those it allows
    (`allowlist`), and who acknowledged that their answers are stored by the AI provider."""

    __tablename__ = "tenant_ai_client_policies"
    __table_args__ = (CheckConstraint(_in("mode", POLICY_MODES), name="ck_tenant_ai_client_policies_mode"),)

    tenant_id = Column(Integer, ForeignKey("tenants.id"), primary_key=True)
    mode = Column(String(16), nullable=False, default="off")
    egress_acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    egress_acknowledged_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class TenantMcpToolOff(Base):
    """A tool the tenant switched off for every assistant. Sparse: with no row every tool the person's roles allow is
    listed."""

    __tablename__ = "tenant_mcp_tools_off"
    __table_args__ = (UniqueConstraint("tenant_id", "tool_name", name="uq_tenant_mcp_tools_off"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    tool_name = Column(String(100), nullable=False)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class TenantAiClient(Base):
    """A client the tenant allows. Removing it refuses the client's tokens in the tenant from the next call."""

    __tablename__ = "tenant_ai_clients"
    __table_args__ = (UniqueConstraint("tenant_id", "client_id", name="uq_tenant_ai_clients_client"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    client_id = Column(String(255), ForeignKey("oauth_clients.client_id"), nullable=False)
    allowed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class OAuthAuthorization(Base):
    """One authorization request: pending until the person decides, then a single-use code."""

    __tablename__ = "oauth_authorizations"
    __table_args__ = (
        CheckConstraint(_in("status", AUTHORIZATION_STATUSES), name="ck_oauth_authorizations_status"),
        CheckConstraint("(status = 'pending') = (tenant_id IS NULL)", name="ck_oauth_authorizations_tenant"),
        Index("ix_oauth_authorizations_code_digest", "code_digest"),
    )

    id = Column(Integer, primary_key=True)
    request_id = Column(String(64), nullable=False, unique=True)
    client_id = Column(String(255), ForeignKey("oauth_clients.client_id"), nullable=False)
    status = Column(String(16), nullable=False, default="pending")
    scopes = Column(String(128), nullable=False)
    redirect_uri = Column(String(512), nullable=False)
    redirect_uri_provided_explicitly = Column(Boolean, nullable=False, default=True)
    code_challenge = Column(String(128), nullable=False)
    state = Column(String(512), nullable=True)
    resource = Column(String(512), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    code_digest = Column(String(64), nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)


class OAuthToken(Base):
    """An access or refresh token. Refresh tokens rotate; using a rotated one again revokes its whole family."""

    __tablename__ = "oauth_tokens"
    __table_args__ = (
        CheckConstraint(_in("kind", TOKEN_KINDS), name="ck_oauth_tokens_kind"),
        Index("ix_oauth_tokens_family", "tenant_id", "family_id"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    token_digest = Column(String(64), nullable=False, unique=True)
    kind = Column(String(16), nullable=False)
    family_id = Column(String(64), nullable=False)
    client_id = Column(String(255), ForeignKey("oauth_clients.client_id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    scopes = Column(String(128), nullable=False)
    resource = Column(String(512), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    rotated_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
