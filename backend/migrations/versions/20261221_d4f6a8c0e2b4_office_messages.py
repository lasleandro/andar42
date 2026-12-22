"""Messages left in the office room (roadmap EN1), under row-level security.

Revision ID: d4f6a8c0e2b4
Revises: c7e9a1b3d5f8
Create Date: 2026-12-21 23:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'd4f6a8c0e2b4'
down_revision = 'c7e9a1b3d5f8'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"


def upgrade() -> None:
    op.create_table('office_messages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('sender_user_id', sa.Integer(), nullable=False),
    sa.Column('recipient_user_id', sa.Integer(), nullable=True),
    sa.Column('recipient_desk', sa.String(length=63), nullable=True),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('read_by_user_id', sa.Integer(), nullable=True),
    sa.CheckConstraint('(recipient_user_id IS NULL) <> (recipient_desk IS NULL)', name='ck_office_messages_recipient'),
    sa.CheckConstraint('char_length(body) BETWEEN 1 AND 1000', name='ck_office_messages_body'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_office_messages_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['sender_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['recipient_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['read_by_user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_office_messages_person', 'office_messages', ['tenant_id', 'recipient_user_id', 'id'], unique=False)
    op.create_index('ix_office_messages_desk', 'office_messages', ['tenant_id', 'project_id', 'recipient_desk', 'id'], unique=False)
    op.execute("ALTER TABLE office_messages ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE office_messages FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON office_messages USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_index('ix_office_messages_desk', table_name='office_messages')
    op.drop_index('ix_office_messages_person', table_name='office_messages')
    op.drop_table('office_messages')
