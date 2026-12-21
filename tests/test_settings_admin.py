"""The gestor de configuração (roadmap FC6b step 0): sets the office up without seeing its work, and without reaching
an administrator's power. Also the desk names it and the administrator set (FC6b step 5)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from backend.app.models import Alert
from oficios_office import Office

NOW = datetime.now(timezone.utc)


def _once() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def _members(api_client, headers) -> dict[int, dict]:
    return {m["user_id"]: m for m in api_client.get("/api/v1/members", headers=headers).json()["data"]}


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


@pytest.mark.postgres
def test_settings_admin_manages_people_short_of_an_administrators_power(api_client, make_member):
    """About 0.7 s: each refusal is its own request, on four members of one tenant."""
    tenant, _, admin = make_member(("tenant_admin",))
    _, gestor_id, gestor = make_member(("settings_admin",), tenant_id=tenant)
    _, colleague_id, _ = make_member((), tenant_id=tenant)
    _, admin_id, _ = make_member(("tenant_admin",), tenant_id=tenant)

    created = api_client.post("/api/v1/projects", json={"template_key": "oficios", "project_key": "oficios", "name": "Ofícios"},
                              headers=gestor | _once())
    assert created.status_code == 201
    project = created.json()["data"]["id"]
    operator = {"role": "operator", "project_id": project, "function_key": "controladoria"}
    invited = api_client.post("/api/v1/invitations", json={"email": "nova@a.test", "grants": [operator]}, headers=gestor | _once())
    assert invited.status_code == 201

    members = _members(api_client, gestor)
    colleague, me, other_admin = members[colleague_id]["id"], members[gestor_id]["id"], members[admin_id]["id"]
    assert api_client.post(f"/api/v1/members/{colleague}/grants", json=operator, headers=gestor | _once()).status_code == 201

    refused = [
        api_client.post("/api/v1/invitations", json={"email": "chefe@a.test", "grants": [{"role": "tenant_admin"}]},
                        headers=gestor | _once()),
        api_client.post(f"/api/v1/members/{colleague}/grants", json={"role": "tenant_admin"}, headers=gestor | _once()),
        api_client.post(f"/api/v1/members/{me}/grants", json=operator, headers=gestor | _once()),
        api_client.post(f"/api/v1/members/{other_admin}/grants", json=operator, headers=gestor | _once()),
        api_client.patch(f"/api/v1/members/{other_admin}", json={"status": "inactive"}, headers=gestor),
        api_client.delete(f"/api/v1/access-grants/{members[admin_id]['grants'][0]['id']}", headers=gestor),
    ]
    assert [r.status_code for r in refused] == [403] * 6
    # The administrator can give the role; a gestor de configuração grant never names a project.
    assert api_client.post(f"/api/v1/members/{colleague}/grants", json={"role": "settings_admin"}, headers=admin | _once()).status_code == 201
    scoped = api_client.post(f"/api/v1/members/{colleague}/grants", json={"role": "settings_admin", "project_id": project},
                             headers=admin | _once())
    assert scoped.status_code == 400


@pytest.mark.postgres
def test_settings_admin_sees_none_of_the_offices_work(office, api_client, make_member):
    """About 1 s: one ofício goes through the graph."""
    case_id = office.existing_case("maria_civel")
    office.release("new_matter")
    office.settle()
    with office.db() as db:
        db.add(Alert(tenant_id=office.tenant, case_id=case_id, kind="urgent", subject_key="at_limit", due_at=NOW,
                     recipient_user_id=office.user, send_at=NOW, status="failed", attempts=3))
        db.commit()
    _, _, gestor = make_member(("settings_admin",), tenant_id=office.tenant)
    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)

    assert api_client.get("/api/v1/office", headers=gestor).json()["data"] == []
    assert api_client.get(f"/api/v1/office/{office.project}", headers=gestor).status_code == 404
    assert api_client.get("/api/v1/tasks/queue", headers=gestor).json()["total"] == 0
    assert api_client.get("/api/v1/cases", headers=gestor).json()["data"] == []
    assert api_client.get(f"/api/v1/cases/{case_id}", headers=gestor).status_code == 404
    assert api_client.get(f"/api/v1/projects/{office.project}/flows", headers=gestor).status_code == 403

    seen = api_client.get(f"/api/v1/projects/{office.project}/health", headers=gestor).json()["data"]
    full = api_client.get(f"/api/v1/projects/{office.project}/health", headers=admin).json()["data"]
    assert [a["case_code"] for a in seen["alerts"]] == [None] and full["alerts"][0]["case_code"]
    assert seen["problems"] == full["problems"]

    trail = api_client.get("/api/v1/audit/events?limit=200", headers=gestor).json()["data"]
    everything = api_client.get("/api/v1/audit/events?limit=200", headers=admin).json()["data"]
    setup = {"auth", "membership", "invitation", "access_grant", "project", "carteira", "secret", "connection", "model",
             "oauth", "tenant"}
    work = {e["id"] for e in everything if e["case_id"] is not None or e["action"].split(".")[0] not in setup}
    assert work and trail and not {e["id"] for e in trail} & work
    assert {e["action"].split(".")[0] for e in trail} <= setup


@pytest.mark.postgres
def test_settings_admin_renames_a_desk_and_the_office_shows_the_new_name(office, api_client, make_member):
    _, _, gestor = make_member(("settings_admin",), tenant_id=office.tenant)
    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    desks = f"/api/v1/projects/{office.project}/desks"

    renamed = api_client.put(f"{desks}/controladoria", json={"name": "Prazos e controle"}, headers=gestor)
    assert renamed.json()["data"] == {"key": "controladoria", "title": "Prazos e controle", "template_title": "Controladoria"}
    office_desks = {d["key"]: d["title"] for d in api_client.get(f"/api/v1/office/{office.project}", headers=admin).json()["data"]["desks"]}
    assert office_desks["controladoria"] == "Prazos e controle" and office_desks["recepcao"] == "Recepção"

    assert api_client.put(f"{desks}/controladoria", json={"name": "Controladoria"}, headers=admin).status_code == 200
    listed = {d["key"]: d["title"] for d in api_client.get(desks, headers=gestor).json()["data"]}
    assert listed["controladoria"] == "Controladoria"
    assert [api_client.put(f"{desks}/{key}", json={"name": name}, headers=gestor).status_code
            for key, name in (("nowhere", "X"), ("recepcao", "   "), ("recepcao", "x" * 41))] == [404, 400, 422]
    assert api_client.put(f"{desks}/recepcao", json={"name": "X"}, headers=office.headers).status_code == 403

    trail = api_client.get("/api/v1/audit/events?action=project.desk_renamed", headers=gestor).json()["data"]
    assert [(e["details"]["from"], e["details"]["to"]) for e in reversed(trail)] == [
        ("Controladoria", "Prazos e controle"), ("Prazos e controle", "Controladoria")]
