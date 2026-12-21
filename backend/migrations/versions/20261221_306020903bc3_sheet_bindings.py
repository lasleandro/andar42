"""Spreadsheet bindings and the rows seen and written, under row-level security (roadmap FC4 step 4).

Revision ID: 306020903bc3
Revises: 8259c6c39cb8
Create Date: 2026-12-21 12:06:13.363806
"""
from alembic import op
import sqlalchemy as sa


revision = '306020903bc3'
down_revision = '8259c6c39cb8'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
TENANT_TABLES = ("sheet_bindings", "sheet_rows")


def upgrade() -> None:
    op.create_table('sheet_bindings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('connection_id', sa.Integer(), nullable=False),
    sa.Column('purpose', sa.String(length=16), nullable=False),
    sa.Column('spreadsheet_id', sa.String(length=255), nullable=False),
    sa.Column('tab', sa.String(length=100), nullable=False),
    sa.Column('key_column', sa.String(length=100), nullable=False),
    sa.Column('columns', sa.JSON(), nullable=False),
    sa.Column('release_column', sa.String(length=100), nullable=True),
    sa.Column('release_value', sa.String(length=100), nullable=True),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("purpose IN ('intake', 'register')", name='ck_sheet_bindings_purpose'),
    sa.ForeignKeyConstraint(['tenant_id', 'connection_id'], ['connections.tenant_id', 'connections.id'], name='fk_sheet_bindings_connection'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_sheet_bindings_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_sheet_bindings_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'purpose', name='uq_sheet_bindings_purpose')
    )
    op.create_index(op.f('ix_sheet_bindings_project_id'), 'sheet_bindings', ['project_id'], unique=False)
    op.create_index(op.f('ix_sheet_bindings_tenant_id'), 'sheet_bindings', ['tenant_id'], unique=False)
    op.create_table('sheet_rows',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('binding_id', sa.Integer(), nullable=False),
    sa.Column('business_id', sa.String(length=255), nullable=False),
    sa.Column('seen', sa.JSON(), nullable=True),
    sa.Column('written', sa.JSON(), nullable=True),
    sa.Column('seen_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('written_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['tenant_id', 'binding_id'], ['sheet_bindings.tenant_id', 'sheet_bindings.id'], name='fk_sheet_rows_binding'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('binding_id', 'business_id', name='uq_sheet_rows_business_id')
    )
    op.create_index(op.f('ix_sheet_rows_binding_id'), 'sheet_rows', ['binding_id'], unique=False)
    op.create_index(op.f('ix_sheet_rows_tenant_id'), 'sheet_rows', ['tenant_id'], unique=False)
    op.add_column('entries', sa.Column('fields', sa.JSON(), nullable=False, server_default=sa.text("'{}'")))
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_column('entries', 'fields')
    op.drop_index(op.f('ix_sheet_rows_tenant_id'), table_name='sheet_rows')
    op.drop_index(op.f('ix_sheet_rows_binding_id'), table_name='sheet_rows')
    op.drop_table('sheet_rows')
    op.drop_index(op.f('ix_sheet_bindings_tenant_id'), table_name='sheet_bindings')
    op.drop_index(op.f('ix_sheet_bindings_project_id'), table_name='sheet_bindings')
    op.drop_table('sheet_bindings')
