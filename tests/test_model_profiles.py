"""Model profiles (roadmap MS5): several models under the tenant's key, a template's steps naming a profile, each
project mapping the profiles to the tenant's models, and every model call recorded with its step."""

from __future__ import annotations

import pytest
import yaml
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.connectors.model import Completion, ModelError, Request
from backend.app.core.database import set_tenant_context
from backend.app.flows.catalog import Capability, Catalog, Touch
from backend.app.flows.definition import FlowDefinition
from backend.app.flows.validator import validate
from backend.app.models import ModelCall, Project
from backend.app.services import (builder_catalog, flow_runs, model_calls, model_profiles, template_sections,
                                  template_store)
from backend.app.services.templates import TEMPLATES, template_flows

pg = pytest.mark.postgres
FLASH, PRO = "gemini-2.5-flash", "gemini-2.5-pro"


class Models:
    """A provider that answers every call and remembers which model each used."""

    def __init__(self):
        self.used: list[str] = []

    def __call__(self, key: str, model: str):
        used = self.used

        class Provider:
            def complete(self, request):
                used.append(model)
                return Completion("{}", model, 10, 2)

            def check(self):
                used.append(model)

        return Provider()


# ── The template's declaration and the flow's step ─────────────────────────


CATALOG = Catalog(capabilities={
    "doc.read": Capability("andar42", outputs={"outcome": "text"}, reads=True, touches=(Touch("model", "read"),)),
    "rows.read": Capability("andar42", outputs={"outcome": "text"}, reads=True),
})


def _flow(capability: str) -> FlowDefinition:
    return FlowDefinition.model_validate({"id": "intake", "version": 1, "title": "Entrada", "start": "read", "nodes": {
        "read": {"type": "connector.call", "capability": capability, "model": "careful",
                 "routes": {"ok": "done", "unknown": "done", "denied": "done"}},
        "done": {"type": "conclusion", "outcome": "done"}}})


@pytest.mark.parametrize("capability, refused", [("doc.read", False), ("rows.read", True)])
def test_model_profile_only_a_model_step_names_one(capability, refused):
    found = [p.detail for p in validate(_flow(capability), CATALOG, {"andar42"}) if p.node == "read"]
    assert any("not a model step" in detail for detail in found) is refused


@pytest.mark.parametrize("declared, problem", [({"careful": {"description": "Ler notas: mais preciso"}}, False),
                                               ({"quick": {"description": "Classificar"}}, True), (None, True)])
def test_model_profile_a_step_names_one_its_template_declares(declared, problem):
    settings = {"key": "t", "version": "1", "name": "T", "link": {"reference_pattern": "x"}}
    found = template_sections.problems(settings | ({"model_profiles": declared} if declared else {}),
                                       [_flow("doc.read")])
    assert any("careful" in detail for detail in found) is problem


def test_model_profile_a_call_without_one_dumps_as_before():
    """The digest of a version published before MS5 does not change."""
    data = _flow("doc.read").model_dump(mode="json")
    del data["nodes"]["read"]["model"]
    assert "model" not in FlowDefinition.model_validate(data).model_dump(mode="json")["nodes"]["read"]


# ── The tenant's models and the calls ──────────────────────────────────────


@pytest.fixture
def tenant(pg_engine, make_member, memory_secrets, add_project):
    """A tenant with its key (the default model flash), pro registered too, and a project."""
    tenant, user, headers = make_member(("tenant_admin",))
    project = add_project(tenant)
    sessions = sessionmaker(bind=pg_engine)
    with sessions() as db:
        set_tenant_context(db, tenant)
        model_calls.set_key(db, tenant, user, "k" * 39, FLASH)
        model_calls.add_model(db, tenant, user, PRO)
        db.commit()
    return sessions, tenant, user, project, headers


def _map(sessions, tenant: int, project_id: int, mapping: dict[str, str]) -> None:
    with sessions() as db:
        set_tenant_context(db, tenant)
        project = db.get(Project, project_id)
        project.settings = {**(project.settings or {}), "model_profiles": mapping}
        db.commit()


@pg
def test_model_call_a_step_uses_the_model_its_profile_maps_to_and_is_recorded_with_its_step(tenant):
    sessions, tenant_id, _, project, _ = tenant
    _map(sessions, tenant_id, project, {"careful": PRO})
    models = Models()
    ask = lambda step: model_calls.complete(sessions, tenant_id, Request("x"), purpose="extraction",  # noqa: E731
                                            provider_for=models, step=step)

    ask(model_calls.Step(project, "intake", "read", "careful"))
    ask(model_calls.Step(project, "intake", "classify", "quick"))  # not mapped: the default
    ask(model_calls.Step(project, "intake", "other"))

    assert models.used == [PRO, FLASH, FLASH]
    with sessions() as db:
        set_tenant_context(db, tenant_id)
        rows = db.execute(select(ModelCall.model, ModelCall.flow_key, ModelCall.node, ModelCall.profile)
                          .order_by(ModelCall.id)).all()
    assert rows == [(PRO, "intake", "read", "careful"), (FLASH, "intake", "classify", "quick"),
                    (FLASH, "intake", "other", None)]


@pg
def test_model_call_a_profile_mapped_to_a_model_no_longer_registered_is_not_configured(tenant):
    """A step is never silently given another model than the one chosen for it."""
    sessions, tenant_id, _, project, _ = tenant
    _map(sessions, tenant_id, project, {"careful": "gemini-retired"})
    with pytest.raises(ModelError) as failed:
        model_calls.complete(sessions, tenant_id, Request("x"), purpose="extraction", provider_for=Models(),
                             step=model_calls.Step(project, "intake", "read", "careful"))
    assert failed.value.category == "not_configured"


