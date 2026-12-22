"""The virtual office (`/api/v1/office`, roadmap FC6 step 2): the projects a person may open as an office, and one
project's office, from the shared projection the panel's queue also reads.

A project is visible to a tenant admin, or to a person with a grant on it; any other project answers 404.
"""

from __future__ import annotations

from datetime import datetime, timezone

from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Case, Entry, Project
from ..services import actor_network, data_center, event_feed, network, panel, projection, station_work, stations, team
from .guards import work_scope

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
def project_office(project_id: int, scope: str = Depends(work_scope), principal: Principal = Depends(get_principal),
                   db: Session = Depends(get_db)) -> dict:
    """The project's desks, each with its state and counts, and the items and stalled runs they count: the person's
    own tasks, or with a manager's `scope=office` the whole team's (roadmap MR0)."""
    project = _visible_project(db, principal, project_id)
    return {"data": projection.office(db, principal, datetime.now(timezone.utc), project, scope)}


@router.get("/{project_id}/team")
def project_team(project_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The project's people and agents by desk, with their avatars (FC6b step 8). No case data."""
    project = _visible_project(db, principal, project_id)
    return {"data": team.team(db, project, principal.user_id)}


@router.get("/{project_id}/stations")
def project_stations(project_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The project's teams as the room seats them (roadmap OR1): people and agents together, each person with the
    grant that seats them. No case data."""
    project = _visible_project(db, principal, project_id)
    return {"data": stations.stations(db, project, principal.user_id)}


@router.get("/{project_id}/stations/{station_key}/tasks")
def station_tasks(project_id: int, station_key: str, offset: int = Query(0, ge=0, le=projection.MAX_ITEMS),
                  limit: int = Query(100, ge=1, le=100), principal: Principal = Depends(get_principal),
                  db: Session = Depends(get_db)) -> dict:
    """The open work of one of the project's areas (roadmap EN3): its functions' open tasks, on the runs the person
    sees, the nearest due first, with the counts of all of them."""
    project = _visible_project(db, principal, project_id)
    items = station_work.station_tasks(db, principal, project, station_key, datetime.now(timezone.utc))
    if items is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Station not found.")
    return {"data": items[offset:offset + limit], "next": offset + limit if len(items) > offset + limit else None,
            "counts": station_work.counts(items)}


def _followed_runs(db: Session, principal: Principal, project: Project, case_id: int) -> list[int]:
    """The runs of a case the person may see in this project (roadmap RA4); 404 otherwise."""
    case = panel.visible_cases(db, principal).filter(Case.id == case_id, Case.project_id == project.id).one_or_none()
    if case is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Case not found.")
    entry_ids = [entry_id for (entry_id,) in db.query(Entry.id).filter(Entry.case_id == case.id)]
    return panel.case_run_ids(db, project.id, entry_ids, case.id)


@router.get("/{project_id}/network")
def project_network(project_id: int, days: int = Query(7), locale: Literal["pt-BR", "en-US"] = Query("pt-BR"),
                    case_id: int | None = Query(None, ge=1), principal: Principal = Depends(get_principal),
                    db: Session = Depends(get_db)) -> dict:
    """The office's actor network over the last day, week or 30 days (roadmap RA1): the people, agents and systems,
    what each did and where, and who passed cases to whom (FC6b step 7). Counted over what the person may see; of one
    case with `case_id` (RA4)."""
    if days not in network.PERIODS:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, "The period is 1, 7 or 30 days.")
    project = _visible_project(db, principal, project_id)
    runs = _followed_runs(db, principal, project, case_id) if case_id is not None else None
    now = datetime.now(timezone.utc)
    return {"data": network.office_network(db, principal, project, days, now, runs)
            | actor_network.actor_network(db, principal, project, days, now, locale, case_id, runs)}


@router.get("/{project_id}/data-center")
def project_data_center(project_id: int, after: int | None = Query(None, ge=0), principal: Principal = Depends(get_principal),
                        db: Session = Depends(get_db)) -> dict:
    """The room's data center (roadmap DC0): a rack per outside system the project's agents work in and per AI
    assistant the office allows, and the agents' trips to them since `after`, as the person may see them."""
    project = _visible_project(db, principal, project_id)
    return {"data": data_center.data_center(db, principal, project, after)}


class EventsQuery(BaseModel):
    """The Eventos view's filters and paging (roadmap EV3). Unknown keys are refused."""

    model_config = ConfigDict(extra="forbid")
    before: int | None = Field(None, ge=1, description="cursor: the next_cursor of the previous page")
    after: int | None = Field(None, ge=0, description="what is new since this id")
    limit: int = Field(50, ge=1, le=event_feed.MAX_PAGE)
    case_id: int | None = Field(None, ge=1)
    desk: str | None = Field(None, pattern=r"^[a-z][a-z0-9_]{0,62}$")
    role: str | None = Field(None, pattern=r"^[a-z][a-z0-9_]{0,62}$")
    member: int | None = Field(None, ge=1)
    agent: str | None = Field(None, pattern=r"^[a-z][a-z0-9_]{0,62}$")
    verb: str | None = Field(None, pattern=r"^[a-z_]{1,32}$")
    since: AwareDatetime | None = None
    until: AwareDatetime | None = None
    mine: bool = False
    locale: Literal["pt-BR", "en-US"] = "pt-BR"


def events_page(db: Session, principal: Principal, project: Project, query: EventsQuery, case_id: int | None = None) -> dict:
    """One page of events as both the office's feed and a case's history answer it."""
    filters = event_feed.Filters(case_id=case_id or query.case_id, desk=query.desk, role=query.role, member=query.member,
                                 agent=query.agent, verb=query.verb, since=query.since, until=query.until, mine=query.mine)
    try:
        rows, cursor = event_feed.feed(db, principal, project, filters, before=query.before, after=query.after,
                                       limit=query.limit, locale=query.locale)
    except event_feed.FilterRefused as refused:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED,
                        f"This project has no such {refused}.") from None
    return {"data": rows, "next_cursor": cursor}


@router.get("/{project_id}/events")
def project_events(project_id: int, query: EventsQuery = Depends(), principal: Principal = Depends(get_principal),
                   db: Session = Depends(get_db)) -> dict:
    """What happened in the project's work, newest first, as the person may see it (roadmap EV3): an event of a
    case if they see the case; an event before any case if their grant covers the whole project."""
    project = _visible_project(db, principal, project_id)
    return events_page(db, principal, project, query)
