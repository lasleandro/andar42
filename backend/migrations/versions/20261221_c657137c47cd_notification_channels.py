"""Push channels on the tenant's Workspace, the notifications they bring, and the quarantine (roadmap FC4 step 2).

A push carries no session: the hooks find the tenant from the channel the push names. Two SECURITY DEFINER functions,
owned by the migration role, are the only way across tenants:

- `intake_find_channel(kind, claim)` returns the tenant, id and token digest of the active channel a push names (a
  Drive channel id, or the mailbox address of a Gmail push);
- `intake_tenants()` lists the tenants with an unpaused connection, for the worker's intake jobs.

With the tenant in hand, the hook and the worker work under row-level security. The quarantine has no tenant.

Revision ID: c657137c47cd
Revises: 684490db4f3a
Create Date: 2026-12-21 11:56:44.611457
"""
from alembic import op
import sqlalchemy as sa


revision = 'c657137c47cd'
down_revision = '684490db4f3a'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
TENANT_TABLES = ("notification_channels", "workspace_notifications")
OWNER_READ_TABLES = ("connections", "notification_channels")
FUNCTIONS = ("intake_find_channel(text, text)", "intake_tenants()")

FIND_CHANNEL = """
CREATE FUNCTION intake_find_channel(p_kind text, p_claim text)
RETURNS TABLE (found_tenant_id integer, found_channel_id integer, found_token_digest text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT tenant_id, id, token_digest FROM notification_channels
    WHERE status = 'active' AND kind = p_kind
      AND CASE WHEN p_kind = 'drive' THEN channel_key = p_claim ELSE resource = lower(p_claim) END
$$
"""

TENANTS = """
CREATE FUNCTION intake_tenants() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT DISTINCT tenant_id FROM connections WHERE NOT paused ORDER BY 1
$$
"""


def upgrade() -> None:
    op.create_table('quarantined_notifications',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('reason', sa.String(length=32), nullable=False),
    sa.Column('claimed', sa.String(length=255), nullable=True),
    sa.Column('source_address', sa.String(length=64), nullable=True),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("reason IN ('bad_signature', 'malformed', 'unknown_channel', 'bad_token')", name='ck_quarantined_notifications_reason'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('notification_channels',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('connection_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('channel_key', sa.String(length=64), nullable=False),
    sa.Column('token_digest', sa.String(length=64), nullable=True),
    sa.Column('resource', sa.String(length=255), nullable=False),
    sa.Column('resource_id', sa.String(length=255), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('renewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_notification_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(kind = 'drive') = (token_digest IS NOT NULL)", name='ck_notification_channels_token'),
    sa.CheckConstraint("kind IN ('gmail', 'drive')", name='ck_notification_channels_kind'),
    sa.CheckConstraint("status IN ('active', 'stopped', 'expired')", name='ck_notification_channels_status'),
    sa.ForeignKeyConstraint(['tenant_id', 'connection_id'], ['connections.tenant_id', 'connections.id'], name='fk_notification_channels_connection'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('channel_key'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_notification_channels_tenant_id')
    )
    op.create_index(op.f('ix_notification_channels_connection_id'), 'notification_channels', ['connection_id'], unique=False)
    op.create_index(op.f('ix_notification_channels_tenant_id'), 'notification_channels', ['tenant_id'], unique=False)
    op.create_index('uq_notification_channels_live', 'notification_channels', ['kind', 'resource'], unique=True, postgresql_where=sa.text("status = 'active'"))
    op.create_table('workspace_notifications',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('channel_id', sa.Integer(), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('processed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('pending', 'done', 'failed')", name='ck_workspace_notifications_status'),
    sa.ForeignKeyConstraint(['tenant_id', 'channel_id'], ['notification_channels.tenant_id', 'notification_channels.id'], name='fk_workspace_notifications_channel'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_workspace_notifications_channel_id'), 'workspace_notifications', ['channel_id'], unique=False)
    op.create_index('ix_workspace_notifications_pending', 'workspace_notifications', ['tenant_id', 'id'], unique=False, postgresql_where=sa.text("status = 'pending'"))
    op.create_index(op.f('ix_workspace_notifications_tenant_id'), 'workspace_notifications', ['tenant_id'], unique=False)
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    for table in OWNER_READ_TABLES:  # the owner role is the one running this migration, whatever its name
        op.execute(f"DO $$ BEGIN EXECUTE format('CREATE POLICY intake_lookup ON {table} FOR SELECT TO %I USING (true)', "
                   f"current_user); END $$")
    for statement in (FIND_CHANNEL, TENANTS):
        op.execute(statement)
    for function in FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")


def downgrade() -> None:
    for function in FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function}")
    op.execute("DROP POLICY IF EXISTS intake_lookup ON connections")
    op.drop_index(op.f('ix_workspace_notifications_tenant_id'), table_name='workspace_notifications')
    op.drop_index('ix_workspace_notifications_pending', table_name='workspace_notifications', postgresql_where=sa.text("status = 'pending'"))
    op.drop_index(op.f('ix_workspace_notifications_channel_id'), table_name='workspace_notifications')
    op.drop_table('workspace_notifications')
    op.drop_index('uq_notification_channels_live', table_name='notification_channels', postgresql_where=sa.text("status = 'active'"))
    op.drop_index(op.f('ix_notification_channels_tenant_id'), table_name='notification_channels')
    op.drop_index(op.f('ix_notification_channels_connection_id'), table_name='notification_channels')
    op.drop_table('notification_channels')
    op.drop_table('quarantined_notifications')
