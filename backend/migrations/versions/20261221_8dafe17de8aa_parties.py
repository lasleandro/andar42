"""Parties of a case under row-level security; simulated cases; blocked entries (roadmap FC4 step 6).

Revision ID: 8dafe17de8aa
Revises: 255244a10cf9
Create Date: 2026-12-21 12:13:25.008821
"""
from alembic import op
import sqlalchemy as sa


revision = '8dafe17de8aa'
down_revision = '255244a10cf9'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.create_table('parties',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('case_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('name_key', sa.String(length=255), nullable=False),
    sa.Column('document', sa.String(length=32), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'case_id'], ['cases.tenant_id', 'cases.id'], name='fk_parties_case'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_parties_case_id'), 'parties', ['case_id'], unique=False)
    op.create_index(op.f('ix_parties_name_key'), 'parties', ['name_key'], unique=False)
    op.create_index(op.f('ix_parties_tenant_id'), 'parties', ['tenant_id'], unique=False)
    op.add_column('cases', sa.Column('simulated', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("ALTER TABLE parties ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE parties FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON parties USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    op.drop_constraint('ck_entries_status', 'entries', type_='check')
    op.create_check_constraint('ck_entries_status', 'entries', "status IN ('new', 'started', 'linked', 'blocked', 'discarded')")


def downgrade() -> None:
    op.drop_constraint('ck_entries_status', 'entries', type_='check')
    op.create_check_constraint('ck_entries_status', 'entries', "status IN ('new', 'started', 'linked', 'discarded')")
    op.drop_column('cases', 'simulated')
    op.drop_index(op.f('ix_parties_tenant_id'), table_name='parties')
    op.drop_index(op.f('ix_parties_name_key'), table_name='parties')
    op.drop_index(op.f('ix_parties_case_id'), table_name='parties')
    op.drop_table('parties')
