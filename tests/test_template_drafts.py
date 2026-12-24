"""The editor's API (roadmap WB1): a draft's files saved with optimistic locking, its layout apart, its problems
after every change with what each node may read, and its palette."""

from __future__ import annotations

import time
import uuid

import pytest
import yaml
from sqlalchemy.orm import sessionmaker

from backend.app.models import TemplateVersion
from backend.app.services import builder_catalog, template_diff, template_drafts, template_store
from backend.app.services.templates import TEMPLATES, from_files

pg = pytest.mark.postgres
BASE = "/api/v1/platform/templates"


def _version(key: str) -> TemplateVersion:
    template = TEMPLATES[key]
    return TemplateVersion(template_key=key, version=template.version, status="draft",
                           bundle={"files": dict(template.files)}, revision=1)


# ── Without a database ──────────────────────────────────────────────────────


def test_template_draft_check_founder_flows_in_under_300_ms():
    """The editor checks the draft after every edit. A generous margin over the measured ~110 ms."""
    version = _version("oficios")
    template_drafts.check(version)  # imports and the product catalog, once per process
    started = time.perf_counter()
    found = template_drafts.check(version)

    assert (time.perf_counter() - started) < 0.3
    assert found["problems"] == [] and len(found["reach"]["oficio_intake"]) == 40


def test_template_draft_check_intake_flow_named_before_it_exists_is_a_plan_problem_not_an_error():
    """As an assistant writes `template.yaml` before its flows (roadmap BM): the words are read once the plan parses."""
    version = _version("contas_a_pagar")
    files = dict(version.bundle["files"])
    del files["flows/invoice_intake.yaml"]
    version.bundle = {"files": files}

    found = template_drafts.check(version)["problems"]

    assert ("plan", "plan.yaml") in {(p["rule"], p["file"]) for p in found}


def test_template_draft_check_reach_lists_values_set_on_every_path_with_their_types():
    reach = template_drafts.check(_version("contas_a_pagar"))["reach"]["invoice_intake"]

    assert reach["reserve"] == {"inputs.entry": "ref<entry>"}
    assert reach["review"]["extract.object"] == "ref<invoice>"


def test_builder_catalog_object_create_offers_the_drafts_types_as_its_parameter():
    template = from_files(dict(TEMPLATES["contas_a_pagar"].files))
    catalog, _, _ = template_store.version_catalog(template)
    create = next(c for c in builder_catalog.palette(template, catalog)["capabilities"] if c["key"] == "object.create")

    assert create["parameters"] == [{"name": "type", "choices": ["invoice", "supplier"]}]
    assert [v["params"] for v in create["variants"]] == [{"type": "invoice"}, {"type": "supplier"}]


def test_builder_catalog_lists_node_types_with_their_schemas_and_the_drafts_flows_and_roles():
    template = from_files(dict(TEMPLATES["contas_a_pagar"].files))
    catalog, _, _ = template_store.version_catalog(template)
    palette = builder_catalog.palette(template, catalog)

    assert [n["type"] for n in palette["node_types"]] == ["human.task", "decision", "wait.timer", "connector.call",
                                                          "subflow", "native.step", "conclusion"]
    assert "decisions" in palette["node_types"][0]["schema"]["properties"]
    assert [f["id"] for f in palette["flows"]] == ["invoice_intake", "invoice_watch"]
    assert {"conferente", "financeiro", "diretoria"} <= set(palette["roles"])
    invoice = next(t for t in palette["types"] if t["key"] == "invoice")
    assert set(invoice["schema"]["required"]) >= {"number", "amount"}  # the preview beside the types form
    assert palette["grammar"]["cardinalities"] == ["one_to_one", "one_to_many", "many_to_one", "many_to_many"]
    assert "case" in palette["grammar"]["kernel_types"] and "choice" in palette["grammar"]["scalar_ranges"]
    assert "external" in palette["grammar"]["value_types"]  # a flow's inputs
    assert "sent" in palette["grammar"]["verbs"]  # what meets an indicator's deadline
    reads = {c["key"]: c["settings"] for c in palette["capabilities"]}  # the steps the settings form names
    assert reads["draft.prepare"] == ["drafting", "deadlines"] and reads["entry.attach"] == []


def test_template_draft_flow_sent_as_content_is_stored_as_yaml_without_defaults():
    definition = yaml.safe_load(TEMPLATES["contas_a_pagar"].files["flows/invoice_watch.yaml"])
    definition["nodes"]["check_due"]["note"] = "Olhar o vencimento."

    text = template_drafts._text("flows/invoice_watch.yaml", None, definition)

    assert yaml.safe_load(text)["nodes"]["check_due"]["note"] == "Olhar o vencimento."
    assert "max_visits: null" not in text


