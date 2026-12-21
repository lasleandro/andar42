"""What the customer's AI assistant may read through MCP (roadmap FC6 step 4): four tools, read-only, each answered
by the same access rules as the web (`projection.py`, `flow_tasks.decidable_tasks`). Nothing here writes, so no
decision or approval can be made through the assistant; the people decide in the panel.

The answers carry titles, codes, states and dates, never the text of an entry or a draft.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.access import Principal, load_principal
from ..core.database import set_user_context
from ..flows.definition import FlowDefinition
from ..models import FlowEffect, FlowRun, FlowTask, FlowVersion, NodeActivation, User
from . import projection

TOOLS = ("list_workflows", "list_my_tasks", "get_run_status", "explain_execution")
LIST_LIMIT = 100


def principal_of(db: Session, user_id: int, tenant_id: int) -> Principal | None:
    """The person a token acts for, with their grants as they are now; None once they lost access to the tenant."""
    set_user_context(db, user_id)
    user = db.get(User, user_id)
    return load_principal(db, user_id, tenant_id, user.session_version) if user is not None else None


def list_workflows(db: Session, principal: Principal) -> list[dict[str, Any]]:
    """The latest published version of each flow, in the projects the person may open."""
    projects = {p.id: p.name for p in db.scalars(projection.visible_projects(principal).limit(LIST_LIMIT))}
    if not projects:
        return []
    latest = (select(FlowVersion.project_id, FlowVersion.flow_key, func.max(FlowVersion.version).label("version"))
              .where(FlowVersion.project_id.in_(projects)).group_by(FlowVersion.project_id, FlowVersion.flow_key).subquery())
    versions = db.scalars(select(FlowVersion).join(latest, (latest.c.project_id == FlowVersion.project_id)
                                                   & (latest.c.flow_key == FlowVersion.flow_key)
                                                   & (latest.c.version == FlowVersion.version))
                          .order_by(FlowVersion.project_id, FlowVersion.flow_key).limit(LIST_LIMIT))
    return [{"project": projects[v.project_id], "flow": v.flow_key, "version": v.version, "title": v.title,
             "published_at": v.published_at.isoformat()} for v in versions]


def list_my_tasks(db: Session, principal: Principal, now: datetime) -> list[dict[str, Any]]:
    """The person's open tasks, the riskiest first: the panel's queue."""
    items = projection.projection(db, principal, now)["items"][:LIST_LIMIT]
    return [{"task_id": i["id"], "run_id": i["run_id"], "title": i["title"], "role": i["role"], "desk": i["desk"],
             "case": i["case"]["code"] if i["case"] else None, "due_at": i["due_at"], "risk": i["risk"],
             "simulation": i["simulation"]} for i in items]


def _visible_run(db: Session, principal: Principal, run_id: int) -> tuple[FlowRun, FlowDefinition] | None:
    run = db.scalars(projection.visible_runs(principal).where(FlowRun.id == run_id)).one_or_none()
    if run is None:
        return None
    return run, FlowDefinition.model_validate(db.get(FlowVersion, run.flow_version_id).definition)


def _title(definition: FlowDefinition, node: str) -> str:
    step = definition.nodes.get(node)
    return (step.title if step is not None else "") or node


def get_run_status(db: Session, principal: Principal, run_id: int) -> dict[str, Any] | None:
    """Where a run is: its state, the step it is on and what it waits for. None when the person may not see it."""
    found = _visible_run(db, principal, run_id)
    if found is None:
        return None
    run, definition = found
    last = db.scalars(select(NodeActivation).where(NodeActivation.run_id == run.id)
                      .order_by(NodeActivation.id.desc()).limit(1)).first()
    waiting = db.scalars(select(FlowTask).where(FlowTask.run_id == run.id, FlowTask.status == "open").order_by(FlowTask.id))
    return {"run_id": run.id, "flow": definition.id, "version": definition.version, "status": run.status,
            "outcome": run.outcome, "simulation": run.simulation,
            "step": _title(definition, last.node) if last else None,
            "waiting_for": [{"task_id": t.id, "title": _title(definition, t.node), "role": t.role,
                             "due_at": t.due_at.isoformat()} for t in waiting]}


def explain_execution(db: Session, principal: Principal, run_id: int) -> dict[str, Any] | None:
    """Each step the run went through, in order, with the decision taken at a task and the outcome of an action."""
    found = _visible_run(db, principal, run_id)
    if found is None:
        return None
    run, definition = found
    decisions = {(t.node, t.visit): t.decision for t in db.scalars(
        select(FlowTask).where(FlowTask.run_id == run.id, FlowTask.status == "decided"))}
    effects = {(e.node, e.visit): (e.capability, e.status) for e in db.scalars(
        select(FlowEffect).where(FlowEffect.run_id == run.id))}
    steps = []
    for activation in db.scalars(select(NodeActivation).where(NodeActivation.run_id == run.id).order_by(NodeActivation.id)):
        key = (activation.node, activation.visit)
        step = {"step": _title(definition, activation.node), "type": definition.nodes[activation.node].type,
                "entered_at": activation.entered_at.isoformat()}
        if key in decisions:
            step["decision"] = decisions[key]
        if key in effects:
            step["action"], step["action_status"] = effects[key]
        steps.append(step)
    return {"run_id": run.id, "flow": definition.id, "version": definition.version, "status": run.status,
            "outcome": run.outcome, "simulation": run.simulation, "steps": steps}
