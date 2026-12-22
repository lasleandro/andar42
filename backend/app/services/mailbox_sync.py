"""Reading a mailbox into entries (roadmap FC4 step 3, H08).

From the cursor, Gmail's history since the last history id stored. Without a cursor, or when Gmail no longer has
that history, a full resync lists every inbox message since a date. Each message is stored once per mailbox and
message id (a unique key), so a late push or an overlapping resync adds nothing. The cursor moves only after its
messages are stored. One reader per mailbox at a time (a session advisory lock); no transaction is open during a call
to Google.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from ..connectors.workspace import HistoryGone, MailboxChanges, Workspace
from ..core.database import tenant_transaction
from ..models import DocumentReference, Entry, MailboxCursor
from .office_events import received_event

#: First key of the advisory lock that keeps a mailbox to one reader (the second is the cursor id).
MAILBOX_LOCK_CLASS = 4245
#: The first read of a mailbox goes back this far; a resync goes back to the last read, less this overlap.
FIRST_READ = timedelta(days=2)
RESYNC_OVERLAP = timedelta(days=1)


def source_key(mailbox: str, message_id: str) -> str:
    return f"{mailbox}:{message_id}"


def _cursor_id(sessions, tenant_id: int, connection_id: int, mailbox: str) -> int:
    with tenant_transaction(sessions, tenant_id) as db:
        db.execute(insert(MailboxCursor).values(tenant_id=tenant_id, connection_id=connection_id, mailbox=mailbox)
                   .on_conflict_do_nothing(constraint="uq_mailbox_cursors_mailbox"))
        return db.scalar(select(MailboxCursor.id).where(MailboxCursor.connection_id == connection_id,
                                                        MailboxCursor.mailbox == mailbox))


def _changes(workspace: Workspace, mailbox: str, history_id: int | None, synced_at: datetime | None,
             now: datetime) -> tuple[MailboxChanges, bool]:
    """What to read, and whether it took a full resync."""
    if history_id is not None:
        try:
            return workspace.mailbox_changes(mailbox, history_id), False
        except HistoryGone:
            pass
    after = synced_at - RESYNC_OVERLAP if synced_at else now - FIRST_READ
    return workspace.mailbox_since(mailbox, after), True


def _store(sessions, tenant_id: int, project_id: int, mailbox: str, workspace: Workspace, message_id: str) -> bool:
    """Store one message as an entry, with its attachments listed; False when it was already stored or is gone."""
    key = source_key(mailbox, message_id)
    with tenant_transaction(sessions, tenant_id) as db:
        if db.scalar(select(Entry.id).where(Entry.project_id == project_id, Entry.source == "gmail",
                                            Entry.source_key == key)) is not None:
            return False
    message = workspace.read_message(mailbox, message_id)
    if message is None:
        return False
    with tenant_transaction(sessions, tenant_id) as db:
        entry_id = db.scalar(insert(Entry).values(
            tenant_id=tenant_id, project_id=project_id, source="gmail", source_key=key, thread_key=message.thread_id,
            sender=message.sender, subject=message.subject, body_text=message.text, received_at=message.received_at,
            status="new", created_at=datetime.now(timezone.utc))
            .on_conflict_do_nothing(constraint="uq_entries_source").returning(Entry.id))
        if entry_id is None:  # another reader stored it first
            return False
        received_event(db, tenant_id, project_id, entry_id, "gmail")
        db.add_all([DocumentReference(tenant_id=tenant_id, entry_id=entry_id, origin_key=a.part_id, filename=a.filename,
                                      mime_type=a.mime_type, size=a.size) for a in message.attachments])
        return True


def sync_mailbox(engine: Engine, tenant_id: int, project_id: int, connection_id: int, mailbox: str,
                 workspace: Workspace) -> int | None:
    """Read what arrived in the mailbox since its cursor. Returns how many entries were stored, or None when another
    reader holds the mailbox."""
    sessions = sessionmaker(bind=engine)
    cursor_id = _cursor_id(sessions, tenant_id, connection_id, mailbox)
    with engine.connect() as lock:
        if not lock.scalar(text("SELECT pg_try_advisory_lock(:k, :id)"), {"k": MAILBOX_LOCK_CLASS, "id": cursor_id}):
            return None
        try:
            with tenant_transaction(sessions, tenant_id) as db:  # read under the lock: the last reader's position
                cursor = db.get(MailboxCursor, cursor_id)
                history_id, synced_at = cursor.history_id, cursor.synced_at
            now = datetime.now(timezone.utc)
            changes, full = _changes(workspace, mailbox, history_id, synced_at, now)
            stored = sum(_store(sessions, tenant_id, project_id, mailbox, workspace, message_id)
                         for message_id in changes.message_ids)
            with tenant_transaction(sessions, tenant_id) as db:
                cursor = db.get(MailboxCursor, cursor_id)
                cursor.history_id, cursor.synced_at = changes.history_id, now
                if full:
                    cursor.full_sync_at = now
            return stored
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(:k, :id)"), {"k": MAILBOX_LOCK_CLASS, "id": cursor_id})
            lock.commit()
