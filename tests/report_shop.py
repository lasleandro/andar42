"""An office of the ofícios template with rows written directly, for the tests of the office's numbers and of the
assistant's tools (roadmap MR1 and MR4): a few rows per test, no flow."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.access import load_principal
from backend.app.core.database import set_tenant_context
from backend.app.models import (AccessGrant, Carteira, Case, Deadline, Entry, FlowRun, FlowTask, FlowVersion, OfficeEvent,
                                Project, TenantMembership)
from backend.app.services.indicators import Question, compute_indicator, indicator_items

#: Noon in São Paulo, a Tuesday.
NOW = datetime(2026, 12, 15, 15, 0, tzinfo=timezone.utc)
H = timedelta(hours=1)


class Shop:
    """One office with the ofícios template, two carteiras and a published flow; rows are added as each test needs."""

    def __init__(self, pg_engine, make_member):
        self.make_member = make_member
        self.tenant, self.admin, self.admin_headers = make_member(("tenant_admin",))
        self.sessions = sessionmaker(bind=pg_engine)
        with self.db() as db:
            project = Project(tenant_id=self.tenant, project_key="oficios", name="Ofícios", template_key="oficios",
                              template_version="1")
            db.add(project)
            db.flush()
            carteiras = [Carteira(tenant_id=self.tenant, project_id=project.id, name=n, model_restrictions={})
                         for n in ("Bancos", "Varejo")]
            version = FlowVersion(tenant_id=self.tenant, project_id=project.id, flow_key="oficio_intake", version=1,
                                  title="Ofícios", definition={}, digest="0" * 64)
            db.add_all([*carteiras, version])
            db.flush()
            self.project, self.version = project.id, version.id
            self.bancos, self.varejo = (c.id for c in carteiras)
            db.commit()

    def db(self):
        db = self.sessions()
        set_tenant_context(db, self.tenant)
        return db

    def add(self, row):
        with self.db() as db:
            db.add(row)
            db.flush()
            row_id = row.id
            db.commit()
            return row_id

    def person(self, role: str, carteira_id: int | None = None, function_key: str | None = None) -> tuple[int, dict]:
        """A member with one grant on the project: their id and their API headers."""
        _, user, headers = self.make_member((), tenant_id=self.tenant)
        with self.db() as db:
            membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user))
            db.add(AccessGrant(tenant_id=self.tenant, membership_id=membership, role=role, project_id=self.project,
                               carteira_id=carteira_id, function_key=function_key))
            db.commit()
        return user, headers

    def member(self, role: str, carteira_id: int | None = None, function_key: str | None = None) -> int:
        return self.person(role, carteira_id, function_key)[0]

    def principal(self, user: int):
        with self.db() as db:
            return load_principal(db, user, self.tenant, 0)

    def run(self, carteira_id=None, entry: int | None = None, **values) -> int:
        """A run, started for `entry` when one is given (so its tasks belong to the entry's case)."""
        return self.add(FlowRun(tenant_id=self.tenant, project_id=self.project, flow_version_id=self.version,
                                carteira_id=carteira_id or self.bancos,
                                inputs={"inputs.entry": str(entry)} if entry else {}, **values))

    def task(self, run: int, *, node="conflict", role="conflitos", created=NOW - 10 * H, decided_by=None, decided=None,
             assignee=None, assigned=None, reason=None, due=NOW + 24 * H, visit=1) -> int:
        return self.add(FlowTask(
            tenant_id=self.tenant, run_id=run, node=node, visit=visit, title="Tarefa", role=role, decisions=["ok"],
            bound={}, bound_digest="0" * 64, due_at=due, created_at=created, status="decided" if decided else "open",
            decision="ok" if decided else None, decided_by=decided_by, decided_at=decided,
            assignee_user_id=assignee, assigned_at=assigned, assignment_reason=reason))

    def case(self, carteira_id=None, opened=NOW - 48 * H, reference: str | None = None) -> int:
        return self.add(Case(tenant_id=self.tenant, project_id=self.project, carteira_id=carteira_id or self.bancos,
                             code=f"C-{uuid.uuid4().hex[:8]}", title="Caso", status="open", opened_at=opened,
                             reference=reference))

    def code_of(self, case: int) -> str:
        with self.db() as db:
            return db.get(Case, case).code

    def deadline(self, case: int, due, *, kind="protocolo", created=NOW - 96 * H, revision=1, status="active",
                 confirmed=None) -> int:
        return self.add(Deadline(tenant_id=self.tenant, case_id=case, kind=kind, due_at=due, status=status,
                                 revision=revision, created_at=created, confirmed_at=confirmed))

    def event(self, verb: str, at, *, case=None, entry=None, task=None, agent=None, audit=None, details=None) -> int:
        actor = {"actor_kind": "agent", "actor_ref": agent} if agent else {"actor_kind": "system"}
        return self.add(OfficeEvent(tenant_id=self.tenant, project_id=self.project, carteira_id=self.bancos, case_id=case,
                                    entry_id=entry, task_id=task, verb=verb, object_type="case", occurred_at=at,
                                    audit_event_id=audit, details=details or {}, **actor))

    def entry(self, case=None, received=NOW - 30 * H) -> int:
        return self.add(Entry(tenant_id=self.tenant, project_id=self.project, source="gmail",
                              source_key=uuid.uuid4().hex, received_at=received, case_id=case))

    def ask(self, key: str, user: int | None = None, **question):
        with self.db() as db:
            return compute_indicator(db, self.principal(user or self.admin), key, Question(**question), NOW)

    def items(self, key: str, user: int | None = None, **question):
        with self.db() as db:
            return indicator_items(db, self.principal(user or self.admin), key, Question(**question), NOW)
