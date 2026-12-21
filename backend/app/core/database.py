"""Database engine, sessions and the tenant context of a transaction.

The schema is owned by Alembic (`backend/migrations`); the application never calls `create_all` on this engine.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..config import get_settings


@lru_cache
def get_engine() -> Engine:
    # hide_parameters: a statement that fails is logged without its values, which can be personal data.
    return create_engine(get_settings().database_url(), pool_pre_ping=True, hide_parameters=True)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autocommit=False, autoflush=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def set_tenant_context(db: Session, tenant_id: int) -> None:
    """Bind the current transaction to one tenant.

    Row-level security policies read `app.tenant_id`. The value is local to the transaction, so a pooled
    connection never carries one request's tenant into the next. The tenant comes from the authenticated
    session or token, never from request input.
    """
    db.execute(text("SELECT set_config('app.tenant_id', :tenant_id, true)"), {"tenant_id": str(int(tenant_id))})
