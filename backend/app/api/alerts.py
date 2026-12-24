"""A person's alerts (`/api/v1/alerts`): the ones delivered and not yet acknowledged, and the acknowledgement.

Only the person's own alerts about cases their grants still cover; any other alert answers 404. Acknowledging twice
answers the first acknowledgement.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Alert, Case, Project
from ..services import alerts, panel
from ..services.templates import template_ref, template_settings
from .guards import member_write

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])

MAX_PAGE = 50


def _body(alert: Alert, case: Case, settings: dict) -> dict:
    return {"id": alert.id, "case_id": case.id, "case_code": case.code, "kind": alert.kind,
            "subject_key": alert.subject_key, "title": alerts.title(alert, case, settings),
            "due_at": alert.due_at.isoformat() if alert.due_at else None, "status": alert.status,
            "escalation": alert.escalation_of is not None,
            "delivered_at": alert.delivered_at.isoformat() if alert.delivered_at else None,
            "acknowledged_at": alert.acknowledged_at.isoformat() if alert.acknowledged_at else None}


def _visible(db: Session, principal: Principal, case_id: int) -> tuple[Case, dict] | None:
    case = panel.visible_cases(db, principal).filter(Case.id == case_id).one_or_none()
    if case is None:
        return None
    return case, template_settings(template_ref(db.get(Project, case.project_id)))


@router.get("")
def my_alerts(limit: int = Query(20, ge=1, le=MAX_PAGE), principal: Principal = Depends(get_principal),
              db: Session = Depends(get_db)) -> dict:
    """The person's alerts waiting for acknowledgement, the nearest date first."""
    bodies = []
    for alert in alerts.open_alerts(db, principal.user_id, limit):
        seen = _visible(db, principal, alert.case_id)
        if seen is not None:
            bodies.append(_body(alert, *seen))
    return {"data": bodies}


@router.post("/{alert_id}/acknowledgements")
def acknowledge(alert_id: int, principal: Principal = Depends(member_write), db: Session = Depends(get_db)) -> dict:
    """Record that the person took notice of the alert."""
    alert = alerts.acknowledge(db, principal.user_id, alert_id, datetime.now(timezone.utc))
    seen = _visible(db, principal, alert.case_id) if alert is not None else None
    if seen is None:
        db.rollback()
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Alert not found.")
    db.commit()
    principal.bind(db)
    return {"data": _body(alert, *seen)}
