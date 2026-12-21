"""The platform console (roadmap FC7 step 0): the operator flag on people and the console's own trail.

`platform_events` belongs to no tenant, so it has no row-level policy: only the console's routes read it, behind the
operator check.

Revision ID: 8a1c4e2f6b70
Revises: 5b7e1c3d9a24
Create Date: 2026-12-21 21:00:00
"""
import sqlalchemy as sa
from alembic import op


revision = '8a1c4e2f6b70'
down_revision = '5b7e1c3d9a24'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('platform_operator', sa.Boolean(), server_default='false', nullable=False))
    op.create_table('platform_events',
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('action', sa.String(length=64), nullable=False),
                    sa.Column('actor_user_id', sa.Integer(), nullable=True),
                    sa.Column('tenant_id', sa.Integer(), nullable=True),
                    sa.Column('details', sa.JSON(), nullable=False),
                    sa.Column('client_address', sa.String(length=64), nullable=True),
                    sa.Column('user_agent', sa.String(length=255), nullable=True),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.ForeignKeyConstraint(['actor_user_id'], ['users.id']),
                    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id']),
                    sa.PrimaryKeyConstraint('id'))
    op.create_index(op.f('ix_platform_events_action'), 'platform_events', ['action'])
    op.create_index(op.f('ix_platform_events_tenant_id'), 'platform_events', ['tenant_id'])
    op.create_index(op.f('ix_platform_events_created_at'), 'platform_events', ['created_at'])


def downgrade() -> None:
    op.drop_table('platform_events')
    op.drop_column('users', 'platform_operator')
