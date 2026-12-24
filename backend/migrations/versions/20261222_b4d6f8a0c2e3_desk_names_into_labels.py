"""Desk names into the tenant's labels (roadmap WB6 step 2).

A project's `settings.desk_names` (`{desk: name}`) becomes `settings.labels` entries `desk.<key>` for every locale
(`{"*": name}`), beside the other words a tenant renames. `projects` is under forced row-level security; the owner
lifts the force for this statement only, inside the migration's transaction.

Revision ID: b4d6f8a0c2e3
Revises: a3c5e7f9b1d2
Create Date: 2026-12-22 23:30:00
"""
from alembic import op


revision = 'b4d6f8a0c2e3'
down_revision = 'a3c5e7f9b1d2'
branch_labels = None
depends_on = None

INTO_LABELS = """
UPDATE projects SET settings = ((settings::jsonb - 'desk_names') || jsonb_build_object('labels',
    COALESCE(settings::jsonb -> 'labels', '{}'::jsonb)
    || (SELECT COALESCE(jsonb_object_agg('desk.' || key, jsonb_build_object('*', value)), '{}'::jsonb)
        FROM jsonb_each(settings::jsonb -> 'desk_names'))))::json
WHERE settings::jsonb ? 'desk_names'
"""

OUT_OF_LABELS = """
UPDATE projects SET settings = (settings::jsonb
    || jsonb_build_object('desk_names', (SELECT jsonb_object_agg(substr(key, 6), value -> '*')
                                         FROM jsonb_each(settings::jsonb -> 'labels')
                                         WHERE key LIKE 'desk.%' AND value ? '*'))
    || jsonb_build_object('labels', (SELECT COALESCE(jsonb_object_agg(key, value), '{}'::jsonb)
                                     FROM jsonb_each(settings::jsonb -> 'labels') WHERE key NOT LIKE 'desk.%')))::json
WHERE EXISTS (SELECT 1 FROM jsonb_each(settings::jsonb -> 'labels') WHERE key LIKE 'desk.%' AND value ? '*')
"""


def _unforced(statement: str) -> None:
    op.execute("ALTER TABLE projects NO FORCE ROW LEVEL SECURITY")
    op.execute(statement)
    op.execute("ALTER TABLE projects FORCE ROW LEVEL SECURITY")


def upgrade() -> None:
    _unforced(INTO_LABELS)


def downgrade() -> None:
    _unforced(OUT_OF_LABELS)
