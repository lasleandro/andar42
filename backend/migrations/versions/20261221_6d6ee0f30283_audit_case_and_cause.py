"""Audit trail: the case an event belongs to and its cause (`kind:id`).

Revision ID: 6d6ee0f30283
Revises: e9515c2c11bb
Create Date: 2026-12-21 09:27:20.571215
"""
from alembic import op
import sqlalchemy as sa


revision = '6d6ee0f30283'
down_revision = 'e9515c2c11bb'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('audit_events', sa.Column('case_id', sa.Integer(), nullable=True))
    op.add_column('audit_events', sa.Column('cause', sa.String(length=128), nullable=True))
    op.create_index(op.f('ix_audit_events_case_id'), 'audit_events', ['case_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_audit_events_case_id'), table_name='audit_events')
    op.drop_column('audit_events', 'cause')
    op.drop_column('audit_events', 'case_id')
