"""The virtual office (`/api/v1/office`, roadmap FC6 step 2): the projects a person may open as an office, and one
project's office, from the shared projection the panel's queue also reads.

A project is visible to a tenant admin, or to a person with a grant on it; any other project answers 404.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Project
from ..services import network, projection, team

router = APIRouter(prefix="/api/v1/office", tags=["office"])


@router.get("")
def office_projects(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The projects the person may open as an office."""
    projects = db.scalars(projection.visible_projects(principal).order_by(Project.name).limit(projection.MAX_ITEMS))
    return {"data": [{"id": p.id, "name": p.name, "template_key": p.template_key} for p in projects]}


def _visible_project(db: Session, principal: Principal, project_id: int) -> Project:
    project = db.scalars(projection.visible_projects(principal).where(Project.id == project_id)).one_or_none()
    if project is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
    return project


@router.get("/{project_id}")
def project_office(project_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The project's desks, each with its state and counts, and the items and stalled runs they count."""
    project = _visible_project(db, principal, project_id)
    return {"data": projection.office(db, principal, datetime.now(timezone.utc), project)}


@router.get("/{project_id}/team")
def project_team(project_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The project's people and agents by desk, with their avatars (FC6b step 8). No case data."""
    project = _visible_project(db, principal, project_id)
    return {"data": team.team(db, project, principal.user_id)}


@router.get("/{project_id}/network")
def project_network(project_id: int, days: int = Query(7), principal: Principal = Depends(get_principal),
                    db: Session = Depends(get_db)) -> dict:
    """Who passed cases to whom over the last day, week or 30 days (FC6b step 7), counting only the runs the person
    may see."""
    if days not in network.PERIODS:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "The period is 1, 7 or 30 days.")
    project = _visible_project(db, principal, project_id)
    return {"data": network.office_network(db, principal, project, days, datetime.now(timezone.utc))}
