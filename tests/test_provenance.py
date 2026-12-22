"""A case's provenance as W3C PROV in JSON-LD (roadmap ON6), on the synthetic ofícios office."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app.models import AuditEvent, DeclaredObject, NodeActivation, ObjectRevision
from oficios_office import arrive, oficio_pdf, reading_office

pytestmark = pytest.mark.postgres


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    """About 1 s: the run goes from arrival to the deadline confirmation."""
    office = reading_office(pg_engine, make_member, service_account_key, flow_checkpointer)
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    with office.db() as db:
        office.oficio = db.scalars(select(DeclaredObject).where(DeclaredObject.type_key == "oficio")).one()
        office.revision = db.scalars(select(ObjectRevision).where(ObjectRevision.object_id == office.oficio.id)).one()
        office.activations = list(db.scalars(select(NodeActivation.id)))
    return office


def _by_id(document: dict) -> dict[str, dict]:
    return {node["@id"]: node for node in document["@graph"]}


def test_provenance_lists_each_activation_once_and_revision_points_to_its_extraction(api_client, office):
    response = api_client.get(f"/api/v1/cases/{office.oficio.case_id}/provenance", headers=office.headers)

    assert response.status_code == 200 and response.headers["content-type"].startswith("application/ld+json")
    document = response.json()
    nodes = _by_id(document)
    activations = Counter(node["@id"] for node in document["@graph"] if node["@id"].startswith("a42:activation/"))
    assert sorted(activations) == sorted(f"a42:activation/{i}" for i in office.activations)
    assert set(activations.values()) == {1}
    revision = nodes[f"a42:revision/{office.revision.id}"]
    extraction = f"a42:extraction/{office.revision.derived_from_id}"
    assert revision["prov:wasDerivedFrom"] == {"@id": extraction} and extraction in nodes
    assert "a42:attributes" not in revision  # ids and digests only by default
    with office.db() as db:
        assert db.scalars(select(AuditEvent).where(AuditEvent.action == "case.provenance_exported")).all() == []


def test_provenance_with_values_carries_attributes_and_is_recorded(api_client, office):
    response = api_client.get(f"/api/v1/cases/{office.oficio.case_id}/provenance?include=values", headers=office.headers)

    revision = _by_id(response.json())[f"a42:revision/{office.revision.id}"]
    assert revision["a42:attributes"] == office.revision.attributes
    with office.db() as db:
        [export] = db.scalars(select(AuditEvent).where(AuditEvent.action == "case.provenance_exported")).all()
    assert (export.actor_user_id, export.case_id) == (office.user, office.oficio.case_id)


def test_provenance_person_without_access_not_found(api_client, office, make_member):
    _, _, outsider = make_member((), tenant_id=office.tenant)

    response = api_client.get(f"/api/v1/cases/{office.oficio.case_id}/provenance", headers=outsider)

    assert response.status_code == 404
