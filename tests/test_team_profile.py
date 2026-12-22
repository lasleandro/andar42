"""The team's profile (roadmap TP3 to TP5): the office's lists, each member's and agent's profession and seniority, and
the profile in the office room. It describes; nothing authorizes by it (decision D-TP1)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.models import AuditEvent
from backend.app.services import team_profile
from backend.app.services.team_profile import ProfileRefused, _new_list

CURRENT = [{"key": "advogado", "name": "Advogado"}, {"key": "estagiario", "name": "Estagiário"}]


def test_team_profile_new_entries_get_keys_and_renamed_ones_keep_theirs():
    kept = _new_list(CURRENT, [{"key": "advogado", "name": "Advogada"}, {"name": "Sócia Diretora"}, {"name": "Sócia-diretora 2"}])
    assert kept == [{"key": "advogado", "name": "Advogada"}, {"key": "socia_diretora", "name": "Sócia Diretora"},
                    {"key": "socia_diretora_2", "name": "Sócia-diretora 2"}]


@pytest.mark.parametrize("incoming", [
    [{"name": " "}],                                             # empty name
    [{"name": "x" * 41}],                                        # too long
    [{"name": "Pleno"}, {"name": "pleno"}],                      # repeated, case aside
    [{"key": "nunca", "name": "Nunca"}],                         # a key the office does not have
    [{"key": "advogado", "name": "A"}, {"key": "advogado", "name": "B"}],  # one key twice
    [{"name": f"N{n}"} for n in range(31)],                      # too many
])
def test_team_profile_list_refuses_what_the_office_cannot_keep(incoming):
    with pytest.raises(ProfileRefused):
        _new_list(CURRENT, incoming)


def _once() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


@pytest.fixture
def office(api_client, make_member):
    """An office with a project and a clerk seated at the Controladoria."""
    tenant, _, admin = make_member(("tenant_admin",))
    _, clerk_id, clerk = make_member((), tenant_id=tenant)
    project = api_client.post("/api/v1/projects", json={"template_key": "oficios", "project_key": "oficios", "name": "Ofícios"},
                              headers=admin | _once()).json()["data"]["id"]
    membership = {m["user_id"]: m["id"] for m in api_client.get("/api/v1/members", headers=admin).json()["data"]}[clerk_id]
    assert api_client.post(f"/api/v1/members/{membership}/grants", json={"role": "operator", "function_key": "controladoria",
                           "project_id": project}, headers=admin | _once()).status_code == 201
    return {"tenant": tenant, "admin": admin, "clerk": clerk, "clerk_id": clerk_id, "membership": membership, "project": project}


def _controladoria(api_client, office) -> dict[str, dict]:
    stations = api_client.get(f"/api/v1/office/{office['project']}/stations", headers=office["clerk"]).json()["data"]
    return {m["name"]: m for m in next(s for s in stations if s["key"] == "controladoria")["members"]}


@pytest.mark.postgres
def test_team_profile_is_set_for_people_and_agents_and_shown_in_the_room(api_client, office, pg_engine):
    admin, url = office["admin"], "/api/v1/team-profile"
    lists = api_client.get(url, headers=admin).json()["data"]
    assert lists == team_profile.DEFAULTS
    renamed = api_client.put(url, json={"professions": [{"key": "advogado", "name": "Advogada"}, {"name": "Controller"}],
                                        "seniorities": lists["seniorities"]}, headers=admin)
    assert renamed.status_code == 200, renamed.json()
    assert renamed.json()["data"]["professions"][1] == {"key": "controller", "name": "Controller"}

    member = api_client.put(f"/api/v1/members/{office['membership']}/profile", json={"profession": "controller", "seniority": "senior"},
                            headers=admin)
    agent = api_client.put(f"/api/v1/projects/{office['project']}/agents/controladoria/profile", json={"profession": "advogado"},
                           headers=admin)
    assert (member.status_code, agent.status_code) == (200, 200)
    shown = _controladoria(api_client, office)
    clerk = next(m for m in shown.values() if m.get("user_id") == office["clerk_id"])
    assert (clerk["profession"], clerk["seniority"]) == ("Controller", "Sênior")
    assert (shown["Leitor"]["profession"], shown["Leitor"]["seniority"]) == ("Advogada", None)
    assert shown["Triador"]["profession"] is None
    listed = next(m for m in api_client.get("/api/v1/members", headers=admin).json()["data"] if m["id"] == office["membership"])
    assert (listed["profession"], listed["seniority"]) == ("controller", "senior")
    desks = {d["key"]: d["agent"] for d in api_client.get(f"/api/v1/projects/{office['project']}/desks", headers=admin).json()["data"]}
    assert desks["controladoria"] == {"name": "Leitor", "profession": "advogado", "seniority": None}

    held = api_client.put(url, json={"professions": [], "seniorities": lists["seniorities"]}, headers=admin)
    assert held.status_code == 409  # the clerk and the Leitor hold them
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, office["tenant"])
        trail = db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == office["tenant"]).order_by(AuditEvent.id)).all()
    assert trail[-3:] == ["tenant.team_profile_changed", "membership.profile_changed", "project.agent_profile_changed"]


@pytest.mark.postgres
def test_team_profile_only_the_settings_change_it_and_unknown_keys_are_refused(api_client, office):
    profile = f"/api/v1/members/{office['membership']}/profile"
    assert api_client.put(profile, json={"profession": "advogado"}, headers=office["clerk"]).status_code == 403
    assert api_client.get("/api/v1/team-profile", headers=office["clerk"]).status_code == 403
    assert api_client.put(profile, json={"profession": "astronauta"}, headers=office["admin"]).status_code == 400
    no_agent = f"/api/v1/projects/{office['project']}/agents/nenhuma/profile"
    assert api_client.put(no_agent, json={"profession": "advogado"}, headers=office["admin"]).status_code == 404
