"""Workspace connections of a project, for the tenant's administrators (roadmap FC4 step 1).

- `GET /api/v1/projects/{id}/connections`: each connection with its state and the result of its last test, per
  subject and scope (the health data). The key never leaves the secret store.
- `POST /api/v1/projects/{id}/connections`: a connection from a service account key with domain-wide delegation.
- `POST /api/v1/connections/{id}/checks`: test it now.
- `PUT /api/v1/connections/{id}/key`: replace its key (FC6b step 6); the key is tested again before use.
- `GET`/`PUT /api/v1/projects/{id}/mappings`: where the project reads and writes in the Workspace: the Drive root
  folder, the answer template, the intake and register spreadsheets (FC6b step 6).

Writes need an `Idempotency-Key`.
"""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Connection, Project
from ..services import connections, installation, project_mappings
from ..services.idempotency import run_once
from .guards import settings_admin, settings_write

router = APIRouter(prefix="/api/v1", tags=["connections"])

_REFUSALS = {
    error_codes.CONNECTION_INVALID: (status.HTTP_400_BAD_REQUEST,
                                     "The key is not a service account key, or a mailbox is outside the Workspace."),
    error_codes.CONFLICT: (status.HTTP_409_CONFLICT, "The project already has a Workspace connection."),
}


Address = Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)]


class ConnectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operator_subject: Address
    mailboxes: list[Address] = Field(min_length=1, max_length=20)
    #: The service account's JSON key. Stored in the secret store, never returned.
    service_account_key: str = Field(min_length=2, max_length=20_000)


class KeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_account_key: str = Field(min_length=2, max_length=20_000)


FileId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.-]{1,200}$")]
Header = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]


class SheetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spreadsheet_id: FileId
    tab: Header
    #: The header of the business id column; rows are found by it, never by their number.
    key_column: Header
    #: Field name to column header.
    columns: dict[Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,39}$")], Header] = Field(max_length=40)
    release_column: Optional[Header] = None
    release_value: Optional[Header] = None


class MappingsIn(BaseModel):
    """Only the keys given change; a file id may be cleared with null."""
    model_config = ConfigDict(extra="forbid")
    drive_root_folder_id: Optional[FileId] = None
    answer_template_id: Optional[FileId] = None
    intake_sheet: Optional[SheetIn] = None
    register_sheet: Optional[SheetIn] = None


def body_of(connection: Connection) -> dict:
    return {"id": connection.id, "project_id": connection.project_id, "kind": connection.kind,
            "operator_subject": connection.operator_subject, "mailboxes": connection.mailboxes, "state": connection.state,
            "paused": connection.paused, "checks": connection.checks,
            "checked_at": connection.checked_at.isoformat() if connection.checked_at else None,
            "last_success_at": connection.last_success_at.isoformat() if connection.last_success_at else None}


def _project(db: Session, principal: Principal, project_id: int) -> Project:
    project = db.query(Project).filter(Project.tenant_id == principal.tenant_id, Project.id == project_id).one_or_none()
    if project is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
    return project


def _refused(refused: connections.ConnectionRefused):
    status_code, message = _REFUSALS[refused.code]
    return api_error(status_code, refused.code, message)


@router.get("/projects/{project_id}/connections")
def list_connections(project_id: int, principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    _project(db, principal, project_id)
    rows = db.query(Connection).filter(Connection.project_id == project_id).order_by(Connection.id).all()
    return {"data": [body_of(connection) for connection in rows]}


@router.post("/projects/{project_id}/connections", status_code=status.HTTP_201_CREATED)
def create_connection(project_id: int, body: ConnectionIn, request: Request,
                      principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> JSONResponse:
    def create() -> tuple[int, dict]:
        project = _project(db, principal, project_id)
        try:
            connection = connections.create_connection(
                db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, project_id=project_id,
                operator_subject=body.operator_subject, mailboxes=body.mailboxes,
                service_account_json=body.service_account_key)
        except connections.ConnectionRefused as refused:
            raise _refused(refused) from None
        installation.activate_when_ready(db, project, principal.user_id)  # roadmap WB4 step 4
        return status.HTTP_201_CREATED, {"data": body_of(connection)}

    return run_once(db, principal, request, {"project_id": project_id, **body.model_dump(mode="json")}, create)


@router.post("/connections/{connection_id}/checks")
def check_connection(connection_id: int, request: Request, principal: Principal = Depends(settings_write),
                     db: Session = Depends(get_db)) -> JSONResponse:
    def check() -> tuple[int, dict]:
        connection = db.get(Connection, connection_id)
        if connection is None or connection.tenant_id != principal.tenant_id:
            raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Connection not found.")
        try:
            connections.check_connection(db, connection, principal.user_id)
        except connections.ConnectionRefused as refused:
            raise _refused(refused) from None
        return status.HTTP_200_OK, {"data": body_of(connection)}

    return run_once(db, principal, request, {"connection_id": connection_id}, check)


def _connection(db: Session, principal: Principal, connection_id: int) -> Connection:
    connection = db.get(Connection, connection_id)
    if connection is None or connection.tenant_id != principal.tenant_id:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Connection not found.")
    return connection


@router.put("/connections/{connection_id}/key")
def replace_key(connection_id: int, body: KeyIn, request: Request, principal: Principal = Depends(settings_write),
                db: Session = Depends(get_db)) -> JSONResponse:
    def replace() -> tuple[int, dict]:
        connection = _connection(db, principal, connection_id)
        try:
            connections.replace_key(db, connection, body.service_account_key, principal.user_id)
        except connections.ConnectionRefused as refused:
            raise _refused(refused) from None
        return status.HTTP_200_OK, {"data": body_of(connection)}

    return run_once(db, principal, request, {"connection_id": connection_id, "key": body.service_account_key}, replace)


@router.get("/projects/{project_id}/mappings")
def get_mappings(project_id: int, principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    return {"data": project_mappings.mappings_of(db, _project(db, principal, project_id))}


@router.put("/projects/{project_id}/mappings")
def set_mappings(project_id: int, body: MappingsIn, principal: Principal = Depends(settings_write),
                 db: Session = Depends(get_db)) -> dict:
    project = _project(db, principal, project_id)
    try:
        mappings = project_mappings.set_mappings(db, project, body.model_dump(exclude_unset=True), principal.user_id)
    except project_mappings.MappingsRefused:
        raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT,
                        "The project needs a Workspace connection before its spreadsheets.") from None
    db.commit()
    return {"data": mappings}
