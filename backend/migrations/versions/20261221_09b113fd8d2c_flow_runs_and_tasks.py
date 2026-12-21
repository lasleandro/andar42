"""Flow layer: published versions, runs, the path of each run, tasks, and the step queue, under row-level security.

Revision ID: 09b113fd8d2c
Revises: 7216d51e19b8
Create Date: 2026-12-21 10:53:43.415042
"""
from alembic import op
import sqlalchemy as sa


revision = '09b113fd8d2c'
down_revision = '7216d51e19b8'
branch_labels = None
depends_on = None

TABLES = ("flow_versions", "flow_runs", "flow_node_activations", "flow_tasks", "flow_wakeups")
TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.create_table('flow_versions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('flow_key', sa.String(length=63), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('definition', sa.JSON(), nullable=False),
    sa.Column('digest', sa.String(length=64), nullable=False),
    sa.Column('published_by', sa.Integer(), nullable=True),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['published_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_flow_versions_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_flow_versions_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'flow_key', 'version', name='uq_flow_versions_number')
    )
    op.create_index(op.f('ix_flow_versions_tenant_id'), 'flow_versions', ['tenant_id'], unique=False)
    op.create_table('flow_runs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('flow_version_id', sa.Integer(), nullable=False),
    sa.Column('carteira_id', sa.Integer(), nullable=True),
    sa.Column('inputs', sa.JSON(), nullable=False),
    sa.Column('simulation', sa.Boolean(), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('outcome', sa.String(length=63), nullable=True),
    sa.Column('started_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('running', 'done', 'failed')", name='ck_flow_runs_status'),
    sa.ForeignKeyConstraint(['started_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id', 'carteira_id'], ['carteiras.tenant_id', 'carteiras.id'], name='fk_flow_runs_carteira'),
    sa.ForeignKeyConstraint(['tenant_id', 'flow_version_id'], ['flow_versions.tenant_id', 'flow_versions.id'], name='fk_flow_runs_version'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_flow_runs_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_flow_runs_tenant_id')
    )
    op.create_index(op.f('ix_flow_runs_project_id'), 'flow_runs', ['project_id'], unique=False)
    op.create_index(op.f('ix_flow_runs_tenant_id'), 'flow_runs', ['tenant_id'], unique=False)
    op.create_table('flow_node_activations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('node', sa.String(length=200), nullable=False),
    sa.Column('visit', sa.Integer(), nullable=False),
    sa.Column('entered_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'run_id'], ['flow_runs.tenant_id', 'flow_runs.id'], name='fk_flow_node_activations_run'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('run_id', 'node', 'visit', name='uq_flow_node_activations_visit')
    )
    op.create_index(op.f('ix_flow_node_activations_tenant_id'), 'flow_node_activations', ['tenant_id'], unique=False)
    op.create_table('flow_tasks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('node', sa.String(length=200), nullable=False),
    sa.Column('visit', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('role', sa.String(length=63), nullable=False),
    sa.Column('decisions', sa.JSON(), nullable=False),
    sa.Column('bound', sa.JSON(), nullable=False),
    sa.Column('bound_digest', sa.String(length=64), nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('decision', sa.String(length=63), nullable=True),
    sa.Column('decided_by', sa.Integer(), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("(status = 'decided') = (decision IS NOT NULL)", name='ck_flow_tasks_decision'),
    sa.CheckConstraint("status IN ('open', 'decided', 'cancelled')", name='ck_flow_tasks_status'),
    sa.ForeignKeyConstraint(['decided_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id', 'run_id'], ['flow_runs.tenant_id', 'flow_runs.id'], name='fk_flow_tasks_run'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('run_id', 'node', 'visit', name='uq_flow_tasks_visit'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_flow_tasks_tenant_id')
    )
    op.create_index('ix_flow_tasks_open', 'flow_tasks', ['tenant_id', 'status', 'due_at'], unique=False)
    op.create_index(op.f('ix_flow_tasks_run_id'), 'flow_tasks', ['run_id'], unique=False)
    op.create_index(op.f('ix_flow_tasks_tenant_id'), 'flow_tasks', ['tenant_id'], unique=False)
    op.create_table('flow_wakeups',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('reason', sa.String(length=20), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('available_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('lease_owner', sa.String(length=200), nullable=True),
    sa.Column('lease_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_error', sa.String(length=200), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("reason IN ('start', 'decision', 'timer', 'recovery')", name='ck_flow_wakeups_reason'),
    sa.CheckConstraint("status IN ('pending', 'done', 'failed')", name='ck_flow_wakeups_status'),
    sa.ForeignKeyConstraint(['tenant_id', 'run_id'], ['flow_runs.tenant_id', 'flow_runs.id'], name='fk_flow_wakeups_run'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_flow_wakeups_pending', 'flow_wakeups', ['status', 'available_at'], unique=False)
    op.create_index(op.f('ix_flow_wakeups_run_id'), 'flow_wakeups', ['run_id'], unique=False)
    op.create_index(op.f('ix_flow_wakeups_tenant_id'), 'flow_wakeups', ['tenant_id'], unique=False)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_index(op.f('ix_flow_wakeups_tenant_id'), table_name='flow_wakeups')
    op.drop_index(op.f('ix_flow_wakeups_run_id'), table_name='flow_wakeups')
    op.drop_index('ix_flow_wakeups_pending', table_name='flow_wakeups')
    op.drop_table('flow_wakeups')
    op.drop_index(op.f('ix_flow_tasks_tenant_id'), table_name='flow_tasks')
    op.drop_index(op.f('ix_flow_tasks_run_id'), table_name='flow_tasks')
    op.drop_index('ix_flow_tasks_open', table_name='flow_tasks')
    op.drop_table('flow_tasks')
    op.drop_index(op.f('ix_flow_node_activations_tenant_id'), table_name='flow_node_activations')
    op.drop_table('flow_node_activations')
    op.drop_index(op.f('ix_flow_runs_tenant_id'), table_name='flow_runs')
    op.drop_index(op.f('ix_flow_runs_project_id'), table_name='flow_runs')
    op.drop_table('flow_runs')
    op.drop_index(op.f('ix_flow_versions_tenant_id'), table_name='flow_versions')
    op.drop_table('flow_versions')
