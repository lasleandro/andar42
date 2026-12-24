"""The facts each indicator counts (roadmap MR1 step 1), read within what the person sees.

A fact is one counted thing (a case opened, a task decided, a deadline due) with the dimensions it can be grouped by
and its value. Every reader is scoped before anything is read: runs by `visible_runs`, cases by `visible_cases`, the
office's events by the Eventos feed's own rule (D-EV5). Simulated runs and cases never count. The sum of a number and
the list behind it are the same facts (`indicators.py`), so they cannot disagree.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..models import Alert, AuditEvent, Case, Deadline, Entry, FlowRun, FlowTask, ModelCall, OfficeEvent, Project
from . import event_feed
from .indicator_catalog import Indicator, bindings
from .panel import SOON, visible_cases
from .projection import visible_runs
from .templates import TemplateRef, known, template_office, template_ref

#: The most facts one number reads; beyond it the answer says it was cut. A year of a busy office (40 cases a day) is
#: about 15,000 cases and 60,000 tasks. Lists of ids go to the database as subqueries, never as parameters.
MAX_FACTS = 200_000
#: Age bands of open work.
BANDS = (("under_1d", timedelta(days=1)), ("1_3d", timedelta(days=3)), ("3_7d", timedelta(days=7)), ("over_7d", None))


@dataclass(frozen=True, slots=True)
class Fact:
    """One counted thing. `member` is `user:<id>` or `agent:<desk key>`; `value` is the unit's (a flag for a rate,
    hours for a duration, a band, or `(component, hours)` for a split)."""

    id: str
    project_id: int
    carteira_id: int | None
    at: datetime | None = None
    value: Any = None
    function: str | None = None
    desk: str | None = None
    member: str | None = None
    case_id: int | None = None
    reason: str | None = None


@dataclass
class Scope:
    """Who reads, over which projects and period; `notes` collects what could not be counted, by code."""

    db: Session
    principal: Principal
    projects: dict[int, Project]
    start: datetime
    end: datetime
    now: datetime
    notes: dict[str, int] = field(default_factory=dict)

    def note(self, code: str, count: int = 1) -> None:
        if count:
            self.notes[code] = self.notes.get(code, 0) + count


def _hours(later: datetime, earlier: datetime) -> float:
    return round((later - earlier).total_seconds() / 3600, 2)


@cache
def _desks_of_template(template_key: TemplateRef) -> dict[str, str]:
    return {node: desk["key"] for desk in template_office(template_key)["desks"] for node in desk["nodes"]}


def _desk_of(project: Project | None) -> dict[str, str]:
    if project is None or not known(template_ref(project)):
        return {}
    return _desks_of_template(template_ref(project))


def _seen_runs(scope: Scope):
    return (visible_runs(scope.principal).where(FlowRun.simulation.is_(False), FlowRun.project_id.in_(scope.projects))
            .with_only_columns(FlowRun.id))


def _seen_cases(scope: Scope):
    return (visible_cases(scope.db, scope.principal)
            .filter(Case.simulated.is_(False), Case.project_id.in_(scope.projects)).with_entities(Case.id).statement)


#: The columns the task readers use: rows, not objects, since a year of an office is tens of thousands of tasks.
_TASK_COLUMNS = (FlowTask.id, FlowTask.node, FlowTask.role, FlowTask.visit, FlowTask.created_at, FlowTask.due_at,
                 FlowTask.assignee_user_id, FlowTask.assigned_at, FlowTask.assignment_reason, FlowTask.decided_by,
                 FlowTask.decided_at, FlowRun.project_id, FlowRun.carteira_id)


def _tasks(scope: Scope, *where) -> list[Any]:
    return (scope.db.query(*_TASK_COLUMNS)
            .join(FlowRun, and_(FlowRun.tenant_id == FlowTask.tenant_id, FlowRun.id == FlowTask.run_id))
            .filter(FlowTask.tenant_id == scope.principal.tenant_id, FlowRun.id.in_(_seen_runs(scope)), *where)
            .limit(MAX_FACTS).all())


def _task_fact(scope: Scope, task: Any, at: datetime | None, value: Any, member: int | None) -> Fact:
    return Fact(f"task:{task.id}", task.project_id, task.carteira_id, at, value, task.role,
                _desk_of(scope.projects.get(task.project_id)).get(task.node), f"user:{member}" if member else None,
                reason=task.assignment_reason)


_EVENT_COLUMNS = (OfficeEvent.id, OfficeEvent.project_id, OfficeEvent.carteira_id, OfficeEvent.case_id,
                  OfficeEvent.entry_id, OfficeEvent.task_id, OfficeEvent.actor_ref, OfficeEvent.occurred_at,
                  OfficeEvent.audit_event_id)
_REAL = func.coalesce(OfficeEvent.details["simulation"].as_boolean(), False).is_(False)


def _events(scope: Scope, *where) -> list[Any]:
    """The office's events the person sees in the period's projects (the Eventos feed's visibility), no simulations."""
    found: list[Any] = []
    for project in scope.projects.values():
        query = event_feed.visible_events(scope.db, scope.principal, project, event_feed.Filters())
        found += query.filter(_REAL, *where).with_entities(*_EVENT_COLUMNS).limit(MAX_FACTS).all()
    return found


def _in_period(column, scope: Scope):
    return and_(column >= scope.start, column < scope.end)


# Cases and runs

def cases_opened(scope: Scope, _: Indicator) -> list[Fact]:
    rows = (scope.db.query(Case.id, Case.project_id, Case.carteira_id, Case.opened_at)
            .filter(Case.id.in_(_seen_cases(scope)), _in_period(Case.opened_at, scope)).limit(MAX_FACTS))
    return [Fact(f"case:{c.id}", c.project_id, c.carteira_id, c.opened_at, case_id=c.id) for c in rows]


def cases_completed(scope: Scope, _: Indicator) -> list[Fact]:
    """A case counts once, at the first run of it that finished in the period."""
    first: dict[int, Any] = {}
    for event in _events(scope, OfficeEvent.verb == "completed", _in_period(OfficeEvent.occurred_at, scope),
                         OfficeEvent.case_id.is_not(None)):
        if event.case_id not in first or event.occurred_at < first[event.case_id].occurred_at:
            first[event.case_id] = event
    return [Fact(f"case:{e.case_id}", e.project_id, e.carteira_id, e.occurred_at, case_id=e.case_id) for e in first.values()]


# Deadlines: the kinds each project's template binds, met by the verb it names (D-MR4)

_DEADLINE_COLUMNS = (Deadline.id, Deadline.kind, Deadline.due_at, Deadline.created_at, Deadline.revision,
                     Deadline.confirmed_at, Deadline.case_id, Case.project_id, Case.carteira_id)
_DEADLINE_CASE = and_(Case.tenant_id == Deadline.tenant_id, Case.id == Deadline.case_id)


def _binds(project: Project):
    return bindings(template_ref(project))


def _deadlines(scope: Scope, *where) -> tuple[list[tuple[Any, str]], Any]:
    """The deadlines of a bound kind matching `where` on cases the person sees, each with the verb that meets it, and
    the query of their cases (for what is read about those cases next)."""
    conditions = (Case.id.in_(_seen_cases(scope)), *where)
    rows = scope.db.query(*_DEADLINE_COLUMNS).join(Case, _DEADLINE_CASE).filter(*conditions).limit(MAX_FACTS).all()
    found = []
    for row in rows:
        verb = _binds(scope.projects[row.project_id]).deadlines.get(row.kind)
        if verb is not None:
            found.append((row, verb))
    return found, select(Deadline.case_id).join(Case, _DEADLINE_CASE).where(*conditions)


def _active(scope: Scope, *where) -> tuple[list[tuple[Any, str]], Any]:
    scope.note("project_without_binding", sum(not _binds(p).deadlines for p in scope.projects.values()))
    return _deadlines(scope, Deadline.status == "active", *where)


def _met_at(scope: Scope, chosen: list[tuple[Any, str]], cases) -> dict[int, datetime]:
    """When each deadline was met: the first event of its verb on its case since the deadline's first revision."""
    if not chosen:
        return {}
    tenant = Deadline.tenant_id == scope.principal.tenant_id
    starts = {(case_id, kind): at for case_id, kind, at in
              scope.db.query(Deadline.case_id, Deadline.kind, func.min(Deadline.created_at))
              .filter(tenant, Deadline.case_id.in_(cases)).group_by(Deadline.case_id, Deadline.kind)}
    events: dict[tuple[int, str], list[datetime]] = {}
    for case_id, verb, at in (scope.db.query(OfficeEvent.case_id, OfficeEvent.verb, OfficeEvent.occurred_at)
                              .filter(OfficeEvent.tenant_id == scope.principal.tenant_id, OfficeEvent.case_id.in_(cases),
                                      OfficeEvent.verb.in_({verb for _, verb in chosen}))):
        events.setdefault((case_id, verb), []).append(at)
    met = {}
    for deadline, verb in chosen:
        since = starts.get((deadline.case_id, deadline.kind), deadline.created_at)
        after = [at for at in events.get((deadline.case_id, verb), []) if at >= since]
        if after:
            met[deadline.id] = min(after)
    return met


def _deadline_fact(deadline: Any, at: datetime, value: Any = None) -> Fact:
    return Fact(f"deadline:{deadline.id}", deadline.project_id, deadline.carteira_id, at, value, case_id=deadline.case_id)


def deadline_met_rate(scope: Scope, _: Indicator) -> list[Fact]:
    chosen, cases = _active(scope, _in_period(Deadline.due_at, scope))
    met = _met_at(scope, chosen, cases)
    facts = []
    for deadline, _ in chosen:
        done = deadline.id in met and met[deadline.id] <= deadline.due_at
        if not done and deadline.due_at > scope.now:
            scope.note("deadline_not_yet_due")
            continue
        scope.note("deadline_revised", int(deadline.revision > 1))
        facts.append(_deadline_fact(deadline, deadline.due_at, done))
    return facts


def _open_deadlines(scope: Scope, *where) -> list[Fact]:
    chosen, cases = _active(scope, *where)
    met = _met_at(scope, chosen, cases)
    return [_deadline_fact(d, d.due_at) for d, _ in chosen if d.id not in met]


def deadlines_at_risk(scope: Scope, _: Indicator) -> list[Fact]:
    return _open_deadlines(scope, Deadline.due_at > scope.now, Deadline.due_at <= scope.now + SOON)


def deadlines_missed_open(scope: Scope, _: Indicator) -> list[Fact]:
    return _open_deadlines(scope, Deadline.due_at <= scope.now)


def time_to_deadline_confirmed(scope: Scope, _: Indicator) -> list[Fact]:
    """Each deadline's first confirmation (revision 1, active or later revised), from the first arrival on its case."""
    chosen, cases = _deadlines(scope, Deadline.status.in_(("active", "superseded")), Deadline.revision == 1,
                               _in_period(Deadline.confirmed_at, scope))
    arrivals = dict(scope.db.query(Entry.case_id, func.min(Entry.received_at))
                    .filter(Entry.tenant_id == scope.principal.tenant_id, Entry.case_id.in_(cases))
                    .group_by(Entry.case_id).all()) if chosen else {}
    facts = []
    for deadline, _ in chosen:
        if deadline.case_id not in arrivals:
            scope.note("case_without_arrival")
            continue
        facts.append(_deadline_fact(deadline, deadline.confirmed_at, _hours(deadline.confirmed_at, arrivals[deadline.case_id])))
    return facts


# Milestones: a template's durations between two verbs on one entry

def milestone(scope: Scope, indicator: Indicator) -> list[Fact]:
    projects = {pid: p for pid, p in scope.projects.items() if indicator.key in _binds(p).milestones}
    scope.note("project_without_binding", len(scope.projects) - len(projects))
    facts = []
    for project in projects.values():
        start_verb, end_verb = _binds(project).milestones[indicator.key]
        sub = Scope(scope.db, scope.principal, {project.id: project}, scope.start, scope.end, scope.now, scope.notes)
        # The entries that reached the end in the period; then all their ends and starts, wherever they fall, since
        # only an entry's first end after its first start counts.
        entries = (select(OfficeEvent.entry_id).where(
            OfficeEvent.tenant_id == scope.principal.tenant_id, OfficeEvent.project_id == project.id,
            OfficeEvent.verb == end_verb, _in_period(OfficeEvent.occurred_at, scope)))
        ends = _events(sub, OfficeEvent.verb == end_verb, OfficeEvent.entry_id.in_(entries), OfficeEvent.occurred_at < scope.end)
        if not ends:
            continue
        starts: dict[int, datetime] = {}
        for event in _events(sub, OfficeEvent.verb == start_verb, OfficeEvent.entry_id.in_(entries)):
            starts[event.entry_id] = min(starts.get(event.entry_id, event.occurred_at), event.occurred_at)
        first_end: dict[int, Any] = {}
        for event in sorted(ends, key=lambda e: e.occurred_at):
            begun = starts.get(event.entry_id)
            if begun is not None and event.occurred_at >= begun and event.entry_id not in first_end:
                first_end[event.entry_id] = event
        for entry_id, event in first_end.items():
            if scope.start <= event.occurred_at < scope.end:
                facts.append(Fact(f"entry:{entry_id}", project.id, event.carteira_id, event.occurred_at,
                                  _hours(event.occurred_at, starts[entry_id]), case_id=event.case_id))
    return facts


# Work at the functions and with each person

def wait_by_function(scope: Scope, _: Indicator) -> list[Fact]:
    """Per task decided in the period: hours in the queue and with the person; per run finished in it, the hours no
    task held (the machine's)."""
    facts = []
    held: dict[int, float] = {}
    for task in _tasks(scope, FlowTask.status == "decided", _in_period(FlowTask.decided_at, scope)):
        reached = task.assigned_at if task.assigned_at and task.assigned_at <= task.decided_at else task.decided_at
        base = _task_fact(scope, task, task.decided_at, None, None)
        facts.append(Fact(f"{base.id}:queue", base.project_id, base.carteira_id, base.at, ("queue", _hours(reached, task.created_at)),
                          base.function, base.desk))
        facts.append(Fact(f"{base.id}:person", base.project_id, base.carteira_id, base.at, ("person", _hours(task.decided_at, reached)),
                          base.function, base.desk))
    finished = (FlowRun.id.in_(_seen_runs(scope)), FlowRun.status == "done", _in_period(FlowRun.finished_at, scope))
    runs = (scope.db.query(FlowRun.id, FlowRun.project_id, FlowRun.carteira_id, FlowRun.created_at, FlowRun.finished_at)
            .filter(*finished).limit(MAX_FACTS).all())
    if runs:
        for run_id, created, decided in (scope.db.query(FlowTask.run_id, FlowTask.created_at, FlowTask.decided_at)
                                         .filter(FlowTask.tenant_id == scope.principal.tenant_id,
                                                 FlowTask.run_id.in_(select(FlowRun.id).where(*finished)),
                                                 FlowTask.decided_at.is_not(None))):
            held[run_id] = held.get(run_id, 0.0) + _hours(decided, created)
    for run in runs:
        machine = max(_hours(run.finished_at, run.created_at) - held.get(run.id, 0.0), 0.0)
        facts.append(Fact(f"run:{run.id}:machine", run.project_id, run.carteira_id, run.finished_at, ("machine", round(machine, 2))))
    return facts


def _band(age: timedelta) -> str:
    return next(name for name, limit in BANDS if limit is None or age < limit)


def open_load_by_age(scope: Scope, _: Indicator) -> list[Fact]:
    return [_task_fact(scope, task, task.created_at, _band(scope.now - task.created_at), task.assignee_user_id)
            for task in _tasks(scope, FlowTask.status == "open")]


def rework_rate(scope: Scope, _: Indicator) -> list[Fact]:
    return [_task_fact(scope, task, task.created_at, task.visit > 1, task.assignee_user_id)
            for task in _tasks(scope, _in_period(FlowTask.created_at, scope))]


def _decided(scope: Scope) -> list[Any]:
    return _tasks(scope, FlowTask.status == "decided", _in_period(FlowTask.decided_at, scope))


def tasks_decided(scope: Scope, _: Indicator) -> list[Fact]:
    return [_task_fact(scope, t, t.decided_at, None, t.decided_by) for t in _decided(scope)]


def tasks_on_time_rate(scope: Scope, _: Indicator) -> list[Fact]:
    return [_task_fact(scope, t, t.decided_at, t.decided_at <= t.due_at, t.decided_by) for t in _decided(scope)]


def time_to_decide(scope: Scope, _: Indicator) -> list[Fact]:
    facts = []
    for task in _decided(scope):
        if task.assigned_at is None or task.assigned_at > task.decided_at:
            scope.note("task_without_assignment")
            continue
        facts.append(_task_fact(scope, task, task.decided_at, _hours(task.decided_at, task.assigned_at), task.decided_by))
    return facts


def tasks_reassigned_away(scope: Scope, _: Indicator) -> list[Fact]:
    """Who lost each task is in the assignment's trail row (`from`), not in the event."""
    asked = (OfficeEvent.tenant_id == scope.principal.tenant_id, OfficeEvent.project_id.in_(scope.projects),
             OfficeEvent.verb == "reassigned", _in_period(OfficeEvent.occurred_at, scope))
    events = _events(scope, *asked[2:])
    if not events:
        return []
    audits = dict(scope.db.query(AuditEvent.id, AuditEvent.details)
                  .filter(AuditEvent.id.in_(select(OfficeEvent.audit_event_id).where(*asked))).all())
    tasks = {t.id: t for t in scope.db.query(FlowTask.id, FlowTask.role, FlowTask.node)
             .filter(FlowTask.id.in_(select(OfficeEvent.task_id).where(*asked)))}
    facts = []
    for event in events:
        previous = (audits.get(event.audit_event_id) or {}).get("from")
        task = tasks.get(event.task_id)
        if previous is None or task is None:
            continue
        facts.append(Fact(f"event:{event.id}", event.project_id, event.carteira_id, event.occurred_at, None, task.role,
                          _desk_of(scope.projects.get(event.project_id)).get(task.node), f"user:{previous}", event.case_id))
    return facts


def _agent_events(scope: Scope, failed: bool) -> list[Fact]:
    verb = OfficeEvent.verb == "failed" if failed else OfficeEvent.verb != "failed"
    return [Fact(f"event:{e.id}", e.project_id, e.carteira_id, e.occurred_at, member=f"agent:{e.actor_ref}", case_id=e.case_id)
            for e in _events(scope, OfficeEvent.actor_kind == "agent", verb, _in_period(OfficeEvent.occurred_at, scope))]


def agent_steps(scope: Scope, _: Indicator) -> list[Fact]:
    return _agent_events(scope, failed=False)


def agent_failures(scope: Scope, _: Indicator) -> list[Fact]:
    return _agent_events(scope, failed=True)


# Alerts and the model

def _alerts(scope: Scope, column) -> list[Any]:
    return (scope.db.query(Alert.id, Alert.delivered_at, Alert.acknowledged_at, Alert.escalated_at, Alert.case_id,
                           Case.project_id, Case.carteira_id)
            .join(Case, and_(Case.tenant_id == Alert.tenant_id, Case.id == Alert.case_id))
            .filter(Case.id.in_(_seen_cases(scope)), _in_period(column, scope)).limit(MAX_FACTS).all())


def escalations(scope: Scope, _: Indicator) -> list[Fact]:
    return [Fact(f"alert:{a.id}", a.project_id, a.carteira_id, a.escalated_at, case_id=a.case_id)
            for a in _alerts(scope, Alert.escalated_at)]


def alerts_acknowledged_rate(scope: Scope, _: Indicator) -> list[Fact]:
    return [Fact(f"alert:{a.id}", a.project_id, a.carteira_id, a.delivered_at,
                 a.acknowledged_at is not None and (a.escalated_at is None or a.acknowledged_at <= a.escalated_at),
                 case_id=a.case_id)
            for a in _alerts(scope, Alert.delivered_at)]


def ai_calls_per_case(scope: Scope, _: Indicator) -> list[Fact]:
    rows = (scope.db.query(ModelCall.id, ModelCall.created_at, ModelCall.case_id,
                           (ModelCall.input_tokens + ModelCall.output_tokens).label("tokens"), Case.project_id, Case.carteira_id)
            .join(Case, and_(Case.tenant_id == ModelCall.tenant_id, Case.id == ModelCall.case_id))
            .filter(Case.id.in_(_seen_cases(scope)), _in_period(ModelCall.created_at, scope)).limit(MAX_FACTS).all())
    return [Fact(f"call:{m.id}", m.project_id, m.carteira_id, m.created_at, m.tokens, case_id=m.case_id) for m in rows]


READERS: dict[str, Callable[[Scope, Indicator], list[Fact]]] = {
    "cases_opened": cases_opened, "cases_completed": cases_completed, "deadline_met_rate": deadline_met_rate,
    "deadlines_at_risk": deadlines_at_risk, "deadlines_missed_open": deadlines_missed_open,
    "time_to_deadline_confirmed": time_to_deadline_confirmed, "wait_by_function": wait_by_function,
    "open_load_by_age": open_load_by_age, "rework_rate": rework_rate, "escalations": escalations,
    "alerts_acknowledged_rate": alerts_acknowledged_rate, "ai_calls_per_case": ai_calls_per_case,
    "tasks_decided": tasks_decided, "tasks_on_time_rate": tasks_on_time_rate, "time_to_decide": time_to_decide,
    "tasks_reassigned_away": tasks_reassigned_away, "agent_steps": agent_steps, "agent_failures": agent_failures,
}


def read_facts(scope: Scope, indicator: Indicator) -> list[Fact]:
    reader = milestone if indicator.binding == "milestone" else READERS[indicator.key]
    return reader(scope, indicator)
