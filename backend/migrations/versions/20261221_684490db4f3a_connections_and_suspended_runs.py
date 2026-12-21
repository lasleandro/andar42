"""Workspace connections under row-level security; a run can be suspended while its connection is unusable.

Revision ID: 684490db4f3a
Revises: 5c4912d44206
Create Date: 2026-12-21 11:51:19.205825
"""
from alembic import op
import sqlalchemy as sa


revision = '684490db4f3a'
down_revision = '5c4912d44206'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.create_table('connections',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=32), nullable=False),
    sa.Column('operator_subject', sa.String(length=255), nullable=False),
    sa.Column('mailboxes', sa.JSON(), nullable=False),
    sa.Column('state', sa.String(length=20), nullable=False),
    sa.Column('checks', sa.JSON(), nullable=False),
    sa.Column('paused', sa.Boolean(), nullable=False),
    sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_success_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("kind IN ('google_workspace')", name='ck_connections_kind'),
    sa.CheckConstraint("state IN ('unchecked', 'ok', 'read_only', 'failing')", name='ck_connections_state'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_connections_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_connections_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'kind', name='uq_connections_project_kind')
    )
    op.create_index(op.f('ix_connections_project_id'), 'connections', ['project_id'], unique=False)
    op.create_index(op.f('ix_connections_tenant_id'), 'connections', ['tenant_id'], unique=False)
    op.execute("ALTER TABLE connections ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE connections FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON connections USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    op.drop_constraint('ck_flow_runs_status', 'flow_runs', type_='check')
    op.create_check_constraint('ck_flow_runs_status', 'flow_runs', "status IN ('running', 'suspended', 'done', 'failed')")


def downgrade() -> None:
    op.drop_constraint('ck_flow_runs_status', 'flow_runs', type_='check')
    op.create_check_constraint('ck_flow_runs_status', 'flow_runs', "status IN ('running', 'done', 'failed')")
    op.drop_index(op.f('ix_connections_tenant_id'), table_name='connections')
    op.drop_index(op.f('ix_connections_project_id'), table_name='connections')
    op.drop_table('connections')
