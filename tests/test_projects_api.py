"""A tenant's projects and their carteiras, through the API (roadmap FC2 step 8). The Andar 42 team installs
templates (roadmap WB4, D-WB1): a tenant administrator lists projects with their version and history, and creates
carteiras, never projects. Real database."""

import uuid

import pytest

pytestmark = pytest.mark.postgres
URL = "/api/v1/projects"


def _key() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def test_projects_listed_with_their_template_version_and_carteiras(api_client, make_member, add_project):
    tenant, _, admin = make_member(("tenant_admin",))
    project = add_project(tenant)

    carteira = api_client.post(f"{URL}/{project}/carteiras", json={"name": "Trabalhista"}, headers={**admin, **_key()})
    listed = api_client.get(URL, headers=admin).json()["data"]

    assert carteira.status_code == 201
    assert [(row["project_key"], row["template_version"], [c["name"] for c in row["carteiras"]]) for row in listed] == [
        ("oficios", "1", ["Trabalhista"])]
    assert listed[0]["history"] == [] and listed[0]["template_name"] == "Ofícios e controladoria"


@pytest.mark.parametrize("roles", [("tenant_admin",), ("settings_admin",)])
def test_projects_creation_from_a_template_is_retired_for_the_tenant(api_client, make_member, roles):
    _, _, admin = make_member(roles)

    created = api_client.post(URL, json={"template_key": "oficios", "project_key": "oficios", "name": "Ofícios"},
                              headers={**admin, **_key()})

    assert created.status_code == 403 and created.json()["detail"]["code"] == "ACCESS_DENIED"


def test_projects_carteira_on_another_tenants_project_is_not_found(api_client, make_member, add_project):
    owner_tenant, _, _ = make_member(("tenant_admin",))
    _, _, stranger = make_member(("tenant_admin",))
    project = add_project(owner_tenant)

    response = api_client.post(f"{URL}/{project}/carteiras", json={"name": "Cível"}, headers={**stranger, **_key()})

    assert response.status_code == 404
    assert api_client.get(URL, headers=stranger).json()["data"] == []
