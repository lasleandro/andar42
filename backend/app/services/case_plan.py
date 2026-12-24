"""The template's case plan at run time (roadmap ON5): triggers start flows on a case, milestones are read from what
happened, and a case closes when its `closes_when` milestone is reached.

A trigger fires in the transaction of what set it off (the office event, or the object entering a state): its row in
`flow_trigger_firings` is unique per trigger, case and occurrence, so the same event seen twice starts one run. A
trigger whose flow the project has not published yet waits: nothing is recorded, and a later occurrence may fire it.
Milestones are never stored.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models import (AuditEvent, Case, DeclaredObject, Entry, FlowEffect, FlowRun, FlowTask, FlowVersion, OfficeEvent,
                      Project, TriggerFiring)
from ..ontology.plan import Milestone, Trigger
from .audit import record_event
from .flow_runs import open_run
from .labels import Words
from .office_events import run_scope
from .panel import case_run_ids
from .templates import template_plan, template_ref


def _published(db: Session, project_id: int, flow_key: str) -> FlowVersion | None:
    return db.scalars(select(FlowVersion).where(FlowVersion.project_id == project_id, FlowVersion.flow_key == flow_key)
                      .order_by(FlowVersion.version.desc()).limit(1)).first()


def _fire(db: Session, project: Project, case_id: int, trigger: Trigger, occurrence: str, given: dict[str, Any]) -> int | None:
    """Start the trigger's flow on the case, once per occurrence; the run's id, or None when it fired before or the
    flow is not published yet."""
    published = _published(db, project.id, trigger.start)
    if published is None:
        return None
    firing = db.scalar(insert(TriggerFiring).values(
        tenant_id=project.tenant_id, case_id=case_id, trigger_key=trigger.id,
        occurrence=occurrence if trigger.repeat else "once", fired_at=datetime.now(timezone.utc),
    ).on_conflict_do_nothing(constraint="uq_flow_trigger_firings_once").returning(TriggerFiring.id))
    if firing is None:
        return None
    case = db.get(Case, case_id)
    inputs = {name: given[name] for name in published.definition.get("inputs", {})}
    run = open_run(db, project.tenant_id, None, published, case.carteira_id, inputs,
                   (project.settings or {}).get("mode") != "live", f"trigger:{trigger.id}", case_id=case_id)
    db.get(TriggerFiring, firing).run_id = run.id
    return run.id


def on_event(db: Session, event: OfficeEvent) -> list[int]:
    """Fire the triggers the event sets off on its case. The runs started."""
    if event.case_id is None:
        return []
    project = db.get(Project, event.project_id)
    started = []
    for trigger in template_plan(template_ref(project)).triggers:
        on = trigger.on
        if on.is_intake or (on.verb, on.object) != (event.verb, event.object_type):
            continue
        if on.type is not None and (event.details or {}).get("type") != on.type:
            continue
        db.flush()  # the event's id names the occurrence
        given = {"case": str(event.case_id), "entry": str(event.entry_id or ""), "object": event.object_id or ""}
        run_id = _fire(db, project, event.case_id, trigger, f"event:{event.id}", given)
        started += [run_id] if run_id else []
    return started


def on_state(db: Session, obj: DeclaredObject) -> list[int]:
    """Fire the triggers of the object's type entering its current state, on its case. The runs started."""
    if obj.case_id is None or obj.state is None:
        return []
    project = db.get(Project, obj.project_id)
    started = []
    for trigger in template_plan(template_ref(project)).triggers:
        if (trigger.on.type, trigger.on.state, trigger.on.verb) != (obj.type_key, obj.state, None):
            continue
        given = {"case": str(obj.case_id), "object": str(obj.id)}
        run_id = _fire(db, project, obj.case_id, trigger, f"revision:{obj.id}.{obj.current_revision}", given)
        started += [run_id] if run_id else []
    return started


def _reached(db: Session, case: Case, milestone: Milestone) -> bool:
    if milestone.effect is not None:
        entry_ids = list(db.scalars(select(Entry.id).where(Entry.case_id == case.id)))
        runs = case_run_ids(db, case.project_id, entry_ids, case.id)
        return bool(runs) and bool(db.scalar(select(exists().where(
            FlowEffect.run_id.in_(runs), FlowEffect.capability == milestone.effect, FlowEffect.status == "done"))))
    in_state = exists().where(DeclaredObject.case_id == case.id, DeclaredObject.type_key == milestone.type,
                              DeclaredObject.state == milestone.state)
    # Reached stays reached: a paid invoice was approved. A move is in the trail (`objects.transition`).
    moved_into = exists().where(AuditEvent.case_id == case.id, AuditEvent.action == "object.transitioned",
                                AuditEvent.details["type"].as_string() == milestone.type,
                                AuditEvent.details["to"].as_string() == milestone.state)
    return bool(db.scalar(select(in_state | moved_into)))


def milestones(db: Session, case: Case, locale: str) -> list[dict[str, Any]]:
    """The plan's milestones on the case, in the template's words, each reached or not, as of now."""
    project = db.get(Project, case.project_id)
    words = Words(project, locale)
    return [{"key": key, "label": words.milestone(key), "reached": _reached(db, case, milestone)}
            for key, milestone in template_plan(template_ref(project)).milestones.items()]


def for_task(db: Session, task: FlowTask, locale: str) -> list[dict[str, Any]]:
    """The milestones of the case the task's run works on, as the panel shows them beside the task; none for a run
    with no case yet (an entry still in triage)."""
    case_id = run_scope(db, db.get(FlowRun, task.run_id)).case_id
    return milestones(db, db.get(Case, case_id), locale) if case_id is not None else []


def close_if_reached(db: Session, case_id: int | None) -> bool:
    """Close the case once its plan's `closes_when` milestone is reached; True when it closed now."""
    case = db.get(Case, case_id) if case_id else None
    if case is None or case.status == "closed":
        return False
    plan = template_plan(template_ref(db.get(Project, case.project_id)))
    if plan.closes_when is None or not _reached(db, case, plan.milestones[plan.closes_when]):
        return False
    case.status = "closed"
    record_event(db, tenant_id=case.tenant_id, actor_user_id=None, action="case.closed", resource_type="case",
                 resource_id=case.id, case_id=case.id, details={"milestone": plan.closes_when})
    return True
