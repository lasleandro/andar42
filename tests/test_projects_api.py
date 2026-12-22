"""Projects from a template, and their carteiras, through the API (roadmap FC2 step 8). Real database."""

import uuid

import pytest

from backend.app.services.templates import TEMPLATES

pytestmark = pytest.mark.postgres
URL = "/api/v1/projects"


def _key() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def _create(api_client, headers, project_key="oficios", template_key="oficios"):
    return api_client.post(URL, json={"template_key": template_key, "project_key": project_key, "name": "Ofícios"},
                           headers={**headers, **_key()})


def test_projects_created_from_the_template_with_a_carteira_are_listed(api_client, make_member):
    _, _, admin = make_member(("tenant_admin",))
    project = _create(api_client, admin).json()["data"]
    assert (project["template_key"], project["template_version"]) == ("oficios", "1")
    carteira = api_client.post(f"{URL}/{project['id']}/carteiras", json={"name": "Trabalhista"}, headers={**admin, **_key()})
    assert carteira.status_code == 201
    listed = api_client.get(URL, headers=admin).json()["data"]
    assert [(row["project_key"], [c["name"] for c in row["carteiras"]]) for row in listed] == [("oficios", ["Trabalhista"])]


@pytest.mark.parametrize("project_key, template_key, status_code", [
    ("oficios", "oficios", 409),
    ("outro", "unknown", 400),
    ("Not A Key", "oficios", 422),
], ids=["key-taken", "unknown-template", "malformed-key"])
def test_projects_creation_refusals(api_client, make_member, project_key, template_key, status_code):
    _, _, admin = make_member(("tenant_admin",))
    _create(api_client, admin)
    assert _create(api_client, admin, project_key, template_key).status_code == status_code


def test_projects_carteira_on_another_tenants_project_is_not_found(api_client, make_member):
    _, _, owner = make_member(("tenant_admin",))
    _, _, stranger = make_member(("tenant_admin",))
    project = _create(api_client, owner).json()["data"]
    response = api_client.post(f"{URL}/{project['id']}/carteiras", json={"name": "Cível"}, headers={**stranger, **_key()})
    assert response.status_code == 404
    assert api_client.get(URL, headers=stranger).json()["data"] == []


def test_projects_templates_are_offered_to_administrators_only(api_client, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    _, _, member = make_member((), tenant_id=tenant)
    assert [t["key"] for t in api_client.get(f"{URL}/templates", headers=admin).json()["data"]] == sorted(TEMPLATES)
    assert api_client.get(f"{URL}/templates", headers=member).status_code == 403
