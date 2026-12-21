"""Workspace connections: creating one, testing it, and whether a flow may use it (roadmap FC4 step 1).

A connection test asks Google for a token per subject and scope, reads and writes separately, and touches no data.
Its result sets the connection's state; a flow whose capability needs a connection that is not `ok` (or is paused)
is suspended by the runtime, and the runs that need nothing from it go on.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable

from sqlalchemy.orm import Session

from .. import error_codes
from ..connectors import google_client
from ..connectors.google_client import MAILBOX_SCOPES, OPERATOR_SCOPES, ScopeResult
from ..flows.catalog import INTERNAL
from ..models import Connection, Project
from .audit import record_event
from .tenant_secrets import resolve_secret, store_secret

SECRET_PURPOSE = "google.service_account"

Check = Callable[[str, str, str], ScopeResult]


class ConnectionRefused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def secret_label(connection_id: int) -> str:
    return f"connection-{connection_id}"


def _domain(address: str) -> str:
    return address.rsplit("@", 1)[-1].lower()


def create_connection(db: Session, *, tenant_id: int, actor_user_id: int, project_id: int, operator_subject: str,
                      mailboxes: list[str], service_account_json: str) -> Connection:
    """A Workspace connection of the project; the caller commits. Every mailbox must be of the operator's domain."""
    if any(_domain(mailbox) != _domain(operator_subject) for mailbox in mailboxes):
        raise ConnectionRefused(error_codes.CONNECTION_INVALID)
    try:
        google_client.delegated_credentials(service_account_json, operator_subject, ())
    except google_client.CredentialInvalid:
        raise ConnectionRefused(error_codes.CONNECTION_INVALID) from None
    if db.query(Connection.id).filter(Connection.project_id == project_id, Connection.kind == "google_workspace").first():
        raise ConnectionRefused(error_codes.CONFLICT)
    connection = Connection(tenant_id=tenant_id, project_id=project_id, kind="google_workspace",
                            operator_subject=operator_subject.lower(), mailboxes=sorted({m.lower() for m in mailboxes}),
                            state="unchecked", checks={}, paused=False, created_by=actor_user_id)
    db.add(connection)
    db.flush()
    store_secret(db, tenant_id=tenant_id, actor_user_id=actor_user_id, purpose=SECRET_PURPOSE,
                 label=secret_label(connection.id), value=service_account_json)
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="connection.created",
                 resource_type="connection", resource_id=connection.id,
                 details={"project_id": project_id, "kind": connection.kind, "mailboxes": len(connection.mailboxes)})
    return connection


def replace_key(db: Session, connection: Connection, service_account_json: str, actor_user_id: int) -> None:
    """Replace the connection's service account key (FC6b step 6); the caller commits. The new key is tested before
    the connection is used again: until then its state is `unchecked`. The key itself is never returned."""
    try:
        google_client.delegated_credentials(service_account_json, connection.operator_subject, ())
    except google_client.CredentialInvalid:
        raise ConnectionRefused(error_codes.CONNECTION_INVALID) from None
    store_secret(db, tenant_id=connection.tenant_id, actor_user_id=actor_user_id, purpose=SECRET_PURPOSE,
                 label=secret_label(connection.id), value=service_account_json)
    record_event(db, tenant_id=connection.tenant_id, actor_user_id=actor_user_id, action="connection.key_replaced",
                 resource_type="connection", resource_id=connection.id, details={"from": connection.state})
    connection.state, connection.checks, connection.checked_at = "unchecked", {}, None


def probe(connection: Connection, service_account_json: str, check: Check) -> dict[str, dict[str, ScopeResult]]:
    """Every scope the connection needs, asked for one at a time."""
    wanted = {connection.operator_subject: OPERATOR_SCOPES} | {mailbox: MAILBOX_SCOPES for mailbox in connection.mailboxes}
    return {subject: {scope: check(service_account_json, subject, scope)
                      for group in scopes.values() for scope in group}
            for subject, scopes in wanted.items()}


def state_of(connection: Connection, results: dict[str, dict[str, ScopeResult]]) -> str | None:
    """The state a test's results show; None when Google could not be reached (the state is kept)."""
    if any(result == "unreachable" for scopes in results.values() for result in scopes.values()):
        return None

    def granted(kind: str) -> bool:
        return all(results[subject][scope] == "granted"
                   for subject, scopes in ((connection.operator_subject, OPERATOR_SCOPES),
                                           *((mailbox, MAILBOX_SCOPES) for mailbox in connection.mailboxes))
                   for scope in scopes[kind])

    if not granted("read"):
        return "failing"
    return "ok" if granted("write") else "read_only"


def record_checks(db: Session, connection: Connection, results: dict[str, dict[str, ScopeResult]],
                  actor_user_id: int | None) -> None:
    """Keep a test's results; a change of state goes to the trail."""
    now = datetime.now(timezone.utc)
    connection.checks, connection.checked_at = results, now
    state = state_of(connection, results)
    if state is None:
        return
    if state == "ok":
        connection.last_success_at = now
    if state != connection.state:
        record_event(db, tenant_id=connection.tenant_id, actor_user_id=actor_user_id, action="connection.state_changed",
                     resource_type="connection", resource_id=connection.id, details={"from": connection.state, "to": state})
        connection.state = state


def service_account_key(db: Session, connection: Connection) -> str:
    key = resolve_secret(db, tenant_id=connection.tenant_id, purpose=SECRET_PURPOSE, label=secret_label(connection.id))
    if key is None:
        raise ConnectionRefused(error_codes.CONNECTION_INVALID)
    return key


def check_connection(db: Session, connection: Connection, actor_user_id: int | None, check: Check | None = None) -> None:
    """Test the connection now and record the result; the caller commits."""
    results = probe(connection, service_account_key(db, connection), check or google_client.check_scope)
    record_checks(db, connection, results, actor_user_id)


def usable(db: Session, project_id: int, kind: str) -> bool:
    """Whether a flow of the project may call a capability that needs a connection of `kind` now: the connection is
    `ok` and neither it nor its project is paused."""
    if kind == INTERNAL:
        return True
    return db.query(Connection.id).join(Project, Project.id == Connection.project_id).filter(
        Connection.project_id == project_id, Connection.kind == kind, Connection.state == "ok",
        Connection.paused.is_(False), Project.status == "active").first() is not None
