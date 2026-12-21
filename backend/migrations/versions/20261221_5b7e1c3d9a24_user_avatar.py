"""Users: the pixel avatar's seven choices (roadmap FC6b step 8).

Revision ID: 5b7e1c3d9a24
Revises: 3f1d2a7c9b40
Create Date: 2026-12-21 18:00:00
"""
import sqlalchemy as sa
from alembic import op


revision = '5b7e1c3d9a24'
down_revision = '3f1d2a7c9b40'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('users', sa.Column('avatar', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'avatar')
