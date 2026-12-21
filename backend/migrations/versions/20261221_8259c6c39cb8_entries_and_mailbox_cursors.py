"""Entries, their documents and the mailbox cursors, under row-level security (roadmap FC4 step 3).

Revision ID: 8259c6c39cb8
Revises: c657137c47cd
Create Date: 2026-12-21 12:02:33.947678
"""
from alembic import op
import sqlalchemy as sa


revision = '8259c6c39cb8'
down_revision = 'c657137c47cd'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
TENANT_TABLES = ("entries", "document_references", "mailbox_cursors")


def upgrade() -> None:
    op.create_table('entries',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('source_key', sa.String(length=512), nullable=False),
    sa.Column('thread_key', sa.String(length=255), nullable=True),
    sa.Column('sender', sa.String(length=320), nullable=True),
    sa.Column('subject', sa.String(length=998), nullable=True),
    sa.Column('body_text', sa.Text(), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("source IN ('gmail', 'sheet')", name='ck_entries_source'),
    sa.CheckConstraint("status IN ('new', 'started', 'linked', 'discarded')", name='ck_entries_status'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_entries_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_entries_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'source', 'source_key', name='uq_entries_source')
    )
    op.create_index(op.f('ix_entries_project_id'), 'entries', ['project_id'], unique=False)
    op.create_index(op.f('ix_entries_tenant_id'), 'entries', ['tenant_id'], unique=False)
    op.create_table('document_references',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('entry_id', sa.Integer(), nullable=False),
    sa.Column('origin_key', sa.String(length=64), nullable=False),
    sa.Column('filename', sa.String(length=255), nullable=False),
    sa.Column('mime_type', sa.String(length=127), nullable=False),
    sa.Column('size', sa.Integer(), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=True),
    sa.Column('drive_file_id', sa.String(length=255), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'entry_id'], ['entries.tenant_id', 'entries.id'], name='fk_document_references_entry'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('entry_id', 'origin_key', name='uq_document_references_origin'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_document_references_tenant_id')
    )
    op.create_index(op.f('ix_document_references_entry_id'), 'document_references', ['entry_id'], unique=False)
    op.create_index(op.f('ix_document_references_tenant_id'), 'document_references', ['tenant_id'], unique=False)
    op.create_table('mailbox_cursors',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('connection_id', sa.Integer(), nullable=False),
    sa.Column('mailbox', sa.String(length=255), nullable=False),
    sa.Column('history_id', sa.BigInteger(), nullable=True),
    sa.Column('synced_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('full_sync_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['tenant_id', 'connection_id'], ['connections.tenant_id', 'connections.id'], name='fk_mailbox_cursors_connection'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'connection_id', 'mailbox', name='uq_mailbox_cursors_mailbox')
    )
    op.create_index(op.f('ix_mailbox_cursors_connection_id'), 'mailbox_cursors', ['connection_id'], unique=False)
    op.create_index(op.f('ix_mailbox_cursors_tenant_id'), 'mailbox_cursors', ['tenant_id'], unique=False)
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_index(op.f('ix_mailbox_cursors_tenant_id'), table_name='mailbox_cursors')
    op.drop_index(op.f('ix_mailbox_cursors_connection_id'), table_name='mailbox_cursors')
    op.drop_table('mailbox_cursors')
    op.drop_index(op.f('ix_document_references_tenant_id'), table_name='document_references')
    op.drop_index(op.f('ix_document_references_entry_id'), table_name='document_references')
    op.drop_table('document_references')
    op.drop_index(op.f('ix_entries_tenant_id'), table_name='entries')
    op.drop_index(op.f('ix_entries_project_id'), table_name='entries')
    op.drop_table('entries')
