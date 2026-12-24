"""The uses of each AI assistant as data, and its reach (roadmap CA1).

- `oauth_clients.scopes`: what the assistant may hold, `andar42:read` (offered to the offices) and `andar42:build`
  (the template builder), in that order, space-separated (Kirya Core's `allowed_scopes`). It replaces the
  `MCP_BUILDER_CLIENTS` list of `.env`. Every row that exists is an assistant offered to the offices, or an office's
  own client: the column is added with `andar42:read` and then given an empty default, so a new assistant offers
  nothing until a use is chosen. An office's own client holds `andar42:read` only.
- `ai_client_reach(client_id)`, a SECURITY DEFINER function owned by the migration role: how many offices allow the
  assistant and how many connections (live refresh tokens) it has, two counts and never an office. It reads
  `tenant_ai_clients` and `tenant_ai_client_policies` through a read policy for the owner role that holds only while
  the function runs (`app.ai_client_reach`, turned on at its start and off before it returns, transaction-local), so
  even where the application and owner roles are one, no other query reads across offices. `env.py` grants the
  function to the application role.

Revision ID: f8b0d2e4a6c7
Revises: e7a9c1d3f5b6
Create Date: 2026-12-24 21:00:00
"""
import sqlalchemy as sa
from alembic import op


revision = 'f8b0d2e4a6c7'
down_revision = 'e7a9c1d3f5b6'
branch_labels = None
depends_on = None

SCOPE_SETS = "scopes IN ('', 'andar42:read', 'andar42:build', 'andar42:read andar42:build')"
OWNER_READ_TABLES = ("tenant_ai_clients", "tenant_ai_client_policies")

REACH = """
CREATE FUNCTION ai_client_reach(p_client_id text, OUT offices integer, OUT connections integer)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
BEGIN
    PERFORM set_config('app.ai_client_reach', 'on', true);
    SELECT count(*) INTO offices FROM tenant_ai_clients a
      JOIN tenant_ai_client_policies p ON p.tenant_id = a.tenant_id AND p.mode = 'allowlist'
     WHERE a.client_id = p_client_id;
    SELECT count(*) INTO connections FROM oauth_tokens
     WHERE client_id = p_client_id AND kind = 'refresh' AND revoked_at IS NULL AND rotated_at IS NULL
       AND expires_at > now();
    PERFORM set_config('app.ai_client_reach', '', true);
END
$$
"""


def upgrade() -> None:
    op.add_column('oauth_clients', sa.Column('scopes', sa.String(length=64), nullable=False,
                                             server_default='andar42:read'))
    op.alter_column('oauth_clients', 'scopes', server_default='')
    op.create_check_constraint('ck_oauth_clients_scopes', 'oauth_clients', SCOPE_SETS)
    op.create_check_constraint('ck_oauth_clients_office_scopes', 'oauth_clients',
                               "tenant_id IS NULL OR scopes = 'andar42:read'")
    for table in OWNER_READ_TABLES:  # the owner role is the one running this migration, whatever its name
        op.execute(f"DO $$ BEGIN EXECUTE format('CREATE POLICY ai_client_reach ON {table} FOR SELECT TO %I "
                   f"USING (current_setting(''app.ai_client_reach'', true) = ''on'')', current_user); END $$")
    op.execute(REACH)
    op.execute("REVOKE ALL ON FUNCTION ai_client_reach(text) FROM PUBLIC")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS ai_client_reach(text)")
    for table in OWNER_READ_TABLES:
        op.execute(f"DROP POLICY IF EXISTS ai_client_reach ON {table}")
    op.drop_constraint('ck_oauth_clients_office_scopes', 'oauth_clients', type_='check')
    op.drop_constraint('ck_oauth_clients_scopes', 'oauth_clients', type_='check')
    op.drop_column('oauth_clients', 'scopes')
