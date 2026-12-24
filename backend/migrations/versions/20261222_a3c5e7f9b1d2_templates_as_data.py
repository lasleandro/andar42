"""Templates as data (roadmap WB0 step 1): the platform's templates and their versions.

Platform tables under forced row-level security: a platform operator's transaction (`app.platform_operator`) reads
and writes them; a tenant's transaction reads the templates and versions its own projects installed (the `projects`
subquery is itself under the tenant's policy). The runtime reads a published version through
`template_bundle(key, version)`. A published version is frozen: the trigger refuses its update and its deletion. So is
a snapshot: a draft's files frozen at one revision for a simulation in the sandbox tenant (WB4 step 1), which
`tenants.sandbox` marks (decision D-WB8).

Revision ID: a3c5e7f9b1d2
Revises: d2e4f6a8b0c1
Create Date: 2026-12-22 23:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'a3c5e7f9b1d2'
down_revision = 'd2e4f6a8b0c1'
branch_labels = None
depends_on = None

OPERATOR = "current_setting('app.platform_operator', true) = 'on'"
INSTALLED = {
    "templates": "EXISTS (SELECT 1 FROM projects p WHERE p.template_key = templates.key)",
    "template_versions": "EXISTS (SELECT 1 FROM projects p WHERE p.template_key = template_versions.template_key "
                         "AND p.template_version = template_versions.version)",
}

FROZEN = """
CREATE FUNCTION template_versions_frozen() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status <> 'draft' THEN
        RAISE EXCEPTION 'template version % % is published and cannot change', OLD.template_key, OLD.version
            USING ERRCODE = 'check_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END
$$
"""

BUNDLE = """
CREATE FUNCTION template_bundle(p_key text, p_version text) RETURNS json
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT json_build_object('name', t.name, 'files', v.bundle -> 'files')
    FROM template_versions v JOIN templates t ON t.key = v.template_key
    WHERE v.template_key = p_key AND v.version = p_version AND v.status IN ('published', 'snapshot')
$$
"""


def upgrade() -> None:
    op.add_column('tenants', sa.Column('sandbox', sa.Boolean(), server_default='false', nullable=False))
    op.create_table('templates',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('name', sa.String(length=255), nullable=False),
    sa.Column('visibility', sa.String(length=8), nullable=False),
    sa.Column('for_tenant_id', sa.Integer(), nullable=True),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("visibility IN ('public', 'private')", name='ck_templates_visibility'),
    sa.CheckConstraint("visibility = 'public' OR for_tenant_id IS NOT NULL", name='ck_templates_private_tenant'),
    sa.ForeignKeyConstraint(['for_tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_index(op.f('ix_templates_for_tenant_id'), 'templates', ['for_tenant_id'], unique=False)
    op.create_table('template_versions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('template_key', sa.String(length=64), nullable=False),
    sa.Column('version', sa.String(length=32), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('bundle', sa.JSON(), nullable=False),
    sa.Column('layout', sa.JSON(), nullable=False),
    sa.Column('revision', sa.Integer(), nullable=False),
    sa.Column('digest', sa.String(length=64), nullable=True),
    sa.Column('based_on', sa.String(length=32), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('published_by', sa.Integer(), nullable=True),
    sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("status IN ('draft', 'published', 'snapshot')", name='ck_template_versions_status'),
    sa.ForeignKeyConstraint(['template_key'], ['templates.key'], ),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['published_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('template_key', 'version', name='uq_template_versions_number')
    )
    op.create_index(op.f('ix_template_versions_template_key'), 'template_versions', ['template_key'], unique=False)
    for table, installed in INSTALLED.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY platform_operator ON {table} USING ({OPERATOR}) WITH CHECK ({OPERATOR})")
        op.execute(f"CREATE POLICY installed ON {table} FOR SELECT USING ({installed})")
    op.execute(FROZEN)
    op.execute("CREATE TRIGGER template_versions_frozen BEFORE UPDATE OR DELETE ON template_versions "
               "FOR EACH ROW EXECUTE FUNCTION template_versions_frozen()")
    # `template_bundle` runs as the owner role (the one running this migration, whatever its name): it reads the
    # published versions and their templates' names, nothing else.
    for table, rows in (("templates", "true"), ("template_versions", "status IN ('published', 'snapshot')")):
        op.execute(f"DO $$ BEGIN EXECUTE format('CREATE POLICY bundle_lookup ON {table} FOR SELECT TO %I "
                   f"USING ({rows.replace(chr(39), chr(39) * 2)})', current_user); END $$")
    op.execute(BUNDLE)
    op.execute("REVOKE ALL ON FUNCTION template_bundle(text, text) FROM PUBLIC")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS template_bundle(text, text)")
    op.drop_table('template_versions')
    op.execute("DROP FUNCTION IF EXISTS template_versions_frozen()")
    op.drop_table('templates')
    op.drop_column('tenants', 'sandbox')
