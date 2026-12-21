"""Reading mailboxes into entries (roadmap FC4 step 3, H08). Real database; Gmail is the in-memory workspace."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update

from backend.app.config import Settings
from backend.app.connectors.gmail_message import html_text, parse_message
from backend.app.intake_worker import IntakeWorker
from backend.app.models import Connection, DocumentReference, MailboxCursor
from backend.app.services import channels
from backend.app.services.mailbox_sync import sync_mailbox
from fake_workspace import FakeWorkspace
from workspace_tenant import Installed


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def test_gmail_message_parse_reads_plain_text_and_lists_attachments():
    raw = {"id": "m1", "threadId": "t1", "internalDate": "1766300000000", "payload": {
        "mimeType": "multipart/mixed", "headers": [{"name": "From", "value": "Vara <vara@tj.test>"},
                                                   {"name": "Subject", "value": "Ofício 77/2026"}],
        "parts": [{"partId": "0", "mimeType": "multipart/alternative", "parts": [
            {"partId": "0.0", "mimeType": "text/plain", "body": {"data": _b64("Prazo de 10 dias.")}},
            {"partId": "0.1", "mimeType": "text/html", "body": {"data": _b64("<p>Prazo de 10 dias.</p>")}}]},
            {"partId": "1", "mimeType": "application/pdf", "filename": "oficio.pdf",
             "body": {"attachmentId": "volatile-id", "size": 2048}}]}}

    message = parse_message(raw)

    assert (message.sender, message.subject, message.text) == ("Vara <vara@tj.test>", "Ofício 77/2026", "Prazo de 10 dias.")
    assert [(a.part_id, a.filename, a.size) for a in message.attachments] == [("1", "oficio.pdf", 2048)]


def test_gmail_message_html_only_is_read_as_text_without_scripts():
    assert html_text("<div>Intime-se</div><script>alert(1)</script><p>a parte</p>") == "Intime-se\na parte"


# ── On the database ──────────────────────────────────────────────────────────

pg = pytest.mark.postgres
SETTINGS = Settings(_env_file=None, pg_local_user="u", pg_local_password="p", pubsub_topic="projects/p/topics/gmail",
                    mailbox_sync_seconds=900,
                    connection_check_seconds=900)


@pytest.fixture
def installed(pg_engine, make_member, memory_secrets, service_account_key):
    installed = Installed(pg_engine, make_member, key=service_account_key)
    with installed.db() as db:  # tested a moment ago: the worker does not test it again
        db.execute(update(Connection).values(checked_at=datetime.now(timezone.utc)))
        db.commit()
    return installed


def _worker(pg_engine, installed, workspace) -> IntakeWorker:
    return IntakeWorker(pg_engine, SETTINGS, workspace_for=lambda key, operator: workspace, tenant_id=installed.tenant)


def _sync(pg_engine, installed, workspace, mailbox=None) -> int | None:
    return sync_mailbox(pg_engine, installed.tenant, installed.project, installed.connection,
                        mailbox or installed.mailboxes[0], workspace)


def _cursor(installed, mailbox) -> MailboxCursor:
    with installed.db() as db:
        return db.scalars(select(MailboxCursor).where(MailboxCursor.mailbox == mailbox)).one()


@pg
def test_mailbox_first_read_goes_back_two_days_and_lists_attachments(pg_engine, installed):
    workspace = FakeWorkspace()
    mailbox = installed.mailboxes[0]
    workspace.deliver(mailbox, subject="antigo", received_at=datetime.now(timezone.utc) - timedelta(days=5))
    workspace.deliver(mailbox, subject="novo", attachments=("oficio.pdf", "anexo.pdf"))

    assert _sync(pg_engine, installed, workspace) == 1

    [entry] = installed.entries()
    assert (entry.subject, entry.source_key.startswith(mailbox + ":"), entry.status) == ("novo", True, "new")
    with installed.db() as db:
        assert db.scalars(select(DocumentReference.filename).order_by(DocumentReference.origin_key)).all() == [
            "oficio.pdf", "anexo.pdf"]
    assert _cursor(installed, mailbox).history_id == workspace.history_id


@pg
def test_mailbox_read_from_the_cursor_takes_only_what_is_new(pg_engine, installed):
    workspace = FakeWorkspace()
    mailbox = installed.mailboxes[0]
    workspace.deliver(mailbox, subject="primeiro")
    _sync(pg_engine, installed, workspace)
    workspace.deliver(mailbox, subject="segundo")
    workspace.calls.clear()

    assert _sync(pg_engine, installed, workspace) == 1
    assert [e.subject for e in installed.entries()] == ["primeiro", "segundo"]
    assert [call[0] for call in workspace.calls] == ["mailbox_changes", "read_message"]


@pg
def test_mailbox_history_gone_resyncs_from_the_last_read_without_duplicates(pg_engine, installed):
    workspace = FakeWorkspace()
    mailbox = installed.mailboxes[0]
    workspace.deliver(mailbox, subject="primeiro")
    _sync(pg_engine, installed, workspace)
    workspace.deliver(mailbox, subject="segundo")
    workspace.oldest_history = workspace.history_id + 1  # Gmail dropped the history the cursor points into

    assert _sync(pg_engine, installed, workspace) == 1
    assert [e.subject for e in installed.entries()] == ["primeiro", "segundo"]
    assert _cursor(installed, mailbox).full_sync_at is not None


@pg
def test_intake_lost_push_interval_read_stores_once_and_the_late_push_adds_nothing(pg_engine, installed):
    """H08: no push arrives; the interval read finds the message; the push that comes later adds no entry."""
    workspace = FakeWorkspace()
    worker = _worker(pg_engine, installed, workspace)
    worker.tick()  # first pass: every mailbox is due and read; the cursors start
    workspace.deliver(installed.mailboxes[0], subject="ofício sem aviso")
    with installed.db() as db:  # the interval passes, with no push
        db.execute(update(MailboxCursor).values(synced_at=datetime.now(timezone.utc) - timedelta(seconds=901)))
        db.commit()

    assert worker.tick() is True
    with installed.db() as db:  # the late push
        channels.accept(db, channels.GMAIL, installed.mailboxes[0], {"history_id": workspace.history_id}, None)
        db.commit()
    assert worker.tick() is False

    assert [e.subject for e in installed.entries()] == ["ofício sem aviso"]
    assert installed.notifications() == [{"history_id": workspace.history_id}]


@pg
def test_intake_push_reads_its_mailbox_before_the_interval(pg_engine, installed):
    workspace = FakeWorkspace()
    worker = _worker(pg_engine, installed, workspace)
    worker.tick()
    workspace.deliver(installed.mailboxes[1], subject="com aviso")
    assert worker.tick() is False  # read a moment ago: not due, and no push yet

    with installed.db() as db:
        channels.accept(db, channels.GMAIL, installed.mailboxes[1], {"history_id": workspace.history_id}, None)
        db.commit()

    assert worker.tick() is True
    assert [e.subject for e in installed.entries()] == ["com aviso"]


@pg
def test_intake_connection_whose_reads_are_refused_is_not_read(pg_engine, installed):
    workspace = FakeWorkspace()
    workspace.deliver(installed.mailboxes[0])
    with installed.db() as db:
        db.execute(update(Connection).values(checked_at=None))
        db.commit()
    worker = IntakeWorker(pg_engine, SETTINGS, workspace_for=lambda key, operator: workspace, tenant_id=installed.tenant,
                          check=lambda key, subject, scope: "denied")

    assert worker.tick() is False
    assert installed.entries() == [] and workspace.calls == []
    with installed.db() as db:
        assert db.get(Connection, installed.connection).state == "failing"
