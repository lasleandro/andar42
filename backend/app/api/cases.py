"""Cases, for the people whose grants cover them (`/api/v1/cases`): the list and the case page with its trail.

Any case outside the person's grants answers 404 (`services/panel.py`).
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Case, Project
from ..services import case_path, network, panel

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
def case_page(case_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """A case with its parties, entries, documents and trail, its path through the desks and its next steps."""
    page = panel.case_page(db, principal, case_id)
    if page is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Case not found.")
    runs = page.pop("run_ids")
    project = db.get(Project, db.get(Case, case_id).project_id)
    page["path"] = case_path.path(db, project, runs)
    page["handoffs"] = network.case_handoffs(db, project, runs)
    page["next"] = case_path.next_steps(db, project, runs, datetime.now(timezone.utc), principal.user_id)
    return {"data": page}
