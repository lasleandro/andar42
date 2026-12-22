"""Objects of declared types (roadmap ON1): storage under row-level security, append-only revisions, links with
cardinality, evidence that follows a value, and the case page's read. Real database."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from backend.app import error_codes
from backend.app.core.database import set_tenant_context
from backend.app.models import Case, DeclaredObject, Entry, Evidence, Extraction, ObjectRevision, Project
from backend.app.ontology.declaration import parse_ontology
from backend.app.services import object_view, objects
from backend.app.services.office_events import SYSTEM, member
from backend.app.services.objects import ObjectRefused

pytestmark = pytest.mark.postgres

ONTOLOGY = parse_ontology("""
types:
  invoice:
    container: case
    identifier: number
    attributes:
      number: {range: text, required: true}
      supplier: {range: ref<supplier>, required: true}
      amount: {range: money, required: true}
      due_on: {range: date}
    states: [received, approved, paid]
    initial: received
    transitions: {received: [approved], approved: [paid]}
  supplier:
    container: project
    identifier: tax_id
    attributes:
      tax_id: {range: text, required: true}
      name: {range: text, required: true}
  audit_note:
    container: case
    restricted_to: [auditor]
    attributes:
      note: {range: text, required: true}
links:
  invoice_entry: {from: invoice, to: entry, cardinality: one_to_one}
  invoice_documents: {from: invoice, to: document, cardinality: many_to_many}
