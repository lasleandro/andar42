"""The tenant's choice of how much of a task a person sees (roadmap MS4).

The author of a template gives a task an `automation` with its level and the levels the tenant may choose instead
(`flows/automation.py`). The tenant's administrator chooses among those, per project, in `settings.automation_levels`
(`{flow_key: {node: level}}`, the node as the run's graph names it, with a subflow's prefix). A choice the published
flow no longer allows is ignored: the author's level applies.

Each step lists, beside its levels, how often the rule decided it, how often a person did, and how many objects the
rule accepted that a person later corrected: what tells the tenant whether the level is right.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from ..flows.automation import level_of
from ..flows.compiler import flatten
from ..flows.definition import FlowDefinition, HumanTask
from ..flows.registry import project_catalog
from ..models import FlowRun, FlowTask, FlowVersion, ObjectRevision, Project
from .audit import record_event

SETTING = "automation_levels"


class LevelRefused(Exception):
    """A level that cannot be chosen: the task has no automation, or its template does not allow the level."""


def chosen(project: Project, flow_key: str, node: str) -> str | None:
    """The level the tenant chose for the task, if any."""
    return ((project.settings or {}).get(SETTING) or {}).get(flow_key, {}).get(node)


def _latest_versions(db: Session, project_id: int) -> list[FlowVersion]:
    latest = (select(FlowVersion.flow_key, func.max(FlowVersion.version).label("version"))
              .where(FlowVersion.project_id == project_id).group_by(FlowVersion.flow_key).subquery())
    return list(db.scalars(select(FlowVersion).join(latest, and_(FlowVersion.flow_key == latest.c.flow_key,
                                                                 FlowVersion.version == latest.c.version))
                           .order_by(FlowVersion.flow_key)))


def _tasks(db: Session, project: Project) -> list[tuple[str, str, HumanTask]]:
    """`(flow_key, node, task)` for every task with an automation in the project's latest published flows."""
    catalog = project_catalog(db, project.id)
    found = []
    for version in _latest_versions(db, project.id):
        nodes = flatten(FlowDefinition.model_validate(version.definition), catalog)
        found += [(version.flow_key, name, spec) for name, spec in nodes.items()
                  if isinstance(spec, HumanTask) and spec.automation is not None]
    return found


def _counts(db: Session, project_id: int, flow_key: str, node: str) -> dict[str, int]:
    runs = (select(FlowRun.id).join(FlowVersion, FlowVersion.id == FlowRun.flow_version_id)
            .where(FlowRun.project_id == project_id, FlowVersion.flow_key == flow_key))
    decided = (select(FlowTask.decided_by_rule, func.count()).where(
        FlowTask.run_id.in_(runs), FlowTask.node == node, FlowTask.status == "decided").group_by(FlowTask.decided_by_rule))
    by_rule = dict(db.execute(decided).all())
    later = aliased(ObjectRevision)
    corrected = db.scalar(select(func.count(func.distinct(ObjectRevision.object_id))).where(
        ObjectRevision.run_id.in_(runs), ObjectRevision.node == node, ObjectRevision.basis == "accepted",
        select(later.id).where(later.object_id == ObjectRevision.object_id, later.number > ObjectRevision.number,
                               later.actor_user_id.is_not(None)).exists()))
    return {"by_rule": by_rule.get(True, 0), "by_person": by_rule.get(False, 0), "corrected": corrected or 0}


def steps(db: Session, project: Project) -> list[dict[str, Any]]:
    """Every task a rule may decide in the project, with its levels and what happened at it."""
    return [{"flow": flow_key, "node": node, "title": spec.title or node, "role": spec.role,
             "level": level_of(spec.automation, chosen(project, flow_key, node)), "default": spec.automation.level,
             "levels": spec.automation.allowed, "decision": spec.automation.decision,
             "doubt_decision": spec.automation.doubt_decision, **_counts(db, project.id, flow_key, node)}
            for flow_key, node, spec in _tasks(db, project)]


def set_level(db: Session, user_id: int, project: Project, flow_key: str, node: str, level: str) -> dict[str, Any]:
    """Choose the level of one task, among those its author allows; `LevelRefused` when the task has no automation or
    the level is not allowed. Audited with the old and new levels; the caller commits."""
    task = next((spec for key, name, spec in _tasks(db, project) if (key, name) == (flow_key, node)), None)
    if task is None:
        raise LevelRefused(f"{flow_key}.{node} has no automation")
    if level not in task.automation.allowed:
        raise LevelRefused(f"{level} is not a level the template allows here")
    before = level_of(task.automation, chosen(project, flow_key, node))
    levels = dict((project.settings or {}).get(SETTING) or {})
    levels[flow_key] = {**levels.get(flow_key, {}), node: level}
    project.settings = {**(project.settings or {}), SETTING: levels}
    record_event(db, tenant_id=project.tenant_id, actor_user_id=user_id, action="project.automation_set",
                 resource_type="project", resource_id=project.id,
                 details={"flow": flow_key, "node": node, "old": before, "new": level})
    return {"flow": flow_key, "node": node, "level": level}
