"""The office's data center (roadmap DC0): the outside systems the project's agents work in and the AI assistants the
office allows, each a rack in the room, and the agents' recent trips to them.

Everything is read from what is already recorded, under the reader's visibility, as the Rede reads it (it shares
`published_definitions` and `system_states` with `actor_network`). Nothing is written. A rack carries a state and, for
an assistant, when it was last called; never an account, a key, a person or a tool.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..flows.catalog import INTERNAL, MODEL_SYSTEM, SYSTEMS_BY_CONNECTION, WORKSPACE
from ..flows.definition import ConnectorCall, FlowDefinition
from ..flows.registry import PRODUCT_CATALOG
from ..models import AuditEvent, Connection, FlowVersion, OfficeEvent, Project
from . import ai_clients, event_feed, model_calls

#: The most trips one reading returns: the room walks a few, never a backlog.
MAX_TRIPS = 20


def published_definitions(db: Session, project: Project) -> list[FlowDefinition]:
    """The latest published version of each of the project's flows."""
    latest: dict[str, FlowVersion] = {}
    for version in db.query(FlowVersion).filter(FlowVersion.project_id == project.id).order_by(FlowVersion.version):
        latest[version.flow_key] = version
    return [FlowDefinition.model_validate(v.definition) for v in latest.values()]


def system_states(db: Session, project: Project, systems: set[str]) -> list[dict[str, str]]:
    """Each system shown, with its connection's state; never the key or the account."""
    connection = db.scalars(select(Connection).where(Connection.project_id == project.id,
                                                     Connection.kind == WORKSPACE)).first()
    workspace = "missing" if connection is None else ("paused" if connection.paused else connection.state)
    model = "ok" if model_calls.credential(db, project.tenant_id) else "missing"
    state = {INTERNAL: "ok", MODEL_SYSTEM: model} | {s: workspace for s in SYSTEMS_BY_CONNECTION[WORKSPACE]}
    order = [s for kinds in SYSTEMS_BY_CONNECTION.values() for s in kinds] + [MODEL_SYSTEM]
    return [{"key": s, "state": state.get(s, "ok")} for s in order if s in systems]


def outside_systems(definitions: list[FlowDefinition]) -> dict[str, list[str]]:
    """Each node whose capability works outside the platform, with those systems in the capability's order."""
    catalog = PRODUCT_CATALOG.capabilities
    found: dict[str, list[str]] = {}
    for definition in definitions:
        for node, spec in definition.nodes.items():
            capability = catalog.get(spec.capability) if isinstance(spec, ConnectorCall) else None
            systems = list(dict.fromkeys(t.system for t in capability.touches if t.system != INTERNAL)) if capability else []
            if systems:
                found[node] = systems
    return found


def assistant_racks(db: Session, tenant_id: int) -> list[dict[str, Any]]:
    """One rack per assistant the office allows, with the time of its latest call from any of its client ids."""
    assistants = ai_clients.allowed_assistants(db, tenant_id)
    ids = [cid for a in assistants for cid in a["client_ids"]]
    last = dict(db.execute(select(AuditEvent.client_id, func.max(AuditEvent.created_at))
                           .where(AuditEvent.tenant_id == tenant_id, AuditEvent.action == "mcp.tool_called",
                                  AuditEvent.client_id.in_(ids or [""]))
                           .group_by(AuditEvent.client_id)).all())
    racks = []
    for assistant in assistants:
        calls = [last[cid] for cid in assistant["client_ids"] if cid in last]
        racks.append({"key": assistant["key"], "kind": "ai_client", "label": assistant["name"], "state": "ok",
                      "last_call_at": max(calls).isoformat() if calls else None})
    return racks


def trips(db: Session, principal: Principal, project: Project, nodes: dict[str, list[str]],
          after: int | None) -> tuple[list[dict[str, Any]], int]:
    """The agents' steps outside the platform since `after`, newest first, and the cursor for the next reading. The
    first reading (`after` None) returns no trips, so opening the room does not replay the past."""
    visible = event_feed.visible_events(db, principal, project, event_feed.Filters())
    cursor = visible.with_entities(func.max(OfficeEvent.id)).scalar() or 0
    if after is None or not nodes:
        return [], max(cursor, after or 0)
    rows = (visible.filter(OfficeEvent.actor_kind == "agent", OfficeEvent.id > after, OfficeEvent.node.in_(list(nodes)))
            .with_entities(OfficeEvent.id, OfficeEvent.occurred_at, OfficeEvent.actor_ref, OfficeEvent.node,
                           OfficeEvent.outcome, OfficeEvent.details)
            .order_by(OfficeEvent.id.desc()).limit(MAX_TRIPS).all())
    return [{"id": row.id, "at": row.occurred_at.isoformat(), "desk": row.actor_ref, "system": nodes[row.node][0],
             "outcome": row.outcome, "simulation": bool((row.details or {}).get("simulation"))} for row in rows], \
        max(cursor, after)


def data_center(db: Session, principal: Principal, project: Project, after: int | None) -> dict[str, Any]:
    """The racks of the project's outside systems and of the office's assistants, and the trips since `after`."""
    nodes = outside_systems(published_definitions(db, project))
    systems = {s for found in nodes.values() for s in found}
    racks = [{"key": s["key"], "kind": "system", "state": s["state"]} for s in system_states(db, project, systems)]
    walked, cursor = trips(db, principal, project, nodes, after)
    return {"racks": racks + assistant_racks(db, project.tenant_id), "trips": walked, "cursor": cursor}
