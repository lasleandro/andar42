"""Who passes cases to whom (roadmap FC6b step 7): the office's network over a period, and one case's hand-offs.

A hand-off is the moment a run leaves one desk for another: two activations of the run, one after the other, at nodes
of different desks. The node activations are what the runtime stores for every step, so the network needs nothing
new. A hand-off is marked `approval` when a person's decision passed the case on: a task decided at the desk it
left, before it left. Otherwise the desk's agent passed it. Only the runs the person may see are counted.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..models import FlowRun, FlowTask, NodeActivation, Project, User
from . import avatars, desks, team
from .projection import visible_runs

PERIODS = (1, 7, 30)


def _desk_of_node(layout: dict[str, Any]) -> dict[str, str]:
    return {node: desk["key"] for desk in layout["desks"] for node in desk["nodes"]}


def _handoffs(db: Session, run_ids: Iterable[int], desk_of: dict[str, str]) -> list[tuple[NodeActivation, NodeActivation]]:
    """Each pair (left, entered) where a run moved from one desk to another, in order."""
    run_ids = list(run_ids)
    if not run_ids:
        return []
    rows = (db.query(NodeActivation).filter(NodeActivation.run_id.in_(run_ids))
            .order_by(NodeActivation.run_id, NodeActivation.entered_at, NodeActivation.id).all())
    pairs, last = [], {}
    for activation in rows:
        desk = desk_of.get(activation.node)
        if desk is None:
            continue
        previous = last.get(activation.run_id)
        if previous is not None and desk_of[previous.node] != desk:
            pairs.append((previous, activation))
        last[activation.run_id] = activation
    return pairs


def _decided(db: Session, run_ids: list[int]) -> list[FlowTask]:
    if not run_ids:
        return []
    return db.query(FlowTask).filter(FlowTask.run_id.in_(run_ids), FlowTask.decided_at.is_not(None)).all()


def _decider(decided: list[FlowTask], left: NodeActivation, entered: NodeActivation, desk_of: dict[str, str]) -> FlowTask | None:
    """The last task decided at the desk the run left, before it entered the next one: the person who passed it on."""
    source = desk_of[left.node]
    tasks = [t for t in decided if t.run_id == left.run_id and desk_of.get(t.node) == source
             and t.decided_at <= entered.entered_at]
    return max(tasks, key=lambda t: t.decided_at) if tasks else None


def office_network(db: Session, principal: Principal, project: Project, days: int, now: datetime,
                   run_ids: list[int] | None = None) -> dict[str, Any]:
    """The project's desks, with their agent and people, and the hand-offs between them in the last `days` days:
    of every run the person may see, or of `run_ids` alone (one case followed, roadmap RA4)."""
    layout = desks.layout(project)
    desk_of = _desk_of_node(layout)
    since = now - timedelta(days=days)
    if run_ids is None:
        run_ids = list(db.scalars(visible_runs(principal).where(FlowRun.project_id == project.id).with_only_columns(FlowRun.id)))
    decided = _decided(db, run_ids)
    counts: Counter[tuple[str, str]] = Counter()
    approved: set[tuple[str, str]] = set()
    for left, entered in _handoffs(db, run_ids, desk_of):
        if entered.entered_at < since:
            continue
        edge = (desk_of[left.node], desk_of[entered.node])
        counts[edge] += 1
        if _decider(decided, left, entered, desk_of) is not None:
            approved.add(edge)
    return {"days": days, "since": since.isoformat(), "desks": team.team(db, project, principal.user_id),
            "edges": [{"from": a, "to": b, "count": n, "approval": (a, b) in approved}
                      for (a, b), n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))],
            "total": sum(counts.values())}


def _person(user: User | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {"user_id": user.id, "name": team.display_name(user.email, user.id), "avatar": avatars.avatar_of(user)}


def case_handoffs(db: Session, project: Project, run_ids: list[int]) -> list[dict[str, Any]]:
    """The case's hand-offs in order: from which desk to which, when, and who passed it on: the person who decided a
    task at the desk it left, or else the desk's agent (`by` None)."""
    layout = desks.layout(project)
    desk_of = _desk_of_node(layout)
    titles = {d["key"]: d["title"] for d in layout["desks"]}
    decided = _decided(db, run_ids)
    people = {u.id: u for u in db.scalars(select(User).where(User.id.in_({t.decided_by for t in decided})))} if decided else {}
    result = []
    for left, entered in _handoffs(db, run_ids, desk_of):
        source, target = desk_of[left.node], desk_of[entered.node]
        by = _decider(decided, left, entered, desk_of)
        result.append({"from": source, "from_title": titles[source], "to": target, "to_title": titles[target],
                       "at": entered.entered_at.isoformat(), "approval": by is not None,
                       "by": _person(people.get(by.decided_by)) if by else None})
    return result
