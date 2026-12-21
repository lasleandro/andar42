"""Readiness evaluation for the platform probe (`/health/ready`), ported from Kirya Core.

Ready means: the database answers and has every Alembic revision this build ships (a newer schema is accepted).
The reason returned to the caller is a fixed code; details go to the server log only.
"""

from __future__ import annotations

import functools
import logging
from typing import Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ..config import PROJECT_ROOT

logger = logging.getLogger(__name__)

DATABASE_UNAVAILABLE = "database_unavailable"
SCHEMA_NOT_CURRENT = "schema_not_current"


def _script_directory():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "backend/migrations"))
    return ScriptDirectory.from_config(cfg)


@functools.cache
def _script_heads() -> frozenset[str]:
    """Alembic heads this build ships. Read once per process: the probe runs every few seconds and the
    script directory never changes while the process lives. A failure is not cached."""
    return frozenset(_script_directory().get_heads())


@functools.cache
def _known_revisions() -> frozenset[str]:
    """Every revision this build knows, so a database revision outside it is recognised as newer."""
    return frozenset(revision.revision for revision in _script_directory().walk_revisions())


def readiness_failure(engine: Engine) -> Optional[str]:
    """Return ``None`` when ready, otherwise a fixed reason code."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
            current = {row[0] for row in connection.execute(text("SELECT version_num FROM alembic_version"))}
    except Exception:
        logger.exception("Readiness: database check failed")
        return DATABASE_UNAVAILABLE
    try:
        # Ready when the database has every revision this build needs. A revision this build does not know means
        # the database is NEWER (a deployment migrates before the new instances start, and a rollback leaves the
        # newer schema in place): the old instances stay ready instead of turning every rollout into an outage.
        if not current - _known_revisions() and not _script_heads() <= current:
            return SCHEMA_NOT_CURRENT
    except Exception:
        logger.exception("Readiness: could not read the migration heads")
        return SCHEMA_NOT_CURRENT
    return None
