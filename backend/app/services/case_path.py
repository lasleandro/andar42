"""A case's way through the office (roadmap FC6b step 3): the desks it passed, the one it is at, and what comes next.

Read from what is already stored: the node activations of the case's runs place it at desks, its open tasks say who
acts next. A desk is `done` when the case passed it, `current` where a task waits or a run is working, `stopped`
where a run failed or was suspended, and `ahead` otherwise.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from ..models import FlowRun, FlowTask, NodeActivation, Project
from . import desks, team
from .panel import risk


def _desk_of_node(layout: dict[str, Any]) -> dict[str, str]:
    return {node: desk["key"] for desk in layout["desks"] for node in desk["nodes"]}


def path(db: Session, project: Project, run_ids: list[int]) -> list[dict[str, Any]]:
    """Every desk of the office in its order, with where this case stands at it."""
    layout = desks.layout(project)
    desk_of = _desk_of_node(layout)
    visited: set[str] = set()
    current: set[str] = set()
    stopped: set[str] = set()
    if run_ids:
        for (node,) in db.query(NodeActivation.node).filter(NodeActivation.run_id.in_(run_ids)):
            if node in desk_of:
                visited.add(desk_of[node])
        for (node,) in db.query(FlowTask.node).filter(FlowTask.run_id.in_(run_ids), FlowTask.status == "open"):
            if node in desk_of:
                current.add(desk_of[node])
        for run in db.query(FlowRun).filter(FlowRun.id.in_(run_ids), FlowRun.status.in_(("failed", "suspended"))):
            last = (db.query(NodeActivation.node).filter(NodeActivation.run_id == run.id)
                    .order_by(NodeActivation.entered_at.desc(), NodeActivation.id.desc()).first())
            if last and last[0] in desk_of:
                stopped.add(desk_of[last[0]])

    def state(key: str) -> str:
        if key in stopped:
            return "stopped"
        if key in current:
            return "current"
        return "done" if key in visited else "ahead"

    return [{"key": d["key"], "title": d["title"], "state": state(d["key"]), "agent": d.get("agent")} for d in layout["desks"]]


def next_steps(db: Session, project: Project, run_ids: list[int], now: datetime, viewer_user_id: int) -> list[dict[str, Any]]:
    """The case's open tasks: what is to be decided, at which desk, by when, and who can do it."""
    if not run_ids:
        return []
    layout = desks.layout(project)
    desk_of = _desk_of_node(layout)
    titles = {d["key"]: d["title"] for d in layout["desks"]}
    tasks = (db.query(FlowTask).filter(FlowTask.run_id.in_(run_ids), FlowTask.status == "open")
             .order_by(FlowTask.due_at, FlowTask.id).all())
    assignees = {p["user_id"]: p for p in team.people_by_id(db, sorted({t.assignee_user_id for t in tasks if t.assignee_user_id}))}
    return [{"task_id": t.id, "title": t.title, "role": t.role, "due_at": t.due_at.isoformat(), "risk": risk(t.due_at, now),
             "desk": desk_of.get(t.node), "desk_title": titles.get(desk_of.get(t.node, "")),
             "people": team.people_for_role(db, project, t.role, viewer_user_id),
             "assignee": assignees.get(t.assignee_user_id), "assignment_reason": t.assignment_reason} for t in tasks]
