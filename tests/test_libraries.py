"""Libraries (roadmap MS6): a template kind whose flows other templates call as subflows, copied into the calling
template when its draft is saved and frozen with it when it is published; checked against the calling template's own
declarations; never installed on its own."""

from __future__ import annotations

import uuid

import pytest
import yaml
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_platform_context, set_tenant_context
from backend.app.flows.catalog import Catalog
from backend.app.flows.compiler import flatten
from backend.app.flows.definition import FlowDefinition
from backend.app.flows.validator import validate
from backend.app.flows.registry import project_catalog
from backend.app.models import Project, Tenant
from backend.app.services import installation, template_drafts, template_store
from backend.app.services.template_store import TemplateRefused
from backend.app.services.templates import TEMPLATES, library_path

pg = pytest.mark.postgres

#: A library flow: how large an amount is.
TRIAGE = {"id": "triage", "version": 1, "title": "Triagem", "inputs": {"amount": "number"}, "start": "size",
          "nodes": {"size": {"type": "decision", "when": [{"ref": "inputs.amount", "above": 100, "then": "large"}],
                             "otherwise": "small"},
                    "large": {"type": "conclusion", "outcome": "large"},
                    "small": {"type": "conclusion", "outcome": "small"}}}


def _calling(library: str, version: int = 1) -> dict:
    """A flow of a template that calls the library's `triage`."""
    return {"id": "check", "version": 1, "title": "Conferir", "inputs": {"amount": "number"}, "start": "triage",
            "nodes": {"triage": {"type": "subflow", "library": library, "flow": "triage", "version": version,
                                 "inputs": {"amount": "inputs.amount"}, "routes": {"large": "done", "small": "done"}},
                      "done": {"type": "conclusion", "outcome": "done"}}}


def _yaml(content: dict) -> str:
    return yaml.safe_dump(content, allow_unicode=True, sort_keys=False)


# ── Resolving a library's flow ─────────────────────────────────────────────


def test_library_subflow_is_found_under_its_library_and_inlined():
    """The catalog holds a library's flow as `<library>/<flow>`: a template flow of the same name is another one."""
    calling = FlowDefinition.model_validate(_calling("triagem"))
    library_flow = FlowDefinition.model_validate(TRIAGE)
    catalog = Catalog(flows={("triagem/triage", 1): library_flow, ("check", 1): calling})

    assert validate(calling, catalog, {"internal"}) == []
    assert {"triage__size", "triage__large", "triage__small"} <= set(flatten(calling, catalog))
    other = Catalog(flows={("triage", 1): library_flow})
    assert [p.detail for p in validate(calling, other, {"internal"})] == ["flow triagem/triage version 1 is not published"]


def test_library_subflow_without_a_library_dumps_as_before():
    """The digest of a version published before MS6 does not change."""
    data = _calling("triagem")
    del data["nodes"]["triage"]["library"]
    assert "library" not in FlowDefinition.model_validate(data).model_dump(mode="json")["nodes"]["triage"]


# ── Checking a template that holds a copy ──────────────────────────────────


#: A library flow that classifies an entry with the list `message_intent`, which the calling template must declare.
CLASSIFY = {"id": "triage", "version": 1, "title": "Triagem", "inputs": {"entry": "ref<entry>"}, "start": "classify",
            "nodes": {"classify": {"type": "connector.call", "capability": "entry.classify",
                                   "params": {"classes": "message_intent"}, "inputs": {"entry": "inputs.entry"},
                                   "routes": {"ok": "done", "unknown": "done", "denied": "done"}},
                      "done": {"type": "conclusion", "outcome": "done"}}}


def _holding_a_copy(declared: bool) -> dict[str, str]:
    files = dict(TEMPLATES["oficios"].files) | {library_path("triagem", 1, "triage"): _yaml(CLASSIFY)}
    if declared:
        ontology = yaml.safe_load(files["ontology.yaml"])
        ontology["choices"] = {"message_intent": {"description": "Intenção", "values": {"invoice": "Nota", "other": "Outra"}}}
        files["ontology.yaml"] = _yaml(ontology)
    return files


