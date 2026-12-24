"""The intake worker: the background side of the Workspace connections (roadmap FC4 steps 1 to 3).

For each tenant with an unpaused connection (`intake_tenants()`, the one way across tenants), under row-level
security:

1. test the connection when its last test is older than `CONNECTION_CHECK_SECONDS`;
2. while its reads are granted, keep its push channels open (`services/channels.py`);
3. take the pending notifications and read the mailboxes and intake tabs they name;
4. read every mailbox and intake tab whose last read is older than `MAILBOX_SYNC_SECONDS`, push or no push (H08);
5. start the template's intake flow for every new entry: simulated until the project's `mode` setting is `live`.

A notification is only a hint to read now: it is marked done when taken, and a read that fails is made good by the
interval read. Google is called outside any transaction. Logs carry ids and error types, never content.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .connectors import google_client
from .connectors.workspace import GoogleWorkspace, Workspace
from .core.database import tenant_transaction
from .models import Connection, MailboxCursor, Project, SheetBinding
from .services import channels, connections
from .services.flow_runs import start_for_entries
from .services.mailbox_sync import sync_mailbox
from .services.sheets import read_intake
from .services.templates import intake_flow, known, template_ref

log = logging.getLogger("andar42.intake")

NOTIFICATIONS_PER_PASS = 50
#: Connection states whose read scopes are granted.
READABLE = ("ok", "read_only")

TAKE_NOTIFICATIONS = text("""
    UPDATE workspace_notifications SET status = 'done', processed_at = now(), attempts = attempts + 1
    WHERE id IN (SELECT n.id FROM workspace_notifications n JOIN notification_channels c ON c.id = n.channel_id
                 WHERE n.status = 'pending' AND c.connection_id = :connection
                 ORDER BY n.id FOR UPDATE OF n SKIP LOCKED LIMIT :batch)
    RETURNING channel_id
""")


class IntakeWorker:
    def __init__(self, engine: Engine, settings: Settings, *,
                 workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace,
                 check: connections.Check | None = None, tenant_id: int | None = None):
        """`workspace_for(key, operator)` builds the Workspace of a connection; `check` asks Google for one scope
        (`google_client.check_scope`). `tenant_id` keeps the worker to one tenant."""
        self.engine = engine
        self.sessions: Callable[[], Session] = sessionmaker(bind=engine)
        self.settings = settings
        self.workspace_for = workspace_for
        self.check = check or google_client.check_scope
        self.tenant_id = tenant_id

    def tenants(self) -> list[int]:
        if self.tenant_id is not None:
            return [self.tenant_id]
        with self.sessions() as db:
            return list(db.scalars(text("SELECT intake_tenants()")))

    def tick(self) -> bool:
        """One pass over every tenant. True when something arrived."""
        busy = False
        for tenant_id in self.tenants():
            with tenant_transaction(self.sessions, tenant_id) as db:
                ids = list(db.scalars(select(Connection.id).join(Project, Project.id == Connection.project_id)
                                      .where(Connection.paused.is_(False), Project.status == "active")
                                      .order_by(Connection.id)))
            for connection_id in ids:
                try:
                    busy = self.connection_pass(tenant_id, connection_id) or busy
                except Exception as exc:  # one connection's failure leaves the others alone
                    log.warning("intake on connection %s failed (%s)", connection_id, type(exc).__name__)
        return busy

    def connection_pass(self, tenant_id: int, connection_id: int) -> bool:
        now = datetime.now(timezone.utc)
        with tenant_transaction(self.sessions, tenant_id) as db:
            connection = db.get(Connection, connection_id)
            key = connections.service_account_key(db, connection)
            subjects = Connection(operator_subject=connection.operator_subject, mailboxes=list(connection.mailboxes))
            project_id, state, checked_at = connection.project_id, connection.state, connection.checked_at
        if checked_at is None or checked_at <= now - timedelta(seconds=self.settings.connection_check_seconds):
            results = connections.probe(subjects, key, self.check)
            with tenant_transaction(self.sessions, tenant_id) as db:
                connection = db.get(Connection, connection_id)
                connections.record_checks(db, connection, results, None)
                state = connection.state
        if state not in READABLE:
            return False
        workspace = self.workspace_for(key, subjects.operator_subject)
        since = now - timedelta(seconds=self.settings.mailbox_sync_seconds)
        with tenant_transaction(self.sessions, tenant_id) as db:
            sheets = {b.id: (b.spreadsheet_id, b.read_at) for b in db.scalars(select(SheetBinding).where(
                SheetBinding.connection_id == connection_id, SheetBinding.purpose == "intake"))}
            fresh = set(db.scalars(select(MailboxCursor.mailbox).where(MailboxCursor.connection_id == connection_id,
                                                                       MailboxCursor.synced_at > since)))
        channels.maintain(self.sessions, tenant_id, connection_id, workspace,
                          sorted({spreadsheet for spreadsheet, _ in sheets.values()}), self.settings)
        notified = self._notified(tenant_id, connection_id)
        mailboxes = {m for kind, m in notified if kind == channels.GMAIL} | (set(subjects.mailboxes) - fresh)
        files = {f for kind, f in notified if kind == channels.DRIVE}
        stored = 0
        for mailbox in sorted(mailboxes):
            stored += sync_mailbox(self.engine, tenant_id, project_id, connection_id, mailbox, workspace) or 0
        for binding_id, (spreadsheet, read_at) in sorted(sheets.items()):
            if spreadsheet in files or read_at is None or read_at <= since:
                stored += read_intake(self.sessions, tenant_id, binding_id, workspace)
        return self._start_runs(tenant_id, project_id) > 0 or stored > 0

    def _start_runs(self, tenant_id: int, project_id: int) -> int:
        with tenant_transaction(self.sessions, tenant_id) as db:
            project = db.get(Project, project_id)
            flow_key = intake_flow(template_ref(project)) if known(template_ref(project)) else None
            if flow_key is None:
                return 0
            return start_for_entries(db, tenant_id, project_id, flow_key,
                                     simulation=(project.settings or {}).get("mode") != "live")

    def _notified(self, tenant_id: int, connection_id: int) -> set[tuple[str, str]]:
        """Take the connection's pending notifications; the (kind, mailbox or file) they name."""
        with tenant_transaction(self.sessions, tenant_id) as db:
            channel_ids = set(db.scalars(TAKE_NOTIFICATIONS, {"connection": connection_id, "batch": NOTIFICATIONS_PER_PASS}))
            if not channel_ids:
                return set()
            return set(db.execute(select(channels.NotificationChannel.kind, channels.NotificationChannel.resource)
                                  .where(channels.NotificationChannel.id.in_(channel_ids))).tuples())
