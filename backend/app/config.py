"""Application settings, read from the environment and from the `.env` file at the repository root."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

from .core.crypto import transport

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Every server and database parameter of the application. Nothing here has a secret default."""

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8042
    frontend_port: int = 5142
    cors_origins: str = "http://localhost:5142"
    hsts_enabled: bool = False
    # Built frontend served by the API. Empty: frontend/dist of the repository, when it has been built.
    frontend_dist: str = ""

    pg_local_host: str = "localhost"
    pg_local_port: int = 5432
    pg_local_user: str
    pg_local_password: str
    andar42_local_database: str = "andar42db"
    pg_sslmode: str = ""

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

    @property
    def frontend_bundle(self) -> Path | None:
        """The built single-page app to serve, or None when there is none (the API then serves only its routes)."""
        candidate = Path(self.frontend_dist) if self.frontend_dist else PROJECT_ROOT / "frontend" / "dist"
        return candidate if (candidate / "index.html").is_file() else None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def database_url(self, database: str | None = None) -> URL:
        """The SQLAlchemy URL of the application database, or of ``database`` on the same server."""
        return URL.create(
            "postgresql+psycopg",
            username=self.pg_local_user,
            password=self.pg_local_password,
            host=self.pg_local_host,
            port=self.pg_local_port,
            database=database or self.andar42_local_database,
            query={"sslmode": self.pg_sslmode},
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
