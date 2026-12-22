"""Workspace connections: creation, the connection test, and suspension of the runs that need one (roadmap FC4
step 1). Google is not called: the scope check is replaced by a fake that answers per subject and scope."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from backend.app.connectors import google_client
from backend.app.connectors.google_client import DOCS, DRIVE, DRIVE_READ, GMAIL_READ, GMAIL_SEND, SHEETS
from backend.app.core.database import set_tenant_context
from backend.app.flow_worker import FlowWorker
from backend.app.flows.catalog import Capability, Catalog
from backend.app.flows.definition import parse_definition
from backend.app.flows.effects import RecordingConnector
from backend.app.models import AuditEvent, Connection, FlowEffect, FlowRun, FlowVersion, FlowWakeup, Project
from backend.app.services.connections import state_of

OPERATOR, MAILBOX = "andar42@escritorio.test", "controladoria@escritorio.test"


def _connection() -> Connection:
    return Connection(operator_subject=OPERATOR, mailboxes=[MAILBOX])


def _results(refused: set[str] = frozenset(), unreachable: set[str] = frozenset()) -> dict:
    def answer(scope: str) -> str:
        return "denied" if scope in refused else "unreachable" if scope in unreachable else "granted"

    return {OPERATOR: {scope: answer(scope) for scope in (DRIVE_READ, DRIVE, SHEETS, DOCS)},
            MAILBOX: {scope: answer(scope) for scope in (GMAIL_READ, GMAIL_SEND)}}


@pytest.mark.parametrize(("refused", "unreachable", "state"), [
    (set(), set(), "ok"),
    ({GMAIL_SEND}, set(), "read_only"),
    ({SHEETS}, set(), "read_only"),
    ({GMAIL_READ}, set(), "failing"),
    ({DRIVE_READ, GMAIL_SEND}, set(), "failing"),
    (set(), {DOCS}, None),
])
def test_connection_state_of_scope_results(refused, unreachable, state):
    """Reads and writes are told apart; Google out of reach changes nothing."""
    assert state_of(_connection(), _results(refused, unreachable)) == state


# ── Through the API ──────────────────────────────────────────────────────────

pg = pytest.mark.postgres


@pytest.fixture
def admin(api_client, make_member, pg_engine, memory_secrets):
    tenant_id, _, headers = make_member(("tenant_admin",))
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        project = Project(tenant_id=tenant_id, project_key="oficios", name="Ofícios", template_key="oficios",
                          template_version="1")
        db.add(project)
        db.flush()
        project_id = project.id
        db.commit()
    return tenant_id, project_id, headers


def _create(api_client, project_id, headers, key, **overrides):
    body = {"operator_subject": OPERATOR, "mailboxes": [MAILBOX], "service_account_key": key} | overrides
    return api_client.post(f"/api/v1/projects/{project_id}/connections", json=body,
                           headers=headers | {"Idempotency-Key": uuid.uuid4().hex})


@pg
def test_connections_api_create_keeps_the_key_in_the_secret_store_only(api_client, admin, service_account_key, memory_secrets):
    _, project_id, headers = admin
    created = _create(api_client, project_id, headers, service_account_key)
    listed = api_client.get(f"/api/v1/projects/{project_id}/connections", headers=headers)

    assert created.status_code == 201
    assert created.json()["data"]["state"] == "unchecked"
    assert list(memory_secrets.values.values()) == [service_account_key]
    assert "private_key" not in created.text + listed.text
    assert [c["mailboxes"] for c in listed.json()["data"]] == [[MAILBOX]]


@pg
@pytest.mark.parametrize("overrides", [{"mailboxes": ["controladoria@other.test"]}, {"service_account_key": "{}"}])
def test_connections_api_create_refuses_foreign_mailbox_or_bad_key(api_client, admin, service_account_key, overrides):
    _, project_id, headers = admin
    answer = _create(api_client, project_id, headers, service_account_key, **overrides)
    assert (answer.status_code, answer.json()["detail"]["code"]) == (400, "CONNECTION_INVALID")


@pg
def test_connections_api_second_connection_of_a_project_conflicts(api_client, admin, service_account_key):
    _, project_id, headers = admin
    _create(api_client, project_id, headers, service_account_key)
    assert _create(api_client, project_id, headers, service_account_key).status_code == 409


@pg
def test_connections_api_check_records_state_and_trail(api_client, admin, service_account_key, monkeypatch, pg_engine):
    tenant_id, project_id, headers = admin
    connection_id = _create(api_client, project_id, headers, service_account_key).json()["data"]["id"]
    asked = []

    def check(key, subject, scope):
        asked.append((subject, scope))
        return "denied" if scope == GMAIL_SEND else "granted"

    monkeypatch.setattr(google_client, "check_scope", check)
    answer = api_client.post(f"/api/v1/connections/{connection_id}/checks",
                             headers=headers | {"Idempotency-Key": uuid.uuid4().hex})

    assert answer.json()["data"]["state"] == "read_only"
    assert answer.json()["data"]["checks"][MAILBOX][GMAIL_SEND] == "denied"
    assert len(asked) == 6  # one token per subject and scope, never two scopes together
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        trail = db.scalars(select(AuditEvent.details).where(AuditEvent.action == "connection.state_changed")).all()
    assert trail == [{"from": "unchecked", "to": "read_only"}]


@pg
def test_connections_api_other_tenant_cannot_check(api_client, admin, service_account_key, make_member):
    _, project_id, headers = admin
    connection_id = _create(api_client, project_id, headers, service_account_key).json()["data"]["id"]
    _, _, stranger = make_member(("tenant_admin",))
    answer = api_client.post(f"/api/v1/connections/{connection_id}/checks",
                             headers=stranger | {"Idempotency-Key": uuid.uuid4().hex})
    assert answer.status_code == 404


@pg
def test_connections_api_replace_key_stores_the_new_key_and_asks_for_a_test(api_client, admin, service_account_key,
                                                                             memory_secrets, pg_engine):
    """FC6b step 6: the key is replaced, never shown back, and the connection is not used until tested again."""
    tenant_id, project_id, headers = admin
    connection_id = _create(api_client, project_id, headers, service_account_key).json()["data"]["id"]
    new_key = service_account_key.replace('"private_key_id": "', '"private_key_id": "new-')
    write = headers | {"Idempotency-Key": uuid.uuid4().hex}

    bad = api_client.put(f"/api/v1/connections/{connection_id}/key", json={"service_account_key": "{}"}, headers=write)
    answer = api_client.put(f"/api/v1/connections/{connection_id}/key", json={"service_account_key": new_key},
                            headers=headers | {"Idempotency-Key": uuid.uuid4().hex})

    assert bad.status_code == 400
    assert answer.status_code == 200 and answer.json()["data"]["state"] == "unchecked"
    assert "private_key" not in answer.text
    assert list(memory_secrets.values.values()) == [new_key]
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        actions = db.scalars(select(AuditEvent.action).where(AuditEvent.resource_type.in_(("connection", "secret_reference")))
                             .order_by(AuditEvent.id)).all()
    assert actions[-2:] == ["secret.rotated", "connection.key_replaced"]


INTAKE = {"spreadsheet_id": "sheet-1", "tab": "Entrada", "key_column": "Linha", "columns": {"reference": "Processo"},
          "release_column": "Situação", "release_value": "Liberado"}


@pg
def test_mappings_api_sets_what_is_given_and_trails_the_names_only(api_client, admin, service_account_key, pg_engine):
    tenant_id, project_id, headers = admin
    url = f"/api/v1/projects/{project_id}/mappings"
    assert api_client.get(url, headers=headers).json()["data"] == {
        "drive_root_folder_id": None, "answer_template_id": None, "intake_sheet": None, "register_sheet": None}

    early = api_client.put(url, json={"intake_sheet": INTAKE}, headers=headers)
    _create(api_client, project_id, headers, service_account_key)
    first = api_client.put(url, json={"drive_root_folder_id": "folder-1", "intake_sheet": INTAKE}, headers=headers)
    again = api_client.put(url, json={"intake_sheet": INTAKE}, headers=headers)
    template = api_client.put(url, json={"answer_template_id": "doc-1"}, headers=headers)

    assert (early.status_code, early.json()["detail"]["code"]) == (409, "CONFLICT")
    assert first.json()["data"]["intake_sheet"] == INTAKE and first.json()["data"]["drive_root_folder_id"] == "folder-1"
    assert again.status_code == 200
    assert template.json()["data"] == first.json()["data"] | {"answer_template_id": "doc-1"}
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        project = db.get(Project, project_id)
        trail = db.scalars(select(AuditEvent.details).where(AuditEvent.action == "project.mappings_changed")
                           .order_by(AuditEvent.id)).all()
    assert project.settings["draft_template_document_id"] == "doc-1"  # the setting the template names
    assert trail == [{"changed": ["drive_root_folder_id", "intake_sheet"]}, {"changed": ["answer_template_id"]}]


@pg
@pytest.mark.parametrize("body", [{"drive_root_folder_id": "../x"}, {"intake_sheet": INTAKE | {"columns": {"Bad Key": "x"}}},
                                  {"chat_space": "spaces/1"}])
def test_mappings_api_refuses_a_malformed_value(api_client, admin, body):
    _, project_id, headers = admin
    assert api_client.put(f"/api/v1/projects/{project_id}/mappings", json=body, headers=headers).status_code == 422


@pg
def test_mappings_api_refuses_a_member_who_does_not_configure(api_client, admin, make_member):
    _, project_id, _ = admin
    _, _, member = make_member(())
    _, _, stranger = make_member(("tenant_admin",))
    assert api_client.get(f"/api/v1/projects/{project_id}/mappings", headers=member).status_code == 403
    assert api_client.get(f"/api/v1/projects/{project_id}/mappings", headers=stranger).status_code == 404


# ── Suspension of the runs that need the connection ──────────────────────────

FETCH = parse_definition("""
id: fetch
version: 1
title: Fetch a message
inputs: {case_ref: ref<case>}
start: fetch
nodes:
  fetch:
    type: connector.call
    capability: mail.read
    inputs: {ref: inputs.case_ref}
    routes: {ok: fetched, unknown: fetched, denied: fetched}
  fetched: {type: conclusion, outcome: fetched}
