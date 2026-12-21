"""Flow timers, and the worker's narrow way across tenants: two functions over the timer and wake-up tables.

Every tenant table is under forced row-level security, so a session sees one tenant at a time. The worker must find due
timers and pending wake-ups of every tenant. Rather than letting the application role read everything, two
SECURITY DEFINER functions, owned by the migration (owner) role, do only that:

- `flow_fire_due_timers(batch)` marks due timers fired and queues each run's wake-up, in one statement;
- `flow_claim_wakeup(worker, lease_seconds, only_tenant)` leases one pending wake-up and returns its ids (wake-up,
  tenant, run); `only_tenant` keeps a worker to one tenant's wake-ups.

A policy for the owner role alone lets these functions see the two tables. With what a claim returns, the worker binds
the tenant and works under row-level security as everywhere else. `flow_queue_lag()` reports how late the oldest due
timer and the oldest pending wake-up are, for the heartbeat and its alert. LangGraph's checkpoint tables live in the
schema `lg`, apart from the domain tables; the worker creates them there (`backend/migrations/env.py` grants it).

Revision ID: 5c4912d44206
Revises: 7cf6ca7cebe9
Create Date: 2026-12-21 11:03:19.524934
"""
from alembic import op
import sqlalchemy as sa


revision = '5c4912d44206'
down_revision = '7cf6ca7cebe9'
branch_labels = None
depends_on = None

TENANT_POLICY = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::integer"
QUEUE_TABLES = ("flow_timers", "flow_wakeups")
FUNCTIONS = ("flow_fire_due_timers(integer)", "flow_claim_wakeup(text, integer, integer)", "flow_queue_lag()")

FIRE_DUE_TIMERS = """
CREATE FUNCTION flow_fire_due_timers(batch integer) RETURNS integer
LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    WITH fired AS (
        UPDATE flow_timers SET fired_at = now()
        WHERE id IN (SELECT id FROM flow_timers WHERE fired_at IS NULL AND due_at <= now()
                     ORDER BY due_at FOR UPDATE SKIP LOCKED LIMIT batch)
        RETURNING tenant_id, run_id
    ), queued AS (
        INSERT INTO flow_wakeups (tenant_id, run_id, reason, status, available_at, attempts, created_at)
        SELECT tenant_id, run_id, 'timer', 'pending', now(), 0, now() FROM fired
        RETURNING 1
    )
    SELECT count(*)::integer FROM queued
$$
"""

CLAIM_WAKEUP = """
CREATE FUNCTION flow_claim_wakeup(worker text, lease_seconds integer, only_tenant integer DEFAULT NULL)
RETURNS TABLE (claimed_id integer, claimed_tenant_id integer, claimed_run_id integer, claimed_reason text,
               claimed_attempts integer)
LANGUAGE sql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    UPDATE flow_wakeups AS w
    SET lease_owner = worker, lease_until = now() + make_interval(secs => lease_seconds), attempts = w.attempts + 1
    WHERE w.id = (SELECT id FROM flow_wakeups
                  WHERE status = 'pending' AND available_at <= now() AND (lease_until IS NULL OR lease_until < now())
                    AND (only_tenant IS NULL OR tenant_id = only_tenant)
                  ORDER BY available_at, id FOR UPDATE SKIP LOCKED LIMIT 1)
    RETURNING w.id, w.tenant_id, w.run_id, w.reason::text, w.attempts
$$
"""

QUEUE_LAG = """
CREATE FUNCTION flow_queue_lag() RETURNS TABLE (timer_lag_seconds double precision, wakeup_lag_seconds double precision)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    SELECT
        COALESCE(EXTRACT(EPOCH FROM now() - (SELECT min(due_at) FROM flow_timers WHERE fired_at IS NULL AND due_at <= now())), 0),
        COALESCE(EXTRACT(EPOCH FROM now() - (SELECT min(available_at) FROM flow_wakeups
                                             WHERE status = 'pending' AND available_at <= now())), 0)
$$
"""


def upgrade() -> None:
    op.create_table('flow_timers',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('tenant_id', sa.Integer(), nullable=False),
    sa.Column('run_id', sa.Integer(), nullable=False),
    sa.Column('node', sa.String(length=200), nullable=False),
    sa.Column('visit', sa.Integer(), nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('fired_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['tenant_id', 'run_id'], ['flow_runs.tenant_id', 'flow_runs.id'], name='fk_flow_timers_run'),
    sa.ForeignKeyConstraint(['tenant_id'], ['tenants.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('run_id', 'node', 'visit', name='uq_flow_timers_visit')
    )
    op.create_index('ix_flow_timers_due', 'flow_timers', ['due_at'], unique=False, postgresql_where='fired_at IS NULL')
    op.create_index(op.f('ix_flow_timers_run_id'), 'flow_timers', ['run_id'], unique=False)
    op.create_index(op.f('ix_flow_timers_tenant_id'), 'flow_timers', ['tenant_id'], unique=False)
    op.execute("ALTER TABLE flow_timers ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE flow_timers FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON flow_timers USING ({TENANT_POLICY}) WITH CHECK ({TENANT_POLICY})")
    for table in QUEUE_TABLES:  # the owner role is the one running this migration, whatever its name
        op.execute(f"DO $$ BEGIN EXECUTE format('CREATE POLICY worker_queue ON {table} TO %I USING (true) WITH CHECK (true)', "
                   f"current_user); END $$")
    for statement in (FIRE_DUE_TIMERS, CLAIM_WAKEUP, QUEUE_LAG):
        op.execute(statement)
    for function in FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
    op.execute("CREATE SCHEMA IF NOT EXISTS lg")


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS lg CASCADE")
    for function in FUNCTIONS:
        op.execute(f"DROP FUNCTION IF EXISTS {function}")
    op.execute("DROP POLICY IF EXISTS worker_queue ON flow_wakeups")
    op.drop_index(op.f('ix_flow_timers_tenant_id'), table_name='flow_timers')
    op.drop_index(op.f('ix_flow_timers_run_id'), table_name='flow_timers')
    op.drop_index('ix_flow_timers_due', table_name='flow_timers', postgresql_where='fired_at IS NULL')
    op.drop_table('flow_timers')
