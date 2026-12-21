"""The deadline subflow's actions (roadmap FC5 step 3; H04, H05): suggest, let a person set and confirm, activate.

**Suggest.** From the case's latest extraction: the term as written (the template's term field), found in the
original; the start is the receipt of the entry that brought it; the calendar policy and the project's holidays give
the filing date, and the template's margins the others. Whatever cannot be computed is left empty for the person.
Earlier proposals of the case are discarded; when the case already has confirmed deadlines, the proposals are their
next revision. Nothing is active until a person confirms.

**Set.** The person who holds the confirmation task may change any proposal, or mark a kind as not applicable with
a reason (`PUT /api/v1/tasks/{id}/deadlines`).

**Activate.** After the confirmation, every kind must have a date or a reason. The proposals become current, the
previous revision of each kind becomes `superseded` (it keeps its value), and the person who decided the
confirmation is recorded as the one who confirmed.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import error_codes
from ..models import Case, Deadline, Entry, Evidence, Extraction, FlowTask, Project
from . import alerts
from .audit import record_event
from .calendar import business_days_before, due_at, parse_term, policy_of


class DeadlineRefused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def kinds_of(settings: dict[str, Any]) -> list[dict]:
    return list(settings["deadlines"]["kinds"])


def current(db: Session, case_id: int) -> dict[str, Deadline]:
    rows = db.scalars(select(Deadline).where(Deadline.case_id == case_id,
                                             Deadline.status.in_(("active", "not_applicable"))))
    return {d.kind: d for d in rows}


def proposed(db: Session, case_id: int) -> dict[str, Deadline]:
    return {d.kind: d for d in db.scalars(select(Deadline).where(Deadline.case_id == case_id,
                                                                 Deadline.status == "proposed"))}


def _term_evidence(db: Session, case_id: int, field: str) -> Evidence | None:
    latest = db.scalar(select(Extraction.id).where(Extraction.case_id == case_id).order_by(Extraction.id.desc()).limit(1))
    if latest is None:
        return None
    return db.scalars(select(Evidence).where(Evidence.extraction_id == latest, Evidence.field == field,
                                            Evidence.located.is_(True))).first()


def _computed(db: Session, entry: Entry, settings: dict, holidays: list[str]) -> tuple[dict[str, datetime | None], dict]:
    """The date of each kind, or None; and the basis shared by all of them."""
    policy_settings = settings["deadlines"]
    policy = policy_of(policy_settings, holidays)
    evidence = _term_evidence(db, entry.case_id, policy_settings["term_field"])
    term = parse_term(evidence.value, policy_settings["units"], policy) if evidence else None
    source = db.get(Entry, evidence.entry_id) if evidence and evidence.entry_id else entry
    basis = {"policy": policy_settings["policy_version"], "evidence_id": evidence.id if evidence else None,
             "term": evidence.value if evidence else None, "start": source.received_at.isoformat(),
             "unit": term.unit if term else None, "assumed_unit": term.assumed_unit if term else None}
    filing = due_at(source.received_at, term, policy) if term else None
    dates: dict[str, datetime | None] = {}
    for kind in kinds_of(settings):
        if kind.get("from") == "term":
            dates[kind["name"]] = filing
        else:
            dates[kind["name"]] = business_days_before(filing, kind["business_days_before"], policy) if filing else None
    return dates, basis


def suggest(db: Session, entry: Entry, settings: dict, now: datetime) -> str:
    """Propose the case's deadlines. `missing` when the filing date could not be computed, `at_limit` when it is
    closer than the policy's urgent window, `unchanged` when the case's current deadlines already hold these dates
    (nothing to confirm), otherwise `proposed`."""
    case_id = entry.case_id
    holidays = (db.get(Project, entry.project_id).settings or {}).get("holidays", [])
    dates, basis = _computed(db, entry, settings, holidays)
    confirmed = current(db, case_id)
    if confirmed and all(v is not None and k in confirmed and confirmed[k].due_at == v for k, v in dates.items()):
        return "unchanged"
    db.execute(update(Deadline).where(Deadline.case_id == case_id, Deadline.status == "proposed")
               .values(status="discarded"))
    for kind, value in dates.items():
        previous = confirmed.get(kind)
        db.add(Deadline(tenant_id=entry.tenant_id, case_id=case_id, kind=kind, due_at=value, status="proposed",
                        revision=previous.revision + 1 if previous else 1, previous_id=previous.id if previous else None,
                        basis=basis))
    db.flush()
    record_event(db, tenant_id=entry.tenant_id, actor_user_id=None, action="deadline.proposed", resource_type="case",
                 resource_id=case_id, case_id=case_id, cause=f"entry:{entry.id}",
                 details={kind: value.isoformat() if value else None for kind, value in dates.items()})
    filing = next((dates[k["name"]] for k in kinds_of(settings) if k.get("from") == "term"), None)
    if filing is None:
        return "missing"
    if filing - now < timedelta(hours=settings["deadlines"]["urgent_within_hours"]):
        return "at_limit"
    return "proposed"


def set_proposals(db: Session, case: Case, settings: dict, actor_user_id: int, values: list[dict]) -> None:
    """A person's proposals: a date, or not applicable with a reason, per kind. The caller commits."""
    names = {k["name"] for k in kinds_of(settings)}
    if any(v["kind"] not in names for v in values):
        raise DeadlineRefused(error_codes.VALIDATION_FAILED)
    open_ = proposed(db, case.id)
    confirmed = current(db, case.id)
    for value in values:
        row = open_.get(value["kind"])
        if row is None:
            previous = confirmed.get(value["kind"])
            row = Deadline(tenant_id=case.tenant_id, case_id=case.id, kind=value["kind"], status="proposed",
                           revision=previous.revision + 1 if previous else 1,
                           previous_id=previous.id if previous else None, basis={})
            db.add(row)
        row.due_at = value.get("due_at")
        row.reason = value.get("not_applicable_reason")
        row.basis = {**(row.basis or {}), "set_by_person": True}
        row.proposed_by = actor_user_id
    db.flush()
    record_event(db, tenant_id=case.tenant_id, actor_user_id=actor_user_id, action="deadline.proposal_set",
                 resource_type="case", resource_id=case.id, case_id=case.id,
                 details={v["kind"]: v["due_at"].isoformat() if v.get("due_at") else "not_applicable" for v in values})


