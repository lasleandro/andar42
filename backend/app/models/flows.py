"""The flow layer's tables: published versions, runs, the path of each run, tasks, and the step queue.

Every table carries `tenant_id` and is under row-level security; references between them are composite keys with the
tenant. These tables are the truth about a run's tasks and wake-ups; LangGraph's checkpoint only keeps the run's
position (`flows/compiler.py`).
"""

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String,
                        UniqueConstraint, false)

from .base import Base

RUN_STATUSES = ("running", "suspended", "done", "failed")
TASK_STATUSES = ("open", "decided", "cancelled")
#: How a task's person was chosen (roadmap EV2): continuity with the case, automatic distribution, taken from the
#: department's queue, or set by a manager.
ASSIGNMENT_REASONS = ("continuity", "distribution", "taken", "manager")
WAKEUP_REASONS = ("start", "decision", "timer", "recovery")
WAKEUP_STATUSES = ("pending", "done", "failed")
EFFECT_STATUSES = ("intended", "done", "denied", "unknown")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def _run_reference(table: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(["tenant_id", "run_id"], ["flow_runs.tenant_id", "flow_runs.id"], name=f"fk_{table}_run")


class FlowVersion(Base):
    """A published version of a flow, in one project. Never changed: the application role may not update or delete
    it (`backend/migrations/env.py`). A correction is a new version."""

    __tablename__ = "flow_versions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_flow_versions_tenant_id"),
        UniqueConstraint("tenant_id", "project_id", "flow_key", "version", name="uq_flow_versions_number"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_flow_versions_project"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False)
    flow_key = Column(String(63), nullable=False)
    version = Column(Integer, nullable=False)
    title = Column(String(200), nullable=False)
    definition = Column(JSON, nullable=False)
    #: SHA-256 of the canonical definition, to tell two publications of the same text apart from a changed one.
    digest = Column(String(64), nullable=False)
    published_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class FlowRun(Base):
    """One run of a published version. It stays on its version until it ends."""

    __tablename__ = "flow_runs"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_flow_runs_tenant_id"),
        CheckConstraint(_in("status", RUN_STATUSES), name="ck_flow_runs_status"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_flow_runs_project"),
        ForeignKeyConstraint(["tenant_id", "flow_version_id"], ["flow_versions.tenant_id", "flow_versions.id"],
                             name="fk_flow_runs_version"),
        ForeignKeyConstraint(["tenant_id", "carteira_id"], ["carteiras.tenant_id", "carteiras.id"], name="fk_flow_runs_carteira"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_flow_runs_case"),
        Index("ix_flow_runs_case", "tenant_id", "case_id"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    flow_version_id = Column(Integer, nullable=False)
    carteira_id = Column(Integer, nullable=True)
    #: The case the run works on (roadmap ON5): set when it starts on a case, or when its intake opens one. Several
    #: runs may be active on one case.
    case_id = Column(Integer, nullable=True)
    #: The run's inputs: references and short values, never document content.
    inputs = Column(JSON, nullable=False, default=dict)
    simulation = Column(Boolean, nullable=False, default=False)
    status = Column(String(20), nullable=False, default="running")
    outcome = Column(String(63), nullable=True)
    started_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class TriggerFiring(Base):
    """A trigger of the template's case plan fired on a case (roadmap ON5): one row per trigger and case, or per
    trigger, case and event for a trigger that repeats, so two workers that see the same event start one run."""

    __tablename__ = "flow_trigger_firings"
    __table_args__ = (
        UniqueConstraint("tenant_id", "case_id", "trigger_key", "occurrence", name="uq_flow_trigger_firings_once"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_flow_trigger_firings_case"),
        ForeignKeyConstraint(["tenant_id", "run_id"], ["flow_runs.tenant_id", "flow_runs.id"], name="fk_flow_trigger_firings_run"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, nullable=False)
    trigger_key = Column(String(63), nullable=False)
    #: `once`, or `event:<id>` for a trigger that repeats.
    occurrence = Column(String(40), nullable=False)
    run_id = Column(Integer, nullable=True)
    fired_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class NodeActivation(Base):
    """A run entered a node (its `visit`-th time). The path of a run, for the flow view and the trail."""

    __tablename__ = "flow_node_activations"
    __table_args__ = (
        UniqueConstraint("run_id", "node", "visit", name="uq_flow_node_activations_visit"),
        _run_reference("flow_node_activations"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    run_id = Column(Integer, nullable=False)
    node = Column(String(200), nullable=False)
    visit = Column(Integer, nullable=False)
    entered_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class FlowTask(Base):
    """A task for whoever holds `role` in the run's project (and carteira), and, once assigned, for one of them
    (roadmap EV2). Decided once: the decision is written by a conditional update on an open task, so a second
    decision finds it decided.

    `bound` holds the values the decision is about; `bound_digest` is what the person saw when deciding, so a decision
    on a task whose values changed is refused as stale."""

    __tablename__ = "flow_tasks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_flow_tasks_tenant_id"),
        UniqueConstraint("run_id", "node", "visit", name="uq_flow_tasks_visit"),
        CheckConstraint(_in("status", TASK_STATUSES), name="ck_flow_tasks_status"),
        CheckConstraint("(status = 'decided') = (decision IS NOT NULL)", name="ck_flow_tasks_decision"),
        CheckConstraint("NOT decided_by_rule OR decided_by IS NULL", name="ck_flow_tasks_rule_has_no_person"),
        _run_reference("flow_tasks"),
        Index("ix_flow_tasks_open", "tenant_id", "status", "due_at"),
        CheckConstraint(_in("assignment_reason", ASSIGNMENT_REASONS), name="ck_flow_tasks_assignment_reason"),
        CheckConstraint("(assignee_user_id IS NULL) = (assignment_reason IS NULL)", name="ck_flow_tasks_assignment"),
        Index("ix_flow_tasks_assignee", "tenant_id", "assignee_user_id", "status"),
        Index("ix_flow_tasks_created", "tenant_id", "status", "created_at"),
        Index("ix_flow_tasks_decider", "tenant_id", "decided_by", "decided_at"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    run_id = Column(Integer, nullable=False, index=True)
    node = Column(String(200), nullable=False)
    visit = Column(Integer, nullable=False)
    title = Column(String(200), nullable=False)
    role = Column(String(63), nullable=False)
    decisions = Column(JSON, nullable=False)
    bound = Column(JSON, nullable=False, default=dict)
    bound_digest = Column(String(64), nullable=False)
    #: Nodes whose deciders may not decide this task (names as the run's graph has them).
    separate_from = Column(JSON, nullable=False, default=list)
    #: For an approval: effect node to the fingerprint of the exact content approved.
    content_digests = Column(JSON, nullable=False, default=dict)
    due_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(20), nullable=False, default="open")
    decision = Column(String(63), nullable=True)
    decided_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    #: The task's automation decided it, not a person (roadmap MS4).
    decided_by_rule = Column(Boolean, nullable=False, default=False, server_default=false())
    decided_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    #: The person the task is assigned to, beside its function (`role`); NULL while it waits in the department's queue.
    assignee_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    assigned_at = Column(DateTime(timezone=True), nullable=True)
    #: Who assigned it; NULL when a rule did (continuity, distribution).
    assigned_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    assignment_reason = Column(String(20), nullable=True)


class FlowWakeup(Base):
    """The step queue: a reason to move a run forward, from `available_at` on. Written in the same transaction as
    its cause (a start, a decision, a fired timer). A worker claims it with a lease; a lease that runs out (the worker
    died) lets another worker claim it again. Pattern of Kirya Core's `run_control.py`, with a due time added."""

    __tablename__ = "flow_wakeups"
    __table_args__ = (
        CheckConstraint(_in("reason", WAKEUP_REASONS), name="ck_flow_wakeups_reason"),
        CheckConstraint(_in("status", WAKEUP_STATUSES), name="ck_flow_wakeups_status"),
        _run_reference("flow_wakeups"),
        Index("ix_flow_wakeups_pending", "status", "available_at"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    run_id = Column(Integer, nullable=False, index=True)
    reason = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    available_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    attempts = Column(Integer, nullable=False, default=0)
    lease_owner = Column(String(200), nullable=True)
    lease_until = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String(200), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class FlowEffect(Base):
    """An external effect of a run: the intent, written before the call with its idempotency key, and the receipt,
    written after it. `status` stays `intended` only if the worker died between the two; the run then asks the
    provider by the key. `unknown` is a first-class outcome: a person reconciles it."""

    __tablename__ = "flow_effects"
    __table_args__ = (
        UniqueConstraint("run_id", "node", "visit", name="uq_flow_effects_visit"),
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_flow_effects_key"),
        CheckConstraint(_in("status", EFFECT_STATUSES), name="ck_flow_effects_status"),
        _run_reference("flow_effects"),
        ForeignKeyConstraint(["tenant_id", "approval_task_id"], ["flow_tasks.tenant_id", "flow_tasks.id"],
                             name="fk_flow_effects_approval"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    run_id = Column(Integer, nullable=False, index=True)
    node = Column(String(200), nullable=False)
    visit = Column(Integer, nullable=False)
    capability = Column(String(127), nullable=False)
    idempotency_key = Column(String(255), nullable=False)
    approval_task_id = Column(Integer, nullable=True)
    status = Column(String(20), nullable=False, default="intended")
    #: What happened, for the trail and for a person reconciling: digests compared, provider reference, refusal.
    receipt = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class FlowTimer(Base):
    """A wait of a run, due at `due_at`. The worker fires due timers (`flow_fire_due_timers`), which queues the run's
    wake-up in the same statement; the waiting node then finds `fired_at` set. Set once per visit, so a run that
    passes the node again after a crash keeps the first due time."""

    __tablename__ = "flow_timers"
    __table_args__ = (
        UniqueConstraint("run_id", "node", "visit", name="uq_flow_timers_visit"),
        _run_reference("flow_timers"),
        Index("ix_flow_timers_due", "due_at", postgresql_where="fired_at IS NULL"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    run_id = Column(Integer, nullable=False, index=True)
    node = Column(String(200), nullable=False)
    visit = Column(Integer, nullable=False)
    due_at = Column(DateTime(timezone=True), nullable=False)
    fired_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
