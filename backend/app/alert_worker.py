"""The alert job of the worker (roadmap FC5 step 4): escalate what was not acknowledged in time, then send what is
due, for each tenant with a Workspace connection (`intake_tenants()`).

Alerts are claimed in one short transaction, sent with no transaction open (Chat first, e-mail when the app cannot
write to the person), and their outcome recorded in another. Logs carry alert ids and error types only.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .connectors.chat import Chat, GoogleChat
from .connectors.workspace import GoogleWorkspace, Workspace
from .core.database import tenant_transaction
from .services import alerts

log = logging.getLogger("andar42.alerts")


class AlertWorker:
    def __init__(self, engine: Engine, settings: Settings, *,
                 chat_for: Callable[[str], Chat] = GoogleChat,
                 workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace,
                 tenant_id: int | None = None):
        """`chat_for(key)` and `workspace_for(key, mailbox)` build the senders from the project's connection key."""
        self.sessions: Callable[[], Session] = sessionmaker(bind=engine)
        self.settings = settings
        self.chat_for = chat_for
        self.workspace_for = workspace_for
        self.tenant_id = tenant_id

    def tenants(self) -> list[int]:
        if self.tenant_id is not None:
            return [self.tenant_id]
        with self.sessions() as db:
            return list(db.scalars(text("SELECT intake_tenants()")))

    def tick(self) -> bool:
        """One pass over every tenant. True when an alert was escalated or sent."""
        busy = False
        for tenant_id in self.tenants():
            try:
                busy = self.tenant_pass(tenant_id) or busy
            except Exception as exc:  # one tenant's failure leaves the others alone
                log.warning("alerts of tenant %s failed (%s)", tenant_id, type(exc).__name__)
        return busy

    def tenant_pass(self, tenant_id: int) -> bool:
        now = datetime.now(timezone.utc)
        with tenant_transaction(self.sessions, tenant_id) as db:
            escalated = alerts.escalate_due(db, now)
        with tenant_transaction(self.sessions, tenant_id) as db:
            deliveries = alerts.claim_due(db, now, self.settings.frontend_url)
        for delivery in deliveries:
            channel = self.send(delivery)
            with tenant_transaction(self.sessions, tenant_id) as db:
                alerts.record_delivery(db, delivery.alert_id, channel, datetime.now(timezone.utc))
        return escalated > 0 or bool(deliveries)

    def send(self, delivery: alerts.Delivery) -> str | None:
        """The channel that delivered the alert, or None."""
        if delivery.key is None:
            return None
        if delivery.google_id:
            try:
                if self.chat_for(delivery.key).send_card(delivery.google_id, delivery.card):
                    return "chat"
            except Exception as exc:  # Chat down or refused: e-mail is the fallback
                log.warning("chat delivery of alert %s failed (%s)", delivery.alert_id, type(exc).__name__)
        if delivery.email is None or delivery.mailbox is None:
            return None
        try:
            mail = alerts.mail(delivery.card, delivery.email, delivery.settings)
            self.workspace_for(delivery.key, delivery.mailbox).send_mail(delivery.mailbox, mail)
        except Exception as exc:
            log.warning("e-mail delivery of alert %s failed (%s)", delivery.alert_id, type(exc).__name__)
            return None
        return "email"
