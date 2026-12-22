"""Indexes the office's numbers read by (roadmap MR1 step 6): events by time, tasks by opening and by decider,
deadlines by kind and due date. No new table: the numbers are counted on read.

Revision ID: e5a7c9b1d3f6
Revises: d4f6a8c0e2b4
Create Date: 2026-12-22 10:00:00
"""
from alembic import op


revision = 'e5a7c9b1d3f6'
down_revision = 'd4f6a8c0e2b4'
branch_labels = None
depends_on = None

INDEXES = (
    ('ix_office_events_occurred', 'office_events', ['tenant_id', 'occurred_at']),
    ('ix_flow_tasks_created', 'flow_tasks', ['tenant_id', 'status', 'created_at']),
    ('ix_flow_tasks_decider', 'flow_tasks', ['tenant_id', 'decided_by', 'decided_at']),
    ('ix_deadlines_due', 'deadlines', ['tenant_id', 'kind', 'due_at']),
)


def upgrade() -> None:
    for name, table, columns in INDEXES:
        op.create_index(name, table, columns, unique=False)


def downgrade() -> None:
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
