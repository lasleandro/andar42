"""Objects of the types a template declares (roadmap ON1): objects, their append-only revisions and their links, all
under row-level security by tenant. The office's events gain the kernel type `draft` and the object type `object`
(roadmaps ON2 and ON3).

Revision ID: c1d3e5f7a9b2
Revises: b8d0f2a4c6e9
Create Date: 2026-12-22 20:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'c1d3e5f7a9b2'
down_revision = 'b8d0f2a4c6e9'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
TABLES = ("objects", "object_revisions", "object_links")
ACTORS = "IN ('member', 'agent', 'external', 'system')"
KERNEL = "'entry', 'case', 'task', 'document', 'message', 'deadline', 'alert', 'run'"
#: The kernel types after this revision (roadmap ON2: `draft` joins), and the type of a declared object.
OBJECT_TYPES_NOW = f"{KERNEL}, 'draft', 'object'"


def _actor(prefix: str) -> list:
    return [sa.Column(f'{prefix}_kind', sa.String(length=16), nullable=False),
            sa.Column(f'{prefix}_user_id', sa.Integer(), nullable=True),
            sa.Column(f'{prefix}_ref', sa.String(length=128), nullable=True)]


def upgrade() -> None:
    op.create_table('objects',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('case_id', sa.Integer(), nullable=True),
    sa.Column('type_key', sa.String(length=63), nullable=False),
    sa.Column('identifier', sa.String(length=255), nullable=True),
    sa.Column('state', sa.String(length=63), nullable=True),
    sa.Column('current_revision', sa.Integer(), nullable=False),
    *_actor('created_by'),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(f"created_by_kind {ACTORS}", name='ck_objects_actor_kind'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_objects_project'),
    sa.ForeignKeyConstraint(['tenant_id', 'case_id'], ['cases.tenant_id', 'cases.id'], name='fk_objects_case'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'id', name='uq_objects_tenant_id'),
    sa.UniqueConstraint('tenant_id', 'project_id', 'type_key', 'identifier', name='uq_objects_identifier')
    )
    op.create_index(op.f('ix_objects_tenant_id'), 'objects', ['tenant_id'], unique=False)
    op.create_index('ix_objects_case', 'objects', ['tenant_id', 'case_id', 'type_key'], unique=False)
    op.create_table('object_revisions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('object_id', sa.Integer(), nullable=False),
    sa.Column('number', sa.Integer(), nullable=False),
    sa.Column('attributes', sa.JSON(), nullable=False),
    sa.Column('basis', sa.String(length=16), nullable=False),
    sa.Column('derived_from_kind', sa.String(length=16), nullable=True),
    sa.Column('derived_from_id', sa.Integer(), nullable=True),
    sa.Column('evidence', sa.JSON(), nullable=False),
    sa.Column('template_version', sa.String(length=32), nullable=False),
    *_actor('actor'),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('node', sa.String(length=200), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("basis IN ('declared', 'proposed', 'confirmed')", name='ck_object_revisions_basis'),
    sa.CheckConstraint("derived_from_kind IS NULL OR derived_from_kind IN ('extraction', 'revision', 'entry')",
                       name='ck_object_revisions_derivation'),
    sa.CheckConstraint(f"actor_kind {ACTORS}", name='ck_object_revisions_actor_kind'),
    sa.ForeignKeyConstraint(['tenant_id', 'object_id'], ['objects.tenant_id', 'objects.id'],
                            name='fk_object_revisions_object'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'object_id', 'number', name='uq_object_revisions_number')
    )
    op.create_index(op.f('ix_object_revisions_tenant_id'), 'object_revisions', ['tenant_id'], unique=False)
    op.create_index(op.f('ix_object_revisions_object_id'), 'object_revisions', ['object_id'], unique=False)
    op.create_table('object_links',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('link_key', sa.String(length=63), nullable=False),
    sa.Column('from_object_id', sa.Integer(), nullable=False),
    sa.Column('to_kind', sa.String(length=63), nullable=False),
    sa.Column('to_id', sa.Integer(), nullable=False),
    *_actor('created_by'),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('removed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('removed_by_user_id', sa.Integer(), nullable=True),
    sa.CheckConstraint(f"created_by_kind {ACTORS}", name='ck_object_links_actor_kind'),
    sa.ForeignKeyConstraint(['tenant_id', 'from_object_id'], ['objects.tenant_id', 'objects.id'],
                            name='fk_object_links_from'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['created_by_user_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['removed_by_user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_object_links_tenant_id'), 'object_links', ['tenant_id'], unique=False)
    op.create_index('ix_object_links_from', 'object_links', ['tenant_id', 'from_object_id', 'link_key'], unique=False)
    op.create_index('ix_object_links_to', 'object_links', ['tenant_id', 'to_kind', 'to_id', 'link_key'], unique=False)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    op.drop_constraint('ck_office_events_object_type', 'office_events', type_='check')
    op.create_check_constraint('ck_office_events_object_type', 'office_events', f"object_type IN ({OBJECT_TYPES_NOW})")


def downgrade() -> None:
    op.drop_constraint('ck_office_events_object_type', 'office_events', type_='check')
    op.create_check_constraint('ck_office_events_object_type', 'office_events', f"object_type IN ({KERNEL})")
    op.drop_table('object_links')
    op.drop_table('object_revisions')
    op.drop_table('objects')
