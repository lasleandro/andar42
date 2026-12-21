"""Alerts about a case's deadlines (roadmap FC5 step 4): scheduled per milestone to the holders, sent by Chat or
e-mail with no case content, acknowledged by the person, escalated once to the substitutes when nobody took notice.

The flow side (activation schedules, a revision cancels, a filing at the limit raises an urgent alert) is in
`test_deadlines.py`."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app.alert_worker import AlertWorker
from backend.app.models import AccessGrant, Alert, Case, Deadline, GoogleIdentity, Party, TenantMembership
from backend.app.services import alerts
from oficios_office import SAMPLES, SETTINGS, TEMPLATE, Office

pytestmark = pytest.mark.postgres
NOW = datetime(2027, 3, 1, 12, 0, tzinfo=timezone.utc)


class FakeChat:
    def __init__(self, installed: set[str]):
        self.installed = installed
        self.cards: list[tuple[str, object]] = []

    def send_card(self, google_user_id, card):
        if google_user_id not in self.installed:
            return False
        self.cards.append((google_user_id, card))
        return True


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _grant(office: Office, make_member, role: str) -> tuple[int, dict]:
    """A new member of the office holding `role` on its project."""
    _, user, headers = make_member((), tenant_id=office.tenant)
    with office.db() as db:
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user))
        db.add(AccessGrant(tenant_id=office.tenant, membership_id=membership, role=role, project_id=office.project))
        db.commit()
    return user, headers


def _case_with_deadline(office: Office, due: datetime) -> int:
    case_id = office.existing_case("maria_civel")
    with office.db() as db:
        db.add(Deadline(tenant_id=office.tenant, case_id=case_id, kind="protocolo", due_at=due, status="active",
                        revision=1, basis={}))
        alerts.schedule(db, db.get(Case, case_id), TEMPLATE, NOW)
        db.commit()
    return case_id


def _alerts(office: Office, *where) -> list[Alert]:
    with office.db() as db:
        return list(db.scalars(select(Alert).where(*where).order_by(Alert.id)))


def _worker(office: Office, chat: FakeChat) -> AlertWorker:
    return AlertWorker(office.installed.sessions.kw['bind'], SETTINGS, chat_for=lambda key: chat,
                       workspace_for=lambda key, mailbox: office.workspace, tenant_id=office.tenant)


def _send_due(office: Office, chat: FakeChat) -> None:
    with office.db() as db:  # what is scheduled is due now
        for alert in db.scalars(select(Alert).where(Alert.status == "scheduled")):
            alert.send_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    _worker(office, chat).tick()


def test_schedule_milestones_folds_past_ones_into_one_alert_now():
    due = NOW + timedelta(hours=30)
    assert alerts._milestones(due, [48, 4], NOW) == [NOW, due - timedelta(hours=4)]
    assert alerts._milestones(due, [24, 4], NOW) == [due - timedelta(hours=24), due - timedelta(hours=4)]
    assert alerts._milestones(NOW + timedelta(hours=1), [48, 4], NOW) == [NOW]


def test_alert_goes_by_chat_or_email_and_carries_no_case_content(office):
    case_id = _case_with_deadline(office, NOW + timedelta(days=5))
    with office.db() as db:
        db.add(GoogleIdentity(user_id=office.user, subject="g-holder", email="holder@a.test"))
        db.commit()
    assert {(a.recipient_user_id, a.send_at) for a in _alerts(office)} == {
        (office.user, NOW + timedelta(days=5) - timedelta(hours=h)) for h in (48, 4)}

    chat = FakeChat(installed=set())  # the app is not installed for the person: e-mail
    _send_due(office, chat)
    [(mailbox, mail)] = office.workspace.sent[:1]
    assert mailbox == office.installed.mailboxes[0] and mail.to == (f"{_email(office, office.user)}",)
    assert mail.subject == "Prazo protocolo do caso OF-2025-maria_civel" and f"/cases/{case_id}" in mail.text

    chat.installed.add("g-holder")
    _send_due(office, chat)  # nothing left to send: the chat card is for the next alert
    with office.db() as db:
        db.add(Alert(tenant_id=office.tenant, case_id=case_id, kind="urgent", subject_key="at_limit",
                     due_at=NOW, recipient_user_id=office.user, send_at=NOW))
        db.commit()
    _send_due(office, chat)
    [(google_id, card)] = chat.cards
    assert google_id == "g-holder" and card.title == "Caso OF-2025-maria_civel chegou no limite do prazo"
    assert {a.channel for a in _alerts(office, Alert.status == "delivered")} == {"email", "chat"}

    sample = SAMPLES["cases"]["maria_civel"]
    with office.db() as db:
        party = db.scalar(select(Party.name).where(Party.case_id == case_id))
    said = " ".join([m.subject + m.text for _, m in office.workspace.sent] + [c.title + " ".join(c.lines) for _, c in chat.cards])
    for private in (party, sample["party_document"], sample["reference"]):
        assert private not in said


def _email(office: Office, user_id: int) -> str:
    from backend.app.models import User

    with office.db() as db:
        return db.scalar(select(User.email).where(User.id == user_id))


def test_unacknowledged_alert_escalates_once_to_the_substitutes(office, make_member):
    substitute, _ = _grant(office, make_member, "project_admin")
    _case_with_deadline(office, NOW + timedelta(days=5))
    _send_due(office, FakeChat(set()))
    [first, second] = _alerts(office, Alert.recipient_user_id == office.user)
    late = first.delivered_at + timedelta(minutes=TEMPLATE["alerts"]["ack_within_minutes"]["milestone"] + 1)

    with office.db() as db:
        assert alerts.escalate_due(db, late) == 2
        db.commit()
    with office.db() as db:
        assert alerts.escalate_due(db, late + timedelta(days=1)) == 0  # once
        db.commit()
    escalations = _alerts(office, Alert.escalation_of.is_not(None))
    assert [a.recipient_user_id for a in escalations] == [substitute]  # one alert, not one per escalated row
    assert {a.status for a in _alerts(office, Alert.recipient_user_id == office.user)} == {"escalated"}

    _send_due(office, FakeChat(set()))
    with office.db() as db:
        assert alerts.escalate_due(db, late + timedelta(days=2)) == 0  # escalation alerts never escalate
        db.commit()


def test_alert_acknowledged_in_time_does_not_escalate(office, make_member, api_client):
    _grant(office, make_member, "project_admin")
    other, other_headers = _grant(office, make_member, "auditor")
    _case_with_deadline(office, NOW + timedelta(days=5))
    _send_due(office, FakeChat(set()))
    mine = api_client.get("/api/v1/alerts", headers=office.headers).json()["data"]
    assert [a["title"] for a in mine] == ["Prazo protocolo do caso OF-2025-maria_civel"] * 2

    assert api_client.post(f"/api/v1/alerts/{mine[0]['id']}/acknowledgements", headers=other_headers).status_code == 404
    answer = api_client.post(f"/api/v1/alerts/{mine[0]['id']}/acknowledgements", headers=office.headers)
    assert answer.status_code == 200 and answer.json()["data"]["status"] == "acknowledged"
    again = api_client.post(f"/api/v1/alerts/{mine[0]['id']}/acknowledgements", headers=office.headers)
    assert again.json()["data"]["acknowledged_at"] == answer.json()["data"]["acknowledged_at"]

    [acknowledged] = _alerts(office, Alert.status == "acknowledged")
    with office.db() as db:
        late = acknowledged.delivered_at + timedelta(days=1)
        assert alerts.escalate_due(db, late) == 0  # the notice covers the other milestone, delivered with it
        db.commit()
    assert _alerts(office, Alert.escalation_of.is_not(None)) == []
    assert [a["id"] for a in api_client.get("/api/v1/alerts", headers=office.headers).json()["data"]] == [mine[1]["id"]]
