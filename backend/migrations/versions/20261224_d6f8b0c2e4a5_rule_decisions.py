"""Decisions taken by a rule (roadmap MS4).

A person's task may be decided by its automation's rule: `flow_tasks.decided_by_rule` says so (the task has no
`decided_by`), so the trail, the panel and the approval check never present it as a person's. An object a rule
accepted gets a revision with the basis `accepted`, apart from a person's `confirmed`.

Revision ID: d6f8b0c2e4a5
Revises: c5e7a9b1d3f4
Create Date: 2026-12-24 16:00:00
"""
import sqlalchemy as sa
from alembic import op


revision = 'd6f8b0c2e4a5'
down_revision = 'c5e7a9b1d3f4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('flow_tasks', sa.Column('decided_by_rule', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_check_constraint('ck_flow_tasks_rule_has_no_person', 'flow_tasks',
                               'NOT decided_by_rule OR decided_by IS NULL')
    op.drop_constraint('ck_object_revisions_basis', 'object_revisions', type_='check')
    op.create_check_constraint('ck_object_revisions_basis', 'object_revisions',
                               "basis IN ('declared', 'proposed', 'confirmed', 'accepted')")


def downgrade() -> None:
    op.execute("UPDATE object_revisions SET basis = 'proposed' WHERE basis = 'accepted'")
    op.drop_constraint('ck_object_revisions_basis', 'object_revisions', type_='check')
    op.create_check_constraint('ck_object_revisions_basis', 'object_revisions',
                               "basis IN ('declared', 'proposed', 'confirmed')")
    op.drop_constraint('ck_flow_tasks_rule_has_no_person', 'flow_tasks', type_='check')
    op.drop_column('flow_tasks', 'decided_by_rule')