@pytest.mark.parametrize("declared", [True, False], ids=["declared here", "not declared here"])
def test_library_copy_reads_only_what_the_calling_template_declares(declared):
    found = [p for p in template_store.problems(_holding_a_copy(declared), "oficios", "1")
             if p["file"] == library_path("triagem", 1, "triage")]
    assert bool(found) is not declared
    assert all(p["detail"].startswith("the library flow triagem/triage: ") for p in found)


def test_library_needs_no_link_and_its_flows_call_no_subflow():
    settings = {"key": "triagem", "version": "1", "name": "Triagem", "kind": "library"}
    files = {"template.yaml": _yaml(settings), "flows/triage.yaml": _yaml(TRIAGE)}
    assert template_store.problems(files, "triagem", "1") == []

    calling = _calling("outra") | {"id": "nested"}
    found = template_store.problems(files | {"flows/nested.yaml": _yaml(calling)}, "triagem", "1")
    assert "a library's flow calls no subflow" in {p["detail"] for p in found}


# ── Copying and publishing (Postgres) ──────────────────────────────────────


def _publish_library(db, operator_id: int) -> str:
    key = f"lib_{uuid.uuid4().hex[:10]}"
    _, draft = template_store.create_template(db, key=key, name="Triagem", visibility="public", for_tenant_id=None,
                                              actor_user_id=operator_id)
    draft.bundle = {"files": {"template.yaml": _yaml({"key": key, "version": "1", "name": "Triagem", "kind": "library"}),
                              "flows/triage.yaml": _yaml(TRIAGE)}}
    template_store.publish(db, key, "1", "", operator_id)
    return key


@pg
def test_library_flow_is_copied_when_a_draft_calls_it_dropped_when_it_no_longer_does_and_frozen_on_publish(operator,
                                                                                                          pg_engine):
    tenant_id, operator_id, _ = operator
    with sessionmaker(bind=pg_engine)() as db:
        set_platform_context(db)
        library = _publish_library(db, operator_id)
        key = f"t_{uuid.uuid4().hex[:10]}"
        _, draft = template_store.create_template(db, key=key, name="Compras", visibility="public", for_tenant_id=None,
                                                  actor_user_id=operator_id)
        copy = library_path(library, 1, "triage")
        save = lambda content: template_drafts.save_file(  # noqa: E731
            db, key, "1", "flows/check.yaml", draft.revision, content=content, actor_user_id=operator_id)

        assert copy in save(_calling(library)).bundle["files"]
        assert copy not in save(_calling(library) | {"nodes": {"done": {"type": "conclusion", "outcome": "done"}},
                                                   "start": "done"}).bundle["files"]
        save(_calling(library))
        published = template_store.publish(db, key, "1", "Usa a triagem.", operator_id)

        assert published.status == "published"
        assert published.bundle["files"][copy] == _yaml(TRIAGE)
        with pytest.raises(TemplateRefused):  # a library is never installed on its own
            installation.published(db, db.get(Tenant, tenant_id), library, "1")
        assert installation.published(db, db.get(Tenant, tenant_id), key, "1").key == key
        db.commit()

        set_tenant_context(db, tenant_id)  # the project that installed it runs the copy
        project = Project(tenant_id=tenant_id, project_key=key, name="Compras", template_key=key, template_version="1",
                          settings={}, status="active")
        db.add(project)
        db.flush()
        assert project_catalog(db, project.id).flow(f"{library}/triage", 1).title == "Triagem"
        db.rollback()


@pg
def test_library_studio_palette_offers_the_public_libraries_flows_only(operator, pg_engine):
    """A private template describes one tenant's work: it is neither offered nor copied into another template."""
    tenant_id, operator_id, _ = operator
    with sessionmaker(bind=pg_engine)() as db:
        set_platform_context(db)
        library = _publish_library(db, operator_id)
        offered = [f for f in template_store.published_libraries(db) if f["library"] == library]
        template_store.set_audience(db, library, "private", tenant_id, operator_id)
        hidden = [f for f in template_store.published_libraries(db) if f["library"] == library]
        copied = template_store.with_libraries(db, {"flows/check.yaml": _yaml(_calling(library))})
        db.rollback()
    assert offered == [{"library": library, "version": 1, "id": "triage", "title": "Triagem",
                        "inputs": {"amount": "number"}, "outcomes": ["large", "small"]}]
    assert (hidden, list(copied)) == ([], ["flows/check.yaml"])
