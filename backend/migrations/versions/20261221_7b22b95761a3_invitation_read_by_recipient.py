"""A person reads the invitations addressed to their verified e-mail, in every tenant.

Sign-in finds a person's pending invitations before it knows the tenant, as it already finds their memberships
(`app.user_id`). The address comes from the server after Google has verified it (`app.user_email`), never from a
request. Writes stay tenant-only: redeeming an invitation binds its tenant first.

Revision ID: 7b22b95761a3
Revises: 338483fe5832
Create Date: 2026-12-21 09:43:30.460420
"""
from alembic import op


revision = '7b22b95761a3'
down_revision = '338483fe5832'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
RECIPIENT_READ = TENANT_POLICY + " OR normalized_recipient = NULLIF(current_setting('app.user_email', true), '')"


def upgrade() -> None:
    op.execute("DROP POLICY tenant_isolation ON user_invitations")
    op.execute(f"CREATE POLICY tenant_isolation ON user_invitations USING ({RECIPIENT_READ}) WITH CHECK ({TENANT_POLICY})")
    op.create_index("ix_user_invitations_normalized_recipient", "user_invitations", ["normalized_recipient"])


def downgrade() -> None:
    op.drop_index("ix_user_invitations_normalized_recipient", table_name="user_invitations")
    op.execute("DROP POLICY tenant_isolation ON user_invitations")
    op.execute(f"CREATE POLICY tenant_isolation ON user_invitations USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