def activate(db: Session, entry: Entry, settings: dict, run_id: int | None) -> str:
    """Make the confirmed proposals current. `incomplete` when a kind has neither a date nor a reason."""
    case_id = entry.case_id
    open_ = proposed(db, case_id)
    names = [k["name"] for k in kinds_of(settings)]
    if not open_ and all(name in current(db, case_id) for name in names):
        return "active"  # another run of the same case confirmed them
    if any(name not in open_ or (open_[name].due_at is None and not open_[name].reason) for name in names):
        return "incomplete"
    confirmed_by = db.scalar(select(FlowTask.decided_by).where(FlowTask.run_id == run_id, FlowTask.status == "decided")
                             .order_by(FlowTask.decided_at.desc()).limit(1)) if run_id else None
    now = datetime.now(timezone.utc)
    previous = current(db, case_id)
    for name in names:
        if name in previous:
            previous[name].status = "superseded"
    db.flush()
    for name in names:
        row = open_[name]
        row.status = "active" if row.due_at is not None else "not_applicable"
        row.confirmed_by, row.confirmed_at = confirmed_by, now
    db.flush()
    record_event(db, tenant_id=entry.tenant_id, actor_user_id=None, action="deadline.activated", resource_type="case",
                 resource_id=case_id, case_id=case_id, cause=f"run:{run_id}" if run_id else f"entry:{entry.id}",
                 details={name: open_[name].due_at.isoformat() if open_[name].due_at else "not_applicable"
                          for name in names} | {"confirmed_by": confirmed_by})
    alerts.schedule(db, db.get(Case, case_id), settings, now)
    return "active"
