"""The office's numbers by e-mail (roadmap MR6): a member's summary choice and each summary sent, unique per member
and period. Both under row-level security, by tenant.

Revision ID: a7c9e1b3d5f8
Revises: f6b8d0a2c4e7
Create Date: 2026-12-22 16:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = 'a7c9e1b3d5f8'
down_revision = 'f6b8d0a2c4e7'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
TABLES = ("report_subscriptions", "report_summaries")


def upgrade() -> None:
    op.create_table('report_subscriptions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('membership_id', sa.Integer(), nullable=False),
    sa.Column('frequency', sa.String(length=8), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("frequency IN ('daily', 'weekly')", name='ck_report_subscriptions_frequency'),
    sa.ForeignKeyConstraint(['tenant_id', 'membership_id'], ['tenant_memberships.tenant_id', 'tenant_memberships.id'],
                            name='fk_report_subscriptions_membership', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'membership_id', name='uq_report_subscriptions_member')
    )
    op.create_index(op.f('ix_report_subscriptions_tenant_id'), 'report_subscriptions', ['tenant_id'], unique=False)
    op.create_table('report_summaries',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('membership_id', sa.Integer(), nullable=False),
    sa.Column('period_key', sa.String(length=32), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('attempts', sa.Integer(), nullable=False),
    sa.Column('retry_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('pending', 'sent', 'failed')", name='ck_report_summaries_status'),
    sa.ForeignKeyConstraint(['tenant_id', 'membership_id'], ['tenant_memberships.tenant_id', 'tenant_memberships.id'],
                            name='fk_report_summaries_membership', ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('tenant_id', 'membership_id', 'period_key', name='uq_report_summaries_period')
    )
    op.create_index(op.f('ix_report_summaries_tenant_id'), 'report_summaries', ['tenant_id'], unique=False)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {table} USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")


def downgrade() -> None:
    op.drop_index(op.f('ix_report_summaries_tenant_id'), table_name='report_summaries')
    op.drop_table('report_summaries')
    op.drop_index(op.f('ix_report_subscriptions_tenant_id'), table_name='report_subscriptions')
    op.drop_table('report_subscriptions')
