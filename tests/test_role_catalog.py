"""The roles page (roadmap FC6b step 9): the access roles' catalogue matches the route guards, and a project's
functions are read from its flow."""

from __future__ import annotations

import uuid

import pytest
import yaml
from backend.app.core.access import public
from backend.app.flows.registry import PRODUCT_CATALOG
from backend.app.services import role_catalog
from backend.app.services.templates import template_flows
from test_route_guards import _admitted, _calls, _routes


def _catalogued() -> dict[tuple[str, str], frozenset[str]]:
    roles: dict[tuple[str, str], frozenset[str]] = {}
    for action in role_catalog.ACCESS_ACTIONS:
        for route in action.routes:
            roles[route] = roles.get(route, frozenset()) | action.roles
    return roles


def _guarded():
    """Every (method, path) of the API that a session reaches, with the route it belongs to."""
    for route in _routes():
        if public in _calls(route.dependant) or route.path.startswith(role_catalog.PLATFORM_PREFIX):
            continue
        for method in route.methods:
            yield (method, route.path), route


def test_role_catalog_covers_every_route_a_session_reaches():
    known = _catalogued().keys() | role_catalog.EVERY_MEMBER
    missing = sorted(key for key, _ in _guarded() if key not in known)
    assert not missing, "routes the roles page does not explain (add them to ACCESS_ACTIONS or EVERY_MEMBER):\n" + "\n".join(map(str, missing))
    existing = {key for key, _ in _guarded()}
    assert not (known - existing), f"catalogue entries without a route: {sorted(known - existing)}"
    assert not (_catalogued().keys() & role_catalog.EVERY_MEMBER)


def test_role_catalog_roles_match_the_route_guards():
    catalogued = _catalogued()
    differ = [f"{key}: guard {sorted(_admitted(route))}, catalogue {sorted(catalogued[key])}"
              for key, route in _guarded() if _admitted(route) and key in catalogued and catalogued[key] != _admitted(route)]
    assert not differ, "\n".join(differ)


def test_role_catalog_every_capability_has_a_tool():
    assert {capability: role_catalog.tool_of(capability) for capability in PRODUCT_CATALOG.capabilities}["mail.send_approved"] == "gmail"


@pytest.mark.parametrize(("node", "decision", "expected"), [
    ("conflict", "cleared", ["case.reserve", "drive.file_case", "sheet.register_case", "case.open"]),
    ("conflict", "blocked", ["entry.block"]),
    ("review_send", "approved", ["mail.send_approved", "followup.create"]),
    ("review_send", "changes", []),
])
def test_role_catalog_effects_after_a_decision_follow_the_flow(node, decision, expected):
    nodes = yaml.safe_load(template_flows("oficios")["oficio_intake"])["nodes"]
    effects = role_catalog.effects_after(nodes, nodes[node]["routes"][decision])
    assert [e["capability"] for e in effects][:len(expected)] == expected
    assert all(e["protected"] == (e["capability"] == "mail.send_approved") for e in effects)


@pytest.mark.postgres
def test_role_catalog_api_explains_the_roles_to_the_settings_only(api_client, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    created = api_client.post("/api/v1/projects", json={"template_key": "oficios", "project_key": "oficios", "name": "Ofícios"},
                              headers=admin | {"Idempotency-Key": uuid.uuid4().hex})
    project = created.json()["data"]["id"]
    _, ana_id, ana = make_member((), tenant_id=tenant)
    members = {m["user_id"]: m["id"] for m in api_client.get("/api/v1/members", headers=admin).json()["data"]}
    api_client.post(f"/api/v1/members/{members[ana_id]}/grants",
                    json={"role": "operator", "project_id": project, "function_key": "controladoria"},
                    headers=admin | {"Idempotency-Key": uuid.uuid4().hex})

    data = api_client.get("/api/v1/roles", headers=admin).json()["data"]
    settings_admin = next(r for r in data["access_roles"] if r["key"] == "settings_admin")
    assert [a["key"] for a in settings_admin["areas"]] == ["people", "projects", "connections", "oversight"]
    operator = next(r for r in data["access_roles"] if r["key"] == "operator")
    assert [(p["user_id"], p["function"]) for p in operator["people"]] == [(ana_id, "controladoria")]

    functions = {f["key"]: f for f in data["projects"][0]["functions"]}
    assert set(functions) == {"controladoria", "conflitos", "redacao", "external_approver"}
    assert functions["external_approver"]["access_role"] is True
    triage = next(t for t in functions["controladoria"]["tasks"] if t["node"] == "triage")
    assert triage["desk"]["key"] == "recepcao" and [d["key"] for d in triage["decisions"]] == ["existing", "new", "discard"]
    assert [p["user_id"] for p in functions["controladoria"]["people"]] == [ana_id]
    # The agents of the function's station work beside its holders (office room OR4).
    assert [a["name"] for a in functions["controladoria"]["agents"]] == ["Triador", "Arquivista", "Leitor"]
    assert [(a["name"], a["kind"]) for a in functions["external_approver"]["agents"]] == [("Mensageiro", "rules")]

    assert api_client.get("/api/v1/roles", headers=ana).status_code == 403
