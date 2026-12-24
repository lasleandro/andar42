"""Application settings, read from the environment and from the `.env` file at the repository root."""

from __future__ import annotations

import base64
import binascii
from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

from .core.crypto import transport

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _urlsafe_b64(text: str) -> bytes:
    """The bytes of base64url text, padded or not; empty when it is not base64url."""
    try:
        return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except (binascii.Error, ValueError):
        return b""


class Settings(BaseSettings):
    """Every server and database parameter of the application. Nothing here has a secret default."""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8042
    frontend_port: int = 5142
    cors_origins: str = "http://localhost:5142"
    hsts_enabled: bool = False
    # Comma-separated addresses or CIDRs of the proxies in front of the API (App Service front ends). Only behind them
    # is X-Forwarded-For believed when the trail records where a request came from. Empty: never believed.
    trusted_proxy_cidrs: str = ""
    # Built frontend served by the API. Empty: frontend/dist of the repository, when it has been built.
    frontend_dist: str = ""

    # Flow worker (roadmap §4.5): its health port, how often it looks for due timers and wake-ups, how long a claimed
    # wake-up stays leased before another worker may take it, and how many attempts a wake-up gets before its run fails.
    worker_port: int = 8043
    flow_worker_poll_seconds: float = 30
    flow_wakeup_lease_seconds: int = 300
    flow_max_attempts: int = 5

    # Workspace intake (roadmap FC4). Gmail pushes arrive through Pub/Sub: the topic the mailboxes are watched on, and
    # the audience and service account of the push subscription's signed token. Drive pushes arrive at
    # `<HOOKS_BASE_URL>/api/v1/hooks/drive` (public HTTPS; empty: no Drive channel is opened). Channels are renewed
    # this long before they expire; a Drive channel lives at most a day. Without any push, each mailbox is read again
    # every `MAILBOX_SYNC_SECONDS`, and each connection is tested every `CONNECTION_CHECK_SECONDS`.
    pubsub_topic: str = ""
    pubsub_push_audience: str = ""
    pubsub_push_service_account: str = ""
    hooks_base_url: str = ""
    hook_requests_per_minute: int = 600
    channel_renew_before_seconds: int = 21600
    drive_channel_ttl_seconds: int = 86400
    mailbox_sync_seconds: int = 900
    connection_check_seconds: int = 900
    # The tenant's model (roadmap FC5): Gemini with the tenant's own key, which is in the secret store; the platform
    # has no key of its own. The model a tenant starts with, and how long one call may take.
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_default_model: str = "gemini-2.5-flash"
    ai_timeout_seconds: float = 120.0

    # The office's numbers (roadmap MR1): the time zone their days, weeks and months are counted in, and how many
    # questions one person asks a minute.
    reports_timezone: str = "America/Sao_Paulo"
    report_reads_per_minute: int = 120

    pg_local_host: str = "localhost"
    pg_local_port: int = 5432
    pg_local_user: str
    pg_local_password: str
    andar42_local_database: str = "andar42db"
    # Owner of the tables, used only to run migrations. Empty: migrations use the application role (one-role setups).
    pg_migration_user: str = ""
    pg_migration_password: str = ""
    pg_sslmode: str = ""

    # Where the browser is sent after sign-in (the frontend). In production the SPA is served by the API itself.
    frontend_url: str = "http://localhost:5142"

    # Sessions: HS256 access and refresh tokens in HttpOnly cookies. The secret is at least 32 bytes (256 bits).
    jwt_secret_key: str = ""
    # The secret being rotated out; tokens it signed stay valid until they expire.
    jwt_previous_secret_key: str = ""
    access_token_minutes: int = 30
    refresh_token_hours: int = 12
    # Send cookies only over HTTPS. Required outside development.
    cookie_secure: bool = False

    # The MCP server for the customer's AI assistant (`/mcp/`) and its OAuth server (`/authorize`, `/token`). Off
    # unless enabled; `public_base_url` is the API's public address, the OAuth issuer (https outside development).
    mcp_enabled: bool = False
    public_base_url: str = "http://localhost:8042"
    oauth_access_token_minutes: int = 60
    oauth_refresh_token_days: int = 30
    # Where Gemini Enterprise returns after sign-in (Google's documented address): the only return address of an
    # office's own Gemini client (roadmap MR5).
    gemini_enterprise_redirect_uri: str = "https://vertexaisearch.cloud.google.com/oauth-redirect"
    # Tool calls one person's assistant makes a minute (roadmap MR4), answered RATE_LIMITED beyond.
    mcp_calls_per_minute: int = 60
    # The template builder for the Andar 42 team's own assistants (`/mcp-build/`, roadmap BM): needs `mcp_enabled`.
    # Which assistants it answers is chosen on the platform console (roadmap CA1), never in a tenant's list.
    mcp_builder_enabled: bool = False

    # Master key of the envelope (backend/app/core/crypto): base64 of 32 bytes, and its id. Until the secret store
    # of FC2 step 6, the key comes from here (Key Vault reference on Azure).
    encryption_key: str = ""
    encryption_key_id: str = "k1"

    # Where tenant secrets live (services/connector_secrets.py): `local_encrypted` (a sealed file, development only)
    # or `azure_key_vault`. Empty path: .secrets/andar42-secrets.enc at the repository root.
    secret_store_provider: str = "local_encrypted"
    local_secret_store_path: str = ""
    azure_key_vault_uri: str = ""
    azure_key_vault_managed_identity_client_id: str = ""

    # Development only: a local account that signs in with this e-mail and password and administers a development
    # office. Refused outside development (local passwords need a second factor there, decision D-20).
    platform_admin_email: str = ""
    platform_admin_password: str = ""

    # Google sign-in: one OAuth client of the platform (openid email profile). The secret is never logged.
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_url: str = "http://localhost:5142/api/v1/auth/google/callback"
    google_timeout_seconds: int = 10

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = ""
    otel_service_name: str = "andar42-api"

    @model_validator(mode="after")
    def _apply_database_link_policy(self) -> "Settings":
        """An empty mode becomes the default of the environment; a weak mode outside development stops startup."""
        development = self.environment.strip().lower() == "development"
        mode = self.pg_sslmode.strip() or ("prefer" if development else "verify-full")
        self.pg_sslmode = transport.check_new_sslmode(mode, environment=self.environment)
        return self

    @model_validator(mode="after")
    def _limit_platform_admin_to_development(self) -> "Settings":
        """The local account exists in development only, and only with a password of at least 12 characters."""
        if not self.platform_admin_password:
            return self
        if self.environment.strip().lower() != "development":
            raise ValueError("PLATFORM_ADMIN_PASSWORD is for development only")
        if len(self.platform_admin_password) < 12 or "@" not in self.platform_admin_email:
            raise ValueError("PLATFORM_ADMIN_EMAIL and a PLATFORM_ADMIN_PASSWORD of at least 12 characters are required together")
        return self

    @model_validator(mode="after")
    def _require_secrets_outside_development(self) -> "Settings":
        """Outside development, a missing or short session secret or master key, cookies allowed over plain HTTP, or
        secrets kept anywhere but Key Vault stop startup. Only lengths are reported."""
        if self.environment.strip().lower() == "development":
            return self
        # App Service passes an unresolved Key Vault reference through as its literal text, which is public.
        for name in ("jwt_secret_key", "jwt_previous_secret_key", "encryption_key", "google_client_secret"):
            if getattr(self, name).startswith("@Microsoft.KeyVault("):
                raise ValueError(f"{name.upper()} is an unresolved Key Vault reference")
        if len(self.jwt_secret_key.encode()) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 bytes outside development")
        if self.jwt_previous_secret_key and len(self.jwt_previous_secret_key.encode()) < 32:
            raise ValueError("JWT_PREVIOUS_SECRET_KEY must be at least 32 bytes")
        if len(_urlsafe_b64(self.encryption_key)) != 32:
            raise ValueError("ENCRYPTION_KEY must be the base64url of 32 bytes outside development")
        if not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true outside development")
        if self.secret_store_provider != "azure_key_vault" or not self.azure_key_vault_uri:
            raise ValueError("SECRET_STORE_PROVIDER must be azure_key_vault, with AZURE_KEY_VAULT_URI, outside development")
        return self

    @property
    def frontend_bundle(self) -> Path | None:
        """The built single-page app to serve, or None when there is none (the API then serves only its routes)."""
        candidate = Path(self.frontend_dist) if self.frontend_dist else PROJECT_ROOT / "frontend" / "dist"
        return candidate if (candidate / "index.html").is_file() else None

    @property
    def local_secret_store_file(self) -> Path:
        return Path(self.local_secret_store_path) if self.local_secret_store_path else PROJECT_ROOT / ".secrets" / "andar42-secrets.enc"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def separate_migration_role(self) -> bool:
        return bool(self.pg_migration_user) and self.pg_migration_user != self.pg_local_user

    def database_url(self, database: str | None = None, *, migration: bool = False) -> URL:
        """The SQLAlchemy URL of the application database, or of ``database`` on the same server.

        ``migration`` gives the owner role's URL, for schema changes; the application never connects with it."""
        owner = migration and self.separate_migration_role
        return URL.create(
            "postgresql+psycopg",
            username=self.pg_migration_user if owner else self.pg_local_user,
            password=self.pg_migration_password if owner else self.pg_local_password,
            host=self.pg_local_host,
            port=self.pg_local_port,
            database=database or self.andar42_local_database,
            query={"sslmode": self.pg_sslmode},
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
