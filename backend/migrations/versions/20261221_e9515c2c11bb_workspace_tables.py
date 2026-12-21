"""Workspace tables (project, carteira, access grant, secret reference, Google identity), under row-level security.

Revision ID: e9515c2c11bb
Revises: f7555ff13e04
Create Date: 2026-12-21 09:23:16.406147
"""
from alembic import op
import sqlalchemy as sa

#: New tenant-owned tables, under the same policy as those of the first migration.
TENANT_TABLES = ("projects", "carteiras", "access_grants", "secret_references")
TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
#: A person reads their own memberships across tenants (to sign in and to switch tenant), and writes only in the bound tenant.
MEMBERSHIP_READ = TENANT_POLICY + " OR user_id = NULLIF(current_setting('app.user_id', true), '')::integer"


revision = 'e9515c2c11bb'
down_revision = 'f7555ff13e04'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Roles move from the membership to access grants; the composite key target comes first, for access_grants.
    op.drop_column('tenant_memberships', 'role')
    op.create_unique_constraint('uq_tenant_memberships_tenant_id', 'tenant_memberships', ['tenant_id', 'id'])
    op.create_table('google_identities',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('subject', sa.String(length=255), nullable=False),
    sa.Column('email', sa.String(length=255), nullable=False),
    sa.Column('hosted_domain', sa.String(length=255), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_sign_in_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('subject'),
    sa.UniqueConstraint('user_id')
    )
    op.create_table('projects',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_key', sa.String(length=64), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('template_key', sa.String(length=64), nullable=False),
    sa.Column('template_version', sa.String(length=32), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_projects_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_key', name='uq_projects_tenant_key')
    )
    op.create_index(op.f('ix_projects_tenant_id'), 'projects', ['tenant_id'], unique=False)
    op.create_table('secret_references',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('purpose', sa.String(length=64), nullable=False),
    sa.Column('label', sa.String(length=128), nullable=False),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.Column('binding_id', sa.String(length=255), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('rotated_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'purpose', 'label', name='uq_secret_references_purpose_label')
    )
    op.create_index(op.f('ix_secret_references_tenant_id'), 'secret_references', ['tenant_id'], unique=False)
    op.create_table('carteiras',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('model_restrictions', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_carteiras_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_carteiras_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'name', name='uq_carteiras_project_name')
    )
    op.create_index(op.f('ix_carteiras_project_id'), 'carteiras', ['project_id'], unique=False)
    op.create_index(op.f('ix_carteiras_tenant_id'), 'carteiras', ['tenant_id'], unique=False)
    op.create_table('access_grants',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('membership_id', sa.Integer(), nullable=False),
    sa.Column('role', sa.String(length=32), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=True),
    sa.Column('carteira_id', sa.Integer(), nullable=True),
    sa.Column('function_key', sa.String(length=64), nullable=True),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("(role = 'operator') = (function_key IS NOT NULL)", name='ck_access_grants_function'),
    sa.CheckConstraint("(role = 'tenant_admin') = (project_id IS NULL)", name='ck_access_grants_scope'),
    sa.CheckConstraint("role IN ('tenant_admin', 'project_admin', 'operator', 'external_approver', 'auditor')", name='ck_access_grants_role'),
    sa.CheckConstraint('carteira_id IS NULL OR project_id IS NOT NULL', name='ck_access_grants_carteira_in_project'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['tenant_id', 'carteira_id'], ['carteiras.tenant_id', 'carteiras.id'], name='fk_access_grants_carteira'),
    sa.ForeignKeyConstraint(['tenant_id', 'membership_id'], ['tenant_memberships.tenant_id', 'tenant_memberships.id'], name='fk_access_grants_membership', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_access_grants_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_access_grants_membership_id'), 'access_grants', ['membership_id'], unique=False)
    op.create_index(op.f('ix_access_grants_tenant_id'), 'access_grants', ['tenant_id'], unique=False)
    op.create_index('uq_access_grants_scope', 'access_grants', ['membership_id', 'role', 'project_id', 'carteira_id', 'function_key'], unique=True, postgresql_nulls_not_distinct=True)

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    op.execute("DROP POLICY tenant_isolation ON tenant_memberships")
    op.execute(f"CREATE POLICY tenant_isolation ON tenant_memberships USING ({MEMBERSHIP_READ}) WITH CHECK ({TENANT_POLICY})")

def downgrade() -> None:
    op.execute("DROP POLICY tenant_isolation ON tenant_memberships")
    op.execute(f"CREATE POLICY tenant_isolation ON tenant_memberships USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    op.drop_index('uq_access_grants_scope', table_name='access_grants', postgresql_nulls_not_distinct=True)
    op.drop_index(op.f('ix_access_grants_tenant_id'), table_name='access_grants')
    op.drop_index(op.f('ix_access_grants_membership_id'), table_name='access_grants')
    op.drop_table('access_grants')
    op.drop_index(op.f('ix_carteiras_tenant_id'), table_name='carteiras')
    op.drop_index(op.f('ix_carteiras_project_id'), table_name='carteiras')
    op.drop_table('carteiras')
    op.drop_index(op.f('ix_secret_references_tenant_id'), table_name='secret_references')
    op.drop_table('secret_references')
    op.drop_index(op.f('ix_projects_tenant_id'), table_name='projects')
    op.drop_table('projects')
    op.drop_table('google_identities')
    op.drop_constraint('uq_tenant_memberships_tenant_id', 'tenant_memberships', type_='unique')
    op.add_column('tenant_memberships', sa.Column('role', sa.VARCHAR(length=32), nullable=False, server_default='member'))