@pytest.mark.parametrize("path, content, detail", [
    ("flows/invoice_watch.yaml", {"id": "invoice_watch"}, "Field required"),
    ("flows/other.yaml", None, "belongs in flows/invoice_watch.yaml"),
])
def test_template_draft_flow_that_is_not_a_definition_is_refused_with_rule_schema(path, content, detail):
    sent = content or yaml.safe_load(TEMPLATES["contas_a_pagar"].files["flows/invoice_watch.yaml"])
    with pytest.raises(template_store.TemplateRefused) as refused:
        template_drafts._text(path, None, sent)

    assert refused.value.problems[0]["rule"] == "schema" and detail in str(refused.value.problems)


# ── Through the API ─────────────────────────────────────────────────────────


@pytest.fixture
def oficios_draft(api_client, operator, pg_engine):
    """A draft of the founder customer's template, from its seeded version, under a fresh key so tests do not meet:
    `(key, headers)`."""
    _, _, headers = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    with sessionmaker(bind=pg_engine)() as db:
        template_store.set_platform_context(db)
        stored, _ = template_store.create_template(db, key=key, name="Ofícios", visibility="public",
                                                   for_tenant_id=None, actor_user_id=None)
        version = template_store.stored_version(db, key, "1")
        files = dict(TEMPLATES["oficios"].files)
        files["template.yaml"] = files["template.yaml"].replace("key: oficios", f"key: {key}")
        version.bundle = {"files": files}
        db.commit()
    return key, headers


def _save(api_client, headers, key, path, revision, **body):
    return api_client.put(f"{BASE}/{key}/drafts/1/files/{path}", json=body, headers=headers | {"If-Match": str(revision)})


@pg
def test_template_drafts_two_saves_from_the_same_revision_second_is_409_with_current_revision(api_client, oficios_draft):
    key, headers = oficios_draft
    office = api_client.get(f"{BASE}/{key}/drafts/1", headers=headers).json()["data"]["files"]["office.yaml"]["content"]

    first = _save(api_client, headers, key, "office.yaml", 1, content=office | {"columns": 3})
    second = _save(api_client, headers, key, "office.yaml", 1, content=office | {"columns": 4})

    assert first.status_code == 200 and first.json()["data"]["revision"] == 2
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "TEMPLATE_DRAFT_STALE" and second.json()["detail"]["revision"] == 2


@pg
def test_template_drafts_layout_changes_neither_revision_nor_files(api_client, oficios_draft, pg_engine):
    key, headers = oficios_draft
    before = api_client.get(f"{BASE}/{key}/drafts/1", headers=headers).json()["data"]
    nodes = yaml.safe_load(before["files"]["flows/oficio_intake.yaml"]["text"])["nodes"]

    moved = api_client.put(f"{BASE}/{key}/drafts/1/layout/oficio_intake", headers=headers,
                           json={"positions": {node: {"x": i * 10, "y": 5} for i, node in enumerate(nodes)}})
    after = api_client.get(f"{BASE}/{key}/drafts/1", headers=headers).json()["data"]

    assert moved.status_code == 200 and after["revision"] == before["revision"]
    assert template_store.digest({n: f["text"] for n, f in after["files"].items()}) == \
        template_store.digest({n: f["text"] for n, f in before["files"].items()})
    assert len(after["layout"]["oficio_intake"]) == len(nodes)


@pg
def test_template_drafts_problems_follow_each_save(api_client, oficios_draft):
    key, headers = oficios_draft
    flow = api_client.get(f"{BASE}/{key}/drafts/1", headers=headers).json()["data"]["files"]["flows/oficio_intake.yaml"]
    approver = next(name for name, node in flow["content"]["nodes"].items()
                    if node["type"] == "connector.call" and node.get("approval"))
    approval = flow["content"]["nodes"][approver]["approval"]
    broken = flow["content"] | {"nodes": {n: v for n, v in flow["content"]["nodes"].items() if n != approval}}
    broken["nodes"][approver] = {k: v for k, v in broken["nodes"][approver].items() if k != "approval"}

    clean = api_client.get(f"{BASE}/{key}/drafts/1/problems", headers=headers).json()["data"]
    saved = _save(api_client, headers, key, "flows/oficio_intake.yaml", 1, content=broken)
    found = api_client.get(f"{BASE}/{key}/drafts/1/problems", headers=headers).json()["data"]

    assert clean["problems"] == [] and saved.status_code == 200
    assert ("effect_without_approval", approver) in {(p["rule"], p["node"]) for p in found["problems"]}
    assert found["revision"] == 2


