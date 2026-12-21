"""A project's health and its pause switches (roadmap FC6 step 5).

`GET /api/v1/projects/{id}/health`, `PUT /api/v1/projects/{id}/status` and `PUT /api/v1/connections/{id}/paused`
answer a tenant admin, the gestor de configuração, or a project admin of that project; anyone else gets 404, as if
the project did not exist. The gestor de configuração sees the problems without case content (no case codes, no run
errors).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import TENANT_WIDE_ROLES, AccessGrant, Connection, Project
from ..services import health
from .guards import member_write

router = APIRouter(prefix="/api/v1", tags=["health"])

TENANT_WIDE = frozenset(TENANT_WIDE_ROLES)


def _project_admin(db: Session, principal: Principal, project_id: int) -> bool:
    return db.query(AccessGrant.id).filter(AccessGrant.membership_id == principal.membership_id,
                                           AccessGrant.role == "project_admin", AccessGrant.project_id == project_id).first() is not None


def _health(db: Session, principal: Principal, project: Project) -> dict:
    """The project's health; with case content only for those who see the project's cases."""
    case_content = "tenant_admin" in principal.roles or _project_admin(db, principal, project.id)
    return health.project_health(db, project, datetime.now(timezone.utc), case_content=case_content)


class ProjectStatusIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["active", "paused"]


class PausedIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paused: bool


def _administered(db: Session, principal: Principal, project_id: int) -> Project:
    """The project, when the person administers it (the tenant, or this project); 404 otherwise."""
    query = select(Project).where(Project.tenant_id == principal.tenant_id, Project.id == project_id)
    if not principal.roles & TENANT_WIDE:
        query = query.where(exists().where(AccessGrant.membership_id == principal.membership_id,
                                           AccessGrant.role == "project_admin", AccessGrant.project_id == Project.id))
    project = db.scalars(query).one_or_none()
    if project is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
    return project


@router.get("/projects/{project_id}/health")
def project_health(project_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """What stops the project's work, each problem with its cause and who acts."""
    project = _administered(db, principal, project_id)
    return {"data": _health(db, principal, project)}


@router.put("/projects/{project_id}/status")
def set_project_status(project_id: int, body: ProjectStatusIn, principal: Principal = Depends(member_write),
                       db: Session = Depends(get_db)) -> dict:
    """Pause the whole project (none of its connections is usable) or resume it."""
    project = _administered(db, principal, project_id)
    health.set_project_status(db, project, body.status, principal.user_id)
    db.commit()
    principal.bind(db)
    return {"data": _health(db, principal, project)}


@router.put("/connections/{connection_id}/paused")
def set_connection_paused(connection_id: int, body: PausedIn, principal: Principal = Depends(member_write),
                          db: Session = Depends(get_db)) -> dict:
    """Pause one connection (its capabilities stop being usable and intake skips it) or resume it."""
    connection = db.get(Connection, connection_id)
    if connection is None or connection.tenant_id != principal.tenant_id:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Connection not found.")
    project = _administered(db, principal, connection.project_id)
    health.set_connection_paused(db, connection, body.paused, principal.user_id)
    db.commit()
    principal.bind(db)
    return {"data": _health(db, principal, project)}
