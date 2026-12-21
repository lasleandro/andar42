"""The deadline subflow of the ofícios flow (roadmap FC5 step 3; H04, H05): suggested from the ofício, confirmed by a
person, revised by a later message without losing the earlier value, and set by hand when the document is unreadable.

1 to 3 s each: the runs go through the whole graph with the Postgres checkpointer, which is the behaviour."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app.models import Alert, Deadline, FlowEffect
from backend.app.services.calendar import Term, business_days_before, due_at, policy_of
from oficios_office import TEMPLATE, Office, arrive, oficio_pdf, reading_office

pytestmark = pytest.mark.postgres
POLICY = policy_of(TEMPLATE["deadlines"], [])


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return reading_office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _deadlines(office: Office, status: str) -> dict[str, Deadline]:
    with office.db() as db:
        return {d.kind: d for d in db.scalars(select(Deadline).where(Deadline.status == status))}


def test_deadlines_are_suggested_confirmed_by_a_person_and_revised_keeping_the_previous_value(office):
    received = datetime.now(timezone.utc) - timedelta(hours=1)
    arrive(office, oficio_pdf("10 dias úteis"), received)
    office.decide_all("conflict", "cleared")

    filing = due_at(received, Term(10, "business_days", False), POLICY)
    proposed = _deadlines(office, "proposed")
    assert {k: d.due_at for k, d in proposed.items()} == {
        "protocolo": filing, "cliente": business_days_before(filing, 4, POLICY),
        "interno": business_days_before(filing, 2, POLICY)}
    assert proposed["protocolo"].basis["term"] == "10 dias úteis" and _deadlines(office, "active") == {}

    assert office.decide_all("confirm_deadlines", "confirmed") == 1
    first = _deadlines(office, "active")
    assert set(first) == {"protocolo", "cliente", "interno"} and first["protocolo"].confirmed_by == office.user
    scheduled = office.count(Alert, Alert.status == "scheduled", Alert.recipient_user_id == office.user)
    assert scheduled >= 3  # at least one milestone per kind, to the controladoria

    arrive(office, oficio_pdf("5 dias úteis"), received + timedelta(minutes=30))  # a later ofício about the same process
    assert office.decide_all("confirm_deadlines", "confirmed") == 1
    active, superseded = _deadlines(office, "active"), _deadlines(office, "superseded")
    assert active["protocolo"].due_at == due_at(received + timedelta(minutes=30), Term(5, "business_days", False), POLICY)
    assert (active["protocolo"].revision, active["protocolo"].previous_id) == (2, first["protocolo"].id)
    assert superseded["protocolo"].due_at == filing
    assert office.count(Alert, Alert.status == "cancelled") == scheduled  # the first revision's alerts
    assert office.count(Alert, Alert.status == "scheduled", Alert.deadline_id.in_([d.id for d in active.values()])) >= 3


def test_unreadable_oficio_is_dated_by_a_person_before_anything_is_active(office, api_client):
    """H04: no text to read, nothing proposed; a confirmation without dates is refused by the flow."""
    arrive(office, b"%PDF scanned image only", datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    assert {d.due_at for d in _deadlines(office, "proposed").values()} == {None}

    office.decide_all("confirm_deadlines", "confirmed")  # nothing set yet: the task comes back
    [task] = office.open_tasks("confirm_deadlines")
    assert task.visit == 2 and _deadlines(office, "active") == {}

    filing = datetime(2027, 1, 20, 23, 59, tzinfo=timezone.utc)
    answer = api_client.put(f"/api/v1/tasks/{task.id}/deadlines", headers=office.headers, json={"deadlines": [
        {"kind": "protocolo", "due_at": filing.isoformat()}, {"kind": "cliente", "due_at": "2027-01-14T23:59:00Z"},
        {"kind": "interno", "not_applicable_reason": "Resposta preparada pelo próprio cliente."}]})
    assert answer.status_code == 200
    assert {d["kind"]: d["due_at"] for d in answer.json()["data"]["deadlines"]}["protocolo"] == filing.isoformat()
    office.decide_all("confirm_deadlines", "confirmed")

    assert _deadlines(office, "active")["protocolo"].due_at == filing
    assert _deadlines(office, "not_applicable")["interno"].reason == "Resposta preparada pelo próprio cliente."


def test_oficio_arriving_at_the_limit_is_flagged(office):
    """H05: a 24-hour term leaves less than the policy's urgent window."""
    arrive(office, oficio_pdf("24 horas"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    with office.db() as db:
        receipt = db.scalar(select(FlowEffect.receipt).where(FlowEffect.capability == "deadline.suggest"))
    assert receipt["outputs"]["status"] == "at_limit"
    assert len(office.open_tasks("confirm_deadlines")) == 1
    assert office.count(Alert, Alert.kind == "urgent") == 1  # to the one controladoria holder, before the confirmation
