"""Review of a proposed object in a task (roadmap ON3 step 4): the task shows each value beside its evidence, a value
with no evidence is a doubt, and a correction writes a `confirmed` revision derived from the proposed one. Real
database."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app import error_codes
from backend.app.flows.catalog import Catalog
from backend.app.flows.definition import FlowDefinition
from backend.app.flows.object_capabilities import OBJECT_CAPABILITIES
from backend.app.models import AccessGrant, Evidence, Extraction, FlowRun, FlowTask, FlowVersion, ObjectRevision, TenantMembership
from backend.app.services import object_review, object_view, objects
from backend.app.services.office_events import SYSTEM
from test_objects import ONTOLOGY, Office

FLOW = {
    "id": "review", "version": 1, "title": "Review", "start": "make",
    "inputs": {"case": "ref<case>", "number": "text", "supplier": "ref<supplier>", "amount": "money"},
    "nodes": {
        "make": {"type": "connector.call", "capability": "object.create", "params": {"type": "invoice"},
                 "inputs": {"number": "inputs.number", "supplier": "inputs.supplier", "amount": "inputs.amount"},
                 "routes": {"ok": "check", "unknown": "end", "denied": "end"}},
        "check": {"type": "human.task", "role": "reviewer", "decisions": ["done"], "routes": {"done": "end"},
                  "due": "P1D", "bind": ["make.object", "inputs.case"]},
        "end": {"type": "conclusion", "outcome": "done"},
    },
}


@pytest.mark.parametrize("ref, expected", [
    ("make.object", "ref<invoice>"), ("inputs.case", "ref<case>"), ("inputs.nothing", None), ("gone.object", None),
])
def test_value_type_bound_ref_typed_from_the_flow(ref, expected):
    catalog = Catalog(capabilities=OBJECT_CAPABILITIES, ontology=ONTOLOGY)
    assert object_review._value_type(FlowDefinition.model_validate(FLOW), catalog, ref) == expected


@pytest.fixture
def review(pg_engine, make_member, monkeypatch):
    """An office with a proposed invoice (the amount backed by evidence, no due date) and an open task binding it."""
    for module in (objects, object_view, object_review):
        monkeypatch.setattr(module, "template_ontology", lambda key: ONTOLOGY)
    office = Office(pg_engine, make_member, roles=())
    with office.db() as db:
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == office.user))
        db.add(AccessGrant(tenant_id=office.tenant, membership_id=membership, role="operator",
                           function_key="reviewer", project_id=office.project))
        extraction = Extraction(tenant_id=office.tenant, case_id=office.case, outcome="complete")
        db.add(extraction)
        db.flush()
        evidence = Evidence(tenant_id=office.tenant, extraction_id=extraction.id, field="amount", value="100.00",
                            located=True, page=1, excerpt="Valor: 100.00")
        db.add(evidence)
        db.flush()
        supplier = office.supplier(db)
        invoice = objects.create(db, tenant_id=office.tenant, project_id=office.project, type_key="invoice",
                                 case_id=office.case, actor=SYSTEM, basis="proposed", evidence={"amount": evidence.id},
                                 attributes={"number": "NF-1", "supplier": str(supplier.id), "amount": "100.00"},
                                 derived_from=("extraction", extraction.id))
        version = FlowVersion(tenant_id=office.tenant, project_id=office.project, flow_key="review", version=1,
                              title="Review", definition=FLOW, digest="0" * 64)
        db.add(version)
        db.flush()
        run = FlowRun(tenant_id=office.tenant, project_id=office.project, flow_version_id=version.id, inputs={})
        db.add(run)
        db.flush()
        task = FlowTask(tenant_id=office.tenant, run_id=run.id, node="check", visit=1, title="Check", role="reviewer",
                        decisions=["done"], bound={"make.object": str(invoice.id), "inputs.case": str(office.case)},
                        bound_digest="0" * 64, due_at=datetime.now(timezone.utc) + timedelta(days=1))
        db.add(task)
        db.flush()
        office.invoice_id, office.supplier_id, office.task, office.evidence = invoice.id, supplier.id, task.id, evidence.id
        db.commit()
    return office


@pytest.mark.postgres
def test_task_objects_values_beside_evidence_and_doubts(api_client, review):
    response = api_client.get(f"/api/v1/tasks/{review.task}/objects?locale=en-US", headers=review.headers)

    assert response.status_code == 200
    [invoice] = response.json()["data"]  # the bound case is not a declared object
    assert (invoice["id"], invoice["revision"], invoice["basis"]) == (review.invoice_id, 1, "proposed")
    attributes = {a["name"]: a for a in invoice["attributes"]}
    assert attributes["amount"]["evidence"]["excerpt"] == "Valor: 100.00" and not attributes["amount"]["doubt"]
    assert attributes["number"]["doubt"] and attributes["number"]["value"] == "NF-1"
    assert attributes["due_on"]["value"] is None and attributes["due_on"]["range"] == "date"


@pytest.mark.postgres
def test_review_object_correction_writes_confirmed_revision_derived_from_proposed(api_client, review):
    response = api_client.put(f"/api/v1/tasks/{review.task}/objects/{review.invoice_id}", headers=review.headers, json={
        "revision": 1,
        "attributes": {"number": "NF-1A", "supplier": str(review.supplier_id), "amount": "100.00", "due_on": "2027-01-10"}})

    assert response.status_code == 200 and response.json()["data"]["revision"] == 2
    with review.db() as db:
        proposed, confirmed = db.scalars(select(ObjectRevision).where(ObjectRevision.object_id == review.invoice_id)
                                         .order_by(ObjectRevision.number)).all()
    assert (confirmed.basis, confirmed.derived_from_kind, confirmed.derived_from_id) == ("confirmed", "revision", proposed.id)
    assert confirmed.attributes["number"] == "NF-1A" and confirmed.attributes["due_on"] == "2027-01-10"
    assert confirmed.evidence == {"amount": review.evidence}  # the unchanged value keeps its evidence
    assert confirmed.actor_user_id == review.user


@pytest.mark.parametrize("body, status, code", [
    ({"revision": 7, "attributes": {"number": "NF-1"}}, 409, error_codes.OBJECT_CONFLICT),
    ({"revision": 1, "attributes": {"number": "NF-1", "amount": "1.234"}}, 400, error_codes.OBJECT_INVALID),
])
@pytest.mark.postgres
def test_review_object_stale_or_invalid_refused_and_nothing_written(api_client, review, body, status, code):
    response = api_client.put(f"/api/v1/tasks/{review.task}/objects/{review.invoice_id}", headers=review.headers,
                              json=body)

    assert (response.status_code, response.json()["detail"]["code"]) == (status, code)
    with review.db() as db:
        assert db.scalars(select(ObjectRevision.number).where(ObjectRevision.object_id == review.invoice_id)).all() == [1]


@pytest.mark.postgres
def test_review_object_not_bound_or_other_person_not_found(api_client, review, make_member):
    _, _, outsider = make_member((), tenant_id=review.tenant)

    unbound = api_client.put(f"/api/v1/tasks/{review.task}/objects/{review.supplier_id}", headers=review.headers,
                             json={"revision": 1, "attributes": {}})
    hidden = api_client.get(f"/api/v1/tasks/{review.task}/objects", headers=outsider)

    assert (unbound.status_code, hidden.status_code) == (404, 404)


@pytest.mark.postgres
def test_review_object_closed_task_refused(api_client, review):
    with review.db() as db:
        task = db.get(FlowTask, review.task)
        task.status, task.decision, task.decided_by, task.decided_at = "decided", "done", review.user, datetime.now(timezone.utc)
        db.commit()

    response = api_client.put(f"/api/v1/tasks/{review.task}/objects/{review.invoice_id}", headers=review.headers,
                              json={"revision": 1, "attributes": {"number": "NF-1"}})

    assert (response.status_code, response.json()["detail"]["code"]) == (409, error_codes.TASK_NOT_OPEN)
