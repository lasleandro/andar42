"""The shared projection (roadmap FC6 step 1): one read model for the panel's queue and the virtual office.

An item is an open task the person may decide: its case, its desk, the role it waits on, its priority, its due date,
the revision of what it binds, and the decisions it offers. A manager may ask for the office's scope instead (roadmap
MR0): every open task of the runs they see, each marked with whether they may decide it. A stalled run (failed, or suspended because a connection
is not usable) is shown on the desk of the node it stopped at. Both are filtered by the person's grants before
anything is counted. The office's desks and the panel's queue are counts over the same items, and both carry the
same `revision`, so two screens showing the same revision show the same work.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..core.crypto.tokens import content_digest
from ..flows.validator import APPROVED
from ..models import AccessGrant, FlowRun, FlowTask, NodeActivation, Project
from . import desks
from .flow_tasks import decidable_tasks
from .panel import entries_and_cases, entry_id_of, task_summary, with_assignees
from .templates import TEMPLATES, template_office

MAX_ITEMS = 500
#: Whose open tasks: the ones the person may decide, or, for a manager, every one of the runs they see (roadmap MR0).
SCOPES = ("mine", "office")
#: A desk's state, the most urgent first.
DESK_STATES = ("failure", "awaiting_approval", "awaiting_data", "free")


def _desk_by_node(template_key: str) -> dict[str, str]:
    if template_key not in TEMPLATES:
        return {}
    return {node: desk["key"] for desk in template_office(template_key)["desks"] for node in desk["nodes"]}


def visible_projects(principal: Principal):
    """The projects a person may open: all of the tenant's for its admin, else those a grant of theirs names."""
    query = select(Project).where(Project.tenant_id == principal.tenant_id)
    if "tenant_admin" in principal.roles:
        return query
    return query.where(exists().where(AccessGrant.membership_id == principal.membership_id,
                                      AccessGrant.project_id == Project.id))


def visible_runs(principal: Principal):
    query = select(FlowRun).where(FlowRun.tenant_id == principal.tenant_id)
    if "tenant_admin" in principal.roles:
        return query
    return query.where(exists().where(
        AccessGrant.membership_id == principal.membership_id, AccessGrant.project_id == FlowRun.project_id,
        or_(AccessGrant.carteira_id.is_(None), AccessGrant.carteira_id == FlowRun.carteira_id)))


def office_tasks(db: Session, principal: Principal):
    """Every task of the runs the person sees, whoever may decide it."""
    seen = visible_runs(principal).with_only_columns(FlowRun.id)
    return (db.query(FlowTask).join(FlowRun, and_(FlowRun.tenant_id == FlowTask.tenant_id, FlowRun.id == FlowTask.run_id))
            .filter(FlowTask.tenant_id == principal.tenant_id, FlowRun.id.in_(seen)))


def _items(db: Session, principal: Principal, now: datetime, project_id: int | None, scope: str) -> list[dict[str, Any]]:
    query = (office_tasks(db, principal) if scope == "office" else decidable_tasks(db, principal)).filter(FlowTask.status == "open")
    if project_id is not None:
        query = query.filter(FlowRun.project_id == project_id)
    tasks = query.order_by(FlowTask.due_at, FlowTask.id).limit(MAX_ITEMS).all()
    if scope == "office" and tasks:
        decidable = {task_id for (task_id,) in decidable_tasks(db, principal).filter(
            FlowTask.id.in_([t.id for t in tasks])).with_entities(FlowTask.id)}
    else:
        decidable = {t.id for t in tasks}
    return [item | {"decidable": item["id"] in decidable} for item in task_items(db, tasks, now)]


