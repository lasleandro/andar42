"""The channel registry (roadmap FC4 step 2): which push channels are open on a connection, their renewal before they
expire, and the acceptance of what a push brings.

Gmail is watched per mailbox and pushes to Pub/Sub; a watch is renewed by calling it again. A Drive channel watches
one file, carries a secret token (kept here as its digest only) and cannot be renewed: a new one is opened, the old
one stopped. A channel left past its expiry is marked `expired`, which the health data shows; the interval sync reads
the mailbox all the same (H08).

A push is accepted only from an active channel and, for Drive, with that channel's token. Anything else goes to the
quarantine, and nothing is asked of Google because of it (H09).
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..connectors.workspace import Workspace
from ..core import crypto
from ..core.database import set_tenant_context, tenant_transaction
from ..models import Connection, NotificationChannel, QuarantinedNotification, WorkspaceNotification

log = logging.getLogger("andar42.intake")

GMAIL, DRIVE = "gmail", "drive"


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ── Keeping channels open ────────────────────────────────────────────────────


@dataclass(frozen=True)
class _Due:
    kind: str
    resource: str
    #: The channel to renew (id, Google's channel id, Drive's resource id); None to open one.
    channel: tuple[int, str, str | None] | None


def _due(db: Session, connection: Connection, files: list[str], settings: Settings, now: datetime) -> list[_Due]:
    """Expire what ran out; list what to open and what to renew."""
    db.execute(update(NotificationChannel).where(NotificationChannel.connection_id == connection.id,
                                                 NotificationChannel.status == "active",
                                                 NotificationChannel.expires_at <= now).values(status="expired"))
    active = {(c.kind, c.resource): c for c in db.scalars(select(NotificationChannel).where(
        NotificationChannel.connection_id == connection.id, NotificationChannel.status == "active"))}
    wanted = ([(GMAIL, mailbox) for mailbox in connection.mailboxes] if settings.pubsub_topic else []) + \
             ([(DRIVE, file_id) for file_id in files] if settings.hooks_base_url else [])
    soon = now + timedelta(seconds=settings.channel_renew_before_seconds)
    due = []
    for kind, resource in wanted:
        channel = active.get((kind, resource))
        if channel is None or channel.expires_at <= soon:
            due.append(_Due(kind, resource, channel and (channel.id, channel.channel_key, channel.resource_id)))
    return due


def maintain(sessions: Callable[[], Session], tenant_id: int, connection_id: int, workspace: Workspace,
             files: list[str], settings: Settings) -> int:
    """Open the channels the connection lacks and renew those close to expiry. Google is called outside any
    transaction; one channel's failure does not stop the others. Returns how many channels changed."""
    now = datetime.now(timezone.utc)
    with tenant_transaction(sessions, tenant_id) as db:
        connection = db.get(Connection, connection_id)
        due = _due(db, connection, files, settings, now)
    changed = 0
    for item in due:
        try:
            (_gmail if item.kind == GMAIL else _drive)(sessions, tenant_id, connection_id, workspace, item, settings, now)
            changed += 1
        except Exception as exc:  # the next pass tries again; the health data shows the channel's expiry
            log.warning("channel %s on connection %s not opened (%s)", item.kind, connection_id, type(exc).__name__)
    return changed


def _gmail(sessions, tenant_id: int, connection_id: int, workspace: Workspace, item: _Due, settings: Settings,
           now: datetime) -> None:
    watch = workspace.watch_mailbox(item.resource, settings.pubsub_topic)
    with tenant_transaction(sessions, tenant_id) as db:
        if item.channel is None:
            db.add(NotificationChannel(tenant_id=tenant_id, connection_id=connection_id, kind=GMAIL,
                                       channel_key=uuid.uuid4().hex, resource=item.resource, status="active",
                                       expires_at=watch.expires_at))
        else:
            db.execute(update(NotificationChannel).where(NotificationChannel.id == item.channel[0])
                       .values(expires_at=watch.expires_at, renewed_at=now))


def _drive(sessions, tenant_id: int, connection_id: int, workspace: Workspace, item: _Due, settings: Settings,
           now: datetime) -> None:
    channel_key, token = uuid.uuid4().hex, secrets.token_urlsafe(32)
    address = f"{settings.hooks_base_url.rstrip('/')}/api/v1/hooks/drive"
    watch = workspace.watch_file(item.resource, channel_key, token, address,
                                 now + timedelta(seconds=settings.drive_channel_ttl_seconds))
    with tenant_transaction(sessions, tenant_id) as db:
        if item.channel is not None:
            db.execute(update(NotificationChannel).where(NotificationChannel.id == item.channel[0])
                       .values(status="stopped", renewed_at=now))
        db.add(NotificationChannel(tenant_id=tenant_id, connection_id=connection_id, kind=DRIVE, channel_key=channel_key,
                                   token_digest=token_digest(token), resource=item.resource, resource_id=watch.resource_id,
                                   status="active", expires_at=watch.expires_at))
    if item.channel is not None and item.channel[2]:
        workspace.stop_channel(item.channel[1], item.channel[2])


# ── Accepting a push ─────────────────────────────────────────────────────────


def quarantine(db: Session, kind: str, reason: str, claimed: str | None, source_address: str | None) -> None:
    db.add(QuarantinedNotification(kind=kind, reason=reason, claimed=(claimed or "")[:255] or None,
                                   source_address=(source_address or "")[:64] or None))


def accept(db: Session, kind: str, claimed: str, payload: dict, source_address: str | None,
           token: str | None = None) -> str | None:
    """Store a push from the active channel it names, for the worker. Returns None when stored, or the reason it was
    quarantined. The caller commits. The tenant comes from the channel registry, never from the push."""
    found = db.execute(text("SELECT * FROM intake_find_channel(:kind, :claimed)"),
                       {"kind": kind, "claimed": claimed}).first()
    reason = "unknown_channel" if found is None else None
    if found is not None and kind == DRIVE and not crypto.tokens.equal(token_digest(token or ""), found[2]):
        reason = "bad_token"
    if reason is not None:
        quarantine(db, kind, reason, claimed, source_address)
        return reason
    tenant_id, channel_id, _ = found
    set_tenant_context(db, tenant_id)
    notification = WorkspaceNotification(tenant_id=tenant_id, channel_id=channel_id, payload=payload, status="pending")
    db.add(notification)
    db.execute(update(NotificationChannel).where(NotificationChannel.id == channel_id)
               .values(last_notification_at=datetime.now(timezone.utc)))
    return None
