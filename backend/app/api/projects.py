"""Projects of the session's tenant and their carteiras, for its administrators (`/api/v1/projects`).

A project is a template installed by the Andar 42 team (roadmap WB4, `api/installations.py`): the list shows each
one's version, what it still needs and its history, read-only. A carteira narrows access within a project; creating
one needs an `Idempotency-Key`. `/{id}/desks` lists the project's desks and renames one (`services/desks.py`);
`/{id}/policy-parameters` reads and sets the values its template's policies use (roadmap ON4); `/{id}/automation` lists
the tasks a rule may decide and sets how much of each a person sees, among the levels the template allows (MS4);
`/{id}/model-profiles` maps each model profile of its template to one of the tenant's models (MS5).
The administrator and the gestor de configuração use all of it.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Carteira, Project
from ..ontology.policies import parameter_value
from ..flows.definition import Level
from ..services import automation_levels, desks, installation, labels, model_profiles, policy_check, team_profile
from ..services.audit import record_event
from ..services.idempotency import run_once
from ..services.templates import template_policies, template_ref
from .guards import settings_admin, settings_write

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])

MAX_LISTED = 200


class CarteiraIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=255)


def _project_body(db: Session, project: Project) -> dict:
    """The project, with its template's version, the connections it still needs and its installation history."""
    return installation.installation_body(db, project)


def _carteira_body(carteira: Carteira) -> dict:
    return {"id": carteira.id, "project_id": carteira.project_id, "name": carteira.name, "status": carteira.status}


@router.get("")
def list_projects(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The tenant's projects with their carteiras. A tenant has few; the list is capped all the same."""
    projects = (db.query(Project).filter(Project.tenant_id == principal.tenant_id).order_by(Project.name, Project.id)
                .limit(MAX_LISTED).all())
    carteiras = (db.query(Carteira).filter(Carteira.tenant_id == principal.tenant_id,
                                           Carteira.project_id.in_([p.id for p in projects]))
                 .order_by(Carteira.name, Carteira.id).limit(MAX_LISTED * 10).all())
    return {"data": [{**_project_body(db, project),
                      "carteiras": [_carteira_body(c) for c in carteiras if c.project_id == project.id]}
                     for project in projects]}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(principal: Principal = Depends(settings_write)) -> None:
    """Retired (roadmap WB4 step 6, D-WB1): the Andar 42 team installs templates, from the platform console."""
    raise api_error(status.HTTP_403_FORBIDDEN, error_codes.ACCESS_DENIED,
                    "Templates are installed by the Andar 42 team.")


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


#: The longest text a label may arrive with, before it is trimmed and checked (`labels.MAX_LABEL`).
_LABEL_SENT = labels.MAX_LABEL * 2


class LabelsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    locale: Literal["pt-BR", "en-US"]
    labels: dict[Annotated[str, StringConstraints(pattern=r"^[a-z_]+(\.[a-z0-9_]+){1,2}$", max_length=140)],
                 Annotated[str, StringConstraints(max_length=_LABEL_SENT)] | None] = Field(min_length=1,
                                                                                                    max_length=200)


@router.get("/{project_id}/labels")
def project_labels(project_id: int, locale: Literal["pt-BR", "en-US"] = Query("pt-BR"),
                   principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The words the office may rename in `locale` (roadmap WB6): each with the template's word and the office's."""
    return {"data": labels.catalog(_project(db, principal, project_id), locale)}


@router.put("/{project_id}/labels")
def set_project_labels(project_id: int, body: LabelsIn, principal: Principal = Depends(settings_write),
                       db: Session = Depends(get_db)) -> dict:
    """Rename some words in one locale; `null` (or the template's word) restores the template's. Audited with the
    old and new words; applies at once to every read, past events included."""
    project = _project(db, principal, project_id)
    try:
        changes = labels.set_labels(project, body.locale, body.labels)
    except labels.LabelRefused as refused:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail={
            "code": error_codes.VALIDATION_FAILED, "message": "A word is not one the office may rename, or does not fit it.",
            "key": refused.key, "reason": refused.reason}) from None
    if changes:
        record_event(db, tenant_id=project.tenant_id, actor_user_id=principal.user_id, action="project.labels_changed",
                     resource_type="project", resource_id=project.id, details={"locale": body.locale, "changes": changes})
    body_out = labels.catalog(project, body.locale)
    db.commit()
    return {"data": body_out}


def _parameters_body(project: Project) -> list[dict]:
    declared = template_policies(template_ref(project)).parameters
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


@router.get("/{project_id}/automation")
def automation(project_id: int, principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """The tasks a rule may decide in the project: the level each runs at, the levels the template allows, and how
    often the rule decided, a person decided, and a person corrected what the rule accepted."""
    return {"data": automation_levels.steps(db, _project(db, principal, project_id))}


class LevelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    flow: Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)]
    node: Annotated[str, StringConstraints(pattern=r"^[a-z](?:_{1,2}[a-z0-9]|[a-z0-9])*$", max_length=200)]
    level: Level


@router.put("/{project_id}/automation")
def set_automation(project_id: int, body: LevelIn, principal: Principal = Depends(settings_write),
                   db: Session = Depends(get_db)) -> dict:
    """Choose how much of one task a person sees, among the levels its template allows; audited with the old and new
    levels. A change applies to the tasks opened after it."""
    project = _project(db, principal, project_id)
    try:
        automation_levels.set_level(db, principal.user_id, project, body.flow, body.node, body.level)
    except automation_levels.LevelRefused:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        "This step has no automation, or the template does not allow this level here.") from None
    steps = automation_levels.steps(db, project)
    db.commit()
    return {"data": steps}


@router.get("/{project_id}/model-profiles")
def read_model_profiles(project_id: int, principal: Principal = Depends(settings_admin),
                        db: Session = Depends(get_db)) -> dict:
    """The model profiles of the project's template, the model each uses, the tenant's models, and the tokens each
    step spent in the last days."""
    return {"data": model_profiles.profiles(db, _project(db, principal, project_id))}


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)]
    #: None: the tenant's default model.
    model: Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9.\-]*$", max_length=100)] | None


@router.put("/{project_id}/model-profiles")
def set_model_profile(project_id: int, body: ProfileIn, principal: Principal = Depends(settings_write),
                      db: Session = Depends(get_db)) -> dict:
    """Map one model profile to one of the tenant's models, or back to the default; audited with the old and new
    models. The steps that run after it use the new model."""
    project = _project(db, principal, project_id)
    try:
        model_profiles.set_profile(db, principal.user_id, project, body.profile, body.model)
    except model_profiles.ProfileRefused:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        "The template declares no such profile, or the tenant has no such model.") from None
    body_out = model_profiles.profiles(db, project)
    db.commit()
    return {"data": body_out}