""")


@pytest.fixture
def ontology(monkeypatch):
    for module in (objects, object_view):
        monkeypatch.setattr(module, "template_ontology", lambda key: ONTOLOGY)
    return ONTOLOGY


class Office:
    """A tenant with a project and one case."""

    def __init__(self, pg_engine, make_member, roles=("tenant_admin",)):
        self.tenant, self.user, self.headers = make_member(roles)
        self.sessions = sessionmaker(bind=pg_engine)
        with self.db() as db:
            project = Project(tenant_id=self.tenant, project_key="p", name="P", template_key="oficios", template_version="1")
            db.add(project)
            db.flush()
            case = Case(tenant_id=self.tenant, project_id=project.id, code=f"C-{uuid.uuid4().hex[:6]}", title="c",
                        status="open")
            db.add(case)
            db.flush()
            entry = Entry(tenant_id=self.tenant, project_id=project.id, source="sheet", source_key=uuid.uuid4().hex,
                          case_id=case.id, status="started", received_at=datetime.now(timezone.utc))
            db.add(entry)
            db.flush()
            self.project, self.case, self.entry = project.id, case.id, entry.id
            db.commit()

    def db(self):
        db = self.sessions()
        set_tenant_context(db, self.tenant)
        return db

    def commit(self, db):
        """Commit, and bind the next transaction to the tenant again (the setting is local to a transaction)."""
        db.commit()
        set_tenant_context(db, self.tenant)

    def supplier(self, db, tax_id="12345678000199"):
        return objects.create(db, tenant_id=self.tenant, project_id=self.project, type_key="supplier",
                              attributes={"tax_id": tax_id, "name": "Alfa"}, actor=SYSTEM)

    def invoice(self, db, number="NF-1", **extra):
        supplier = self.supplier(db, tax_id=uuid.uuid4().hex[:14])
        return objects.create(db, tenant_id=self.tenant, project_id=self.project, type_key="invoice",
                              case_id=self.case, actor=SYSTEM,
                              attributes={"number": number, "supplier": str(supplier.id), "amount": "100.00"} | extra)


@pytest.fixture
def office(pg_engine, make_member, ontology):
    return Office(pg_engine, make_member)


def test_objects_create_first_revision_and_initial_state(office):
    with office.db() as db:
        invoice = office.invoice(db)
        office.commit(db)
        revision = objects.current(db, invoice)

    assert (invoice.state, invoice.identifier, revision.number, revision.basis) == ("received", "NF-1", 1, "declared")
    assert revision.attributes["amount"] == "100.00"


@pytest.mark.parametrize("attributes, case, problem", [
    ({"number": "1", "supplier": "999999999", "amount": "1"}, True, "supplier points to nothing of its type"),
    ({"number": "1", "amount": "1"}, True, "supplier is not valid"),
    ({"number": "1", "supplier": "1", "amount": "1.234"}, True, "amount is not valid"),
    ({"tax_id": "1", "name": "x"}, False, None),
])
def test_objects_create_wrong_attributes_refused(office, attributes, case, problem):
    with office.db() as db:
        type_key = "invoice" if "number" in attributes else "supplier"
        if problem is None:  # a project-level type given a case
            with pytest.raises(ObjectRefused):
                objects.create(db, tenant_id=office.tenant, project_id=office.project, type_key=type_key,
                               case_id=office.case, attributes=attributes, actor=SYSTEM)
            return
        with pytest.raises(ObjectRefused) as refused:
            objects.create(db, tenant_id=office.tenant, project_id=office.project, type_key=type_key,
                           case_id=office.case if case else None, attributes=attributes, actor=SYSTEM)
    assert refused.value.code == error_codes.OBJECT_INVALID and problem in refused.value.problems


def test_objects_same_identifier_conflicts(office):
    with office.db() as db:
        office.supplier(db, "11111111000111")
        with pytest.raises(ObjectRefused) as refused:
            office.supplier(db, "11111111000111")
    assert refused.value.code == error_codes.OBJECT_CONFLICT


def test_objects_revise_keeps_previous_and_derivation(office):
    with office.db() as db:
        invoice = office.invoice(db)
        first = objects.current(db, invoice)
        second = objects.revise(db, invoice, {"amount": "250.50"}, actor=member(office.user), basis="confirmed")
        office.commit(db)
        rows = db.scalars(select(ObjectRevision).where(ObjectRevision.object_id == invoice.id)
                          .order_by(ObjectRevision.number)).all()

    assert [r.attributes["amount"] for r in rows] == ["100.00", "250.50"]
    assert (second.derived_from_kind, second.derived_from_id, second.basis) == ("revision", first.id, "confirmed")


def test_objects_revision_cannot_be_updated_by_application_role(office):
    with office.db() as db:
        invoice = office.invoice(db)
        office.commit(db)
        with pytest.raises(DBAPIError):
            db.execute(text("UPDATE object_revisions SET basis = 'confirmed' WHERE object_id = :id"), {"id": invoice.id})


def test_objects_other_tenant_sees_nothing(pg_engine, make_member, ontology):
    first, second = Office(pg_engine, make_member), Office(pg_engine, make_member)
    with first.db() as db:
        first.invoice(db)
        db.commit()
    with second.db() as db:
        assert db.scalars(select(DeclaredObject).where(DeclaredObject.project_id == first.project)).all() == []


def test_objects_transition_follows_declared_moves(office):
    with office.db() as db:
        invoice = office.invoice(db)
        with pytest.raises(ObjectRefused):
            objects.transition(db, invoice, "paid", actor=SYSTEM)
        objects.transition(db, invoice, "approved", actor=SYSTEM)
        objects.transition(db, invoice, "paid", actor=SYSTEM)
    assert invoice.state == "paid"


def test_objects_link_cardinality_and_target_type(office):
    with office.db() as db:
        invoice, other = office.invoice(db, "NF-1"), office.invoice(db, "NF-2")
        first = objects.link(db, invoice, "invoice_entry", "entry", office.entry, actor=SYSTEM)
        assert objects.link(db, invoice, "invoice_entry", "entry", office.entry, actor=SYSTEM).id == first.id
        with pytest.raises(ObjectRefused) as one_per_target:
            objects.link(db, other, "invoice_entry", "entry", office.entry, actor=SYSTEM)
        with pytest.raises(ObjectRefused) as wrong_kind:
            objects.link(db, other, "invoice_entry", "case", office.case, actor=SYSTEM)
        objects.unlink(db, first, actor=SYSTEM)
        assert objects.link(db, other, "invoice_entry", "entry", office.entry, actor=SYSTEM).from_object_id == other.id

    assert one_per_target.value.code == error_codes.OBJECT_CONFLICT
    assert wrong_kind.value.code == error_codes.OBJECT_INVALID


def test_objects_link_two_sessions_at_once_one_wins(office):
    """Two sessions link different invoices to the same entry by a one-to-one link: the target lock lets one in."""
    with office.db() as db:
        ids = [office.invoice(db, f"NF-{n}").id for n in (1, 2)]
        db.commit()
    results: list[str] = []
    barrier = threading.Barrier(2)

    def attempt(object_id):
        with office.db() as db:
            barrier.wait()
            try:
                objects.link(db, db.get(DeclaredObject, object_id), "invoice_entry", "entry", office.entry, actor=SYSTEM)
                db.commit()
                results.append("linked")
            except ObjectRefused:
                results.append("refused")

    threads = [threading.Thread(target=attempt, args=(object_id,)) for object_id in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == ["linked", "refused"]


def _evidence(db, office) -> int:
    extraction = Extraction(tenant_id=office.tenant, case_id=office.case, outcome="complete")
    db.add(extraction)
    db.flush()
    row = Evidence(tenant_id=office.tenant, extraction_id=extraction.id, field="amount", value="100.00",
                   located=True, page=1, excerpt="Valor: 100.00")
    db.add(row)
    db.flush()
    return row.id


def test_objects_confirmed_value_keeps_the_evidence_the_reviewer_saw(office):
    with office.db() as db:
        evidence_id = _evidence(db, office)
        supplier = office.supplier(db)
        invoice = objects.create(db, tenant_id=office.tenant, project_id=office.project, type_key="invoice",
                                 case_id=office.case, actor=SYSTEM, basis="proposed",
                                 attributes={"number": "NF-9", "supplier": str(supplier.id), "amount": "100.00"},
                                 evidence={"amount": evidence_id}, derived_from=("extraction", 1))
        confirmed = objects.revise(db, invoice, {"number": "NF-9A"}, actor=member(office.user), basis="confirmed")
    assert confirmed.evidence == {"amount": evidence_id}


def test_case_objects_endpoint_values_evidence_and_restricted_types(api_client, pg_engine, make_member, ontology):
    office = Office(pg_engine, make_member)
    with office.db() as db:
        evidence_id = _evidence(db, office)
        supplier = office.supplier(db)
        invoice = objects.create(db, tenant_id=office.tenant, project_id=office.project, type_key="invoice",
                                 case_id=office.case, actor=SYSTEM, basis="proposed", evidence={"amount": evidence_id},
                                 attributes={"number": "NF-1", "supplier": str(supplier.id), "amount": "100.00"})
        objects.link(db, invoice, "invoice_entry", "entry", office.entry, actor=SYSTEM)
        objects.create(db, tenant_id=office.tenant, project_id=office.project, type_key="audit_note",
                       case_id=office.case, attributes={"note": "x"}, actor=SYSTEM)
        db.commit()
    _, _, viewer = make_member((), tenant_id=office.tenant)

    admin = api_client.get(f"/api/v1/cases/{office.case}/objects?locale=en-US", headers=office.headers)
    outsider = api_client.get(f"/api/v1/cases/{office.case}/objects", headers=viewer)

    assert admin.status_code == 200
    body = admin.json()["data"]
    assert [o["type"] for o in body] == ["audit_note", "invoice"]
    amount = next(a for a in body[1]["attributes"] if a["name"] == "amount")
    assert amount["evidence"]["excerpt"] == "Valor: 100.00"
    assert body[1]["links"][0]["to_id"] == office.entry
    assert outsider.status_code == 404


def test_visible_types_restricted_type_hidden_without_its_role(pg_engine, make_member, ontology):
    office = Office(pg_engine, make_member)
    with office.db() as db:
        project = db.get(Project, office.project)
        from backend.app.core.access import Principal
        from backend.app.models import AccessGrant, TenantMembership
        _, user, _ = make_member((), tenant_id=office.tenant)
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user))
        plain = Principal(user, office.tenant, membership, 0, frozenset())
        assert object_view.visible_types(db, plain, project) == {"invoice", "supplier"}
        db.add(AccessGrant(tenant_id=office.tenant, membership_id=membership, role="auditor", project_id=project.id))
        db.flush()
        assert "audit_note" in object_view.visible_types(db, plain, project)
