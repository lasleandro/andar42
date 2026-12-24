"""A task's person, beside its department (roadmap EV2 and EV6): every decision is attached to a person.

A task belongs to a function (`FlowTask.role`) and, once assigned, to one member who may decide it. The member is
chosen, in this order, among the eligible ones (`eligible_members`):

1. **Continuity**: the member of the same function who last decided or held a task of the same case.
2. **Distribution**: when the function's station distributes (`assignment` in the template's `office.yaml`), the
   eligible member with the fewest open tasks assigned in the project; on a tie, the one assigned longest ago.
3. **Department queue**: otherwise no one; an eligible member takes it, or decides it, which takes it.

A manager (the office's administrator, or the project's) assigns or reassigns at any time. A member who loses the
function gets their open tasks back in the queue, in the same transaction as the access change. Every assignment
writes the audit row `task.assigned` and an office event.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..models import AccessGrant, Entry, FlowRun, FlowTask, OfficeEvent, TenantMembership, User
from .audit import record_event
from .office_events import SYSTEM, Actor, RunScope, member, record_office_event, run_scope
from .templates import TemplateRef, known, template_office

QUEUE, DISTRIBUTION = "continuity_then_queue", "continuity_then_distribution"
MANAGER_ROLES = frozenset({"tenant_admin", "project_admin"})
#: The events that say who held or decided a function's task of a case, and whose person they name.
_HELD = ("assigned", "taken", "reassigned")


class AssignmentRefused(Exception):
    """An assignment that cannot be made. `code` is one of `error_codes`."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def eligible_members(db: Session, task: FlowTask, run: FlowRun | None = None) -> list[int]:
    """The members who may hold the task: an active membership and account, a grant on the run's project (and
    carteira) for its function, and no decision in this run of a task it must be kept apart from."""
    run = run or db.get(FlowRun, task.run_id)
    holders = set(db.scalars(
        select(TenantMembership.user_id)
        .join(User, User.id == TenantMembership.user_id)
        .join(AccessGrant, AccessGrant.membership_id == TenantMembership.id)
        .where(TenantMembership.tenant_id == task.tenant_id, TenantMembership.status == "active",
               User.is_active.is_(True), AccessGrant.project_id == run.project_id,
               or_(AccessGrant.carteira_id.is_(None), AccessGrant.carteira_id == run.carteira_id),
               or_(and_(AccessGrant.role == "operator", AccessGrant.function_key == task.role),
                   AccessGrant.role == task.role))))
    if task.separate_from:
        holders -= set(db.scalars(select(FlowTask.decided_by).where(
            FlowTask.tenant_id == task.tenant_id, FlowTask.run_id == task.run_id,
            FlowTask.node.in_(task.separate_from), FlowTask.decided_by.is_not(None))))
    return sorted(holders)


def is_manager(db: Session, principal: Principal, project_id: int) -> bool:
    """The office's administrator, or an administrator of this project (D-EV4)."""
    if "tenant_admin" in principal.roles:
        return True
    return db.scalar(select(exists().where(AccessGrant.membership_id == principal.membership_id,
                                           AccessGrant.role == "project_admin",
                                           AccessGrant.project_id == project_id))) or False


def policy(template_key: TemplateRef, role: str) -> str:
    """How the station of `role` assigns a task without continuity: the department's queue unless it distributes."""
    if not known(template_key):
        return QUEUE
    for station in template_office(template_key).get("stations") or []:
        if role in station.get("roles", []):
            return station.get("assignment", QUEUE)
    return QUEUE


def continuity(db: Session, task: FlowTask, scope: RunScope, eligible: list[int]) -> int | None:
    """The eligible member of the task's function who last decided or held a task of the same case (D-EV6: the same
    case only). Events written before the entry was linked reach the case through it."""
    if scope.case_id is None:
        return None
    entries = select(Entry.id).where(Entry.tenant_id == task.tenant_id, Entry.case_id == scope.case_id)
    rows = db.execute(
        select(OfficeEvent.verb, OfficeEvent.actor_user_id, OfficeEvent.to_user_id)
        .where(OfficeEvent.tenant_id == task.tenant_id, OfficeEvent.to_role == task.role,
               OfficeEvent.verb.in_(("decided", *_HELD)),
               or_(OfficeEvent.case_id == scope.case_id, OfficeEvent.entry_id.in_(entries)))
        .order_by(OfficeEvent.id.desc())).all()
    for verb, actor_user_id, to_user_id in rows:
        person = actor_user_id if verb == "decided" else to_user_id
        if person in eligible:
            return person
    return None


def distribution(db: Session, task: FlowTask, run: FlowRun, eligible: list[int]) -> int | None:
    """The eligible member with the fewest open tasks assigned in the project; on a tie, the one whose last
    assignment is the oldest (never assigned first), then the lowest id, so the choice can be explained."""
    if not eligible:
        return None
    rows = dict((user_id, (count, last)) for user_id, count, last in db.execute(
        select(FlowTask.assignee_user_id, func.count().filter(FlowTask.status == "open"), func.max(FlowTask.assigned_at))
        .join(FlowRun, and_(FlowRun.tenant_id == FlowTask.tenant_id, FlowRun.id == FlowTask.run_id))
        .where(FlowTask.tenant_id == task.tenant_id, FlowRun.project_id == run.project_id,
               FlowTask.assignee_user_id.in_(eligible))
        .group_by(FlowTask.assignee_user_id)))
    never = datetime.min.replace(tzinfo=timezone.utc)
    return min(eligible, key=lambda user_id: (rows.get(user_id, (0, None))[0], rows.get(user_id, (0, None))[1] or never,
                                              user_id))


