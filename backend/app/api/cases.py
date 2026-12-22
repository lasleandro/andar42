"""Cases, for the people whose grants cover them (`/api/v1/cases`): the list and the case page with its trail.

Any case outside the person's grants answers 404 (`services/panel.py`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Case, Project
from ..services import assignment, case_path, case_plan, network, object_view, panel, provenance
from ..services.audit import record_event
from .office import EventsQuery, events_page

router = APIRouter(prefix="/api/v1/cases", tags=["cases"])

MAX_PAGE = 100


@router.get("")
def list_cases(search: str | None = Query(None, min_length=1, max_length=100), offset: int = Query(0, ge=0, le=10_000),
               limit: int = Query(50, ge=1, le=MAX_PAGE), principal: Principal = Depends(get_principal),
               db: Session = Depends(get_db)) -> dict:
    """The cases the person may see, the newest first; `search` matches code, reference or title."""
    cases, more = panel.cases(db, principal, search, limit, offset)
    return {"data": cases, "next": offset + limit if more else None}


@router.get("/{case_id}")
def case_page(case_id: int, locale: Literal["pt-BR", "en-US"] = Query("pt-BR"), principal: Principal = Depends(get_principal),
              db: Session = Depends(get_db)) -> dict:
    """A case with its parties, entries, documents and trail, its path through the desks, its next steps and its plan's
    milestones (roadmap ON5)."""
    page = panel.case_page(db, principal, case_id)
    if page is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Case not found.")
    runs = page.pop("run_ids")
    project = db.get(Project, db.get(Case, case_id).project_id)
    page["path"] = case_path.path(db, project, runs)
    page["handoffs"] = network.case_handoffs(db, project, runs)
    page["project_id"] = project.id  # its actor network is the project's, followed on this case (roadmap RA4)
    page["next"] = case_path.next_steps(db, project, runs, datetime.now(timezone.utc), principal.user_id)
    page["can_assign"] = assignment.is_manager(db, principal, project.id)
    page["milestones"] = case_plan.milestones(db, db.get(Case, case_id), locale)
    return {"data": page}


@router.get("/{case_id}/events")
def case_events(case_id: int, query: EventsQuery = Depends(), principal: Principal = Depends(get_principal),
                db: Session = Depends(get_db)) -> dict:
    """The case's history (roadmap EV5): the office's events of the case and of its entries, newest first."""
    case = panel.visible_cases(db, principal).filter(Case.id == case_id).one_or_none()
    if case is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Case not found.")
    return events_page(db, principal, db.get(Project, case.project_id), query, case_id=case.id)


@router.get("/{case_id}/provenance")
def case_provenance(case_id: int, include: Literal["ids", "values"] = Query("ids"),
                    principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> JSONResponse:
    """The case as W3C PROV in JSON-LD (roadmap ON6): ids and digests; with `include=values`, the values of its
    objects too, recorded in the trail as an export."""
    case = panel.visible_cases(db, principal).filter(Case.id == case_id).one_or_none()
    if case is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Case not found.")
    document = provenance.case_provenance(db, case, include_values=include == "values")
    if include == "values":
        record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="case.provenance_exported",
                     resource_type="case", resource_id=case.id, case_id=case.id, details={"include": include})
        db.commit()
    return JSONResponse(document, media_type="application/ld+json")


@router.get("/{case_id}/objects")
def case_objects(case_id: int, locale: Literal["pt-BR", "en-US"] = Query("pt-BR"), offset: int = Query(0, ge=0, le=10_000),
                 limit: int = Query(50, ge=1, le=MAX_PAGE), principal: Principal = Depends(get_principal),
                 db: Session = Depends(get_db)) -> dict:
    """The case's declared objects (roadmap ON1 step 4): current values, evidence and links, in the reader's words."""
    case = panel.visible_cases(db, principal).filter(Case.id == case_id).one_or_none()
    if case is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Case not found.")
    return object_view.case_objects(db, principal, case, locale, offset, limit)
