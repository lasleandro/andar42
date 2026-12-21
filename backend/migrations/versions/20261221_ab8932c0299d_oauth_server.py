"""The OAuth server in front of /mcp/ (roadmap FC6 step 4): clients, the tenant's allowed clients, authorization
requests and tokens.

`oauth_clients` is the platform's list (no tenant). The others are under row-level security; an authorization request
has no tenant while pending, so its policy also admits rows with none. A code or token is found by its digest before
the tenant is known through two SECURITY DEFINER functions, owned by the migration role:

- `oauth_code_tenant(digest)` returns the tenant of an approved authorization whose code has that digest;
- `oauth_token_tenant(digest)` returns the tenant of the token with that digest.

Revision ID: ab8932c0299d
Revises: 702ae8fa076a
Create Date: 2026-12-21 13:29:09.084741
"""
from alembic import op
import sqlalchemy as sa


revision = 'ab8932c0299d'
down_revision = '702ae8fa076a'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
PENDING_OR_TENANT = f"tenant_id IS NULL OR {TENANT_POLICY}"
TENANT_TABLES = ("tenant_ai_clients", "oauth_tokens")
OWNER_READ_TABLES = ("oauth_authorizations", "oauth_tokens")
FUNCTIONS = ("oauth_code_tenant(text)", "oauth_token_tenant(text)")

CODE_TENANT = """
CREATE FUNCTION oauth_code_tenant(p_digest text) RETURNS integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT tenant_id FROM oauth_authorizations WHERE code_digest = p_digest AND status = 'approved'
$$
"""

TOKEN_TENANT = """
CREATE FUNCTION oauth_token_tenant(p_digest text) RETURNS integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT tenant_id FROM oauth_tokens WHERE token_digest = p_digest
$$
"""


def upgrade() -> None:
    op.create_table('oauth_clients',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.String(length=255), nullable=False),
    sa.Column('client_name', sa.String(length=150), nullable=False),
    sa.Column('redirect_uris', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('active', 'disabled')", name='ck_oauth_clients_status'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('client_id')
    )
    op.create_table('oauth_authorizations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('request_id', sa.String(length=64), nullable=False),
    sa.Column('client_id', sa.String(length=255), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('scopes', sa.String(length=128), nullable=False),
    sa.Column('redirect_uri', sa.String(length=512), nullable=False),
    sa.Column('redirect_uri_provided_explicitly', sa.Boolean(), nullable=False),
    sa.Column('code_challenge', sa.String(length=128), nullable=False),
    sa.Column('state', sa.String(length=512), nullable=True),
    sa.Column('resource', sa.String(length=512), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=True),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('code_digest', sa.String(length=64), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("(status = 'pending') = (tenant_id IS NULL)", name='ck_oauth_authorizations_tenant'),
    sa.CheckConstraint("status IN ('pending', 'approved', 'denied', 'exchanged')", name='ck_oauth_authorizations_status'),
    sa.ForeignKeyConstraint(['client_id'], ['oauth_clients.client_id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('request_id')
    )
    op.create_index('ix_oauth_authorizations_code_digest', 'oauth_authorizations', ['code_digest'], unique=False)
    op.create_index(op.f('ix_oauth_authorizations_tenant_id'), 'oauth_authorizations', ['tenant_id'], unique=False)
    op.create_table('oauth_tokens',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('token_digest', sa.String(length=64), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('family_id', sa.String(length=64), nullable=False),
    sa.Column('client_id', sa.String(length=255), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('scopes', sa.String(length=128), nullable=False),
    sa.Column('resource', sa.String(length=512), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('rotated_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("kind IN ('access', 'refresh')", name='ck_oauth_tokens_kind'),
    sa.ForeignKeyConstraint(['client_id'], ['oauth_clients.client_id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_digest')
    )
    op.create_index('ix_oauth_tokens_family', 'oauth_tokens', ['tenant_id', 'family_id'], unique=False)
    op.create_index(op.f('ix_oauth_tokens_tenant_id'), 'oauth_tokens', ['tenant_id'], unique=False)
    op.create_table('tenant_ai_clients',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('client_id', sa.String(length=255), nullable=False),
    sa.Column('allowed_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['allowed_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['client_id'], ['oauth_clients.client_id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'client_id', name='uq_tenant_ai_clients_client')
    )
    op.create_index(op.f('ix_tenant_ai_clients_tenant_id'), 'tenant_ai_clients', ['tenant_id'], unique=False)
    for table, policy in [(t, TENANT_POLICY) for t in TENANT_TABLES] + [("oauth_authorizations", PENDING_OR_TENANT)]:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({policy}) WITH CHECK ({policy})")
    for table in OWNER_READ_TABLES:  # the owner role is the one running this migration, whatever its name
        op.execute(f"DO $$ BEGIN EXECUTE format('CREATE POLICY oauth_lookup ON {table} FOR SELECT TO %I USING (true)', "
                   f"current_user); END $$")
    for statement in (CODE_TENANT, TOKEN_TENANT):
        op.execute(statement)
    for function in FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")


def downgrade() -> None:
    for function in FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function}")
    op.drop_index(op.f('ix_tenant_ai_clients_tenant_id'), table_name='tenant_ai_clients')
    op.drop_table('tenant_ai_clients')
    op.drop_index(op.f('ix_oauth_tokens_tenant_id'), table_name='oauth_tokens')
    op.drop_index('ix_oauth_tokens_family', table_name='oauth_tokens')
    op.drop_table('oauth_tokens')
    op.drop_index(op.f('ix_oauth_authorizations_tenant_id'), table_name='oauth_authorizations')
    op.drop_index('ix_oauth_authorizations_code_digest', table_name='oauth_authorizations')
    op.drop_table('oauth_authorizations')
    op.drop_table('oauth_clients')