def _write(db: Session, task: FlowTask, scope: RunScope, *, to: int | None, reason: str | None, verb: str,
           actor: Actor, by: int | None, previous: int | None) -> None:
    """Set (or clear) the task's person, with its audit row and its event."""
    task.assignee_user_id, task.assignment_reason = to, reason
    task.assigned_at = datetime.now(timezone.utc) if to is not None else None
    task.assigned_by = by if to is not None else None
    audit = record_event(db, tenant_id=task.tenant_id, actor_user_id=by, action="task.assigned", resource_type="task",
                         resource_id=task.id, cause=f"run:{task.run_id}",
                         details={"node": task.node, "from": previous, "to": to, "reason": reason or "access_changed"})
    record_office_event(db, tenant_id=task.tenant_id, **scope.fields(), actor=actor, verb=verb, object_type="task",
                        object_id=task.id, task_id=task.id, node=task.node, to_role=task.role, to_user_id=to,
                        outcome=reason or "access_changed", details=scope.details(task.visit), audit_event=audit)


def assign_on_open(db: Session, run: FlowRun, task: FlowTask) -> None:
    """Choose the person of a task just opened: continuity, then distribution when the station distributes;
    otherwise it waits in the department's queue."""
    scope = run_scope(db, run)
    eligible = eligible_members(db, task, run)
    person, reason = continuity(db, task, scope, eligible), "continuity"
    if person is None and policy(scope.template_key, task.role) == DISTRIBUTION:
        person, reason = distribution(db, task, run, eligible), "distribution"
    if person is not None:
        _write(db, task, scope, to=person, reason=reason, verb="assigned", actor=SYSTEM, by=None, previous=None)


def take_for_decision(db: Session, principal: Principal, task: FlowTask) -> None:
    """Deciding an unassigned task takes it first, in the same transaction (D-EV3): no decision without its person."""
    _write(db, task, run_scope(db, db.get(FlowRun, task.run_id)), to=principal.user_id, reason="taken", verb="taken",
           actor=member(principal.user_id), by=principal.user_id, previous=None)


def _visible_task(db: Session, principal: Principal, task_id: int) -> tuple[FlowTask, FlowRun, bool] | None:
    """The task, locked, with its run and whether the principal manages its project; None when the principal can
    neither decide it nor manage it (a 404, the same as a task that does not exist)."""
    from .flow_tasks import decidable_tasks  # flow_tasks writes through this module

    found = (db.query(FlowTask, FlowRun).join(FlowRun, and_(FlowRun.tenant_id == FlowTask.tenant_id, FlowRun.id == FlowTask.run_id))
             .filter(FlowTask.tenant_id == principal.tenant_id, FlowTask.id == task_id)
             .with_for_update(of=FlowTask).one_or_none())
    if found is None:
        return None
    task, run = found
    manager = is_manager(db, principal, run.project_id)
    if not manager and decidable_tasks(db, principal).filter(FlowTask.id == task_id).first() is None:
        return None
    return task, run, manager


def set_assignee(db: Session, principal: Principal, task_id: int, user_id: int) -> FlowTask | None:
    """Take a task (yourself, while it is unassigned) or, as a manager, assign or reassign it to an eligible member.
    The row is locked as read, so of two people taking the same task one wins. The caller commits."""
    found = _visible_task(db, principal, task_id)
    if found is None:
        return None
    task, run, manager = found
    if task.status != "open":
        raise AssignmentRefused(error_codes.TASK_NOT_OPEN)
    if task.assignee_user_id == user_id:
        return task
    yourself = user_id == principal.user_id
    if not manager and not (yourself and task.assignee_user_id is None):
        raise AssignmentRefused(error_codes.TASK_ALREADY_ASSIGNED if yourself else error_codes.ACCESS_DENIED)
    if user_id not in eligible_members(db, task, run):
        raise AssignmentRefused(error_codes.TASK_ASSIGNEE_NOT_ELIGIBLE)
    previous = task.assignee_user_id
    if yourself and previous is None and not manager:
        reason, verb = "taken", "taken"
    else:
        reason, verb = "manager", "assigned" if previous is None else "reassigned"
    _write(db, task, run_scope(db, run), to=user_id, reason=reason, verb=verb, actor=member(principal.user_id),
           by=principal.user_id, previous=previous)
    return task


def eligible_people(db: Session, principal: Principal, task_id: int) -> list[int] | None:
    """For a manager, the members the task can be assigned to; None when the principal does not manage it."""
    found = _visible_task(db, principal, task_id)
    if found is None or not found[2]:
        return None
    task, run, _ = found
    return eligible_members(db, task, run)


def release_lost_access(db: Session, tenant_id: int, user_id: int, actor_user_id: int | None) -> int:
    """Put back in the department's queue the open tasks of `user_id` they may no longer hold (a function moved or
    removed, a membership suspended), in the caller's transaction. Returns how many."""
    db.flush()
    released = 0
    tasks = db.scalars(select(FlowTask).where(FlowTask.tenant_id == tenant_id, FlowTask.assignee_user_id == user_id,
                                              FlowTask.status == "open").with_for_update()).all()
    for task in tasks:
        run = db.get(FlowRun, task.run_id)
        if user_id in eligible_members(db, task, run):
            continue
        _write(db, task, run_scope(db, run), to=None, reason=None, verb="reassigned", actor=SYSTEM, by=actor_user_id,
               previous=user_id)
        released += 1
    return released
