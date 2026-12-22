"""Projects of the session's tenant and their carteiras, for its administrators (`/api/v1/projects`).

A project is created from a template (`services/templates.py`); a carteira narrows access within a project.
Both creations need an `Idempotency-Key`. `/{id}/desks` lists the project's desks and renames one (`services/desks.py`);
`/{id}/policy-parameters` reads and sets the values its template's policies use (roadmap ON4).
The administrator and the gestor de configuração use all of it.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Carteira, Project
from ..ontology.policies import parameter_value
from ..services import desks, policy_check, team_profile
from ..services.audit import record_event
from ..services.idempotency import run_once
from ..services.templates import TEMPLATES, template_policies
from .guards import settings_admin, settings_write

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])

MAX_LISTED = 200


class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_key: str = Field(max_length=64)
    project_key: str = Field(pattern=r"^[a-z][a-z0-9-]{1,62}$")
    name: str = Field(min_length=1, max_length=255)


class DeskNameIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=desks.MAX_NAME)


class CarteiraIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=255)


def _project_body(project: Project) -> dict:
    return {"id": project.id, "project_key": project.project_key, "name": project.name, "template_key": project.template_key,
            "template_version": project.template_version, "status": project.status}


def _carteira_body(carteira: Carteira) -> dict:
    return {"id": carteira.id, "project_id": carteira.project_id, "name": carteira.name, "status": carteira.status}


@router.get("/templates")
def list_templates(principal: Principal = Depends(settings_admin)) -> dict:
    """The templates a project can be created from."""
    return {"data": [{"key": t.key, "version": t.version, "name": t.name} for t in TEMPLATES.values()]}


@router.get("")
def list_projects(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The tenant's projects with their carteiras. A tenant has few; the list is capped all the same."""
    projects = (db.query(Project).filter(Project.tenant_id == principal.tenant_id).order_by(Project.name, Project.id)
                .limit(MAX_LISTED).all())
    carteiras = (db.query(Carteira).filter(Carteira.tenant_id == principal.tenant_id,
                                           Carteira.project_id.in_([p.id for p in projects]))
                 .order_by(Carteira.name, Carteira.id).limit(MAX_LISTED * 10).all())
    return {"data": [{**_project_body(project),
                      "carteiras": [_carteira_body(c) for c in carteiras if c.project_id == project.id]}
                     for project in projects]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectIn, request: Request, principal: Principal = Depends(settings_write),
                   db: Session = Depends(get_db)) -> JSONResponse:
    """Install a template as a new project of the tenant."""

    def create() -> tuple[int, dict]:
        template = TEMPLATES.get(body.template_key)
        if template is None:
            raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "Unknown template.")
        taken = db.query(Project.id).filter(Project.tenant_id == principal.tenant_id,
                                            Project.project_key == body.project_key).first()
        if taken is not None:
            raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "A project with this key exists.")
        project = Project(tenant_id=principal.tenant_id, project_key=body.project_key, name=body.name.strip(),
                          template_key=template.key, template_version=template.version, status="active")
        db.add(project)
        db.flush()
        record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="project.created",
                     resource_type="project", resource_id=project.id,
                     details={"template": template.key, "version": template.version})
        return status.HTTP_201_CREATED, {"data": {**_project_body(project), "carteiras": []}}

    return run_once(db, principal, request, body.model_dump(), create)


@router.post("/{project_id}/carteiras", status_code=status.HTTP_201_CREATED)
def create_carteira(project_id: int, body: CarteiraIn, request: Request, principal: Principal = Depends(settings_write),
                    db: Session = Depends(get_db)) -> JSONResponse:
    """Add a carteira to a project of the tenant."""

    def create() -> tuple[int, dict]:
        if db.query(Project.id).filter(Project.tenant_id == principal.tenant_id, Project.id == project_id).first() is None:
            raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
        name = body.name.strip()
        taken = db.query(Carteira.id).filter(Carteira.tenant_id == principal.tenant_id, Carteira.project_id == project_id,
                                             Carteira.name == name).first()
        if taken is not None:
            raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "A carteira with this name exists.")
        carteira = Carteira(tenant_id=principal.tenant_id, project_id=project_id, name=name, model_restrictions={},
                            status="active")
        db.add(carteira)
        db.flush()
        record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="carteira.created",
                     resource_type="carteira", resource_id=carteira.id, details={"project_id": project_id})
        return status.HTTP_201_CREATED, {"data": _carteira_body(carteira)}

    return run_once(db, principal, request, {"project_id": project_id, **body.model_dump()}, create)


def _project(db: Session, principal: Principal, project_id: int) -> Project:
    project = db.query(Project).filter(Project.tenant_id == principal.tenant_id, Project.id == project_id).one_or_none()
    if project is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
    return project


def _desk_body(desk: dict) -> dict:
    return {"key": desk["key"], "title": desk["title"], "template_title": desk["template_title"]}


@router.get("/{project_id}/desks")
def list_desks(project_id: int, principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The project's desks with their current and template names, and each one's agent with its profile (roadmap TP4).
    No counts: those are the office's."""
    project = _project(db, principal, project_id)
    return {"data": [_desk_body(desk) | {"agent": desk.get("agent") and {"name": desk["agent"]["name"],
                                                                         **team_profile.agent_profile(project, desk["key"])}}
                     for desk in desks.layout(project)["desks"]]}


@router.put("/{project_id}/desks/{desk_key}")
def rename_desk(project_id: int, desk_key: str, body: DeskNameIn, principal: Principal = Depends(settings_write),
                db: Session = Depends(get_db)) -> dict:
    """Rename a desk. Sending the template's name restores it."""
    project = _project(db, principal, project_id)
    name = body.name.strip()
    if not name:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "A desk needs a name.")
    try:
        desk = desks.rename(db, project, desk_key, name, principal.user_id)
    except desks.UnknownDesk:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Desk not found.") from None
    db.commit()
    return {"data": _desk_body(desk)}


def _parameters_body(project: Project) -> list[dict]:
    declared = template_policies(project.template_key).parameters
    values = policy_check.parameters(project)
    return [{"name": name, "range": spec.range, "description": spec.description,
             "default": parameter_value(spec, spec.default), "value": values[name]}
            for name, spec in declared.items()]


@router.get("/{project_id}/policy-parameters")
def policy_parameters(project_id: int, principal: Principal = Depends(settings_admin),
                      db: Session = Depends(get_db)) -> dict:
    """The parameters the project's template declares for its policies, with their defaults and current values."""
    return {"data": _parameters_body(_project(db, principal, project_id))}


class ParametersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    values: dict[Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)],
                 str | int | float] = Field(min_length=1, max_length=50)


@router.put("/{project_id}/policy-parameters")
def set_policy_parameters(project_id: int, body: ParametersIn, principal: Principal = Depends(settings_write),
                          db: Session = Depends(get_db)) -> dict:
    """Set some of the parameters, each checked by its range; audited with the old and new values. A change applies
    to decisions after it."""
    project = _project(db, principal, project_id)
    try:
        policy_check.set_parameters(db, principal.user_id, project, body.values)
    except ValueError:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        "A value is not a parameter of this office, or does not fit it.") from None
    body = _parameters_body(project)
    db.commit()
    return {"data": body}
