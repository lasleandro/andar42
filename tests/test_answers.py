"""The answer to an ofício (roadmap FC5 steps 5 to 8): drafted from the office's template, completed by a lawyer,
approved on one exact version by someone else, sent once, followed by its providência, and reconstructed for an audit.

Scenarios H06 (document changed or approver's access removed after approval), H07 (a send without an answer is found,
never sent again), H10 (no model and no Docs: the lawyer writes and links the draft) and H16 (reconstruction of a send).

1 to 3 s each: the runs go through the whole graph with the Postgres checkpointer, which is the behaviour."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, select, update

from backend.app.models import AccessGrant, Draft, FlowEffect, FlowRun, FlowTimer, FollowUp, Project, TenantMembership
from backend.app.services import flow_tasks, model_calls
from oficios_office import REFERENCE, SAMPLES, Office, OficioReader, arrive, oficio_pdf, reading_office

pytestmark = pytest.mark.postgres
SENDER = "vara@tribunal.test"


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    office = reading_office(pg_engine, make_member, service_account_key, flow_checkpointer)
    office.writer = office.member("redacao")
    office.approver = office.member("external_approver")
    return office


def _to_review(office: Office) -> Draft:
    """An ofício arrives, is cleared and dated; the lawyer completes the one field without source."""
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    office.decide_all("confirm_deadlines", "confirmed")
    draft = _draft(office)
    text = office.workspace.documents[draft.document_id][0]
    office.workspace.write_document(draft.document_id, text.replace("[PREENCHER: numero_oficio]", "77/2026"))
    assert office.decide_all("write_draft", "ready", office.writer[2]) == 1
    assert len(office.open_tasks("review_send")) == 1
    return _draft(office)


def _draft(office: Office) -> Draft:
    with office.db() as db:
        return db.scalars(select(Draft)).one()


def _effects(office: Office, capability: str) -> list[FlowEffect]:
    with office.db() as db:
        return list(db.scalars(select(FlowEffect).where(FlowEffect.capability == capability).order_by(FlowEffect.id)))


def _outcome(office: Office) -> str | None:
    with office.db() as db:
        return db.scalar(select(FlowRun.outcome).join(Draft, Draft.run_id == FlowRun.id))


def test_answer_is_drafted_completed_approved_and_sent_once_with_its_providencia(office, api_client):
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    office.decide_all("confirm_deadlines", "confirmed")

    draft = _draft(office)
    assert draft.fields["processo"] == REFERENCE and draft.fields["orgao"] == "Vara Cível"
    assert draft.fields["numero_oficio"] is None and draft.recipients == [SENDER]
    text = office.workspace.documents[draft.document_id][0]
    assert "[PREENCHER: numero_oficio]" in text and f"Processo {REFERENCE}" in text and "{{" not in text

    office.decide_all("write_draft", "ready", office.writer[2])  # the marker is still there: back to the lawyer
    [task] = office.open_tasks("write_draft")
    assert task.visit == 2 and office.open_tasks("review_send") == []

    office.workspace.write_document(draft.document_id, text.replace("[PREENCHER: numero_oficio]", "77/2026"))
    office.decide_all("write_draft", "ready", office.writer[2])
    [review] = office.open_tasks("review_send")
    detail = api_client.get(f"/api/v1/tasks/{review.id}", headers=office.approver[1]).json()["data"]["draft"]
    assert "Ofício 77/2026" in detail["review"]["text"]
    assert {"change": "added", "text": f"Ofício 77/2026 - Processo {REFERENCE}"} in detail["review"]["differences"]

    office.decide_all("review_send", "approved", office.approver[2])
    [(mailbox, mail)] = office.workspace.sent
    assert mailbox == office.installed.mailboxes[0] and mail.to == (SENDER,) and mail.subject.startswith("Re: Ofício")
    [(name, _, pdf)] = mail.attachments
    assert name.startswith("Resposta OF-") and "Ofício 77/2026".encode() in pdf
    sent = _draft(office)
    assert (sent.status, sent.sent_by, sent.sent_reference) == ("sent", "gmail", "sent-1")
    assert office.count(FollowUp, FollowUp.manual.is_(False)) == 1 and _outcome(office) == "answered"


def test_document_changed_after_approval_is_not_sent_and_goes_back_to_review(office):
    """H06: the approval binds the text, the recipients and the subject the approver saw."""
    draft = _to_review(office)
    [review] = office.open_tasks("review_send")
    with office.db() as db:
        flow_tasks.decide(db, office.approver[2], review.id, "approved", review.bound_digest)
        db.commit()
    office.workspace.write_document(draft.document_id, "Outro texto, escrito depois da aprovação.\n")
    office.settle()

    assert office.workspace.sent == []
    [refused] = _effects(office, "mail.send_approved")
    assert (refused.status, refused.receipt["refusal"]) == ("denied", "changed_after_approval")
    [again] = office.open_tasks("review_send")
    assert again.visit == 2 and again.bound_digest != review.bound_digest

    office.decide_all("review_send", "approved", office.approver[2])  # the new version, approved again
    [(_, mail)] = office.workspace.sent
    assert b"Outro texto" in mail.attachments[0][2]


def test_approver_who_lost_access_before_the_send_needs_a_new_approval(office):
    """H06, the negative case of the project document: the authorization is checked again at send time."""
    _to_review(office)
    [review] = office.open_tasks("review_send")
    with office.db() as db:
        flow_tasks.decide(db, office.approver[2], review.id, "approved", review.bound_digest)
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == office.approver[0]))
        db.execute(delete(AccessGrant).where(AccessGrant.membership_id == membership))
        db.commit()
    office.settle()

    assert office.workspace.sent == []
    assert _effects(office, "mail.send_approved")[0].receipt["refusal"] == "approver_no_longer_authorized"
    other = office.member("external_approver")
    assert office.decide_all("review_send", "approved", other[2]) == 1
    assert len(office.workspace.sent) == 1


def _fire_timers(office: Office) -> None:
    with office.db() as db:
        db.execute(update(FlowTimer).where(FlowTimer.fired_at.is_(None)).values(due_at=datetime.now(timezone.utc)))
        db.commit()
    office.settle()


def test_send_without_an_answer_is_found_in_the_mailbox_and_never_sent_again(office):
    """H07: the timeout leaves the send unknown; no providência until it is confirmed, then exactly one."""
    _to_review(office)
    office.workspace.send_times_out = True  # Gmail sent it, but the answer never came
    office.decide_all("review_send", "approved", office.approver[2])
    assert [e.status for e in _effects(office, "mail.send_approved")] == ["unknown"]
    assert office.count(FollowUp) == 0

    _fire_timers(office)
    assert len(office.workspace.sent) == 1 and office.count(FollowUp) == 1
    assert _draft(office).sent_reference == "sent-1" and _outcome(office) == "answered"
    assert [e.receipt["outputs"]["status"] for e in _effects(office, "mail.confirm_sent")] == ["sent"]


def test_send_not_found_is_reconciled_by_a_person_who_sent_it_by_hand(office):
    """H07: nothing in the mailbox; a person says they sent it, and the providência is marked manual."""
    _to_review(office)
    office.workspace.send_times_out = "before"
    office.decide_all("review_send", "approved", office.approver[2])
    _fire_timers(office)
    assert office.workspace.sent == [] and office.count(FollowUp) == 0

    assert office.decide_all("reconcile", "sent_by_hand") == 1
    assert _draft(office).sent_by == "manual" and office.count(FollowUp, FollowUp.manual.is_(True)) == 1


def test_without_model_and_docs_the_lawyer_writes_and_links_the_draft(office, api_client):
    """H10: the model key is gone and the office has no Docs template set; the flow goes on by hand."""
    with office.db() as db:
        model_calls.remove_key(db, office.tenant, None)
        db.execute(update(Project).values(settings={"drive_root_folder_id": "root", "mode": "live"}))
        db.commit()
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    [confirm] = office.open_tasks("confirm_deadlines")
    api_client.put(f"/api/v1/tasks/{confirm.id}/deadlines", headers=office.headers, json={"deadlines": [
        {"kind": "protocolo", "due_at": "2027-02-01T23:59:00Z"}, {"kind": "cliente", "due_at": "2027-01-26T23:59:00Z"},
        {"kind": "interno", "due_at": "2027-01-28T23:59:00Z"}]})
    office.decide_all("confirm_deadlines", "confirmed")
    draft = _draft(office)
    assert draft.document_id is None and draft.fields["processo"] is None  # nothing read, nothing written

    [task] = office.open_tasks("write_draft")
    office.workspace.documents["handwritten-answer-document-0001"] = ["Resposta redigida à mão.\n", 3]
    answer = api_client.put(f"/api/v1/tasks/{task.id}/draft", headers=office.writer[1], json={
        "document_url": "https://docs.google.com/document/d/handwritten-answer-document-0001/edit"})
    assert answer.status_code == 200 and answer.json()["data"]["draft"]["manual"] is True
    assert api_client.put(f"/api/v1/tasks/{task.id}/draft", headers=office.writer[1],
                          json={"document_url": "https://example.test/not-a-document"}).status_code == 400

    office.decide_all("write_draft", "ready", office.writer[2])
    assert len(office.open_tasks("review_send")) == 1


def test_send_is_reconstructed_without_its_body(office, api_client):
    """H16: rule, author, version, approval and receipt of a send, from the case page; the body is not there."""
    _to_review(office)
    office.decide_all("review_send", "approved", office.approver[2])
    with office.db() as db:
        case_id = _draft(office).case_id
    auditor = office.member("auditor")
    page = api_client.get(f"/api/v1/cases/{case_id}", headers=auditor[1]).json()["data"]
    [send] = page["sends"]
    assert send["rule"] | {"flow_version": None} == {
        "flow": "oficio_intake", "flow_version": None, "node": "send", "visit": 1, "capability": "mail.send_approved",
        "message_class": "resposta_oficio", "follow_up_rules": ["retorno_oficio"]}
    assert send["author"]["email"].endswith("@a.test") and send["approval"]["matches"] is True
    assert send["approval"]["approved_by"] != send["author"]["email"]
    assert send["version"]["digest"] == send["approval"]["digest"] and send["version"]["revision_id"]
    assert (send["receipt"]["status"], send["receipt"]["reference"]) == ("done", "sent-1")
    assert "77/2026" not in str(page["sends"]) and SAMPLES["cases"]["maria_civel"]["party_name"] not in str(page["sends"])


def test_whole_journey_runs_in_simulation_without_writing_or_sending(pg_engine, make_member, memory_secrets,
                                                                     service_account_key, flow_checkpointer):
    """Milestone B on the synthetic samples: every step of the journey runs, nothing is written to Docs or sent."""
    office = Office(pg_engine, make_member, service_account_key, flow_checkpointer, mode="simulation",
                    provider_for=OficioReader())
    with office.db() as db:
        model_calls.set_key(db, office.tenant, None, "k" * 39, "gemini-2.5-flash")
        db.commit()
    writer, approver = office.member("redacao"), office.member("external_approver")
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    office.decide_all("confirm_deadlines", "confirmed")
    office.decide_all("write_draft", "ready", writer[2])
    office.decide_all("review_send", "approved", approver[2])

    assert _outcome(office) == "answered" and office.workspace.sent == []
    assert not any(call[0] in ("copy_file", "fill_document", "send_mail") for call in office.workspace.calls)
    [send] = _effects(office, "mail.send_approved")
    assert send.receipt["simulated"] is True and send.receipt["matches_approval"] is True
    assert office.count(FollowUp) == 1
