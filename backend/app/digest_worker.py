"""The summary job of the worker (roadmap MR6): send the office's numbers by e-mail to the members who chose a daily
or weekly summary, for each tenant with a Workspace connection (`intake_tenants()`).

As with alerts, summaries are claimed in one short transaction, sent with no transaction open, and their outcome
recorded in another. Logs carry summary ids and error types only.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .connectors.workspace import GoogleWorkspace, Workspace
from .core.database import tenant_transaction
from .services import report_summaries

log = logging.getLogger("andar42.summaries")


class DigestWorker:
    def __init__(self, engine: Engine, *, workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace,
                 tenant_id: int | None = None, clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        """`workspace_for(key, mailbox)` builds the sender from the project's connection key."""
        self.sessions: Callable[[], Session] = sessionmaker(bind=engine)
        self.workspace_for = workspace_for
        self.tenant_id = tenant_id
        self.clock = clock

    def tenants(self) -> list[int]:
        if self.tenant_id is not None:
            return [self.tenant_id]
        with self.sessions() as db:
            return list(db.scalars(text("SELECT intake_tenants()")))

    def tick(self) -> bool:
        """One pass over every tenant. True when a summary was sent or tried."""
        busy = False
        for tenant_id in self.tenants():
            try:
                busy = self.tenant_pass(tenant_id) or busy
            except Exception as exc:  # one tenant's failure leaves the others alone
                log.warning("summaries of tenant %s failed (%s)", tenant_id, type(exc).__name__)
        return busy

    def tenant_pass(self, tenant_id: int) -> bool:
        with tenant_transaction(self.sessions, tenant_id) as db:
            deliveries = report_summaries.claim_due(db, self.clock())
        for delivery in deliveries:
            sent = self.send(delivery)
            with tenant_transaction(self.sessions, tenant_id) as db:
                report_summaries.record(db, delivery.summary_id, sent, self.clock())
        return bool(deliveries)

    def send(self, delivery: report_summaries.SummaryDelivery) -> bool:
        if delivery.mail is None or delivery.key is None or delivery.mailbox is None:
            return False
        try:
            self.workspace_for(delivery.key, delivery.mailbox).send_mail(delivery.mailbox, delivery.mail)
        except Exception as exc:
            log.warning("summary %s was not sent (%s)", delivery.summary_id, type(exc).__name__)
            return False
        return True
