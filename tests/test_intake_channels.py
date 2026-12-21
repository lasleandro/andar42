"""Push channels and the hooks that receive them (roadmap FC4 step 2, H09). Real database; Google is the in-memory
workspace, and the Pub/Sub token check runs against the fake Google key set."""

from __future__ import annotations

import base64
import json
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from backend.app.config import Settings, get_settings
from backend.app.models import NotificationChannel, QuarantinedNotification
from backend.app.services import channels, pubsub_push
from fake_workspace import FakeWorkspace
from workspace_tenant import Installed

pytestmark = pytest.mark.postgres
SETTINGS = Settings(_env_file=None, pg_local_user="u", pg_local_password="p", pubsub_topic="projects/p/topics/gmail",
                    hooks_base_url="https://andar42.test")


@pytest.fixture
def installed(pg_engine, make_member):
    return Installed(pg_engine, make_member)


def _maintain(installed: Installed, workspace, files=()) -> int:
    return channels.maintain(installed.sessions, installed.tenant, installed.connection, workspace, list(files), SETTINGS)


def _quarantined(pg_engine, claimed: str) -> list[str]:
    with Session(pg_engine) as db:
        return list(db.scalars(select(QuarantinedNotification.reason).where(QuarantinedNotification.claimed == claimed)))


# ── Keeping channels open ────────────────────────────────────────────────────


def test_channels_maintain_opens_what_is_missing_once(installed):
    workspace = FakeWorkspace()
    assert _maintain(installed, workspace, files=[installed.sheet]) == 3
    assert _maintain(installed, workspace, files=[installed.sheet]) == 0

    opened = installed.channels()
    assert sorted((c.kind, c.resource) for c in opened) == sorted(
        [("gmail", m) for m in installed.mailboxes] + [("drive", installed.sheet)])
    drive = next(c for c in opened if c.kind == "drive")
    token = next(call[3] for call in workspace.calls if call[0] == "watch_file")
    assert drive.token_digest == channels.token_digest(token) and token not in repr(vars(drive))


def test_channels_maintain_renews_gmail_in_place_and_replaces_drive(installed):
    workspace = FakeWorkspace()
    _maintain(installed, workspace, files=[installed.sheet])
    with installed.db() as db:  # everything due in an hour: inside the renewal window
        db.execute(update(NotificationChannel).values(expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        db.commit()
    old_drive = next(c for c in installed.channels() if c.kind == "drive")

    _maintain(installed, workspace, files=[installed.sheet])

    after = installed.channels()
    assert [(c.kind, c.status) for c in after if c.kind == "gmail"] == [("gmail", "active")] * 2
    assert all(c.renewed_at is not None for c in after if c.kind == "gmail")
    assert [(c.channel_key == old_drive.channel_key, c.status) for c in after if c.kind == "drive"] == [
        (True, "stopped"), (False, "active")]
    assert workspace.stopped == [old_drive.channel_key]


def test_channels_past_expiry_are_marked_expired(installed):
    _maintain(installed, FakeWorkspace())
    with installed.db() as db:
        db.execute(update(NotificationChannel).values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)))
        db.commit()
    unreachable = FakeWorkspace()
    unreachable.watch_mailbox = lambda mailbox, topic: (_ for _ in ()).throw(TimeoutError())

    assert _maintain(installed, unreachable) == 0
    assert [c.status for c in installed.channels()] == ["expired", "expired"]


# ── The Drive hook ───────────────────────────────────────────────────────────


def _drive_push(api_client, channel_key: str, token: str, state: str = "update"):
    return api_client.post("/api/v1/hooks/drive", headers={
        "X-Goog-Channel-ID": channel_key, "X-Goog-Channel-Token": token, "X-Goog-Resource-State": state,
        "X-Goog-Message-Number": "7"})


@pytest.fixture
def drive_channel(installed):
    workspace = FakeWorkspace()
    _maintain(installed, workspace, files=[installed.sheet])
    channel_key, token = next((call[2], call[3]) for call in workspace.calls if call[0] == "watch_file")
    return channel_key, token


def test_hooks_drive_push_with_its_token_is_stored_for_the_channels_tenant(api_client, installed, drive_channel):
    channel_key, token = drive_channel
    assert _drive_push(api_client, channel_key, token).status_code == 204
    assert installed.notifications() == [{"state": "update", "message_number": 7}]


def test_hooks_drive_push_with_a_wrong_token_is_quarantined_without_a_call(api_client, installed, drive_channel, pg_engine):
    """H09: nothing is stored for the tenant and nothing reaches Google (the hook holds no Workspace at all)."""
    channel_key, _ = drive_channel
    assert _drive_push(api_client, channel_key, "forged").status_code == 403
    assert installed.notifications() == []
    assert _quarantined(pg_engine, channel_key) == ["bad_token"]


