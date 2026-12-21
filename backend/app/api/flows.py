"""Flow versions and runs of a project, for the tenant's administrators (roadmap FC3 steps 7 and 8).

- `POST /api/v1/projects/{id}/flows` publishes a YAML definition as the next immutable version; the answer lists every
  publication rule it breaks.
- `GET /api/v1/projects/{id}/flows` lists the published versions.
- `POST /api/v1/projects/{id}/runs` starts a run on a version (the latest unless one is named); `simulation` runs the
  same graph with connectors that only record what they would do.
- `GET /api/v1/runs/{id}` shows a run: its status, its path, its tasks and its effects (intended, for a simulation).
- `GET /api/v1/flow-versions/{id}/graph` gives a version's nodes and edges, for the read-only flow view (FC6 step 3).

Writes need an `Idempotency-Key`.
"""

from __future__ import annotations

from typing import Annotated, Union

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..flows.definition import FlowDefinition
from ..flows.validator import edges
from ..models import FlowEffect, FlowRun, FlowTask, FlowVersion, NodeActivation, Project
from ..services import flow_runs
from ..services.idempotency import run_once
from .guards import tenant_admin, tenant_admin_write

router = APIRouter(prefix="/api/v1", tags=["flows"])

MAX_LISTED = 200
_REFUSALS = {
    error_codes.FLOW_INVALID: (status.HTTP_422_UNPROCESSABLE_CONTENT, "The definition breaks the publication rules."),
    error_codes.FLOW_VERSION_NOT_NEXT: (status.HTTP_409_CONFLICT, "That version number is not the next one."),
    error_codes.VALIDATION_FAILED: (status.HTTP_400_BAD_REQUEST, "The run's inputs do not match the flow."),
    error_codes.NOT_FOUND: (status.HTTP_404_NOT_FOUND, "Flow or carteira not found."),
}

InputValue = Union[Annotated[str, StringConstraints(max_length=500)], int, bool]


class PublishIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: The flow's YAML text.
    definition: str = Field(min_length=1, max_length=200_000)


class StartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    flow_key: str = Field(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)
    version: int | None = Field(default=None, ge=1)
    carteira_id: int | None = Field(default=None, ge=1)
    inputs: dict[Annotated[str, StringConstraints(max_length=63)], InputValue] = Field(default_factory=dict, max_length=50)
    simulation: bool = False


def _refused(refused: flow_runs.FlowRefused) -> HTTPException:
    status_code, message = _REFUSALS[refused.code]
    return HTTPException(status_code=status_code,
                         detail={"code": refused.code, "message": message, "problems": refused.problems})


def _project(db: Session, principal: Principal, project_id: int) -> Project:
    project = db.query(Project).filter(Project.tenant_id == principal.tenant_id, Project.id == project_id).one_or_none()
    if project is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
    return project


def _version_body(version: FlowVersion) -> dict:
    return {"id": version.id, "flow_key": version.flow_key, "version": version.version, "title": version.title,
            "digest": version.digest, "published_at": version.published_at.isoformat()}


@router.get("/projects/{project_id}/flows")
def list_versions(project_id: int, principal: Principal = Depends(tenant_admin), db: Session = Depends(get_db)) -> dict:
    """The project's published versions, newest first."""
    _project(db, principal, project_id)
    versions = (db.query(FlowVersion).filter(FlowVersion.tenant_id == principal.tenant_id,
                                             FlowVersion.project_id == project_id)
                .order_by(FlowVersion.flow_key, FlowVersion.version.desc()).limit(MAX_LISTED).all())
    return {"data": [_version_body(v) for v in versions]}


@router.post("/projects/{project_id}/flows", status_code=status.HTTP_201_CREATED)
def publish_version(project_id: int, body: PublishIn, request: Request, principal: Principal = Depends(tenant_admin_write),
                    db: Session = Depends(get_db)) -> JSONResponse:
    """Publish the next version of a flow."""

    def create() -> tuple[int, dict]:
        _project(db, principal, project_id)
        try:
            version = flow_runs.publish(db, principal, project_id, body.definition)
        except flow_runs.FlowRefused as refused:
            raise _refused(refused) from None
        return status.HTTP_201_CREATED, {"data": _version_body(version)}

    return run_once(db, principal, request, {"project_id": project_id, **body.model_dump()}, create)


@router.post("/projects/{project_id}/runs", status_code=status.HTTP_201_CREATED)
def start_run(project_id: int, body: StartIn, request: Request, principal: Principal = Depends(tenant_admin_write),
              db: Session = Depends(get_db)) -> JSONResponse:
    """Start a run; the worker moves it on."""

    def create() -> tuple[int, dict]:
        _project(db, principal, project_id)
        try:
            run = flow_runs.start(db, principal, project_id, body.flow_key, body.version, body.carteira_id, body.inputs,
                                  body.simulation)
        except flow_runs.FlowRefused as refused:
            raise _refused(refused) from None
        return status.HTTP_201_CREATED, {"data": _run_body(db, run)}

    return run_once(db, principal, request, {"project_id": project_id, **body.model_dump()}, create)


def _run_body(db: Session, run: FlowRun) -> dict:
    version = db.get(FlowVersion, run.flow_version_id)
    path = db.query(NodeActivation).filter(NodeActivation.run_id == run.id).order_by(NodeActivation.id).all()
    tasks = db.query(FlowTask).filter(FlowTask.run_id == run.id).order_by(FlowTask.id).all()
    effects = db.query(FlowEffect).filter(FlowEffect.run_id == run.id).order_by(FlowEffect.id).all()
    return {
        "id": run.id, "project_id": run.project_id, "carteira_id": run.carteira_id, "flow_version_id": version.id,
        "flow_key": version.flow_key,
        "version": version.version, "status": run.status, "outcome": run.outcome, "simulation": run.simulation,
        "path": [{"node": a.node, "visit": a.visit, "entered_at": a.entered_at.isoformat()} for a in path],
        "tasks": [{"id": t.id, "node": t.node, "visit": t.visit, "role": t.role, "status": t.status,
                   "decision": t.decision} for t in tasks],
        "effects": [{"node": e.node, "visit": e.visit, "capability": e.capability, "status": e.status,
                     "receipt": e.receipt} for e in effects],
    }


@router.get("/runs/{run_id}")
def get_run(run_id: int, principal: Principal = Depends(tenant_admin), db: Session = Depends(get_db)) -> dict:
    run = db.query(FlowRun).filter(FlowRun.tenant_id == principal.tenant_id, FlowRun.id == run_id).one_or_none()
    if run is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Run not found.")
    return {"data": _run_body(db, run)}


def _graph_node(key: str, node) -> dict:
    extra = {name: getattr(node, name) for name in ("role", "capability", "outcome") if hasattr(node, name)}
    return {"key": key, "type": node.type, "title": node.title} | extra


@router.get("/flow-versions/{version_id}/graph")
def version_graph(version_id: int, principal: Principal = Depends(tenant_admin), db: Session = Depends(get_db)) -> dict:
    """A published version's nodes and edges (each labelled with the decision, outcome or condition taken)."""
    version = (db.query(FlowVersion).filter(FlowVersion.tenant_id == principal.tenant_id, FlowVersion.id == version_id)
               .one_or_none())
    if version is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Flow version not found.")
    definition = FlowDefinition.model_validate(version.definition)
    return {"data": {**_version_body(version), "start": definition.start,
                     "nodes": [_graph_node(key, node) for key, node in definition.nodes.items()],
                     "edges": [{"source": key, "target": target, "label": label}
                               for key, node in definition.nodes.items() for label, target in edges(node)]}}