@pg
def test_template_drafts_publish_refuses_a_draft_with_problems_and_keeps_it(api_client, oficios_draft):
    key, headers = oficios_draft
    _save(api_client, headers, key, "office.yaml", 1, content={"columns": 1, "desks": [{"key": "d", "title": "D",
                                                                                       "nodes": ["ghost"]}]})

    published = api_client.post(f"{BASE}/{key}/versions/1/publish", json={"notes": "x"}, headers=headers)
    shown = api_client.get(f"{BASE}/{key}", headers=headers).json()["data"]["versions"]

    assert published.status_code == 422 and published.json()["detail"]["problems"][0]["rule"] == "office"
    assert shown[0]["status"] == "draft"


@pg
def test_template_drafts_a_flow_is_removed_with_its_layout(api_client, operator, pg_engine):
    _, _, headers = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    api_client.post(BASE, json={"key": key, "name": "X", "visibility": "public"}, headers=headers)
    flow = yaml.safe_load(TEMPLATES["contas_a_pagar"].files["flows/invoice_watch.yaml"])
    _save(api_client, headers, key, "flows/invoice_watch.yaml", 1, content=flow)
    api_client.put(f"{BASE}/{key}/drafts/1/layout/invoice_watch", json={"positions": {"wait_due": {"x": 1, "y": 2}}},
                   headers=headers)

    removed = api_client.delete(f"{BASE}/{key}/drafts/1/files/flows/invoice_watch.yaml",
                                headers=headers | {"If-Match": '"2"'})
    draft = api_client.get(f"{BASE}/{key}/drafts/1", headers=headers).json()["data"]

    assert removed.json()["data"]["revision"] == 3
    assert "flows/invoice_watch.yaml" not in draft["files"] and draft["layout"] == {}


@pg
@pytest.mark.parametrize("method, path", [
    ("get", "/drafts/1"), ("put", "/drafts/1/files/office.yaml"), ("delete", "/drafts/1/files/flows/x.yaml"),
    ("put", "/drafts/1/layout/x"), ("get", "/drafts/1/problems"), ("get", "/drafts/1/catalog")])
def test_template_drafts_do_not_exist_for_a_tenant_administrator(api_client, make_member, method, path):
    _, _, headers = make_member(("tenant_admin",))
    sent = {"json": {}} if method == "put" else {}

    assert getattr(api_client, method)(f"{BASE}/oficios{path}", headers=headers | {"If-Match": "1"},
                                       **sent).status_code == 404


@pg
def test_template_drafts_new_template_starts_publishable_with_a_type_and_a_flow_to_choose(api_client, operator):
    """A new template is not empty (the studio follow-up): the case plan's and the canvas's lists offer its starter
    type, states and flow from the first screen, and the draft has no problem."""
    _, _, headers = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    api_client.post(BASE, json={"key": key, "name": "Novo", "visibility": "public"}, headers=headers)

    palette = api_client.get(f"{BASE}/{key}/drafts/1/catalog", headers=headers).json()["data"]
    checked = api_client.get(f"{BASE}/{key}/drafts/1/problems", headers=headers).json()["data"]

    assert [(t["key"], t["states"]) for t in palette["types"]] == [("item", ["received", "done"])]
    assert [f["id"] for f in palette["flows"]] == ["intake"]
    assert checked["problems"] == []
    assert set(palette["starter"]) == {"ontology.yaml", "plan.yaml", "vocabulary.yaml", "flows/intake.yaml"}  # for older drafts


@pg
def test_template_drafts_founder_template_rebuilt_from_an_empty_draft_equals_its_seeded_version(api_client, operator):
    """Roadmap WB3's check: every part saved into a new template's empty draft as the forms and the canvas send it
    (parsed content, never the YAML text) gives the seeded version's flows, types, policies, plan, office and words,
    compared after parsing; and the rebuilt draft is publishable."""
    _, _, headers = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    created = api_client.post(BASE, json={"key": key, "name": "Ofícios", "visibility": "public"}, headers=headers)
    assert created.status_code == 201
    founder = dict(TEMPLATES["oficios"].files)
    revision = 1
    for path, text in founder.items():
        content = yaml.safe_load(text)
        if path == "template.yaml":
            content["key"] = key
        saved = _save(api_client, headers, key, path, revision, content=content)
        assert saved.status_code == 200, (path, saved.json())
        revision = saved.json()["data"]["revision"]
    removed = api_client.delete(f"{BASE}/{key}/drafts/1/files/flows/intake.yaml",  # the starter flow, not the founder's
                                headers=headers | {"If-Match": str(revision)})
    assert removed.status_code == 200

    rebuilt = {path: file["text"] for path, file in
               api_client.get(f"{BASE}/{key}/drafts/1", headers=headers).json()["data"]["files"].items()}
    assert set(rebuilt) == set(founder)
    difference = template_diff.compare(founder, rebuilt)
    assert difference == {"flows": [], "files_changed": []}
    assert api_client.get(f"{BASE}/{key}/drafts/1/problems", headers=headers).json()["data"]["problems"] == []