@pg
def test_model_set_key_makes_its_model_the_default_and_keeps_the_others(tenant):
    sessions, tenant_id, user, _, _ = tenant
    with sessions() as db:
        set_tenant_context(db, tenant_id)
        model_calls.set_key(db, tenant_id, user, "n" * 39, PRO)
        db.commit()
        set_tenant_context(db, tenant_id)
        assert [(c.model, c.is_default) for c in model_calls.credentials(db, tenant_id)] == [(PRO, True), (FLASH, False)]


# ── The API ────────────────────────────────────────────────────────────────


@pg
def test_model_credential_api_registers_and_removes_a_model_but_not_the_default_nor_one_in_use(api_client, tenant):
    sessions, tenant_id, _, project, admin = tenant
    added = api_client.post("/api/v1/model-credential/models", json={"model": "gemini-2.5-flash-lite"}, headers=admin)
    assert added.status_code == 201
    models = {m["model"]: m for m in added.json()["data"]["models"]}
    assert (sorted(models), models[FLASH]["is_default"]) == ([FLASH, "gemini-2.5-flash-lite", PRO], True)
    assert api_client.post("/api/v1/model-credential/models", json={"model": PRO}, headers=admin).status_code == 409

    remove = lambda model: api_client.delete(f"/api/v1/model-credential/models/{models[model]['id']}",  # noqa: E731
                                             headers=admin).status_code
    _map(sessions, tenant_id, project, {"careful": PRO})
    assert (remove(FLASH), remove(PRO), remove("gemini-2.5-flash-lite")) == (409, 409, 204)


@pg
def test_model_profiles_api_maps_a_declared_profile_to_a_registered_model_and_sums_each_step(api_client, tenant,
                                                                                            monkeypatch):
    sessions, tenant_id, _, project, admin = tenant
    monkeypatch.setattr(model_profiles, "template_model_profiles", lambda ref: {"careful": "Ler notas: mais preciso"})
    path = f"/api/v1/projects/{project}/model-profiles"

    assert api_client.put(path, json={"profile": "quick", "model": PRO}, headers=admin).status_code == 400
    assert api_client.put(path, json={"profile": "careful", "model": "gemini-x"}, headers=admin).status_code == 400
    mapped = api_client.put(path, json={"profile": "careful", "model": PRO}, headers=admin)

    assert mapped.status_code == 200, mapped.json()
    data = mapped.json()["data"]
    assert data["profiles"] == [{"key": "careful", "description": "Ler notas: mais preciso", "model": PRO}]
    assert (data["default"], sorted(data["models"])) == (FLASH, [FLASH, PRO])
    reset = api_client.put(path, json={"profile": "careful", "model": None}, headers=admin)
    assert reset.json()["data"]["profiles"][0]["model"] is None


# ── End to end ─────────────────────────────────────────────────────────────


def _intake_reading_carefully() -> str:
    """The invoice intake as a version 2 whose reading names the profile `careful`."""
    data = yaml.safe_load(template_flows("contas_a_pagar")["invoice_intake"])
    data["version"] = 2
    data["nodes"]["extract"]["model"] = "careful"
    return yaml.safe_dump(data, allow_unicode=True)


@pg
def test_model_profile_an_invoice_is_read_by_the_model_its_project_maps_the_profile_to(api_client, pg_engine, make_member,
                                                                                       memory_secrets, service_account_key,
                                                                                       flow_checkpointer, monkeypatch):
    """About 1 s: one invoice arrives and is read."""
    from invoices_office import INVOICE, InvoicesOffice

    office = InvoicesOffice(pg_engine, make_member, service_account_key, flow_checkpointer)
    with office.db() as db:
        model_calls.add_model(db, office.tenant, None, PRO)
        flow_runs.publish(db, office.people["conferente"][2], office.project, _intake_reading_carefully())
        db.commit()
    _map(sessionmaker(bind=pg_engine), office.tenant, office.project, {"careful": PRO})
    office.arrive(INVOICE)

    with office.db() as db:
        call = db.scalars(select(ModelCall).where(ModelCall.purpose == "extraction")).one()
    assert (call.model, call.flow_key, call.node, call.profile) == (PRO, "invoice_intake", "extract", "careful")
    office.open_task("review")  # the reading went on as before

    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    monkeypatch.setattr(model_profiles, "template_model_profiles", lambda ref: {"careful": "Ler notas"})
    [step] = api_client.get(f"/api/v1/projects/{office.project}/model-profiles", headers=admin).json()["data"]["usage"]
    assert step == {"flow": "invoice_intake", "node": "extract", "profile": "careful", "model": PRO, "calls": 1,
                    "input_tokens": 50, "output_tokens": 10}


def test_model_profile_the_studio_palette_offers_the_profiles_the_draft_declares():
    files = dict(TEMPLATES["oficios"].files)
    settings = yaml.safe_load(files["template.yaml"]) | {"model_profiles": {"quick": {"description": "Classificar"}}}
    template = template_store.from_files(files | {"template.yaml": yaml.safe_dump(settings, allow_unicode=True)})
    catalog, _, _ = template_store.version_catalog(template)

    assert builder_catalog.palette(template, catalog)["model_profiles"] == [{"key": "quick", "description": "Classificar"}]
