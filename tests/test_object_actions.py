"""The generic capabilities on declared objects (roadmap ON3): signatures derived from the declaration, their
connectors on a run, the declared-object event, and the ofício proposed by the ofícios flow's reading."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app.flows import validator as rules
from backend.app.flows.catalog import Catalog
from backend.app.flows.compiler import PARAMS
from backend.app.flows.definition import FlowDefinition
from backend.app.flows.object_capabilities import OBJECT_CAPABILITIES
from backend.app.models import DeclaredObject, Evidence, FlowEffect, FlowRun, FlowVersion, OfficeEvent
from backend.app.services import object_actions, objects
from backend.app.services.object_actions import object_connectors
from oficios_office import arrive, oficio_pdf, reading_office
from test_objects import ONTOLOGY, Office

CATALOG = Catalog(capabilities=OBJECT_CAPABILITIES, ontology=ONTOLOGY)


def _flow(node: dict, inputs: dict | None = None) -> FlowDefinition:
    return FlowDefinition.model_validate({
        "id": "objects", "version": 1, "title": "Objects", "inputs": inputs or {}, "start": "act", "nodes": {
            "act": node | {"type": "connector.call", "routes": {"ok": "done", "unknown": "done", "denied": "done"}},
            "done": {"type": "conclusion", "outcome": "done"}}})


def _problems(node: dict, inputs: dict | None = None) -> list[tuple[str, str]]:
    return [(p.rule, p.detail) for p in rules.validate(_flow(node, inputs), CATALOG, {"andar42", "google_workspace"})]


def test_signature_create_requires_the_required_attributes_only():
    signature = CATALOG.signature("object.create", {"type": "invoice"})

    assert signature.inputs["supplier"] == "ref<supplier>" and signature.outputs == {"object": "ref<invoice>"}
    assert signature.optional == {"due_on"}
    problems = _problems({"capability": "object.create", "params": {"type": "invoice"},
                          "inputs": {"number": "inputs.number"}}, {"number": "text"})
    assert ("missing_reference", "input amount is not given") in problems
    assert ("missing_reference", "input due_on is not given") not in problems


def test_signature_entry_extract_gives_each_readable_attribute():
    signature = CATALOG.signature("entry.extract", {"type": "invoice"})

    assert signature.inputs == {"entry": "ref<entry>"}
    assert signature.outputs["amount"] == "money" and signature.outputs["outcome"] == "text"
    assert "supplier" not in signature.outputs  # a reference is not read from a message


@pytest.mark.parametrize("node, detail", [
    ({"capability": "object.create", "params": {"type": "employee"}}, "'employee' is not a declared type"),
    ({"capability": "object.create", "params": {}}, "object.create takes the parameters ['type']"),
    ({"capability": "object.transition", "params": {"type": "invoice", "state": "lost"}, "inputs": {}},
     "a invoice has no state 'lost'"),
    ({"capability": "object.link", "params": {"link": "nothing"}}, "'nothing' is not a declared link"),
    ({"capability": "object.find", "params": {"type": "audit_note"}}, "a audit_note has no identifier to find it by"),
])
def test_validate_parametrized_call_naming_nothing_is_refused(node, detail):
    assert (rules.MISSING_REFERENCE, detail) in _problems(node)


def test_validate_link_takes_typed_object_and_target():
    problems = _problems({"capability": "object.link", "params": {"link": "invoice_entry"},
                          "inputs": {"object": "inputs.invoice", "target": "inputs.case"}},
                         {"invoice": "ref<invoice>", "case": "ref<case>"})

    assert problems == [(rules.INCOMPATIBLE_TYPES, "input target takes ref<entry>, inputs.case is ref<case>")]


# ── Connectors on a run ─────────────────────────────────────────────────────


@pytest.fixture
def run(pg_engine, make_member, ontology):
    """An office (`test_objects.Office`) with a run on its entry, and a function that writes a call's intent."""
    office = Office(pg_engine, make_member)
    with office.db() as db:
        version = FlowVersion(tenant_id=office.tenant, project_id=office.project, flow_key="objects", version=1,
                              title="Objects", definition={}, digest="0" * 64)
        db.add(version)
        db.flush()
        flow_run = FlowRun(tenant_id=office.tenant, project_id=office.project, flow_version_id=version.id,
                           inputs={"inputs.entry": str(office.entry)})
        db.add(flow_run)
        db.flush()
        office.run = flow_run.id
        db.commit()
    count = iter(range(1, 1000))

    def intend(capability: str) -> str:
        visit = next(count)
        key = f"t{office.tenant}-r{office.run}-act-v{visit}"
        with office.db() as db:
            db.add(FlowEffect(tenant_id=office.tenant, run_id=office.run, node="act", visit=visit, capability=capability,
                              idempotency_key=key, receipt={}))
            db.commit()
        return key

    office.intend = intend
    return office


