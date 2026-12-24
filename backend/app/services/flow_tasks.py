"""Tasks of flow runs: opened by the run, decided by a person who holds the task's role.

A task's `role` names a function (an `operator` grant with that `function_key`) or an access role (for example
`external_approver`). The grant must be in the run's project, and, if it names a carteira, in the run's carteira. A
person without such a grant does not see the task at all: no count and no hint that it exists.

A decision is written by a conditional update of an open task, under a row lock, together with the run's wake-up
and the trail event: a second decision finds the task decided.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, exists, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Query, Session

from .. import error_codes
from ..core.access import Principal
from ..core.crypto.tokens import content_digest
from ..flows.definition import HumanTask
from ..models import AccessGrant, FlowRun, FlowTask, FlowWakeup, NodeActivation, TenantMembership, User
from . import assignment, objects
from .audit import record_event
from .office_events import SYSTEM, member, node_actor, record_office_event, run_scope
from .object_review import task_objects
from .policy_check import Refusal, decision_refusal


class TaskRefused(Exception):
    """A decision that cannot be taken. `code` is one of `error_codes`; `refusal` names the policy that forbids it."""

    def __init__(self, code: str, refusal: Refusal | None = None):
        super().__init__(code)
        self.code = code
        self.refusal = refusal


def open_task(db: Session, run: FlowRun, node: str, visit: int, spec: HumanTask, bound: dict[str, Any],
              content_digests: dict[str, str] | None = None) -> FlowTask:
    """The task of this visit, opened the first time. Called again after a crash or a resume, it returns the same
    row. For an approval, `content_digests` are the fingerprints of the content it approves (effect node to digest);
    the task's `bound_digest` covers them, so the person decides on that exact content."""
    now = datetime.now(timezone.utc)
    content_digests = content_digests or {}
    opened = db.scalar(insert(FlowTask).values(
        tenant_id=run.tenant_id, run_id=run.id, node=node, visit=visit, title=spec.title or node, role=spec.role,
        decisions=list(spec.decisions), bound=bound, bound_digest=content_digest({"bound": bound, "content": content_digests}),
        separate_from=list(spec.separate_from), content_digests=content_digests, due_at=now + spec.due,
        status="open", created_at=now,
    ).on_conflict_do_nothing(constraint="uq_flow_tasks_visit").returning(FlowTask.id))
    task = db.query(FlowTask).filter(FlowTask.run_id == run.id, FlowTask.node == node, FlowTask.visit == visit).one()
    if opened is not None:
        _routed_event(db, run, task)
        assignment.assign_on_open(db, run, task)
    return task


def decide_by_rule(db: Session, run: FlowRun, node: str, visit: int, spec: HumanTask, bound: dict[str, Any],
                   content_digests: dict[str, str], decision: str, level: str) -> FlowTask | None:
    """The task of this visit, decided by its automation's rule instead of a person (roadmap MS4); None when the rule
    cannot take it (an object it would accept does not take its values), and a person decides.

    The task is written decided, with no person (`decided_by_rule`), so the trail, the panel and the approval check
    tell it apart. Accepting (the rule's `decision`) writes an `accepted` revision of each proposed object the task
    binds, never a `confirmed` one. Called again after a crash, it returns the task written the first time."""
    task = db.query(FlowTask).filter(FlowTask.run_id == run.id, FlowTask.node == node, FlowTask.visit == visit).one_or_none()
    if task is not None:
        return task
    now = datetime.now(timezone.utc)
    task = FlowTask(tenant_id=run.tenant_id, run_id=run.id, node=node, visit=visit, title=spec.title or node, role=spec.role,
                    decisions=list(spec.decisions), bound=bound,
                    bound_digest=content_digest({"bound": bound, "content": content_digests}),
                    separate_from=list(spec.separate_from), content_digests=content_digests, due_at=now + spec.due,
                    status="decided", decision=decision, decided_by_rule=True, decided_at=now, created_at=now)
    db.add(task)
    db.flush()
    if decision == spec.automation.decision and not _accepted(db, run, task):
        db.delete(task)
        db.flush()
        return None
    audit = record_event(db, tenant_id=run.tenant_id, actor_user_id=None, action="task.decided", resource_type="task",
                         resource_id=task.id, cause=f"run:{run.id}",
                         details={"node": node, "visit": visit, "decision": decision, "rule": level})
    scope = run_scope(db, run)
    record_office_event(db, tenant_id=run.tenant_id, **scope.fields(), actor=SYSTEM, verb="decided", object_type="task",
                        object_id=task.id, task_id=task.id, node=node, outcome=decision, to_role=task.role,
                        details=scope.details(visit) | {"rule": level}, audit_event=audit)
    return task


def _accepted(db: Session, run: FlowRun, task: FlowTask) -> bool:
    """Write an `accepted` revision of each proposed object the task binds; False when one does not take it."""
    savepoint = db.begin_nested()
    try:
        for obj in task_objects(db, task):
            if objects.current(db, obj).basis == "proposed":
                objects.revise(db, obj, {}, actor=SYSTEM, basis="accepted", run_id=run.id, node=task.node)
    except objects.ObjectRefused:
        savepoint.rollback()
        return False
    savepoint.commit()
    return True


