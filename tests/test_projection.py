"""The shared projection (roadmap FC6 step 1): the panel's queue and the virtual office count the same work."""

from __future__ import annotations

import pytest
from sqlalchemy import select, update

from backend.app.models import FlowRun
from oficios_office import Office


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _desks(body: dict) -> dict[str, tuple[str, int, int]]:
    return {d["key"]: (d["state"], d["tasks"], d["stalled"]) for d in body["desks"]}


@pytest.mark.postgres
def test_projection_queue_and_office_count_the_same_work_under_one_revision(office, api_client):
    """H15 on the server: the queue and the office carry the same revision and the same tasks. About 1 s: the runs
    go through the graph with the Postgres checkpointer."""
    office.existing_case("maria_civel")
    office.existing_case("maria_trabalhista")
    office.release("homonym")
    office.release("new_matter")
    office.settle()

    queue = api_client.get(f"/api/v1/tasks/queue?project_id={office.project}", headers=office.headers).json()
    room = api_client.get(f"/api/v1/office/{office.project}", headers=office.headers).json()["data"]

    assert queue["revision"] == room["revision"] and queue["total"] == len(room["items"]) == 2
    assert sum(d["tasks"] for d in room["desks"]) + room["unplaced"] == queue["total"]
    assert {t["desk"] for t in queue["data"]} == {"recepcao", "cadastro"}
    assert _desks(room)["recepcao"] == ("awaiting_data", 1, 0) and _desks(room)["arquivo"] == ("free", 0, 0)
    projects = api_client.get("/api/v1/office", headers=office.headers).json()["data"]
    assert [p["id"] for p in projects] == [office.project]


@pytest.mark.postgres
def test_projection_suspended_run_puts_its_desk_in_failure_and_changes_the_revision(office, api_client):
    office.release("new_matter")
    office.settle()
    before = api_client.get(f"/api/v1/office/{office.project}", headers=office.headers).json()["data"]
    with office.db() as db:
        [run] = db.scalars(select(FlowRun.id)).all()
        db.execute(update(FlowRun).values(status="suspended"))
        db.commit()

    after = api_client.get(f"/api/v1/office/{office.project}", headers=office.headers).json()["data"]
    [stalled] = after["stalled"]
    assert (stalled["run_id"], stalled["status"]) == (run, "suspended")
    assert _desks(after)[stalled["desk"]][0] == "failure"
    assert after["revision"] != before["revision"]


@pytest.mark.postgres
def test_projection_member_without_grants_sees_no_office(office, api_client, make_member):
    office.release("new_matter")
    office.settle()
    _, _, stranger = make_member((), tenant_id=office.tenant)

    assert api_client.get("/api/v1/office", headers=stranger).json()["data"] == []
    assert api_client.get(f"/api/v1/office/{office.project}", headers=stranger).status_code == 404
    assert api_client.get(f"/api/v1/office/{office.project}/network", headers=stranger).status_code == 404
    assert api_client.get(f"/api/v1/office/{office.project}/network?days=2", headers=office.headers).status_code == 400
    queue = api_client.get("/api/v1/tasks/queue", headers=stranger).json()
    assert (queue["data"], queue["total"]) == ([], 0)


@pytest.mark.postgres
def test_projection_office_scope_shows_a_manager_the_team_tasks_they_cannot_decide(office, api_client):
    """MR0: a project administrator with no operator grant sees the team's open tasks in the office's scope, each
    marked not decidable, and the same counts on the desks; an operator asking for that scope is refused."""
    office.release("new_matter")
    office.release("homonym")
    office.settle()
    _, manager, _ = office.member("project_admin")

    mine = api_client.get(f"/api/v1/tasks/queue?project_id={office.project}", headers=manager).json()
    team = api_client.get(f"/api/v1/tasks/queue?project_id={office.project}&scope=office", headers=manager).json()
    room = api_client.get(f"/api/v1/office/{office.project}?scope=office", headers=manager).json()["data"]

    assert mine["total"] == 0 and team["total"] == 2 and team["scope"] == "office"
    assert all(not item["decidable"] for item in team["data"])
    assert room["revision"] == team["revision"] and sum(d["tasks"] for d in room["desks"]) + room["unplaced"] == 2
    operator = api_client.get("/api/v1/tasks/queue?scope=office", headers=office.headers)
    assert (operator.status_code, operator.json()["detail"]["code"]) == (403, "ACCESS_DENIED")
    own = api_client.get(f"/api/v1/tasks/queue?project_id={office.project}", headers=office.headers).json()
    assert own["scope"] == "mine" and all(item["decidable"] for item in own["data"])
