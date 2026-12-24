"""Installing templates in a tenant (`/api/v1/platform/tenants/{tenant_id}/projects`, roadmap WB4 steps 4 to 6),
for Kognita's platform operators only (decision D-WB1).

An operator lists a tenant's installations (what each is, never its work), installs a published version as a new
project, upgrades a project to a newer version, undoes the last upgrade, withdraws an installation no run has used,
and publishes a single flow into a project (the route tenant administrators had). Each write names the tenant's
name as the operator confirmed it on screen: a mismatch is refused, so a write never lands in the wrong tenant. The
transaction is bound to the tenant in the path. Anyone else gets 404, as on every console route; writes check CSRF and
are rate-limited.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Project
from ..services import flow_runs, installation
from ..services.template_store import TemplateRefused
from .platform import operator_write, platform_operator
from .templates_admin import Key, Version, refused

router = APIRouter(prefix="/api/v1/platform/tenants", tags=["platform"])

MAX_LISTED = 200
Notes = Annotated[str, StringConstraints(max_length=2000, strip_whitespace=True)]


class Confirmed(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: The tenant's name, as the operator confirmed it before applying.
    tenant_name: str = Field(min_length=1, max_length=255)
    notes: Notes | None = None


class InstallIn(Confirmed):
    template_key: Key
    version: Version
    project_key: str = Field(pattern=r"^[a-z][a-z0-9-]{1,62}$")
    name: str = Field(min_length=1, max_length=255)


class UpgradeIn(Confirmed):
    version: Version


class FlowIn(Confirmed):
    #: The flow's YAML text.
    definition: str = Field(min_length=1, max_length=200_000)


def _confirmed(db: Session, tenant_id: int, body: Confirmed) -> None:
    """The tenant is the one the operator confirmed by name."""
    try:
        tenant = installation.bind(db, tenant_id)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    if tenant.display_name.strip() != body.tenant_name.strip():
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        "The tenant's name does not match the tenant: check where this goes.")


def _answer(db: Session, project: Project, missing: list[str]) -> dict:
    body = installation.installation_body(db, project) | {"missing": missing}
    db.commit()
    return {"data": body}


@router.get("/{tenant_id}/projects")
def list_installations(tenant_id: int, principal: Principal = Depends(platform_operator),
                       db: Session = Depends(get_db)) -> dict:
    """The tenant's projects: template, version, status, missing connections and history."""
    try:
        tenant = installation.bind(db, tenant_id)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    projects = db.scalars(select(Project).where(Project.tenant_id == tenant.id).order_by(Project.name, Project.id)
                          .limit(MAX_LISTED)).all()
    return {"data": [installation.installation_body(db, project) for project in projects]}


@router.post("/{tenant_id}/projects", status_code=status.HTTP_201_CREATED)
def install(tenant_id: int, body: InstallIn, principal: Principal = Depends(operator_write),
            db: Session = Depends(get_db)) -> dict:
    """Install a published version as a new project of the tenant."""
    _confirmed(db, tenant_id, body)
    try:
        project, missing = installation.install(db, principal.user_id, tenant_id, key=body.template_key,
                                                version=body.version, project_key=body.project_key, name=body.name,
                                                notes=body.notes)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    return _answer(db, project, missing)


@router.post("/{tenant_id}/projects/{project_id}/upgrade")
def upgrade(tenant_id: int, project_id: int, body: UpgradeIn, principal: Principal = Depends(operator_write),
            db: Session = Depends(get_db)) -> dict:
    """Move a project to a newer version: runs in progress finish on theirs."""
    _confirmed(db, tenant_id, body)
    try:
        project, missing = installation.upgrade(db, principal.user_id, tenant_id, project_id, version=body.version,
                                                notes=body.notes)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    return _answer(db, project, missing)


@router.post("/{tenant_id}/projects/{project_id}/undo")
def undo(tenant_id: int, project_id: int, body: Confirmed, principal: Principal = Depends(operator_write),
         db: Session = Depends(get_db)) -> dict:
    """Return a project to the version before its last upgrade."""
    _confirmed(db, tenant_id, body)
    try:
        project, missing = installation.undo(db, principal.user_id, tenant_id, project_id, notes=body.notes)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    return _answer(db, project, missing)


@router.post("/{tenant_id}/projects/{project_id}/withdraw")
def withdraw(tenant_id: int, project_id: int, body: Confirmed, principal: Principal = Depends(operator_write),
             db: Session = Depends(get_db)) -> dict:
    """Archive an installation no run has used."""
    _confirmed(db, tenant_id, body)
    try:
        project = installation.withdraw(db, principal.user_id, tenant_id, project_id, notes=body.notes)
    except TemplateRefused as refusal:
        raise refused(refusal) from None
    return _answer(db, project, [])


@router.post("/{tenant_id}/projects/{project_id}/flows", status_code=status.HTTP_201_CREATED)
def publish_flow(tenant_id: int, project_id: int, body: FlowIn, principal: Principal = Depends(operator_write),
                 db: Session = Depends(get_db)) -> dict:
    """Publish the next version of one flow in a tenant's project; 422 lists every publication rule it breaks."""
    _confirmed(db, tenant_id, body)
    if db.scalars(select(Project.id).where(Project.tenant_id == tenant_id, Project.id == project_id)).first() is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
    acting = Principal(user_id=principal.user_id, tenant_id=tenant_id, membership_id=0, session_version=0,
                       roles=frozenset())
    try:
        version = flow_runs.publish(db, acting, project_id, body.definition)
    except flow_runs.FlowRefused as refusal:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT if refusal.code == error_codes.FLOW_INVALID
                            else status.HTTP_409_CONFLICT,
                            detail={"code": refusal.code, "message": "The definition cannot be published.",
                                    "problems": refusal.problems}) from None
    answer = {"data": {"id": version.id, "flow_key": version.flow_key, "version": version.version,
                       "title": version.title, "digest": version.digest}}
    db.commit()
    return answer
