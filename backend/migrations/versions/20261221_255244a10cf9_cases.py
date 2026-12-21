"""Cases and their per-year counter under row-level security, the case an entry is linked to, and installation
settings on projects (roadmap FC4 step 5).

Revision ID: 255244a10cf9
Revises: 306020903bc3
Create Date: 2026-12-21 12:09:27.421085
"""
from alembic import op
import sqlalchemy as sa


revision = '255244a10cf9'
down_revision = '306020903bc3'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
TENANT_TABLES = ("cases", "case_counters")


def upgrade() -> None:
    op.create_table('case_counters',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('year', sa.Integer(), nullable=False),
    sa.Column('last', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_case_counters_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'year', name='uq_case_counters_year')
    )
    op.create_index(op.f('ix_case_counters_tenant_id'), 'case_counters', ['tenant_id'], unique=False)
    op.create_table('cases',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('carteira_id', sa.Integer(), nullable=True),
    sa.Column('code', sa.String(length=32), nullable=False),
    sa.Column('reference', sa.String(length=255), nullable=True),
    sa.Column('title', sa.String(length=255), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('restricted', sa.Boolean(), nullable=False),
    sa.Column('drive_folder_id', sa.String(length=255), nullable=True),
    sa.Column('opened_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('reserved', 'open', 'blocked', 'closed')", name='ck_cases_status'),
    sa.ForeignKeyConstraint(['tenant_id', 'carteira_id'], ['carteiras.tenant_id', 'carteiras.id'], name='fk_cases_carteira'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_cases_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_cases_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'code', name='uq_cases_code')
    )
    op.create_index(op.f('ix_cases_carteira_id'), 'cases', ['carteira_id'], unique=False)
    op.create_index(op.f('ix_cases_project_id'), 'cases', ['project_id'], unique=False)
    op.create_index(op.f('ix_cases_reference'), 'cases', ['reference'], unique=False)
    op.create_index(op.f('ix_cases_tenant_id'), 'cases', ['tenant_id'], unique=False)
    op.add_column('entries', sa.Column('case_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_entries_case_id'), 'entries', ['case_id'], unique=False)
    op.create_foreign_key('fk_entries_case', 'entries', 'cases', ['tenant_id', 'case_id'], ['tenant_id', 'id'])
    op.add_column('projects', sa.Column('settings', sa.JSON(), nullable=False, server_default=sa.text("'{}'")))
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_column('projects', 'settings')
    op.drop_constraint('fk_entries_case', 'entries', type_='foreignkey')
    op.drop_index(op.f('ix_entries_case_id'), table_name='entries')
    op.drop_column('entries', 'case_id')
    op.drop_index(op.f('ix_cases_tenant_id'), table_name='cases')
    op.drop_index(op.f('ix_cases_reference'), table_name='cases')
    op.drop_index(op.f('ix_cases_project_id'), table_name='cases')
    op.drop_index(op.f('ix_cases_carteira_id'), table_name='cases')
    op.drop_table('cases')
    op.drop_index(op.f('ix_case_counters_tenant_id'), table_name='case_counters')
    op.drop_table('case_counters')
