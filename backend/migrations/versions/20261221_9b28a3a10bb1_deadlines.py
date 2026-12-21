"""Deadlines of a case and their revisions, under row-level security (roadmap FC5 step 3).

Revision ID: 9b28a3a10bb1
Revises: 96cbd0372d3f
Create Date: 2026-12-21 12:40:40.648871
"""
from alembic import op
import sqlalchemy as sa


revision = '9b28a3a10bb1'
down_revision = '96cbd0372d3f'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.create_table('deadlines',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('case_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=63), nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('revision', sa.Integer(), nullable=False),
    sa.Column('previous_id', sa.Integer(), nullable=True),
    sa.Column('basis', sa.JSON(), nullable=False),
    sa.Column('reason', sa.Text(), nullable=True),
    sa.Column('proposed_by', sa.Integer(), nullable=True),
    sa.Column('confirmed_by', sa.Integer(), nullable=True),
    sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status <> 'active' OR due_at IS NOT NULL", name='ck_deadlines_active_due'),
    sa.CheckConstraint("status <> 'not_applicable' OR reason IS NOT NULL", name='ck_deadlines_not_applicable_reason'),
    sa.CheckConstraint("status IN ('proposed', 'active', 'not_applicable', 'superseded', 'discarded')", name='ck_deadlines_status'),
    sa.ForeignKeyConstraint(['confirmed_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['proposed_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id', 'case_id'], ['cases.tenant_id', 'cases.id'], name='fk_deadlines_case'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_deadlines_tenant_id')
    )
    op.create_index(op.f('ix_deadlines_case_id'), 'deadlines', ['case_id'], unique=False)
    op.create_index(op.f('ix_deadlines_tenant_id'), 'deadlines', ['tenant_id'], unique=False)
    op.create_index('uq_deadlines_current', 'deadlines', ['case_id', 'kind'], unique=True, postgresql_where=sa.text("status IN ('active', 'not_applicable')"))
    op.create_index('uq_deadlines_proposed', 'deadlines', ['case_id', 'kind'], unique=True, postgresql_where=sa.text("status = 'proposed'"))
    op.execute("ALTER TABLE deadlines ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE deadlines FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON deadlines USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_index('uq_deadlines_proposed', table_name='deadlines', postgresql_where=sa.text("status = 'proposed'"))
    op.drop_index('uq_deadlines_current', table_name='deadlines', postgresql_where=sa.text("status IN ('active', 'not_applicable')"))
    op.drop_index(op.f('ix_deadlines_tenant_id'), table_name='deadlines')
    op.drop_index(op.f('ix_deadlines_case_id'), table_name='deadlines')
    op.drop_table('deadlines')
