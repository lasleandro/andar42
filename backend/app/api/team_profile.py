"""The team's profile (roadmap TP3 and TP4), for the office's administrator and gestor de configuração.

`/api/v1/team-profile` reads and replaces the office's lists of professions and seniorities; a member's profile is set
at `/api/v1/members/{id}/profile` and a desk agent's at `/api/v1/projects/{id}/agents/{desk}/profile`. The profile
only describes (decision D-TP1): nothing reads it to allow or refuse anything.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Project, Tenant, TenantMembership
from ..services import desks, team_profile
from .guards import settings_admin, settings_write

router = APIRouter(prefix="/api/v1", tags=["team-profile"])

Key = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")]


class EntryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Key | None = None
    name: Annotated[str, StringConstraints(max_length=team_profile.MAX_NAME, strip_whitespace=True)]


class ListsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    professions: list[EntryIn] = Field(max_length=team_profile.MAX_ENTRIES)
    seniorities: list[EntryIn] = Field(max_length=team_profile.MAX_ENTRIES)


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profession: Key | None = None
    seniority: Key | None = None


def _refused(refused: team_profile.ProfileRefused):
    if isinstance(refused, team_profile.ProfileInUse):
        return api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "Someone holds an entry that was left out.")
    return api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "Check the names and the keys.")


@router.get("/team-profile")
def read_lists(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    return {"data": team_profile.lists(db.get(Tenant, principal.tenant_id))}


@router.put("/team-profile")
def replace_lists(body: ListsIn, principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> dict:
    """Keep the lists as sent; an entry anyone holds cannot be left out (409)."""
    try:
        lists = team_profile.replace(db, db.get(Tenant, principal.tenant_id), body.model_dump(), principal.user_id)
    except team_profile.ProfileRefused as refused:
        raise _refused(refused) from None
    db.commit()
    return {"data": lists}


@router.put("/members/{membership_id}/profile")
def set_member_profile(membership_id: int, body: ProfileIn, principal: Principal = Depends(settings_write),
                       db: Session = Depends(get_db)) -> dict:
    membership = db.query(TenantMembership).filter(TenantMembership.tenant_id == principal.tenant_id,
                                                   TenantMembership.id == membership_id).one_or_none()
    if membership is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Member not found.")
    try:
        profile = team_profile.set_member(db, db.get(Tenant, principal.tenant_id), membership, body.model_dump(), principal.user_id)
    except team_profile.ProfileRefused as refused:
        raise _refused(refused) from None
    db.commit()
    return {"data": profile}


@router.put("/projects/{project_id}/agents/{desk_key}/profile")
def set_agent_profile(project_id: int, desk_key: str, body: ProfileIn, principal: Principal = Depends(settings_write),
                      db: Session = Depends(get_db)) -> dict:
    project = db.query(Project).filter(Project.tenant_id == principal.tenant_id, Project.id == project_id).one_or_none()
    if project is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
    try:
        profile = team_profile.set_agent(db, db.get(Tenant, principal.tenant_id), project, desk_key, body.model_dump(),
                                         principal.user_id)
    except desks.UnknownDesk:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Desk agent not found.") from None
    except team_profile.ProfileRefused as refused:
        raise _refused(refused) from None
    db.commit()
    return {"data": profile}
