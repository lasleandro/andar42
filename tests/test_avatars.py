"""Pixel avatars and the office's team, people and agents together (roadmap FC6b step 8)."""

from __future__ import annotations

import uuid

import pytest
from backend.app.services import avatars
from backend.app.services.team import display_name

CHOICE = {"body": "female", "skin": "bronze", "hair": "bob", "hair_color": "black", "shirt": "teal", "pants": "navy",
          "shoes": "brown"}


def _once() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


@pytest.mark.parametrize("choices", [
    CHOICE | {"hair": "mohawk"},
    {k: v for k, v in CHOICE.items() if k != "shoes"},
    CHOICE | {"hat": "none"},
])
def test_avatars_validate_a_choice_outside_the_lists_is_refused(choices):
    with pytest.raises(avatars.InvalidAvatar):
        avatars.validate(choices)


def test_avatars_derived_is_stable_and_from_the_lists():
    first, again = avatars.derived(7), avatars.derived(7)
    assert first == again
    assert avatars.validate(first) == first
    assert len({tuple(avatars.derived(user).values()) for user in range(20)}) > 10


@pytest.mark.parametrize(("email", "name"), [("ana.lima@x.test", "Ana Lima"), ("joao_souza@x.test", "Joao Souza"),
                                             (None, "#3")])
def test_team_display_name_reads_the_work_address(email, name):
    assert display_name(email, 3) == name


@pytest.mark.postgres
def test_avatars_a_person_chooses_and_the_change_is_in_the_trail(api_client, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    _, _, person = make_member((), tenant_id=tenant)

    before = api_client.get("/api/v1/me/avatar", headers=person).json()["data"]
    assert before["chosen"] is False
    assert set(before["options"]) == set(CHOICE)
    saved = api_client.put("/api/v1/me/avatar", json=CHOICE, headers=person)
    assert saved.status_code == 200
    assert api_client.get("/api/v1/auth/session", headers=person).json()["user"]["avatar"] == CHOICE

    assert api_client.put("/api/v1/me/avatar", json=CHOICE | {"skin": "green"}, headers=person).status_code == 400
    assert api_client.put("/api/v1/me/avatar", json=CHOICE | {"hat": "none"}, headers=person).status_code == 422
    events = api_client.get("/api/v1/audit/events", headers=admin).json()["data"]
    assert [e["action"] for e in events].count("user.avatar_changed") == 1


@pytest.mark.postgres
def test_team_seats_people_at_the_desks_of_their_functions(api_client, make_member):
    """About 0.5 s: a project and three grants made through the API."""
    tenant, _, admin = make_member(("tenant_admin",))
    _, clerk_id, clerk = make_member((), tenant_id=tenant)
    _, lawyer_id, _ = make_member((), tenant_id=tenant)
    _, _, outsider = make_member((), tenant_id=tenant)
    project = api_client.post("/api/v1/projects", json={"template_key": "oficios", "project_key": "oficios", "name": "Ofícios"},
                              headers=admin | _once()).json()["data"]["id"]
    members = {m["user_id"]: m["id"] for m in api_client.get("/api/v1/members", headers=admin).json()["data"]}
    for user, grant in ((clerk_id, {"role": "operator", "function_key": "controladoria"}),
                        (lawyer_id, {"role": "operator", "function_key": "conflitos"}),
                        (lawyer_id, {"role": "external_approver"})):
        added = api_client.post(f"/api/v1/members/{members[user]}/grants", json=grant | {"project_id": project},
                                headers=admin | _once())
        assert added.status_code == 201

    desks = {d["key"]: d for d in api_client.get(f"/api/v1/office/{project}/team", headers=clerk).json()["data"]}
    seated = {key: {p["user_id"] for p in desk["people"]} for key, desk in desks.items()}
    assert seated["recepcao"] == seated["arquivo"] == seated["controladoria"] == {clerk_id}
    assert seated["cadastro"] == {lawyer_id}
    assert seated["secretaria"] == {clerk_id, lawyer_id}  # the approval, and the reconciliation of the send
    assert seated["assistencia"] == set()  # nobody holds `redacao` yet
    assert {key: desk["agent"]["kind"] for key, desk in desks.items() if desk["agent"]["kind"] == "ai"} == {"controladoria": "ai"}
    assert next(p for p in desks["recepcao"]["people"] if p["user_id"] == clerk_id)["you"] is True
    assert api_client.get(f"/api/v1/office/{project}/team", headers=outsider).status_code == 404
