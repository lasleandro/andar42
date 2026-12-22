"""The panel's API (roadmap FC4 step 7): the queue, a task with its entry, choosing a case in triage, the case page."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update

from backend.app.models import Entry, FlowTask
from backend.app.services.panel import risk
from oficios_office import Office

NOW = datetime(2026, 12, 21, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize("due, expected", [(-1, "late"), (0, "late"), (60, "soon"), (5 * 60, "on_time")])
def test_risk_by_minutes_to_due_time(due, expected):
    assert risk(NOW + timedelta(minutes=due), NOW) == expected


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _write(headers: dict) -> dict:
    return headers | {"Idempotency-Key": str(uuid.uuid4())}


@pytest.mark.postgres
def test_panel_triage_of_a_homonym_is_completed_from_the_panel(office, api_client):
    """H02 to its end: the person sees the doubt, picks the case and the entry is filed in it. About 1 s: the runs
    go through the graph with the Postgres checkpointer."""
    civel = office.existing_case("maria_civel")
    office.existing_case("maria_trabalhista")
    office.release("homonym")
    office.settle()

    [task] = api_client.get("/api/v1/tasks/queue", headers=office.headers).json()["data"]
    assert (task["node"], task["risk"], task["entry"]["source"]) == ("triage", "on_time", "sheet")
    detail = api_client.get(f"/api/v1/tasks/{task['id']}", headers=office.headers).json()["data"]
    assert detail["entry"]["proposed_link"] == "doubtful"
    assert [c["parties"][0]["name"] for c in detail["candidates"]] == ["Maria Silva", "Maria Silva"]

    chosen = api_client.post(f"/api/v1/tasks/{task['id']}/case", json={"case_id": civel}, headers=_write(office.headers))
    assert chosen.status_code == 201
    decided = api_client.post(f"/api/v1/tasks/{task['id']}/decisions", headers=_write(office.headers),
                              json={"decision": "existing", "bound_digest": task["bound_digest"]})
    assert decided.status_code == 201
    office.settle()

    page = api_client.get(f"/api/v1/cases/{civel}", headers=office.headers).json()["data"]
    assert [e["status"] for e in page["entries"]] == ["linked"] and page["folder_id"] in office.case_folders()
    history = api_client.get(f"/api/v1/cases/{civel}/events", headers=office.headers).json()["data"]
    assert {("decided", "existing"), ("linked", "ok")} <= {(e["verb"], e["outcome"]) for e in history}
    # Its way through the office (FC6b step 3): triaged, filed, and now at the controladoria for its deadlines.
    states = {d["key"]: d["state"] for d in page["path"]}
    assert (states["recepcao"], states["arquivo"], states["controladoria"], states["secretaria"]) == (
        "done", "done", "current", "ahead")
    [step] = page["next"]
    assert (step["title"], step["desk"]) == ("Confirmar prazos", "controladoria") and step["people"]
    # Its network (FC6b step 7): the hand-offs in order, the first passed on by the person who triaged it.
    handoffs = page["handoffs"]
    assert [(h["from"], h["to"]) for h in handoffs] == [
        ("recepcao", "cadastro"), ("cadastro", "arquivo"), ("arquivo", "cadastro"), ("cadastro", "controladoria")]
    assert handoffs[0]["approval"] and handoffs[0]["by"]["avatar"] and [h["by"] for h in handoffs[1:]] == [None] * 3
    # The office's network counts the same hand-offs: this is the project's only run.
    net = api_client.get(f"/api/v1/office/{office.project}/network?days=7", headers=office.headers).json()["data"]
    assert net["total"] == len(handoffs) == sum(e["count"] for e in net["edges"])
    assert {(e["from"], e["to"]) for e in net["edges"] if e["approval"]} == {("recepcao", "cadastro")}
    queue = api_client.get("/api/v1/tasks/queue", headers=office.headers).json()["data"]
    assert [(t["node"], t["entry"]["case"]["id"]) for t in queue] == [("confirm_deadlines", civel)]


@pytest.mark.postgres
def test_panel_queue_puts_the_late_task_first(office, api_client):
    office.release("new_matter")
    office.release("oficio_1234")
    office.settle()
    with office.db() as db:
        earlier, later = db.scalars(select(FlowTask.id).order_by(FlowTask.id)).all()
        db.execute(update(FlowTask).where(FlowTask.id == later).values(due_at=datetime.now(timezone.utc) - timedelta(hours=1)))
        db.commit()

    tasks = api_client.get("/api/v1/tasks/queue", headers=office.headers).json()["data"]
    assert [(t["id"], t["risk"]) for t in tasks] == [(later, "late"), (earlier, "on_time")]


@pytest.mark.postgres
def test_panel_member_without_grants_sees_no_task_and_no_case(office, api_client, make_member):
    case = office.existing_case("maria_civel")
    office.release("homonym")
    office.settle()
    [task] = office.open_tasks("triage")
    _, _, stranger = make_member((), tenant_id=office.tenant)

    assert api_client.get("/api/v1/tasks/queue", headers=stranger).json()["data"] == []
    assert api_client.get(f"/api/v1/tasks/{task.id}", headers=stranger).status_code == 404
    assert api_client.get(f"/api/v1/cases/{case}", headers=stranger).status_code == 404
    assert api_client.get("/api/v1/cases", headers=stranger).json()["data"] == []
    refused = api_client.post(f"/api/v1/tasks/{task.id}/case", json={"case_id": case}, headers=_write(stranger))
    assert refused.status_code == 404
    with office.db() as db:
        assert db.scalar(select(Entry.case_id)) is None
    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    assert [c["id"] for c in api_client.get("/api/v1/cases?search=0000001", headers=admin).json()["data"]] == [case]
    # The header's search also finds a case by a party's name (FC6b step 1), and only in the person's own cases.
    assert [c["id"] for c in api_client.get("/api/v1/cases?search=maria%20sil", headers=admin).json()["data"]] == [case]
    assert api_client.get("/api/v1/cases?search=maria", headers=stranger).json()["data"] == []
