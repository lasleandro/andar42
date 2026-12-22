"""The office's operational events (roadmap EV0), append-only and under row-level security.

Revision ID: b3d5f7a9c1e2
Revises: 4e7b2d9c1a05
Create Date: 2026-12-21 20:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'b3d5f7a9c1e2'
down_revision = '4e7b2d9c1a05'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
ACTOR_KINDS = ("member", "agent", "external", "system")
VERBS = ("received", "proposed", "routed", "assigned", "taken", "reassigned", "decided", "updated", "created", "opened",
         "linked", "closed", "reopened", "cancelled", "extracted", "produced", "validated", "stored", "recorded",
         "requested", "sent", "confirmed", "executed", "scheduled", "expired", "escalated", "paused", "resumed",
         "completed", "failed")
OBJECT_TYPES = ("entry", "case", "task", "document", "message", "deadline", "alert", "run")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def upgrade() -> None:
    op.create_table('office_events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('project_id', sa.Integer(), nullable=False),
    sa.Column('carteira_id', sa.Integer(), nullable=True),
    sa.Column('case_id', sa.Integer(), nullable=True),
    sa.Column('entry_id', sa.Integer(), nullable=True),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('task_id', sa.Integer(), nullable=True),
    sa.Column('node', sa.String(length=200), nullable=True),
    sa.Column('actor_kind', sa.String(length=16), nullable=False),
    sa.Column('actor_user_id', sa.Integer(), nullable=True),
    sa.Column('actor_ref', sa.String(length=128), nullable=True),
    sa.Column('verb', sa.String(length=32), nullable=False),
    sa.Column('object_type', sa.String(length=16), nullable=False),
    sa.Column('object_id', sa.String(length=128), nullable=True),
    sa.Column('term_key', sa.String(length=64), nullable=True),
    sa.Column('outcome', sa.String(length=63), nullable=True),
    sa.Column('to_role', sa.String(length=63), nullable=True),
    sa.Column('to_user_id', sa.Integer(), nullable=True),
    sa.Column('details', sa.JSON(), nullable=False),
    sa.Column('cause', sa.String(length=128), nullable=True),
    sa.Column('audit_event_id', sa.Integer(), nullable=True),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint(_in("actor_kind", ACTOR_KINDS), name='ck_office_events_actor_kind'),
    sa.CheckConstraint(_in("verb", VERBS), name='ck_office_events_verb'),
    sa.CheckConstraint(_in("object_type", OBJECT_TYPES), name='ck_office_events_object_type'),
    sa.CheckConstraint("(actor_kind = 'member') = (actor_user_id IS NOT NULL)", name='ck_office_events_member'),
    sa.CheckConstraint("(actor_kind IN ('agent', 'external')) = (actor_ref IS NOT NULL)", name='ck_office_events_ref'),
    sa.ForeignKeyConstraint(['tenant_id', 'project_id'], ['projects.tenant_id', 'projects.id'], name='fk_office_events_project'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.ForeignKeyConstraint(['audit_event_id'], ['audit_events.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_office_events_feed', 'office_events', ['tenant_id', 'project_id', 'id'], unique=False)
    op.create_index('ix_office_events_case', 'office_events', ['tenant_id', 'case_id', 'id'], unique=False)
    op.create_index('ix_office_events_entry', 'office_events', ['tenant_id', 'entry_id'], unique=False)
    op.create_index('ix_office_events_continuity', 'office_events', ['tenant_id', 'case_id', 'to_role'], unique=False)
    op.execute("ALTER TABLE office_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE office_events FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON office_events USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_index('ix_office_events_continuity', table_name='office_events')
    op.drop_index('ix_office_events_entry', table_name='office_events')
    op.drop_index('ix_office_events_case', table_name='office_events')
    op.drop_index('ix_office_events_feed', table_name='office_events')
    op.drop_table('office_events')
