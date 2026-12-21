"""The flow view's data (roadmap FC6 step 3): a published version's graph, and the path of a finished case on it."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.app.models import AuditEvent, FlowRun
from oficios_office import Office


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


@pytest.mark.postgres
def test_flow_view_path_of_a_finished_case_matches_its_trail(office, api_client, make_member):
    """A new matter blocked by conflict: every step of the path is an edge of the graph, and each decision in the
    trail is the label of the edge the run took from that task. About 1 s: the run goes through the graph."""
    office.release("new_matter")
    office.settle()
    office.decide_all("conflict", "blocked")
    office.settle()
    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    with office.db() as db:
        [run_id] = db.scalars(select(FlowRun.id)).all()
        decided = [(e.details["node"], e.details["decision"]) for e in db.scalars(
            select(AuditEvent).where(AuditEvent.action == "task.decided", AuditEvent.cause == f"run:{run_id}"))]

    run = api_client.get(f"/api/v1/runs/{run_id}", headers=admin).json()["data"]
    graph = api_client.get(f"/api/v1/flow-versions/{run['flow_version_id']}/graph", headers=admin).json()["data"]
    path = [step["node"] for step in run["path"]]
    edges = {(e["source"], e["target"]): e["label"] for e in graph["edges"]}

    assert run["status"] == "done" and path[0] == graph["start"] and decided == [("conflict", "blocked")]
    assert all((a, b) in edges for a, b in zip(path, path[1:]))
    taken = {a: edges[(a, b)] for a, b in zip(path, path[1:])}
    assert [(node, taken[node]) for node, _ in decided] == decided
    assert {n["key"] for n in graph["nodes"]} >= set(path)
    assert api_client.get(f"/api/v1/flow-versions/{run['flow_version_id']}/graph", headers=office.headers).status_code == 403
