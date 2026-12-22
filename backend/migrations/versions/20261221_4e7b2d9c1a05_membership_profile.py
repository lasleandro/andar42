"""A member's profession and seniority in the office (roadmap TP4): descriptive, never authorizing.

Revision ID: 4e7b2d9c1a05
Revises: 8a1c4e2f6b70
Create Date: 2026-12-21 18:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '4e7b2d9c1a05'
down_revision = '8a1c4e2f6b70'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('tenant_memberships', sa.Column('profession', sa.String(length=64), nullable=True))
    op.add_column('tenant_memberships', sa.Column('seniority', sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column('tenant_memberships', 'seniority')
    op.drop_column('tenant_memberships', 'profession')
