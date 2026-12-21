"""Flow effects (intent and receipt) under row-level security; separation of duties and approved content on tasks.

Revision ID: 7cf6ca7cebe9
Revises: 09b113fd8d2c
Create Date: 2026-12-21 10:59:32.641941
"""
from alembic import op
import sqlalchemy as sa


revision = '7cf6ca7cebe9'
down_revision = '09b113fd8d2c'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.create_table('flow_effects',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('node', sa.String(length=200), nullable=False),
    sa.Column('visit', sa.Integer(), nullable=False),
    sa.Column('capability', sa.String(length=127), nullable=False),
    sa.Column('idempotency_key', sa.String(length=255), nullable=False),
    sa.Column('approval_task_id', sa.Integer(), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('receipt', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('intended', 'done', 'denied', 'unknown')", name='ck_flow_effects_status'),
    sa.ForeignKeyConstraint(['tenant_id', 'approval_task_id'], ['flow_tasks.tenant_id', 'flow_tasks.id'], name='fk_flow_effects_approval'),
    sa.ForeignKeyConstraint(['tenant_id', 'run_id'], ['flow_runs.tenant_id', 'flow_runs.id'], name='fk_flow_effects_run'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('run_id', 'node', 'visit', name='uq_flow_effects_visit'),
    sa.UniqueConstraint('tenant_id', 'idempotency_key', name='uq_flow_effects_key')
    )
    op.create_index(op.f('ix_flow_effects_run_id'), 'flow_effects', ['run_id'], unique=False)
    op.create_index(op.f('ix_flow_effects_tenant_id'), 'flow_effects', ['tenant_id'], unique=False)
    op.execute("ALTER TABLE flow_effects ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE flow_effects FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON flow_effects USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    op.add_column('flow_tasks', sa.Column('separate_from', sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    op.add_column('flow_tasks', sa.Column('content_digests', sa.JSON(), nullable=False, server_default=sa.text("'{}'")))


def downgrade() -> None:
    op.drop_column('flow_tasks', 'content_digests')
    op.drop_column('flow_tasks', 'separate_from')
    op.drop_index(op.f('ix_flow_effects_tenant_id'), table_name='flow_effects')
    op.drop_index(op.f('ix_flow_effects_run_id'), table_name='flow_effects')
    op.drop_table('flow_effects')
