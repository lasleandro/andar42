"""Every member through their assistant (roadmap MR5 step 1, copied from Kirya Core's BYOA): the tenant's policy, an
office's own confidential client (Gemini Enterprise), the tools a tenant switches off per assistant, and the two web
assistants the platform knows from the start.

- `oauth_clients` gains the columns of an office's own client: its tenant, the host entry it was issued from, the
  digest of its secret. The table stays the platform's list, without row-level security; the services filter an
  office's clients by tenant.
- `tenant_ai_client_policies`: `off` (also with no row) or `allowlist`, with the egress acknowledgment. A tenant that
  already allowed a client keeps working: it gets an `allowlist` row.
- `tenant_mcp_tools_off`: a row per (assistant, tool) switched off.
- Claude (`claude-ai`) and ChatGPT (`chatgpt`), public clients with their documented return addresses (Kirya's
  `oauth_preregistered_clients`). An existing row of the same id is left as it is.

Revision ID: f6b8d0a2c4e7
Revises: e5a7c9b1d3f6
Create Date: 2026-12-22 14:00:00
"""
import json

from alembic import op
import sqlalchemy as sa


revision = 'f6b8d0a2c4e7'
down_revision = 'e5a7c9b1d3f6'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
TENANT_TABLES = ("tenant_ai_client_policies", "tenant_mcp_tools_off")
CLIENTS = (
    ("claude-ai", "Claude", ["https://claude.ai/api/mcp/auth_callback", "https://claude.com/api/mcp/auth_callback"]),
    ("chatgpt", "ChatGPT", ["https://chatgpt.com/connector_platform_oauth_redirect"]),
)


def upgrade() -> None:
    op.add_column('oauth_clients', sa.Column('tenant_id', sa.Integer(), nullable=True))
    op.add_column('oauth_clients', sa.Column('host', sa.String(length=64), nullable=True))
    op.add_column('oauth_clients', sa.Column('secret_digest', sa.String(length=64), nullable=True))
    op.add_column('oauth_clients', sa.Column('secret_rotated_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('oauth_clients', sa.Column('created_by', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_oauth_clients_tenant_id', 'oauth_clients', 'tenants', ['tenant_id'], ['id'])
    op.create_foreign_key('fk_oauth_clients_created_by', 'oauth_clients', 'users', ['created_by'], ['id'])
    op.create_index(op.f('ix_oauth_clients_tenant_id'), 'oauth_clients', ['tenant_id'], unique=False)
    op.create_check_constraint('ck_oauth_clients_dedicated', 'oauth_clients',
                               "(tenant_id IS NULL) = (secret_digest IS NULL) AND (tenant_id IS NULL) = (host IS NULL)")
    op.create_table('tenant_ai_client_policies',
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('mode', sa.String(length=16), nullable=False),
    sa.Column('egress_acknowledged_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('egress_acknowledged_by', sa.Integer(), nullable=True),
    sa.Column('updated_by', sa.Integer(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("mode IN ('off', 'allowlist')", name='ck_tenant_ai_client_policies_mode'),
    sa.ForeignKeyConstraint(['egress_acknowledged_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('tenant_id')
    )
    op.create_table('tenant_mcp_tools_off',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.String(length=255), nullable=False),
    sa.Column('tool_name', sa.String(length=100), nullable=False),
    sa.Column('updated_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'client_id', 'tool_name', name='uq_tenant_mcp_tools_off')
    )
    op.create_index(op.f('ix_tenant_mcp_tools_off_tenant_id'), 'tenant_mcp_tools_off', ['tenant_id'], unique=False)
    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    # Run as the migration role, which owns the tables and is not held by their policies.
    op.execute("INSERT INTO tenant_ai_client_policies (tenant_id, mode, updated_at) "
               "SELECT DISTINCT tenant_id, 'allowlist', now() FROM tenant_ai_clients")
    for client_id, name, redirects in CLIENTS:
        op.execute(sa.text("INSERT INTO oauth_clients (client_id, client_name, redirect_uris, status, created_at) "
                           "VALUES (:id, :name, CAST(:uris AS json), 'active', now()) ON CONFLICT (client_id) DO NOTHING")
                   .bindparams(id=client_id, name=name, uris=json.dumps(redirects)))


def downgrade() -> None:
    op.drop_index(op.f('ix_tenant_mcp_tools_off_tenant_id'), table_name='tenant_mcp_tools_off')
    op.drop_table('tenant_mcp_tools_off')
    op.drop_table('tenant_ai_client_policies')
    op.drop_constraint('ck_oauth_clients_dedicated', 'oauth_clients', type_='check')
    op.drop_index(op.f('ix_oauth_clients_tenant_id'), table_name='oauth_clients')
    op.drop_constraint('fk_oauth_clients_created_by', 'oauth_clients', type_='foreignkey')
    op.drop_constraint('fk_oauth_clients_tenant_id', 'oauth_clients', type_='foreignkey')
    for column in ('created_by', 'secret_rotated_at', 'secret_digest', 'host', 'tenant_id'):
        op.drop_column('oauth_clients', column)
