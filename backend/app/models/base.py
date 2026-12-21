"""Declarative base shared by every model, so Alembic sees one metadata."""

from sqlalchemy.orm import declarative_base

Base = declarative_base()