""")
WAIT = parse_definition("""
id: wait
version: 1
title: Wait for a person
inputs: {case_ref: ref<case>}
start: review
nodes:
  review:
    type: human.task
    role: reviewer
    decisions: [done]
    routes: {done: finished}
    due: P1D
  finished: {type: conclusion, outcome: finished}
""")
CATALOG = Catalog(capabilities={"mail.read": Capability("google_workspace", inputs={"ref": "ref<case>"})})


class Workspace:
    def __init__(self, pg_engine, make_member):
        self.tenant, _, _ = make_member(())
        self.sessions = sessionmaker(bind=pg_engine)
        with self.db() as db:
            project = Project(tenant_id=self.tenant, project_key="oficios", name="Ofícios",
                              template_key="oficios", template_version="1")
            db.add(project)
            db.flush()
            self.project = project.id
            self.connection = Connection(tenant_id=self.tenant, project_id=project.id, kind="google_workspace",
                                         operator_subject=OPERATOR, mailboxes=[MAILBOX], state="failing", checks={})
            db.add(self.connection)
            db.flush()
            self.connection = self.connection.id
            db.commit()

    def db(self):
        db = self.sessions()
        set_tenant_context(db, self.tenant)
        return db

    def start(self, definition) -> int:
        with self.db() as db:
            version = FlowVersion(tenant_id=self.tenant, project_id=self.project, flow_key=definition.id, version=1,
                                  title=definition.title, definition=definition.model_dump(mode="json"), digest="0" * 64)
            db.add(version)
            db.flush()
            run = FlowRun(tenant_id=self.tenant, project_id=self.project, flow_version_id=version.id,
                          inputs={"inputs.case_ref": "msg-1"})
            db.add(run)
            db.flush()
            db.add(FlowWakeup(tenant_id=self.tenant, run_id=run.id, reason="start"))
            run_id = run.id
            db.commit()
            return run_id

    def set_state(self, state: str) -> None:
        with self.db() as db:
            db.execute(update(Connection).where(Connection.id == self.connection).values(state=state))
            db.execute(update(FlowWakeup).where(FlowWakeup.status == "pending")
                       .values(available_at=datetime.now(timezone.utc)))
            db.commit()


@pg
def test_connections_refused_connection_suspends_only_the_runs_that_need_it(pg_engine, make_member, flow_checkpointer):
    workspace = Workspace(pg_engine, make_member)
    needs_it, does_not = workspace.start(FETCH), workspace.start(WAIT)
    worker = FlowWorker(pg_engine, flow_checkpointer, catalog=CATALOG, connectors={"mail.read": RecordingConnector({})},
                        tenant_id=workspace.tenant)
    while worker.tick():
        pass

    with workspace.db() as db:
        assert db.get(FlowRun, needs_it).status == "suspended"
        assert db.get(FlowRun, does_not).status == "running"  # waiting on its task, not suspended
        wakeup = db.scalars(select(FlowWakeup).where(FlowWakeup.run_id == needs_it)).one()
        assert (wakeup.status, wakeup.attempts) == ("pending", 0)
        assert db.scalars(select(FlowEffect).where(FlowEffect.run_id == needs_it)).all() == []

    workspace.set_state("ok")
    while worker.tick():
        pass

    with workspace.db() as db:
        run = db.get(FlowRun, needs_it)
        actions = db.scalars(select(AuditEvent.action).where(AuditEvent.resource_id == str(needs_it),
                                                             AuditEvent.resource_type == "flow_run")
                             .order_by(AuditEvent.id)).all()
    assert (run.status, run.outcome) == ("done", "fetched")
    assert actions == ["flow.run_suspended", "flow.effect_executed", "flow.run_resumed", "flow.run_finished"]
