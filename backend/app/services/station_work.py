"""An area's open work (roadmap EN3): the open tasks of a station's functions, as the reader may see them.

Visibility is the runs': a grant over the whole project sees every task, a grant limited to a carteira only the tasks
of runs in it, so a task before any case (triage) only with a project-wide grant (D-EN8). The counts are of the same
rows, so they never reveal a task the reader cannot see.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import and_
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..models import FlowRun, FlowTask, Project
from .projection import MAX_ITEMS, task_items, visible_runs
from .stations import template_stations


def station_tasks(db: Session, principal: Principal, project: Project, station_key: str,
                  now: datetime) -> list[dict[str, Any]] | None:
    """The station's open tasks the reader sees, the nearest due first; None for a station the project lacks."""
    station = next((s for s in template_stations(project) if s["key"] == station_key), None)
    if station is None:
        return None
    seen_runs = visible_runs(principal).where(FlowRun.project_id == project.id).with_only_columns(FlowRun.id)
    tasks = (db.query(FlowTask)
             .join(FlowRun, and_(FlowRun.tenant_id == FlowTask.tenant_id, FlowRun.id == FlowTask.run_id))
             .filter(FlowTask.tenant_id == principal.tenant_id, FlowTask.status == "open",
                     FlowTask.role.in_(station["roles"]), FlowRun.id.in_(seen_runs))
             .order_by(FlowTask.due_at, FlowTask.id).limit(MAX_ITEMS).all())
    return task_items(db, tasks, now)


def counts(items: list[dict[str, Any]]) -> dict[str, int]:
    """Open, late, due soon and still in the queue (no person yet), over every row the reader sees."""
    return {"open": len(items), "late": sum(i["risk"] == "late" for i in items),
            "soon": sum(i["risk"] == "soon" for i in items), "unassigned": sum(i["assignee"] is None for i in items)}
