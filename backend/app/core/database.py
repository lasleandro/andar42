"""Database engine, sessions and the tenant context of a transaction.

The schema is owned by Alembic (`backend/migrations`); the application never calls `create_all` on this engine.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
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


def set_user_context(db: Session, user_id: int) -> None:
    """Bind the current transaction to the signed-in person, so they can read their own memberships in every tenant
    (to sign in and to switch tenant). Transaction-local, like the tenant."""
    db.execute(text("SELECT set_config('app.user_id', :user_id, true)"), {"user_id": str(int(user_id))})


def set_email_context(db: Session, email: str) -> None:
    """Bind the current transaction to a verified e-mail address, so sign-in can read the invitations addressed to it
    in every tenant. Only after the identity provider has verified the address. Transaction-local, like the tenant."""
    db.execute(text("SELECT set_config('app.user_email', :email, true)"), {"email": email})


def set_platform_context(db: Session) -> None:
    """Bind the current transaction to a platform operator, so it reads and writes the platform's templates (roadmap
    WB0). Only the operator routes call it, after their guard. Transaction-local, like the tenant."""
    db.execute(text("SELECT set_config('app.platform_operator', 'on', true)"))


@contextmanager
def tenant_transaction(sessions: Callable[[], Session], tenant_id: int) -> Iterator[Session]:
    """One short transaction bound to a tenant, committed when the block ends without an error: the unit of work of
    the background jobs, which call no external service while it is open."""
    with sessions() as db:
        set_tenant_context(db, tenant_id)
        yield db
        db.commit()
