"""Publishing a flow version and starting runs (roadmap FC3 step 7).

Publishing checks the definition against the publication rules (`flows/validator.py`) with the project's catalog and
the tenant's connections, and stores an immutable version: the next number of that flow in the project. A run starts
on one version and stays on it; a new version only changes the runs started after it.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.crypto.tokens import content_digest
from ..flows.definition import DefinitionError, FlowDefinition, parse_definition
from ..flows.registry import project_catalog, project_connections
from ..flows.validator import Problem, validate
from ..models import Carteira, Entry, FlowEffect, FlowRun, FlowTask, FlowVersion, FlowWakeup, NodeActivation, Project
from .audit import record_event
from .event_vocabulary import ontology_problems, problems as vocabulary_problems
from .templates import template_ref


class FlowRefused(Exception):
    """A publication or a start that cannot be done. `code` is one of `error_codes`; `problems` says why, for a
    publication, rule by rule."""

    def __init__(self, code: str, problems: list[dict] | None = None):
        super().__init__(code)
        self.code = code
        self.problems = problems or []


def _problem(problem: Problem) -> dict:
    return {"rule": problem.rule, "node": problem.node, "detail": problem.detail}


def publish(db: Session, principal: Principal, project_id: int, text: str) -> FlowVersion:
    """Store a new version of a flow; the caller commits."""
    try:
        definition = parse_definition(text)
    except DefinitionError as refused:
        raise FlowRefused(error_codes.FLOW_INVALID, [{"rule": "schema", "node": None, "detail": p} for p in refused.problems])
    catalog = project_catalog(db, project_id)
    problems = [_problem(p) for p in validate(definition, catalog, project_connections(db, project_id))]
    project = db.get(Project, project_id)
    # The template's words for the flow's events must name what the flow has (roadmap EV0 step 3).
    problems += [{"rule": "vocabulary", "node": None, "detail": detail}
                 for detail in vocabulary_problems(template_ref(project), definition, catalog.capabilities)]
    # And the words of the template's declared types (roadmap ON0 step 4).
    problems += [{"rule": "vocabulary", "node": None, "detail": detail}
                 for detail in ontology_problems(template_ref(project))]
    if problems:
        raise FlowRefused(error_codes.FLOW_INVALID, problems)
    latest = db.query(func.max(FlowVersion.version)).filter(
        FlowVersion.tenant_id == principal.tenant_id, FlowVersion.project_id == project_id,
        FlowVersion.flow_key == definition.id).scalar() or 0
    not_next = FlowRefused(error_codes.FLOW_VERSION_NOT_NEXT,
                           [{"rule": "version", "node": None, "detail": f"the next version of {definition.id} is {latest + 1}"}])
    if definition.version != latest + 1:
        raise not_next
    version = FlowVersion(tenant_id=principal.tenant_id, project_id=project_id, flow_key=definition.id,
                          version=definition.version, title=definition.title, definition=definition.model_dump(mode="json"),
                          digest=content_digest(definition.model_dump(mode="json")), published_by=principal.user_id)
    db.add(version)
    try:
        db.flush()
    except IntegrityError:  # published by someone else at the same moment
        raise not_next from None
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="flow.published",
                 resource_type="flow_version", resource_id=version.id,
                 details={"project_id": project_id, "flow": definition.id, "version": definition.version,
                          "digest": version.digest})
    return version


def start(db: Session, principal: Principal, project_id: int, flow_key: str, version: int | None,
          carteira_id: int | None, inputs: dict[str, Any], simulation: bool) -> FlowRun:
    """Start a run on a version (the latest unless one is named) and queue its first wake-up; the caller commits."""
    query = db.query(FlowVersion).filter(FlowVersion.tenant_id == principal.tenant_id,
                                         FlowVersion.project_id == project_id, FlowVersion.flow_key == flow_key)
    if version is not None:
        query = query.filter(FlowVersion.version == version)
    published = query.order_by(FlowVersion.version.desc()).first()
    if published is None:
        raise FlowRefused(error_codes.NOT_FOUND)
    if carteira_id is not None and db.query(Carteira.id).filter(
            Carteira.tenant_id == principal.tenant_id, Carteira.project_id == project_id, Carteira.id == carteira_id).first() is None:
        raise FlowRefused(error_codes.NOT_FOUND)
    expected = FlowDefinition.model_validate(published.definition).inputs
    if set(inputs) != set(expected):
        raise FlowRefused(error_codes.VALIDATION_FAILED,
                          [{"rule": "inputs", "node": None, "detail": f"the flow takes {sorted(expected)}"}])
    return open_run(db, principal.tenant_id, principal.user_id, published, carteira_id, inputs, simulation, None)


def open_run(db: Session, tenant_id: int, user_id: int | None, published: FlowVersion, carteira_id: int | None,
             inputs: dict[str, Any], simulation: bool, cause: str | None, case_id: int | None = None) -> FlowRun:
    """A run of the published version, with its first wake-up queued and its start audited; `case_id` when it starts
    on a case (roadmap ON5). The caller commits."""
    run = FlowRun(tenant_id=tenant_id, project_id=published.project_id, flow_version_id=published.id,
                  carteira_id=carteira_id, case_id=case_id,
                  inputs={f"inputs.{key}": value for key, value in inputs.items()},
                  simulation=simulation, started_by=user_id)
    db.add(run)
    db.flush()
    db.add(FlowWakeup(tenant_id=tenant_id, run_id=run.id, reason="start"))
    record_event(db, tenant_id=tenant_id, actor_user_id=user_id, action="flow.run_started",
                 resource_type="flow_run", resource_id=run.id, cause=cause or f"run:{run.id}",
                 details={"flow": published.flow_key, "version": published.version, "simulation": simulation})
    return run


def start_for_entries(db: Session, tenant_id: int, project_id: int, flow_key: str, simulation: bool) -> int:
    """Start the project's intake flow (its latest version) for every new entry; the caller commits. Without a
    published version, the entries wait. Returns how many runs started."""
    published = (db.query(FlowVersion).filter(FlowVersion.project_id == project_id, FlowVersion.flow_key == flow_key)
                 .order_by(FlowVersion.version.desc()).first())
    if published is None:
        return 0
    entries = (db.query(Entry).filter(Entry.project_id == project_id, Entry.status == "new")
               .order_by(Entry.id).with_for_update(skip_locked=True).all())
    for entry in entries:
        open_run(db, tenant_id, None, published, None, {"entry": str(entry.id)}, simulation, f"entry:{entry.id}")
        entry.status = "started"
    return len(entries)


def run_body(db: Session, run: FlowRun) -> dict[str, Any]:
    """A run: its status, its path, its tasks and its effects (intended, for a simulation)."""
    version = db.get(FlowVersion, run.flow_version_id)
    path = db.query(NodeActivation).filter(NodeActivation.run_id == run.id).order_by(NodeActivation.id).all()
    tasks = db.query(FlowTask).filter(FlowTask.run_id == run.id).order_by(FlowTask.id).all()
    effects = db.query(FlowEffect).filter(FlowEffect.run_id == run.id).order_by(FlowEffect.id).all()
    return {
        "id": run.id, "project_id": run.project_id, "carteira_id": run.carteira_id, "flow_version_id": version.id,
        "flow_key": version.flow_key,
        "version": version.version, "status": run.status, "outcome": run.outcome, "simulation": run.simulation,
        "path": [{"node": a.node, "visit": a.visit, "entered_at": a.entered_at.isoformat()} for a in path],
        "tasks": [{"id": t.id, "node": t.node, "visit": t.visit, "role": t.role, "status": t.status,
                   "decision": t.decision} for t in tasks],
        "effects": [{"node": e.node, "visit": e.visit, "capability": e.capability, "status": e.status,
                     "receipt": e.receipt} for e in effects],
    }
