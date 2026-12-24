"""Extractions of an entry, before its case (roadmap MS2).

`entry.extract` reads one entry's message and attachments before any case exists: its extraction belongs to the
entry. `extractions.case_id` becomes optional, `entry_id` is added (same tenant, by the composite key), and every
extraction belongs to a case or to an entry.

Revision ID: c5e7a9b1d3f4
Revises: b4d6f8a0c2e3
Create Date: 2026-12-24 14:00:00
"""
import sqlalchemy as sa
from alembic import op


revision = 'c5e7a9b1d3f4'
down_revision = 'b4d6f8a0c2e3'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('extractions', sa.Column('entry_id', sa.Integer(), nullable=True))
    op.create_index('ix_extractions_entry_id', 'extractions', ['entry_id'])
    op.create_foreign_key('fk_extractions_entry', 'extractions', 'entries', ['tenant_id', 'entry_id'],
                          ['tenant_id', 'id'])
    op.alter_column('extractions', 'case_id', existing_type=sa.Integer(), nullable=True)
    op.create_check_constraint('ck_extractions_owner', 'extractions', 'case_id IS NOT NULL OR entry_id IS NOT NULL')


def downgrade() -> None:
    op.execute("DELETE FROM extractions WHERE case_id IS NULL")
    op.drop_constraint('ck_extractions_owner', 'extractions', type_='check')
    op.alter_column('extractions', 'case_id', existing_type=sa.Integer(), nullable=False)
    op.drop_constraint('fk_extractions_entry', 'extractions', type_='foreignkey')
    op.drop_index('ix_extractions_entry_id', table_name='extractions')
    op.drop_column('extractions', 'entry_id')
