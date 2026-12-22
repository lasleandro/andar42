"""The office's actor network (roadmap RA1): who acted, what they did and where, over a period.

Everything here is counted from what is already recorded, under the reader's visibility:

- the people's tasks and decisions, from the `decided` events and the open tasks the reader may see;
- the agents' steps, from the events of each capability, and the systems they touch, from the catalog (RA0);
- the arrivals, from the `received` events, read from their source's system by the desk the flow starts at;
- the failures, from the `paused` and `failed` events, which carry the step where the run stopped.

Nothing is written and nothing is stored: the words come from the template's vocabulary in the reader's language,
and the sentences are composed by the frontend.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..flows.catalog import INTERNAL, MODEL_SYSTEM, SYSTEMS_BY_CONNECTION, WORKSPACE, Capability
from ..flows.definition import ConnectorCall, FlowDefinition
from ..flows.registry import PRODUCT_CATALOG
from ..models import Case, Connection, FlowRun, FlowTask, FlowVersion, OfficeEvent, Project, User
from . import avatars, desks, event_feed, model_calls, team
from .event_vocabulary import (DEFAULT_LOCALE, LOCALES, decision_phrase, node_phrase, node_place, term_label,
                               vocabulary)
from .projection import visible_runs
from .stations import template_stations

#: An entry's source, by the system it is read from.
SOURCE_SYSTEMS = {"gmail": "gmail", "sheet": "sheets"}
_NOT_DONE = ("unknown", "denied")


def _definitions(db: Session, project: Project) -> list[FlowDefinition]:
    """The latest published version of each of the project's flows."""
    latest: dict[str, FlowVersion] = {}
    for version in db.query(FlowVersion).filter(FlowVersion.project_id == project.id).order_by(FlowVersion.version):
        latest[version.flow_key] = version
    return [FlowDefinition.model_validate(v.definition) for v in latest.values()]


def _nodes(definitions: list[FlowDefinition]) -> dict[str, tuple[str, Any]]:
    """Each node, with the flow it belongs to."""
    return {node: (d.id, spec) for d in definitions for node, spec in d.nodes.items()}


def _events(db: Session, principal: Principal, project: Project, since: datetime, case_id: int | None) -> list[tuple]:
    """The visible events of the period, grouped: (verb, node, actor kind, actor user, outcome, term, count)."""
    query = event_feed.visible_events(db, principal, project, event_feed.Filters(since=since, case_id=case_id))
    columns = (OfficeEvent.verb, OfficeEvent.node, OfficeEvent.actor_kind, OfficeEvent.actor_user_id,
               OfficeEvent.outcome, OfficeEvent.term_key)
    return query.with_entities(*columns, func.count(OfficeEvent.id)).group_by(*columns).all()


def _open_tasks(db: Session, principal: Principal, project: Project, run_ids: list[int] | None) -> Counter:
    """Open tasks the reader may see, by (node, assignee)."""
    query = (db.query(FlowTask.node, FlowTask.assignee_user_id, func.count(FlowTask.id))
             .filter(FlowTask.tenant_id == principal.tenant_id, FlowTask.status == "open"))
    if run_ids is None:
        visible = visible_runs(principal).where(FlowRun.project_id == project.id).with_only_columns(FlowRun.id)
        query = query.filter(FlowTask.run_id.in_(visible))
    else:
        query = query.filter(FlowTask.run_id.in_(run_ids or [0]))
    return Counter({(node, user): n for node, user, n in query.group_by(FlowTask.node, FlowTask.assignee_user_id)})


def _person(user_id: int, rows: dict[int, tuple], viewer: int) -> dict[str, Any]:
    if user_id not in rows:
        return {"user_id": user_id, "name": None, "removed": True, "avatar": None, "you": False}
    email, avatar = rows[user_id]
    return {"user_id": user_id, "name": team.display_name(email, user_id), "you": user_id == viewer,
            "avatar": dict(avatar) if avatar else avatars.derived(user_id), "removed": False}


