"""A task's person (roadmap EV2): who it is assigned to, when, by whom, and by which rule.

Revision ID: c7e9a1b3d5f8
Revises: b3d5f7a9c1e2
Create Date: 2026-12-21 21:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'c7e9a1b3d5f8'
down_revision = 'b3d5f7a9c1e2'
branch_labels = None
depends_on = None

REASONS = ("continuity", "distribution", "taken", "manager")


def upgrade() -> None:
    op.add_column('flow_tasks', sa.Column('assignee_user_id', sa.Integer(), nullable=True))
    op.add_column('flow_tasks', sa.Column('assigned_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('flow_tasks', sa.Column('assigned_by', sa.Integer(), nullable=True))
    op.add_column('flow_tasks', sa.Column('assignment_reason', sa.String(length=20), nullable=True))
    op.create_foreign_key('fk_flow_tasks_assignee', 'flow_tasks', 'users', ['assignee_user_id'], ['id'])
    op.create_foreign_key('fk_flow_tasks_assigned_by', 'flow_tasks', 'users', ['assigned_by'], ['id'])
    op.create_check_constraint('ck_flow_tasks_assignment_reason', 'flow_tasks',
                               f"assignment_reason IN ({', '.join(repr(r) for r in REASONS)})")
    op.create_check_constraint('ck_flow_tasks_assignment', 'flow_tasks',
                               "(assignee_user_id IS NULL) = (assignment_reason IS NULL)")
    op.create_index('ix_flow_tasks_assignee', 'flow_tasks', ['tenant_id', 'assignee_user_id', 'status'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_flow_tasks_assignee', table_name='flow_tasks')
    op.drop_constraint('ck_flow_tasks_assignment', 'flow_tasks', type_='check')
    op.drop_constraint('ck_flow_tasks_assignment_reason', 'flow_tasks', type_='check')
    op.drop_constraint('fk_flow_tasks_assigned_by', 'flow_tasks', type_='foreignkey')
    op.drop_constraint('fk_flow_tasks_assignee', 'flow_tasks', type_='foreignkey')
    op.drop_column('flow_tasks', 'assignment_reason')
    op.drop_column('flow_tasks', 'assigned_by')
    op.drop_column('flow_tasks', 'assigned_at')
    op.drop_column('flow_tasks', 'assignee_user_id')
