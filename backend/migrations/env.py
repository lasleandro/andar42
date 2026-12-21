"""Alembic environment. Online mode only: the schema is always changed against a live database."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from backend.app.config import get_settings
from backend.app.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations() -> None:
    # A caller (the tests) may hand over its own connection; otherwise the application settings name the database.
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(get_settings().database_url(), poolclass=pool.NullPool)
    with engine.connect() as live:
        context.configure(connection=live, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