def task_items(db: Session, tasks: list[FlowTask], now: datetime) -> list[dict[str, Any]]:
    """Open tasks as the queue and the office show them: with their desk, case and person."""
    runs = {r.id: r for r in db.query(FlowRun).filter(FlowRun.id.in_({t.run_id for t in tasks}))} if tasks else {}
    projects = {p.id: p for p in db.scalars(select(Project).where(Project.id.in_({r.project_id for r in runs.values()})))} if runs else {}
    desk_titles = {pid: {d["key"]: d["title"] for d in desks.layout(p)["desks"]} for pid, p in projects.items()}
    entries, cases = entries_and_cases(db, list(runs.values()))
    items = []
    for task in tasks:
        run = runs[task.run_id]
        entry = entries.get(entry_id_of(run))
        case = cases.get(entry.case_id) if entry else None
        project = projects.get(run.project_id)
        desk = _desk_by_node(project.template_key if project else "").get(task.node)
        items.append(task_summary(task, run, entry, case, now) | {
            "project_id": run.project_id, "desk": desk, "desk_title": desk_titles.get(run.project_id, {}).get(desk),
            "case": {"id": case.id, "code": case.code, "reference": case.reference} if case else None,
            "approval": APPROVED in task.decisions})
    return with_assignees(db, items)


def _stalled(db: Session, principal: Principal, project_id: int | None) -> list[dict[str, Any]]:
    """Runs stopped on a step: the node, its desk, and why (`failed` or `suspended`)."""
    query = visible_runs(principal).where(FlowRun.status.in_(("failed", "suspended")))
    if project_id is not None:
        query = query.where(FlowRun.project_id == project_id)
    runs = list(db.scalars(query.order_by(FlowRun.id).limit(MAX_ITEMS)))
    if not runs:
        return []
    last = (select(NodeActivation.run_id, func.max(NodeActivation.id).label("id"))
            .where(NodeActivation.run_id.in_([r.id for r in runs])).group_by(NodeActivation.run_id).subquery())
    nodes = dict(db.execute(select(NodeActivation.run_id, NodeActivation.node)
                            .join(last, and_(last.c.run_id == NodeActivation.run_id, last.c.id == NodeActivation.id))).tuples().all())
    templates = dict(db.execute(select(Project.id, Project.template_key)
                                .where(Project.id.in_({r.project_id for r in runs}))).tuples().all())
    return [{"run_id": r.id, "project_id": r.project_id, "status": r.status, "node": nodes.get(r.id),
             "desk": _desk_by_node(templates[r.project_id]).get(nodes.get(r.id, "")), "simulation": r.simulation}
            for r in runs]


def projection(db: Session, principal: Principal, now: datetime, project_id: int | None = None,
               scope: str = "mine") -> dict[str, Any]:
    """The person's open work and stalled runs, in one project or all, with the revision that identifies them; with
    `scope="office"` (a manager's, checked by the caller), the office's open work."""
    items = _items(db, principal, now, project_id, scope)
    stalled = _stalled(db, principal, project_id)
    revision = content_digest({"scope": scope,
                               "items": [[i["id"], i["bound_digest"], i["desk"], i["assignee_user_id"]] for i in items],
                               "stalled": [[s["run_id"], s["status"], s["node"]] for s in stalled]})
    return {"revision": revision, "generated_at": now.isoformat(), "scope": scope, "items": items, "stalled": stalled}


def _desk_state(items: list[dict], stalled: list[dict]) -> str:
    if stalled:
        return "failure"
    if any(item["approval"] for item in items):
        return "awaiting_approval"
    return "awaiting_data" if items else "free"


def office(db: Session, principal: Principal, now: datetime, project: Project, scope: str = "mine") -> dict[str, Any]:
    """The project's office: each desk of its template with its state and the counts of the shared projection."""
    view = projection(db, principal, now, project.id, scope)
    layout = desks.layout(project)
    shown = []
    for desk in layout["desks"]:
        items = [i for i in view["items"] if i["desk"] == desk["key"]]
        stalled = [s for s in view["stalled"] if s["desk"] == desk["key"]]
        shown.append({"key": desk["key"], "title": desk["title"], "agent": desk.get("agent"), "state": _desk_state(items, stalled),
                      "tasks": len(items), "late": sum(1 for i in items if i["risk"] == "late"), "stalled": len(stalled)})
    placed = {desk["key"] for desk in layout["desks"]}
    return view | {"project": {"id": project.id, "name": project.name}, "columns": layout["columns"], "desks": shown,
                   "unplaced": sum(1 for i in view["items"] if i["desk"] not in placed)}
