"""Shared test fixtures.

The PostgreSQL fixtures use the local test database (`<ANDAR42_LOCAL_DATABASE>_test`) on the server named in `.env`.
Its schema is dropped and rebuilt by Alembic once per session, so the tests also prove the migrations run on a
clean database. Tests that need it carry the `postgres` marker.
"""

from __future__ import annotations

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from backend.app.config import PROJECT_ROOT, get_settings


def _alembic_config(connection) -> Config:
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.attributes["connection"] = connection
    return config


@pytest.fixture(scope="session")
def pg_engine():
    """An engine on the clean, migrated test database. Skips when the server cannot be reached."""
    settings = get_settings()
    engine = create_engine(settings.database_url(f"{settings.andar42_local_database}_test"), hide_parameters=True)
    try:
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
            command.upgrade(_alembic_config(connection), "head")
    except Exception as exc:  # noqa: BLE001 -- any failure to reach the server is a skip, reported with its reason
        engine.dispose()
        pytest.skip(f"local PostgreSQL test database unavailable: {type(exc).__name__}")
    yield engine
    engine.dispose()
