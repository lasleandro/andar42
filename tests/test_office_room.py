"""The office room (roadmap ROADMAP_OFFICE_ROOM): stations where people and agents sit alike (OR1), and moving a person
to another station to change their function (OR3)."""

from __future__ import annotations

import uuid

import pytest
import yaml
from backend.app.services.templates import template_flows, template_office


def _once() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def test_office_room_every_agent_and_every_task_role_has_one_station():
    office = template_office("oficios")
    agents = [key for station in office["stations"] for key in station["agents"]]
    assert sorted(agents) == sorted(desk["key"] for desk in office["desks"] if desk.get("agent"))
    roles = {node["role"] for text in template_flows("oficios").values()
             for node in yaml.safe_load(text)["nodes"].values() if node["type"] == "human.task"}
    seated = [role for station in office["stations"] for role in station["roles"]]
    assert sorted(seated) == sorted(roles)


@pytest.fixture
def room(api_client, make_member):
    """A project with a clerk (controladoria) and a lawyer (conflitos, and the approval)."""
    tenant, _, admin = make_member(("tenant_admin",))
    _, clerk_id, clerk = make_member((), tenant_id=tenant)
    _, lawyer_id, lawyer = make_member((), tenant_id=tenant)
    project = api_client.post("/api/v1/projects", json={"template_key": "oficios", "project_key": "oficios", "name": "Ofícios"},
                              headers=admin | _once()).json()["data"]["id"]
    members = {m["user_id"]: m["id"] for m in api_client.get("/api/v1/members", headers=admin).json()["data"]}
    for user, grant in ((clerk_id, {"role": "operator", "function_key": "controladoria"}),
                        (lawyer_id, {"role": "operator", "function_key": "conflitos"}),
                        (lawyer_id, {"role": "external_approver"})):
        assert api_client.post(f"/api/v1/members/{members[user]}/grants", json=grant | {"project_id": project},
                               headers=admin | _once()).status_code == 201
    return {"tenant": tenant, "admin": admin, "project": project, "clerk_id": clerk_id, "clerk": clerk,
            "lawyer_id": lawyer_id, "lawyer": lawyer, "members": members}


def _stations(api_client, room, who="clerk") -> dict[str, dict]:
    answer = api_client.get(f"/api/v1/office/{room['project']}/stations", headers=room[who])
    assert answer.status_code == 200
    return {station["key"]: station for station in answer.json()["data"]}


@pytest.mark.postgres
def test_office_room_stations_seat_people_and_agents_together(api_client, room):
    stations = _stations(api_client, room)
    names = {key: [(m["kind"], m["name"]) for m in station["members"]] for key, station in stations.items()}
    clerk = next(m for m in stations["controladoria"]["members"] if m["kind"] == "person")
    assert {name for kind, name in names["controladoria"] if kind == "agent"} == {"Arquivista", "Leitor", "Triador"}
    assert [m["name"] for m in stations["controladoria"]["members"]] == sorted(m["name"] for m in stations["controladoria"]["members"])
    assert clerk["user_id"] == room["clerk_id"] and clerk["you"] is True and clerk["grant_id"]
    assert {m.get("user_id") for m in stations["conflitos"]["members"] if m["kind"] == "person"} == {room["lawyer_id"]}
    assert {m.get("user_id") for m in stations["aprovacao"]["members"] if m["kind"] == "person"} == {room["lawyer_id"]}
    assert names["redacao"] == [("agent", "Redator")]  # nobody holds `redacao` yet: only its agent sits there
    leitor = next(m for m in stations["controladoria"]["members"] if m["name"] == "Leitor")
    assert (leitor["agent"]["kind"], leitor["desk"]) == ("ai", "controladoria")


@pytest.mark.postgres
def test_office_room_stations_are_for_the_projects_people_only(api_client, room, make_member):
    _, _, outsider = make_member((), tenant_id=room["tenant"])
    assert api_client.get(f"/api/v1/office/{room['project']}/stations", headers=outsider).status_code == 404


def _seat(stations: dict, station: str, user_id: int) -> dict | None:
    return next((m for m in stations[station]["members"] if m["kind"] == "person" and m["user_id"] == user_id), None)


@pytest.mark.postgres
def test_office_room_move_changes_the_function_and_records_it(api_client, room):
    """OR3: the grant itself changes, so the person leaves one station and sits at the other, in one step."""
    grant = _seat(_stations(api_client, room), "controladoria", room["clerk_id"])["grant_id"]
    answer = api_client.put(f"/api/v1/access-grants/{grant}/function", json={"to": "redacao"}, headers=room["admin"] | _once())
    assert answer.status_code == 200
    assert answer.json()["data"] == {"id": grant, "role": "operator", "project_id": room["project"], "carteira_id": None,
                                          "function_key": "redacao"}
    stations = _stations(api_client, room)
    assert _seat(stations, "controladoria", room["clerk_id"]) is None
    assert _seat(stations, "redacao", room["clerk_id"])["grant_id"] == grant
    assert stations["redacao"]["separate_from"] == ["aprovacao"] and stations["aprovacao"]["separate_from"] == ["redacao"]
    (event,) = api_client.get("/api/v1/audit/events?action=access_grant.function_changed", headers=room["admin"]).json()["data"]
    assert event["resource_id"] == str(grant)
    assert event["details"] == {"from": "controladoria", "to": "redacao", "project_id": room["project"], "carteira_id": None,
                                     "membership_id": room["members"][room["clerk_id"]]}


@pytest.mark.postgres
@pytest.mark.parametrize(("station", "to", "expected"), [
    ("conflitos", "external_approver", 409),  # the lawyer already sits at Aprovação
    ("conflitos", "conflitos", 409),
    ("conflitos", "tenant_admin", 400),  # not a station's role: the move gives no other power
    ("conflitos", "nobody", 400),
])
def test_office_room_move_refusals(api_client, room, station, to, expected):
    grant = _seat(_stations(api_client, room), station, room["lawyer_id"])["grant_id"]
    answer = api_client.put(f"/api/v1/access-grants/{grant}/function", json={"to": to}, headers=room["admin"] | _once())
    assert answer.status_code == expected
    assert _seat(_stations(api_client, room), station, room["lawyer_id"])["grant_id"] == grant


@pytest.mark.postgres
def test_office_room_only_the_administrator_moves_people(api_client, room, make_member):
    """D-OR5: the gestor de configuração and the people themselves cannot move anyone."""
    _, _, gestor = make_member(("settings_admin",), tenant_id=room["tenant"])
    grant = _seat(_stations(api_client, room), "controladoria", room["clerk_id"])["grant_id"]
    for headers in (gestor, room["clerk"], room["lawyer"]):
        answer = api_client.put(f"/api/v1/access-grants/{grant}/function", json={"to": "redacao"}, headers=headers | _once())
        assert answer.status_code == 403
    assert _seat(_stations(api_client, room), "controladoria", room["clerk_id"])["grant_id"] == grant
