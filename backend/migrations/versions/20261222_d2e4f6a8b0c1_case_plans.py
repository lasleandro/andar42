"""Case plans (roadmap ON5): a run may belong to a case (`flow_runs.case_id`), and each firing of a plan's trigger on
a case is one row, unique per trigger, case and occurrence, under row-level security by tenant.

Revision ID: d2e4f6a8b0c1
Revises: c1d3e5f7a9b2
Create Date: 2026-12-22 23:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'd2e4f6a8b0c1'
down_revision = 'c1d3e5f7a9b2'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.add_column('flow_runs', sa.Column('case_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_flow_runs_case', 'flow_runs', 'cases', ['tenant_id', 'case_id'], ['tenant_id', 'id'])
    op.create_index('ix_flow_runs_case', 'flow_runs', ['tenant_id', 'case_id'], unique=False)
    op.create_table('flow_trigger_firings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('case_id', sa.Integer(), nullable=False),
    sa.Column('trigger_key', sa.String(length=63), nullable=False),
    sa.Column('occurrence', sa.String(length=40), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('fired_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'case_id'], ['cases.tenant_id', 'cases.id'], name='fk_flow_trigger_firings_case'),
    sa.ForeignKeyConstraint(['tenant_id', 'run_id'], ['flow_runs.tenant_id', 'flow_runs.id'],
                            name='fk_flow_trigger_firings_run'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'case_id', 'trigger_key', 'occurrence', name='uq_flow_trigger_firings_once')
    )
    op.create_index(op.f('ix_flow_trigger_firings_tenant_id'), 'flow_trigger_firings', ['tenant_id'], unique=False)
    op.execute("ALTER TABLE flow_trigger_firings ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE flow_trigger_firings FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON flow_trigger_firings USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_table('flow_trigger_firings')
    op.drop_index('ix_flow_runs_case', table_name='flow_runs')
    op.drop_constraint('fk_flow_runs_case', 'flow_runs', type_='foreignkey')
    op.drop_column('flow_runs', 'case_id')