def test_hooks_drive_push_of_an_unknown_channel_is_quarantined(api_client, pg_engine):
    claimed = uuid.uuid4().hex
    assert _drive_push(api_client, claimed, "anything").status_code == 204
    assert _quarantined(pg_engine, claimed) == ["unknown_channel"]


def test_hooks_drive_sync_handshake_is_acknowledged_and_not_stored(api_client, installed, drive_channel, pg_engine):
    channel_key, token = drive_channel
    assert _drive_push(api_client, channel_key, token, state="sync").status_code == 204
    assert installed.notifications() == [] and _quarantined(pg_engine, channel_key) == []


# ── The Gmail hook ───────────────────────────────────────────────────────────


def _gmail_body(mailbox: str, history_id: int = 4242) -> dict:
    data = json.dumps({"emailAddress": mailbox, "historyId": history_id}).encode()
    return {"message": {"data": base64.b64encode(data).decode(), "messageId": "1"}, "subscription": "projects/p/s"}


def test_hooks_gmail_push_without_a_valid_token_is_quarantined(api_client, installed, pg_engine):
    _maintain(installed, FakeWorkspace())
    answer = api_client.post("/api/v1/hooks/gmail", json=_gmail_body(installed.mailboxes[0]))
    assert answer.status_code == 403
    assert installed.notifications() == []


def test_hooks_gmail_push_names_the_mailbox_whose_tenant_stores_it(api_client, installed, monkeypatch, pg_engine):
    _maintain(installed, FakeWorkspace())
    monkeypatch.setattr(pubsub_push, "verified", lambda authorization: True)
    stranger = f"someone@{uuid.uuid4().hex[:8]}.test"

    known = api_client.post("/api/v1/hooks/gmail", json=_gmail_body(installed.mailboxes[0].upper()))
    unknown = api_client.post("/api/v1/hooks/gmail", json=_gmail_body(stranger))
    malformed = api_client.post("/api/v1/hooks/gmail", json={"message": {"data": "not base64!"}})

    assert (known.status_code, unknown.status_code, malformed.status_code) == (204, 204, 400)
    assert installed.notifications() == [{"history_id": 4242}]
    assert _quarantined(pg_engine, stranger) == ["unknown_channel"]


# ── The Pub/Sub token ────────────────────────────────────────────────────────

PUSH_ACCOUNT = "pubsub-push@andar42-test.iam.gserviceaccount.com"


@pytest.fixture
def push_settings(fake_google, monkeypatch):
    monkeypatch.setenv("PUBSUB_PUSH_AUDIENCE", "https://andar42.test/api/v1/hooks/gmail")
    monkeypatch.setenv("PUBSUB_PUSH_SERVICE_ACCOUNT", PUSH_ACCOUNT)
    get_settings.cache_clear()
    yield fake_google
    get_settings.cache_clear()


def _push_token(fake_google, **overrides) -> str:
    import jwt

    now = int(time.time())
    claims = {"iss": "https://accounts.google.com", "aud": "https://andar42.test/api/v1/hooks/gmail",
              "email": PUSH_ACCOUNT, "email_verified": True, "sub": "1", "iat": now, "exp": now + 300} | overrides
    return "Bearer " + jwt.encode(claims, fake_google.key, algorithm="RS256", headers={"kid": fake_google.KID})


@pytest.mark.parametrize(("overrides", "accepted"), [
    ({}, True),
    ({"email": "someone-else@andar42-test.iam.gserviceaccount.com"}, False),
    ({"aud": "https://elsewhere.test/hook"}, False),
    ({"email_verified": False}, False),
    ({"exp": int(time.time()) - 10}, False),
])
def test_pubsub_push_token_is_checked_for_audience_account_and_expiry(push_settings, overrides, accepted):
    assert pubsub_push.verified(_push_token(push_settings, **overrides)) is accepted


def test_intake_lookup_functions_are_the_only_way_across_tenants(pg_engine, installed):
    """Without a tenant, the application role sees no channel; the lookup function still finds the mailbox's."""
    _maintain(installed, FakeWorkspace())
    with Session(pg_engine) as db:
        assert db.scalars(select(NotificationChannel.id)).all() == []
        found = db.execute(text("SELECT found_tenant_id FROM intake_find_channel('gmail', :m)"),
                           {"m": installed.mailboxes[0]}).scalar_one()
    assert found == installed.tenant