def _system_states(db: Session, project: Project, systems: set[str]) -> list[dict[str, str]]:
    """Each system shown, with its connection's state; never the key or the account."""
    connection = db.scalars(select(Connection).where(Connection.project_id == project.id,
                                                     Connection.kind == WORKSPACE)).first()
    workspace = "missing" if connection is None else ("paused" if connection.paused else connection.state)
    model = "ok" if model_calls.credential(db, project.tenant_id) else "missing"
    state = {INTERNAL: "ok", MODEL_SYSTEM: model} | {s: workspace for s in SYSTEMS_BY_CONNECTION[WORKSPACE]}
    order = [s for kinds in SYSTEMS_BY_CONNECTION.values() for s in kinds] + [MODEL_SYSTEM]
    return [{"key": s, "state": state.get(s, "ok")} for s in order if s in systems]


class _Words:
    """The template's words in the reader's language."""

    def __init__(self, template_key: str | None, locale: str):
        self.template, self.locale = template_key, locale

    def phrase(self, flow: str, node: str) -> str | None:
        return node_phrase(self.template, flow, node, self.locale)

    def decision(self, flow: str, node: str, outcome: str) -> str | None:
        return decision_phrase(self.template, flow, node, outcome, self.locale)

    def place(self, flow: str, node: str, system: str) -> str | None:
        return term_label(self.template, node_place(self.template, flow, node, system), self.locale)


def _touchpoints(layout: dict, nodes: dict, catalog: dict[str, Capability], steps: Counter, failures: Counter,
                 words: _Words) -> list[dict[str, Any]]:
    """One per desk, system, access and place: the steps that act there, with what completed and what did not. A
    failure counts against the step's first system, or, for a pause, against the system of the paused connection."""
    merged: dict[tuple, dict[str, Any]] = {}
    for desk in layout["desks"]:
        for node in desk["nodes"]:
            flow, spec = nodes.get(node, (None, None))
            capability = catalog.get(spec.capability) if isinstance(spec, ConnectorCall) else None
            if capability is None:
                continue
            for index, touch in enumerate(capability.touches):
                place = words.place(flow, node, touch.system)
                key = (desk["key"], touch.system, touch.access, place)
                item = merged.setdefault(key, {"desk": desk["key"], "system": touch.system, "access": touch.access,
                                               "place": place, "protected": False, "done": 0, "failed": 0, "steps": []})
                done = steps[(node, "ok")]
                failed = sum(n for (n_node, kind), n in failures.items() if n_node == node
                             and (kind == touch.system or (kind is None and index == 0)))
                failed += sum(steps[(node, outcome)] for outcome in _NOT_DONE) if index == 0 else 0
                item["done"] += done
                item["failed"] += failed
                item["protected"] = item["protected"] or capability.protected
                item["steps"].append({"node": node, "verb": capability.verb, "phrase": words.phrase(flow, node),
                                      "title": spec.title, "done": done, "failed": failed})
    return list(merged.values())