def _routed_event(db: Session, run: FlowRun, task: FlowTask) -> None:
    """The office's event of a task opened (roadmap EV1 step 3): the agent of the desk the run came from routed it
    to the task's function; at the start of a run, the platform itself."""
    scope = run_scope(db, run)
    before = (db.query(NodeActivation.node).filter(NodeActivation.run_id == run.id, NodeActivation.node != task.node)
              .order_by(NodeActivation.id.desc()).first())
    actor = node_actor(scope.template_key, before.node) if before else SYSTEM
    record_office_event(db, tenant_id=run.tenant_id, **scope.fields(), actor=actor, verb="routed", object_type="task",
                        object_id=task.id, task_id=task.id, node=task.node, to_role=task.role,
                        details=scope.details(task.visit))


def _grant_covers(principal: Principal):
    """SQL condition: the principal holds a grant that lets them decide the task of the joined run."""
    return exists().where(
        AccessGrant.membership_id == principal.membership_id,
        AccessGrant.project_id == FlowRun.project_id,
        or_(AccessGrant.carteira_id.is_(None), AccessGrant.carteira_id == FlowRun.carteira_id),
        or_(and_(AccessGrant.role == "operator", AccessGrant.function_key == FlowTask.role), AccessGrant.role == FlowTask.role),
    )


def still_holds(db: Session, task: FlowTask) -> bool:
    """Whether whoever decided the task still holds its role in the run's project (and carteira), with an active
    membership and account: an approval is used only while its author could still give it."""
    run = db.get(FlowRun, task.run_id)
    return bool(db.query(exists().where(
        TenantMembership.user_id == task.decided_by, TenantMembership.status == "active",
        User.id == TenantMembership.user_id, User.is_active.is_(True),
        AccessGrant.membership_id == TenantMembership.id, AccessGrant.project_id == run.project_id,
        or_(AccessGrant.carteira_id.is_(None), AccessGrant.carteira_id == run.carteira_id),
        or_(and_(AccessGrant.role == "operator", AccessGrant.function_key == task.role), AccessGrant.role == task.role),
    )).scalar())


def decidable_tasks(db: Session, principal: Principal) -> Query:
    """The tasks of the session's tenant the principal may decide, open or not."""
    return (db.query(FlowTask).join(FlowRun, and_(FlowRun.tenant_id == FlowTask.tenant_id, FlowRun.id == FlowTask.run_id))
            .filter(FlowTask.tenant_id == principal.tenant_id, _grant_covers(principal)))


def _decided_one_to_keep_apart(db: Session, principal: Principal, task: FlowTask) -> bool:
    """True when the principal decided, in this run, a task this one must be kept apart from."""
    if not task.separate_from:
        return False
    return db.query(FlowTask.id).filter(FlowTask.tenant_id == task.tenant_id, FlowTask.run_id == task.run_id,
                                        FlowTask.node.in_(task.separate_from),
                                        FlowTask.decided_by == principal.user_id).first() is not None


def decide(db: Session, principal: Principal, task_id: int, decision: str, seen_digest: str) -> FlowTask | None:
    """Decide a task, queue the run's wake-up and write the trail event; the caller commits.

    None when the task does not exist for this person. `TaskRefused` when it is not open, when the decision is not
    one it offers, when its values changed since the person saw them, when the person decided a task this one is kept
    apart from, when it is assigned to someone else, or when a declared policy forbids it (roadmap ON4). An unassigned task is taken by whoever decides it (EV2)."""
    task = decidable_tasks(db, principal).filter(FlowTask.id == task_id).with_for_update(of=FlowTask).one_or_none()
    if task is None:
        return None
    if task.status != "open":
        raise TaskRefused(error_codes.TASK_NOT_OPEN)
    if decision not in task.decisions:
        raise TaskRefused(error_codes.VALIDATION_FAILED)
    if seen_digest != task.bound_digest:
        raise TaskRefused(error_codes.TASK_STALE)
    if _decided_one_to_keep_apart(db, principal, task):
        raise TaskRefused(error_codes.TASK_SEPARATION_OF_DUTIES)
    if task.assignee_user_id is None:
        assignment.take_for_decision(db, principal, task)
    elif task.assignee_user_id != principal.user_id:
        raise TaskRefused(error_codes.TASK_ASSIGNED_TO_OTHER)
    refusal = decision_refusal(db, principal.user_id, task, decision)
    if refusal is not None:
        raise TaskRefused(error_codes.POLICY_FORBIDS, refusal)
    task.status, task.decision = "decided", decision
    task.decided_by, task.decided_at = principal.user_id, datetime.now(timezone.utc)
    db.add(FlowWakeup(tenant_id=task.tenant_id, run_id=task.run_id, reason="decision"))
    audit = record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="task.decided",
                         resource_type="task", resource_id=task.id, cause=f"run:{task.run_id}",
                         details={"node": task.node, "visit": task.visit, "decision": decision})
    scope = run_scope(db, db.get(FlowRun, task.run_id))
    record_office_event(db, tenant_id=principal.tenant_id, **scope.fields(), actor=member(principal.user_id),
                        verb="decided", object_type="task", object_id=task.id, task_id=task.id, node=task.node,
                        outcome=decision, to_role=task.role, details=scope.details(task.visit), audit_event=audit)
    return task
