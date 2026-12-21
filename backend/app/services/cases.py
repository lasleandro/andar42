"""Cases: reserving a code before anything is written outside (roadmap FC4 step 5).

The code comes from the project's counter for the year, taken in the same transaction as the case row, so two
openings never get the same number and a failed one leaves no gap in use.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models import Case, CaseCounter
from .audit import record_event


def reserve_case(db: Session, *, tenant_id: int, project_id: int, title: str, prefix: str, reference: str | None = None,
                 carteira_id: int | None = None, restricted: bool = False, simulated: bool = False,
                 cause: str | None = None) -> Case:
    """A case in `reserved` state with the next code of the year (`PREFIX-YYYY-NNNN`); the caller commits."""
    year = datetime.now(timezone.utc).year
    number = db.scalar(insert(CaseCounter).values(tenant_id=tenant_id, project_id=project_id, year=year, last=1)
                       .on_conflict_do_update(constraint="uq_case_counters_year", set_={"last": CaseCounter.last + 1})
                       .returning(CaseCounter.last))
    case = Case(tenant_id=tenant_id, project_id=project_id, carteira_id=carteira_id, code=f"{prefix}-{year}-{number:04d}",
                reference=reference, title=title[:255], status="reserved", restricted=restricted, simulated=simulated)
    db.add(case)
    db.flush()
    record_event(db, tenant_id=tenant_id, actor_user_id=None, action="case.reserved", resource_type="case",
                 resource_id=case.id, case_id=case.id, cause=cause, details={"case_code": case.code})
    return case
