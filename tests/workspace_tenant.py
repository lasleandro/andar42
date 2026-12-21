"""A tenant with a project and a usable Workspace connection, for the intake tests."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.models import Connection, Entry, NotificationChannel, Project, WorkspaceNotification
from backend.app.services.connections import SECRET_PURPOSE, secret_label
from backend.app.services.tenant_secrets import store_secret


class Installed:
    """Two mailboxes of a unique domain, a unique sheet id, and (with `key`) the service account key stored."""

    def __init__(self, pg_engine, make_member, key: str | None = None):
        self.tenant, _, _ = make_member(())
        self.sessions = sessionmaker(bind=pg_engine)
        domain = f"{uuid.uuid4().hex[:8]}.test"
        self.mailboxes = [f"controladoria@{domain}", f"intimacoes@{domain}"]
        self.sheet = f"sheet-{uuid.uuid4().hex}"  # Drive file ids are unique everywhere
        with self.db() as db:
            project = Project(tenant_id=self.tenant, project_key="oficios", name="Ofícios",
                              template_key="oficios", template_version="1")
            db.add(project)
            db.flush()
            connection = Connection(tenant_id=self.tenant, project_id=project.id, kind="google_workspace",
                                    operator_subject=f"andar42@{domain}", mailboxes=self.mailboxes, state="ok", checks={})
            db.add(connection)
            db.flush()
            self.project, self.connection = project.id, connection.id
            if key is not None:
                store_secret(db, tenant_id=self.tenant, actor_user_id=None, purpose=SECRET_PURPOSE,
                             label=secret_label(connection.id), value=key)
            db.commit()

    def db(self) -> Session:
        db = self.sessions()
        set_tenant_context(db, self.tenant)
        return db

    def channels(self) -> list[NotificationChannel]:
        with self.db() as db:
            return list(db.scalars(select(NotificationChannel).order_by(NotificationChannel.id)))

    def notifications(self) -> list[dict]:
        with self.db() as db:
            return [n.payload for n in db.scalars(select(WorkspaceNotification).order_by(WorkspaceNotification.id))]

    def entries(self) -> list[Entry]:
        with self.db() as db:
            return list(db.scalars(select(Entry).order_by(Entry.id)))