def actor_network(db: Session, principal: Principal, project: Project, days: int, now: datetime,
                  locale: str = DEFAULT_LOCALE, case_id: int | None = None, run_ids: list[int] | None = None) -> dict[str, Any]:
    """The people, agents, tasks, touchpoints, arrivals and systems of the period, as the reader may see them; of one
    case when `case_id` (with its `run_ids`) is given."""
    words = _Words(project.template_key, locale if locale in LOCALES else DEFAULT_LOCALE)
    layout = desks.layout(project)
    desk_of = {node: desk["key"] for desk in layout["desks"] for node in desk["nodes"]}
    definitions = _definitions(db, project)
    nodes = _nodes(definitions)
    rows = _events(db, principal, project, now - timedelta(days=days), case_id)

    decided: dict[tuple[int, str], Counter] = defaultdict(Counter)   # (person, node) -> outcomes
    steps: Counter = Counter()                                        # (node, outcome) of the agents' steps
    failures: Counter = Counter()                                     # (node, system or None)
    arrivals: Counter = Counter()                                     # source term
    for verb, node, actor_kind, actor_user, outcome, term, count in rows:
        if verb == "decided" and actor_kind == "member" and node:
            decided[(actor_user, node)][outcome] += count
        elif verb == "received":
            arrivals[term] += count
        elif verb in ("paused", "failed") and node:
            kinds = SYSTEMS_BY_CONNECTION.get(outcome or "", ())
            failures[(node, kinds[0] if verb == "paused" and len(kinds) == 1 else None)] += count
        elif actor_kind == "agent" and node:
            steps[(node, outcome)] += count
    if case_id is not None and run_ids is None:
        run_ids = []
    open_tasks = _open_tasks(db, principal, project, run_ids)

    desk_people = team.team(db, project, principal.user_id)
    seated = {p["user_id"]: p for d in desk_people for p in d["people"]}
    seats: dict[int, list[str]] = defaultdict(list)
    for desk in desk_people:
        for person in desk["people"]:
            seats[person["user_id"]].append(desk["key"])
    holds = team.functions(db, project)
    stations = {role: s["title"] for s in template_stations(project) for role in s["roles"]}
    involved = set(seated) | {u for u, _ in decided} | {u for (_, u) in open_tasks if u}
    users = {uid: (email, avatar) for uid, email, avatar in
             db.execute(select(User.id, User.email, User.avatar).where(User.id.in_(involved or {0})))}

    lines: dict[tuple[int, str], dict[str, Any]] = {}

    def line(user_id: int, desk: str) -> dict[str, Any]:
        return lines.setdefault((user_id, desk), {"user_id": user_id, "desk": desk, "titles": [], "outcomes": [],
                                                  "decided": 0, "open": 0})

    for (user_id, node), outcomes in decided.items():
        if node not in desk_of:
            continue
        flow, spec = nodes.get(node, (None, None))
        item = line(user_id, desk_of[node])
        if spec is not None and spec.title not in item["titles"]:
            item["titles"].append(spec.title)
        for outcome, count in outcomes.items():
            item["outcomes"].append({"node": node, "outcome": outcome, "phrase": words.decision(flow, node, outcome),
                                     "count": count})
            item["decided"] += count
    queue: Counter = Counter()
    for (node, user_id), count in open_tasks.items():
        if node not in desk_of:
            continue
        if user_id is None:
            queue[desk_of[node]] += count
            continue
        item = line(user_id, desk_of[node])
        spec = nodes.get(node, (None, None))[1]
        if spec is not None and spec.title not in item["titles"]:
            item["titles"].append(spec.title)
        item["open"] += count

    people = []
    for user_id in sorted(involved, key=lambda u: (seated.get(u, {}).get("name") or "~", u)):
        person = _person(user_id, users, principal.user_id)
        mine = [ln for (u, _), ln in lines.items() if u == user_id]
        people.append(person | {
            "functions": sorted({stations.get(role, role) for role in holds.get(user_id, set()) if role in stations}),
            "desks": seats.get(user_id, []), "decided": sum(ln["decided"] for ln in mine), "open": sum(ln["open"] for ln in mine)})

    catalog = dict(PRODUCT_CATALOG.capabilities)
    touchpoints = _touchpoints(layout, nodes, catalog, steps, failures, words)
    start = desk_of.get(definitions[0].start) if definitions else None
    sources = {term: source for source, term in vocabulary(project.template_key)["sources"].items()}
    arrived = [{"desk": start, "system": SOURCE_SYSTEMS.get(sources.get(term, ""), "andar42"),
                "source": sources.get(term), "count": count} for term, count in arrivals.items() if start]
    shown = {t["system"] for t in touchpoints} | {a["system"] for a in arrived}
    return {
        "agents": [{"key": d["key"], "title": d["title"], "agent": d.get("agent"), "queue": queue[d["key"]]}
                   for d in layout["desks"]],
        "people": people,
        "tasks": list(lines.values()),
        "touchpoints": touchpoints,
        "arrivals": arrived,
        "systems": _system_states(db, project, shown),
        "actions": sum(row[-1] for row in rows),
        "case_id": case_id,
        "case_code": db.scalar(select(Case.code).where(Case.id == case_id)) if case_id is not None else None,
    }
