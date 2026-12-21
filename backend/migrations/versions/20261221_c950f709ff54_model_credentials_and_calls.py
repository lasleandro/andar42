"""The tenant's model credential and the calls made with it, under row-level security (roadmap FC5 step 1).

Revision ID: c950f709ff54
Revises: 8dafe17de8aa
Create Date: 2026-12-21 12:32:29.481258
"""
from alembic import op
import sqlalchemy as sa


revision = 'c950f709ff54'
down_revision = '8dafe17de8aa'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.create_table('model_calls',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('purpose', sa.String(length=63), nullable=False),
    sa.Column('model', sa.String(length=100), nullable=False),
    sa.Column('outcome', sa.String(length=40), nullable=False),
    sa.Column('input_tokens', sa.Integer(), nullable=False),
    sa.Column('output_tokens', sa.Integer(), nullable=False),
    sa.Column('latency_ms', sa.Integer(), nullable=False),
    sa.Column('case_id', sa.Integer(), nullable=True),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_model_calls_case', 'model_calls', ['tenant_id', 'case_id'], unique=False)
    op.create_index(op.f('ix_model_calls_created_at'), 'model_calls', ['created_at'], unique=False)
    op.create_index(op.f('ix_model_calls_tenant_id'), 'model_calls', ['tenant_id'], unique=False)
    op.create_table('model_credentials',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.Column('model', sa.String(length=100), nullable=False),
    sa.Column('state', sa.String(length=16), nullable=False),
    sa.Column('last_error', sa.String(length=40), nullable=True),
    sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_success_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('set_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("provider IN ('gemini')", name='ck_model_credentials_provider'),
    sa.CheckConstraint("state IN ('unchecked', 'ok', 'failing')", name='ck_model_credentials_state'),
    sa.ForeignKeyConstraint(['set_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', name='uq_model_credentials_tenant')
    )
    op.create_index(op.f('ix_model_credentials_tenant_id'), 'model_credentials', ['tenant_id'], unique=False)
    for table in ('model_calls', 'model_credentials'):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_index(op.f('ix_model_credentials_tenant_id'), table_name='model_credentials')
    op.drop_table('model_credentials')
    op.drop_index(op.f('ix_model_calls_tenant_id'), table_name='model_calls')
    op.drop_index(op.f('ix_model_calls_created_at'), table_name='model_calls')
    op.drop_index('ix_model_calls_case', table_name='model_calls')
    op.drop_table('model_calls')
