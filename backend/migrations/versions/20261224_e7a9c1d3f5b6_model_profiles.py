"""Several models per tenant, and the step of every model call (roadmap MS5).

A tenant registers several models (`model_credentials`, one row per provider and model); one of them is the default,
which a step without a model profile uses. The key stays one per provider (the tenant's secret). Every model call
records the flow, the node and the profile of the step that made it, so the cost of a step can be told apart.

The existing rows (at most one per tenant) become their tenant's default: the column is added with the default
`true` and then given `false` for the rows to come, so no row is updated under row-level security.

Revision ID: e7a9c1d3f5b6
Revises: d6f8b0c2e4a5
Create Date: 2026-12-24 18:00:00
"""
import sqlalchemy as sa
from alembic import op


revision = 'e7a9c1d3f5b6'
down_revision = 'd6f8b0c2e4a5'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('model_credentials', sa.Column('is_default', sa.Boolean(), nullable=False, server_default=sa.true()))
    op.alter_column('model_credentials', 'is_default', server_default=sa.false())
    op.drop_constraint('uq_model_credentials_tenant', 'model_credentials', type_='unique')
    op.create_unique_constraint('uq_model_credentials_model', 'model_credentials', ['tenant_id', 'provider', 'model'])
    op.create_index('uq_model_credentials_default', 'model_credentials', ['tenant_id'], unique=True,
                    postgresql_where=sa.text('is_default'))
    op.add_column('model_calls', sa.Column('flow_key', sa.String(length=63), nullable=True))
    op.add_column('model_calls', sa.Column('node', sa.String(length=63), nullable=True))
    op.add_column('model_calls', sa.Column('profile', sa.String(length=63), nullable=True))


def downgrade() -> None:
    op.drop_column('model_calls', 'profile')
    op.drop_column('model_calls', 'node')
    op.drop_column('model_calls', 'flow_key')
    op.execute('DELETE FROM model_credentials WHERE NOT is_default')
    op.drop_index('uq_model_credentials_default', table_name='model_credentials')
    op.drop_constraint('uq_model_credentials_model', 'model_credentials', type_='unique')
    op.create_unique_constraint('uq_model_credentials_tenant', 'model_credentials', ['tenant_id'])
    op.drop_column('model_credentials', 'is_default')
