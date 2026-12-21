"""Google sign-in: the tenant's Workspace domain and e-mail invitations.

Revision ID: 338483fe5832
Revises: 6d6ee0f30283
Create Date: 2026-12-21 09:29:23.274419
"""
from alembic import op
import sqlalchemy as sa


revision = '338483fe5832'
down_revision = '6d6ee0f30283'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('tenants', sa.Column('google_hosted_domain', sa.String(length=255), nullable=True))
    op.add_column('tenants', sa.Column('google_jit_enabled', sa.Boolean(), server_default='false', nullable=False))
    op.create_unique_constraint('uq_tenants_google_hosted_domain', 'tenants', ['google_hosted_domain'])
    op.add_column('user_invitations', sa.Column('initial_grants', sa.JSON(), nullable=False, server_default='[]'))
    op.alter_column('user_invitations', 'user_id',
               existing_type=sa.INTEGER(),
               nullable=True)
    op.alter_column('user_invitations', 'token_hash',
               existing_type=sa.VARCHAR(length=128),
               nullable=True)
    op.alter_column('user_invitations', 'normalized_recipient',
               existing_type=sa.VARCHAR(length=255),
               nullable=False)


def downgrade() -> None:
    op.alter_column('user_invitations', 'normalized_recipient',
               existing_type=sa.VARCHAR(length=255),
               nullable=True)
    op.alter_column('user_invitations', 'token_hash',
               existing_type=sa.VARCHAR(length=128),
               nullable=False)
    op.alter_column('user_invitations', 'user_id',
               existing_type=sa.INTEGER(),
               nullable=False)
    op.drop_column('user_invitations', 'initial_grants')
    op.drop_constraint('uq_tenants_google_hosted_domain', 'tenants', type_='unique')
    op.drop_column('tenants', 'google_jit_enabled')
    op.drop_column('tenants', 'google_hosted_domain')
