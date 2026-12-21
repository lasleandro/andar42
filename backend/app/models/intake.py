"""Intake from the tenant's Workspace: connections, push channels and the notifications they bring (roadmap FC4).

Every table with `tenant_id` is under row-level security; references are composite keys with the tenant. The
quarantine has no tenant: what lands there could not be tied to one.
"""

from datetime import datetime, timezone

from sqlalchemy import (JSON, BigInteger, Boolean, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String,
                        UniqueConstraint, text)

from .base import Base

CONNECTION_KINDS = ("google_workspace",)
#: `ok`: every read and write scope granted. `read_only`: reads granted, some write refused. `failing`: some read
#: refused. `unchecked`: never tested.
CONNECTION_STATES = ("unchecked", "ok", "read_only", "failing")
CHANNEL_KINDS = ("gmail", "drive")
CHANNEL_STATUSES = ("active", "stopped", "expired")
NOTIFICATION_STATUSES = ("pending", "done", "failed")
QUARANTINE_REASONS = ("bad_signature", "malformed", "unknown_channel", "bad_token")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class Connection(Base):
    """A project's connection to a Workspace: a service account with domain-wide delegation, used as the operator
    account (Drive, Sheets, Docs) and as each mailbox in scope (Gmail). The key is in the secret store."""

    __tablename__ = "connections"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_connections_tenant_id"),
        UniqueConstraint("tenant_id", "project_id", "kind", name="uq_connections_project_kind"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_connections_project"),
        CheckConstraint(_in("kind", CONNECTION_KINDS), name="ck_connections_kind"),
        CheckConstraint(_in("state", CONNECTION_STATES), name="ck_connections_state"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    kind = Column(String(32), nullable=False)
    operator_subject = Column(String(255), nullable=False)
    mailboxes = Column(JSON, nullable=False, default=list)
    state = Column(String(20), nullable=False, default="unchecked")
    # The last test, per subject and scope: {"subject": {"scope": "granted" | "denied" | "unreachable"}}.
    checks = Column(JSON, nullable=False, default=dict)
    paused = Column(Boolean, nullable=False, default=False)
    checked_at = Column(DateTime(timezone=True), nullable=True)
    last_success_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class NotificationChannel(Base):
    """A push channel the platform opened on the tenant's Workspace: Gmail's watch of a mailbox (delivered through
    Pub/Sub) or a Drive channel on a file. A Drive channel carries a secret token, kept here only as its digest."""

    __tablename__ = "notification_channels"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_notification_channels_tenant_id"),
        ForeignKeyConstraint(["tenant_id", "connection_id"], ["connections.tenant_id", "connections.id"],
                             name="fk_notification_channels_connection"),
        CheckConstraint(_in("kind", CHANNEL_KINDS), name="ck_notification_channels_kind"),
        CheckConstraint(_in("status", CHANNEL_STATUSES), name="ck_notification_channels_status"),
        CheckConstraint("(kind = 'drive') = (token_digest IS NOT NULL)", name="ck_notification_channels_token"),
        # One live watch per mailbox or file across every tenant: a notification names its mailbox, not its tenant.
        Index("uq_notification_channels_live", "kind", "resource", unique=True, postgresql_where=text("status = 'active'")),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    connection_id = Column(Integer, nullable=False, index=True)
    kind = Column(String(16), nullable=False)
    #: The id Google echoes back: random, unique everywhere.
    channel_key = Column(String(64), nullable=False, unique=True)
    token_digest = Column(String(64), nullable=True)
    #: The mailbox address (Gmail) or the file id (Drive).
    resource = Column(String(255), nullable=False)
    #: Drive's id of the watched resource, needed to stop the channel.
    resource_id = Column(String(255), nullable=True)
    status = Column(String(16), nullable=False, default="active")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    renewed_at = Column(DateTime(timezone=True), nullable=True)
    last_notification_at = Column(DateTime(timezone=True), nullable=True)


class WorkspaceNotification(Base):
    """A notification accepted from a known channel: stored and acknowledged by the hook, processed by the worker."""

    __tablename__ = "workspace_notifications"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "channel_id"], ["notification_channels.tenant_id", "notification_channels.id"],
                             name="fk_workspace_notifications_channel"),
        CheckConstraint(_in("status", NOTIFICATION_STATUSES), name="ck_workspace_notifications_status"),
        Index("ix_workspace_notifications_pending", "tenant_id", "id", postgresql_where=text("status = 'pending'")),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    channel_id = Column(Integer, nullable=False, index=True)
    #: What Google said, minus anything that names a person: a history id, a resource state, a message number.
    payload = Column(JSON, nullable=False, default=dict)
    status = Column(String(16), nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    received_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    processed_at = Column(DateTime(timezone=True), nullable=True)


class QuarantinedNotification(Base):
    """A push that could not be tied to a tenant's channel, or failed its origin check. Nothing in it is acted on;
    no call to Google follows it (H09)."""

    __tablename__ = "quarantined_notifications"
    __table_args__ = (CheckConstraint(_in("reason", QUARANTINE_REASONS), name="ck_quarantined_notifications_reason"),)

    id = Column(Integer, primary_key=True)
    kind = Column(String(16), nullable=False)
    reason = Column(String(32), nullable=False)
    #: The channel id or mailbox the sender claimed, cut to 255 characters. Untrusted.
    claimed = Column(String(255), nullable=True)
    source_address = Column(String(64), nullable=True)
    received_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class MailboxCursor(Base):
    """Where the reading of one mailbox stands: Gmail's history id after the last message stored, and when it was
    last read. The history id moves only once every message up to it is stored."""

    __tablename__ = "mailbox_cursors"
    __table_args__ = (
        UniqueConstraint("tenant_id", "connection_id", "mailbox", name="uq_mailbox_cursors_mailbox"),
        ForeignKeyConstraint(["tenant_id", "connection_id"], ["connections.tenant_id", "connections.id"],
                             name="fk_mailbox_cursors_connection"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    connection_id = Column(Integer, nullable=False, index=True)
    mailbox = Column(String(255), nullable=False)
    history_id = Column(BigInteger, nullable=True)
    synced_at = Column(DateTime(timezone=True), nullable=True)
    full_sync_at = Column(DateTime(timezone=True), nullable=True)


SHEET_PURPOSES = ("intake", "register")


class SheetBinding(Base):
    """A spreadsheet tab the project reads or writes, and how its columns map to fields. `intake`: a row whose
    `release_column` holds `release_value` becomes an entry. `register`: the platform writes a row per case. Rows are
    found by the `key_column` (the business id), never by their number."""

    __tablename__ = "sheet_bindings"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_sheet_bindings_tenant_id"),
        UniqueConstraint("tenant_id", "project_id", "purpose", name="uq_sheet_bindings_purpose"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_sheet_bindings_project"),
        ForeignKeyConstraint(["tenant_id", "connection_id"], ["connections.tenant_id", "connections.id"],
                             name="fk_sheet_bindings_connection"),
        CheckConstraint(_in("purpose", SHEET_PURPOSES), name="ck_sheet_bindings_purpose"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    connection_id = Column(Integer, nullable=False)
    purpose = Column(String(16), nullable=False)
    spreadsheet_id = Column(String(255), nullable=False)
    tab = Column(String(100), nullable=False)
    #: The header of the business id column.
    key_column = Column(String(100), nullable=False)
    #: Field name to column header.
    columns = Column(JSON, nullable=False, default=dict)
    release_column = Column(String(100), nullable=True)
    release_value = Column(String(100), nullable=True)
    #: When an `intake` tab was last read; it is read again on the interval, push or no push.
    read_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class SheetRow(Base):
    """What a row held when last read (`seen`) and what the platform last wrote to it (`written`), by business id.
    A row whose cells differ from `written` was edited by a person."""

    __tablename__ = "sheet_rows"
    __table_args__ = (
        UniqueConstraint("binding_id", "business_id", name="uq_sheet_rows_business_id"),
        ForeignKeyConstraint(["tenant_id", "binding_id"], ["sheet_bindings.tenant_id", "sheet_bindings.id"],
                             name="fk_sheet_rows_binding"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    binding_id = Column(Integer, nullable=False, index=True)
    business_id = Column(String(255), nullable=False)
    seen = Column(JSON, nullable=True)
    written = Column(JSON, nullable=True)
    seen_at = Column(DateTime(timezone=True), nullable=True)
    written_at = Column(DateTime(timezone=True), nullable=True)