@pytest.fixture
def ontology(monkeypatch):
    from backend.app.services import object_view

    for module in (objects, object_view, object_actions):
        monkeypatch.setattr(module, "template_ontology", lambda key: ONTOLOGY)
    return ONTOLOGY




@pytest.mark.postgres
def test_object_actions_create_find_transition_link_on_the_run_case(run, pg_engine):
    connectors = object_connectors(pg_engine)
    supplier = connectors["object.create"].execute(run.tenant, run.intend("object.create"), {
        PARAMS: {"type": "supplier"}, "tax_id": "12345678000199", "name": "Alfa"})
    invoice = connectors["object.create"].execute(run.tenant, run.intend("object.create"), {
        PARAMS: {"type": "invoice"}, "number": "NF-1", "supplier": supplier.outputs["object"], "amount": "10.00"})
    found = connectors["object.find"].execute(run.tenant, run.intend("object.find"),
                                              {PARAMS: {"type": "supplier"}, "identifier": "12345678000199"})
    moved = connectors["object.transition"].execute(run.tenant, run.intend("object.transition"), {
        PARAMS: {"type": "invoice", "state": "approved"}, "object": invoice.outputs["object"]})
    linked = connectors["object.link"].execute(run.tenant, run.intend("object.link"), {
        PARAMS: {"link": "invoice_entry"}, "object": invoice.outputs["object"], "target": str(run.entry)})
    skipped = connectors["object.transition"].execute(run.tenant, run.intend("object.transition"), {
        PARAMS: {"type": "invoice", "state": "received"}, "object": invoice.outputs["object"]})

    assert [r.outcome for r in (supplier, invoice, found, moved, linked)] == ["ok"] * 5
    assert found.outputs == {"found": True, "object": supplier.outputs["object"]}
    assert skipped.outcome == "denied"  # approved -> received is not a declared move
    with run.db() as db:
        stored = db.get(DeclaredObject, int(invoice.outputs["object"]))
        assert (stored.case_id, stored.state, stored.run_id) == (run.case, "approved", run.run)
        assert db.get(DeclaredObject, int(supplier.outputs["object"])).case_id is None  # a project-level type


@pytest.mark.postgres
def test_object_actions_wrong_attributes_denied_and_nothing_written(run, pg_engine):
    result = object_connectors(pg_engine)["object.create"].execute(
        run.tenant, run.intend("object.create"), {PARAMS: {"type": "invoice"}, "number": "NF-1", "supplier": "999999",
                                                  "amount": "10.00"})

    assert result.outcome == "denied"
    with run.db() as db:
        assert db.scalars(select(DeclaredObject).where(DeclaredObject.project_id == run.project)).all() == []


# ── The ofícios flow: the reading proposes an `oficio` ──────────────────────


@pytest.mark.postgres
def test_oficio_reading_proposes_an_oficio_with_evidence(pg_engine, make_member, memory_secrets, service_account_key,
                                                         flow_checkpointer):
    """About 1 s: the run goes from arrival to the deadline confirmation."""
    office = reading_office(pg_engine, make_member, service_account_key, flow_checkpointer)
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")

    with office.db() as db:
        oficio = db.scalars(select(DeclaredObject).where(DeclaredObject.type_key == "oficio")).one()
        revision = objects.current(db, oficio)
        evidence = db.get(Evidence, revision.evidence["reference"])
        event = db.scalars(select(OfficeEvent).where(OfficeEvent.node == "extract")).one()

    assert (revision.basis, revision.derived_from_kind) == ("proposed", "extraction")
    assert revision.attributes["reference"] == evidence.value and evidence.located
    assert (event.object_type, event.object_id, event.details["type"], event.term_key) == (
        "object", str(oficio.id), "oficio", "oficio")
