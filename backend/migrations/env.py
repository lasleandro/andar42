"""Alembic environment. Online mode only: the schema is always changed against a live database.

Migrations run as the owner role (`PG_MIGRATION_USER`). After them, the application role (`PG_LOCAL_USER`) is given
data access to every table and nothing else: it owns no table, so it cannot alter one or turn row-level security off.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool, text
from sqlalchemy.engine import Connection

from backend.app.config import get_settings
from backend.app.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata

#: Rows the application writes and never changes or removes: the trail and the office's events (append-only),
#: published flow versions (a correction is a new version) and the revisions of declared objects (roadmap ON1). A
#: table is skipped until the migration that creates it has run.
WRITE_ONCE_TABLES = ("audit_events", "office_events", "flow_versions", "object_revisions")
#: The ways across tenants (migrations 5c4912d44206, c657137c47cd, ab8932c0299d and f8b0d2e4a6c7), and the runtime's
#: read of a published template version (a3c5e7f9b1d2), executable by the application role only.
WORKER_FUNCTIONS = ("flow_fire_due_timers(integer)", "flow_claim_wakeup(text, integer, integer)", "flow_queue_lag()",
                    "intake_find_channel(text, text)", "intake_tenants()", "oauth_code_tenant(text)",
                    "oauth_token_tenant(text)", "template_bundle(text, text)", "ai_client_reach(text)")
#: LangGraph's checkpoint tables; the worker creates them there (they hold run positions, no tenant data).
CHECKPOINT_SCHEMA = "lg"


def grant_application_role(connection: Connection, role: str) -> None:
    """Data access for the application role on every table and sequence, now and for tables created later by the owner.
    Idempotent: runs after every migration."""
    quoted = connection.dialect.identifier_preparer.quote(role)
    for statement in (
        f"GRANT USAGE ON SCHEMA public TO {quoted}",
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {quoted}",
        f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {quoted}",
        f"REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM {quoted}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {quoted}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {quoted}",
    ):
        connection.execute(text(statement))
    for table in WRITE_ONCE_TABLES:
        if connection.scalar(text("SELECT to_regclass(:name)"), {"name": f"public.{table}"}) is not None:
            connection.execute(text(f"REVOKE UPDATE, DELETE ON {table} FROM {quoted}"))
    for function in WORKER_FUNCTIONS:
        if connection.scalar(text("SELECT to_regprocedure(:name)"), {"name": function}) is not None:
            connection.execute(text(f"GRANT EXECUTE ON FUNCTION {function} TO {quoted}"))
    if connection.scalar(text("SELECT to_regnamespace(:name)"), {"name": CHECKPOINT_SCHEMA}) is not None:
        connection.execute(text(f"GRANT USAGE, CREATE ON SCHEMA {CHECKPOINT_SCHEMA} TO {quoted}"))


def _migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()
    settings = get_settings()
    application_role = config.attributes.get("application_role", settings.pg_local_user)
    if config.attributes.get("grant_application_role", settings.separate_migration_role):
        grant_application_role(connection, application_role)
        if connection.in_transaction():
            connection.commit()


def run_migrations() -> None:
    # A caller (the tests) may hand over its own connection; otherwise the settings name the database and the owner role.
    connection = config.attributes.get("connection")
    if connection is not None:
        _migrate(connection)
        return
    engine = create_engine(get_settings().database_url(migration=True), poolclass=pool.NullPool)
    with engine.connect() as live:
        _migrate(live)


run_migrations()
