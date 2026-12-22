"""The proof of the ontology roadmap (ON7): "Contas a pagar", a second template made of files only, publishes with no
problem, and a synthetic invoice runs from its arrival to the payment row and the paid case, in simulation and against
the Workspace test double."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.app.flows.catalog import Catalog
from backend.app.flows.definition import FlowDefinition, parse_definition
from backend.app.flows.registry import PRODUCT_CATALOG
from backend.app.flows.validator import POLICY_UNMET, validate
from backend.app.models import Case, DeclaredObject, FlowEffect, FlowRun, FlowVersion, ObjectRevision
from backend.app.services import object_review
from backend.app.services.event_vocabulary import ontology_problems
from backend.app.services.templates import (TEMPLATES, template_flows, template_ontology, template_plan,
                                            template_policies)
from invoices_office import INVOICE, TEMPLATE, InvoicesOffice

CONNECTIONS = {"andar42", "google_workspace"}


def _template_catalog(key: str) -> tuple[Catalog, list[FlowDefinition]]:
    definitions = [parse_definition(text) for text in template_flows(key).values()]
    catalog = Catalog(capabilities=PRODUCT_CATALOG.capabilities, functions=PRODUCT_CATALOG.functions,
                      flows={(d.id, d.version): d for d in definitions}, ontology=template_ontology(key),
                      policies=template_policies(key))
    return catalog, definitions


@pytest.mark.parametrize("key", sorted(TEMPLATES))
def test_template_publishes_with_no_problem(key):
    catalog, definitions = _template_catalog(key)

    assert {d.id: [(p.rule, p.node, p.detail) for p in validate(d, catalog, CONNECTIONS)] for d in definitions} == {
        d.id: [] for d in definitions}
    assert ontology_problems(key) == []
    assert template_plan(key).intake is not None


def test_invoice_flow_without_the_second_approval_refused_by_the_policy():
    catalog, definitions = _template_catalog(TEMPLATE)
    intake = next(d for d in definitions if d.id == "invoice_intake").model_dump(mode="json", by_alias=True)
    intake["nodes"]["approve"]["routes"]["approved"] = "mark_approved"
    del intake["nodes"]["second_approval"]
    intake["nodes"]["write_payment"]["approval"] = "approve"

    problems = validate(FlowDefinition.model_validate(intake), catalog, CONNECTIONS)

    assert [(p.rule, p.node) for p in problems if p.rule == POLICY_UNMET] == [(POLICY_UNMET, "mark_approved")]


@pytest.mark.postgres
@pytest.mark.parametrize("mode", ["live", "simulation"])
def test_invoice_runs_from_arrival_to_payment_and_the_case_closes(api_client, pg_engine, make_member, memory_secrets,
                                                                  service_account_key, flow_checkpointer, mode):
    """About 2 s: two flows run to their end, through four tasks and a wait."""
    office = InvoicesOffice(pg_engine, make_member, service_account_key, flow_checkpointer, mode=mode)
    office.arrive(INVOICE)

    review = office.open_task("review")
    reviewer_headers = office.people["conferente"][1]
    [proposed] = api_client.get(f"/api/v1/tasks/{review.id}/objects?locale=en-US", headers=reviewer_headers).json()["data"]
    assert {a["name"]: a["value"] for a in proposed["attributes"]} == INVOICE
    assert not any(a["doubt"] for a in proposed["attributes"])  # each value cites the invoice
    corrected = api_client.put(f"/api/v1/tasks/{review.id}/objects/{proposed['id']}", headers=reviewer_headers,
                               json={"revision": 1, "attributes": INVOICE | {"supplier_name": "Papelaria Alfa"}})
    assert corrected.status_code == 200
    office.decide("review", "confirmed", "conferente")
    office.decide("approve", "approved", "financeiro")
    office.decide("second_approval", "approved", "diretoria")
    pay = office.open_task("pay")  # of the watch flow, whose run has the case and no entry
    on_the_way = api_client.get(f"/api/v1/tasks/{pay.id}/milestones?locale=en-US", headers=office.people["financeiro"][1])
    assert on_the_way.json()["data"] == [{"key": "approved", "label": "Approved", "reached": True},
                                         {"key": "paid", "label": "Paid", "reached": False}]
    office.decide("pay", "paid", "financeiro")

    with office.db() as db:
        invoice = db.scalars(select(DeclaredObject).where(DeclaredObject.type_key == "invoice")).one()
        supplier = db.scalars(select(DeclaredObject).where(DeclaredObject.type_key == "supplier")).one()
        write = db.scalars(select(FlowEffect).where(FlowEffect.capability == "sheet.write_object")).one()
        runs = {db.get(FlowVersion, run.flow_version_id).flow_key: run for run in db.scalars(select(FlowRun))}
        case = db.get(Case, invoice.case_id)
        bases = list(db.scalars(select(ObjectRevision.basis).where(ObjectRevision.object_id == invoice.id)
                                .order_by(ObjectRevision.number)))
    assert (invoice.state, supplier.identifier, case.status) == ("paid", INVOICE["supplier_tax_id"], "closed")
    assert bases == ["proposed", "confirmed"]
    assert write.status == "done" and write.receipt["matches_approval"] is True
    assert {key: (run.status, run.case_id) for key, run in runs.items()} == {
        "invoice_intake": ("done", case.id), "invoice_watch": ("done", case.id)}
    expected_rows = [[INVOICE["number"], INVOICE["supplier_tax_id"], "Papelaria Alfa", "7500.00", INVOICE["due_on"]]]
    assert office.payment_rows() == (expected_rows if mode == "live" else [])

    events = api_client.get(f"/api/v1/cases/{case.id}/events?locale=en-US", headers=office.people["financeiro"][1])
    created = [e for e in events.json()["data"] if e["verb"] == "created" and e["object_type"] == "object"]
    assert [e["term"] for e in created] == ["the supplier"]
    milestones = api_client.get(f"/api/v1/cases/{case.id}?locale=pt-BR", headers=office.people["financeiro"][1])
    assert milestones.json()["data"]["milestones"] == [{"key": "approved", "label": "Aprovada", "reached": True},
                                                       {"key": "paid", "label": "Paga", "reached": True}]
    assert object_review is not None
