"""What the panel shows (roadmap FC4 step 7): a person's queue of open tasks, a task with the entry it is about, and
the cases a person may see, with their trail.

A person sees a task when they may decide it (`flow_tasks.decidable_tasks`), and a case when they administer the
tenant or a grant of theirs covers the case's project (and carteira). The queue itself is the shared projection's
(`projection.py`), built from the helpers here.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import exists, or_
from sqlalchemy.orm import Query, Session

from ..core.access import Principal
from .. import error_codes
from ..models import (AccessGrant, Case, Deadline, DocumentReference, Draft, Entry, FlowEffect, FlowRun, FlowTask, Party,
                      Project)
from . import deadlines, draft_view, team
from .audit import record_event
from .flow_tasks import decidable_tasks
from .linking import entry_reference, link_entry, name_key
from .templates import template_ref, template_settings

#: A task due within this time is at risk.
SOON = timedelta(hours=4)
CANDIDATES = 10
BODY_LIMIT = 20_000
DRIVE_FILE_URL = "https://drive.google.com/file/d/"
#: The run input naming the entry a run is about (as `flow_runs.start_for_entries` stores it).
ENTRY_INPUT = "inputs.entry"


class PanelRefused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def risk(due_at: datetime, now: datetime) -> str:
    if due_at <= now:
        return "late"
    return "soon" if due_at - now <= SOON else "on_time"


def visible_cases(db: Session, principal: Principal) -> Query:
    query = db.query(Case).filter(Case.tenant_id == principal.tenant_id)
    if "tenant_admin" in principal.roles:
        return query
    return query.filter(exists().where(
        AccessGrant.membership_id == principal.membership_id, AccessGrant.project_id == Case.project_id,
        or_(AccessGrant.carteira_id.is_(None), AccessGrant.carteira_id == Case.carteira_id)))


def entry_id_of(run: FlowRun) -> int | None:
    value = str((run.inputs or {}).get(ENTRY_INPUT, ""))
    return int(value) if value.isdigit() else None


def _case_body(case: Case) -> dict[str, Any]:
    return {"id": case.id, "code": case.code, "reference": case.reference, "title": case.title, "status": case.status,
            "simulated": case.simulated, "folder_id": case.drive_folder_id,
            "opened_at": case.opened_at.isoformat() if case.opened_at else None}


def _entry_summary(entry: Entry, case: Case | None) -> dict[str, Any]:
    return {"id": entry.id, "source": entry.source, "sender": entry.sender, "subject": entry.subject,
            "received_at": entry.received_at.isoformat(), "status": entry.status,
            "case": {"id": case.id, "code": case.code} if case else None}


def task_summary(task: FlowTask, run: FlowRun, entry: Entry | None, case: Case | None, now: datetime) -> dict[str, Any]:
    return {"id": task.id, "run_id": task.run_id, "node": task.node, "title": task.title, "role": task.role,
            "decisions": task.decisions, "bound_digest": task.bound_digest, "due_at": task.due_at.isoformat(),
            "risk": risk(task.due_at, now), "status": task.status, "decision": task.decision,
            "simulation": run.simulation, "entry": _entry_summary(entry, case) if entry else None,
            "assignee_user_id": task.assignee_user_id, "assignment_reason": task.assignment_reason}


def with_assignees(db: Session, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each task's person (roadmap EV2), with name and character, or None while it waits in the department's queue."""
    people = {p["user_id"]: p for p in team.people_by_id(db, sorted({i["assignee_user_id"] for i in items
                                                                     if i.get("assignee_user_id")}))}
    for item in items:
        item["assignee"] = people.get(item.get("assignee_user_id"))
    return items


def entries_and_cases(db: Session, runs: list[FlowRun]) -> tuple[dict[int, Entry], dict[int, Case]]:
    entry_ids = {entry_id_of(run) for run in runs} - {None}
    entries = {e.id: e for e in db.query(Entry).filter(Entry.id.in_(entry_ids))} if entry_ids else {}
    case_ids = {e.case_id for e in entries.values()} - {None}
    cases = {c.id: c for c in db.query(Case).filter(Case.id.in_(case_ids))} if case_ids else {}
    return entries, cases


def _documents(db: Session, entry_ids: list[int]) -> dict[int, list[dict]]:
    documents: dict[int, list[dict]] = {i: [] for i in entry_ids}
    for d in db.query(DocumentReference).filter(DocumentReference.entry_id.in_(entry_ids)).order_by(DocumentReference.id):
        documents[d.entry_id].append({"id": d.id, "filename": d.filename, "mime_type": d.mime_type, "size": d.size,
                                      "url": f"{DRIVE_FILE_URL}{d.drive_file_id}/view" if d.drive_file_id else None})
    return documents


def _candidates(db: Session, principal: Principal, entry: Entry) -> list[dict]:
    """Cases of the entry's project the entry may be about: by its reference or by a party it names."""
    conditions = []
    template_key = template_ref(db.get(Project, entry.project_id))
    reference = entry_reference(entry, template_settings(template_key)["link"]["reference_pattern"])
    if reference:
        conditions.append(Case.reference == reference)
    party = (entry.fields or {}).get("party_name", "").strip()
    if party:
        conditions.append(exists().where(Party.case_id == Case.id, Party.name_key == name_key(party)))
    if not conditions:
        return []
    cases = (visible_cases(db, principal).filter(Case.project_id == entry.project_id, or_(*conditions))
             .order_by(Case.id.desc()).limit(CANDIDATES).all())
    parties = _parties(db, [c.id for c in cases])
    return [_case_body(c) | {"parties": parties[c.id]} for c in cases]


def _parties(db: Session, case_ids: list[int]) -> dict[int, list[dict]]:
    parties: dict[int, list[dict]] = {i: [] for i in case_ids}
    for p in db.query(Party).filter(Party.case_id.in_(case_ids)).order_by(Party.id):
        parties[p.case_id].append({"name": p.name, "document": p.document})
    return parties


def _deadlines(db: Session, case_id: int, statuses: tuple[str, ...]) -> list[dict]:
    rows = db.query(Deadline).filter(Deadline.case_id == case_id, Deadline.status.in_(statuses)).order_by(Deadline.id).all()
    return [{"id": d.id, "kind": d.kind, "due_at": d.due_at.isoformat() if d.due_at else None, "status": d.status,
             "revision": d.revision, "previous_id": d.previous_id, "reason": d.reason, "basis": d.basis}
            for d in rows]


def _decidable(db: Session, principal: Principal, task_id: int) -> tuple[FlowTask, FlowRun, Entry | None] | None:
    task = decidable_tasks(db, principal).filter(FlowTask.id == task_id).one_or_none()
    if task is None:
        return None
    run = db.get(FlowRun, task.run_id)
    entry_id = entry_id_of(run)
    return task, run, db.get(Entry, entry_id) if entry_id else None


def task_detail(db: Session, principal: Principal, task_id: int, now: datetime) -> dict | None:
    """A task the person may decide, with its entry, the link proposed and the cases it may be about."""
    found = _decidable(db, principal, task_id)
    if found is None:
        return None
    task, run, entry = found
    case = db.get(Case, entry.case_id) if entry and entry.case_id else None
    body = with_assignees(db, [task_summary(task, run, entry, case, now) | {"bound": task.bound}])[0]
    body["mine"] = task.assignee_user_id in (None, principal.user_id)
    if entry is None:
        return body
    proposal = (db.query(FlowEffect.receipt).filter(FlowEffect.run_id == run.id,
                                                    FlowEffect.capability == "entry.propose_link").scalar() or {})
    body["entry"] |= {"text": (entry.body_text or "")[:BODY_LIMIT], "fields": entry.fields or {},
                      "documents": _documents(db, [entry.id])[entry.id],
                      "proposed_link": proposal.get("outputs", {}).get("link")}
    body["candidates"] = _candidates(db, principal, entry)
    if case is not None:
        body["deadlines"] = _deadlines(db, case.id, ("proposed", "active", "not_applicable"))
    draft = draft_view.for_task(db, task)
    if draft is not None:
        body["draft"] = draft
    return body


def set_draft(db: Session, principal: Principal, task_id: int, document_link: str | None,
              recipients: list[str] | None) -> bool:
    """Link a document or set the recipients of the open task's draft. False when the task is not the person's or
    its run has no draft; the caller commits."""
    found = _decidable(db, principal, task_id)
    if found is None:
        return False
    try:
        return draft_view.update(db, principal, found[0], document_link, recipients) is not None
    except draft_view.DraftRefused as refused:
        raise PanelRefused(refused.code) from None


def choose_case(db: Session, principal: Principal, task_id: int, case_id: int) -> Entry | None:
    """Link the entry of an open task to a case the person chose (triage: the entry is about an existing case).
    None when the task or the case is not the person's to see; the caller commits."""
    found = _decidable(db, principal, task_id)
    if found is None or found[2] is None:
        return None
    task, run, entry = found
    if task.status != "open":
        raise PanelRefused(error_codes.TASK_NOT_OPEN)
    case = visible_cases(db, principal).filter(Case.id == case_id, Case.project_id == entry.project_id).one_or_none()
    if case is None:
        return None
    if entry.status == "linked" and entry.case_id != case.id:
        raise PanelRefused(error_codes.CONFLICT)
    link_entry(db, entry, case.id)
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="entry.case_chosen",
                 resource_type="entry", resource_id=entry.id, case_id=case.id, cause=f"run:{run.id}",
                 details={"task_id": task.id, "case_code": case.code})
    return entry


def set_deadlines(db: Session, principal: Principal, task_id: int, values: list[dict]) -> Case | None:
    """The proposals of the open task's case, as the person sets them before confirming. None when the task is not
    the person's or its entry has no case; the caller commits."""
    found = _decidable(db, principal, task_id)
    if found is None or found[2] is None or found[2].case_id is None:
        return None
    task, _, entry = found
    if task.status != "open":
        raise PanelRefused(error_codes.TASK_NOT_OPEN)
    case = db.get(Case, entry.case_id)
    try:
        deadlines.set_proposals(db, case, template_settings(template_ref(db.get(Project, case.project_id))),
                                principal.user_id, values)
    except deadlines.DeadlineRefused as refused:
        raise PanelRefused(refused.code) from None
    return case


def cases(db: Session, principal: Principal, search: str | None, limit: int, offset: int) -> tuple[list[dict], bool]:
    """The cases the person may see, the newest first, optionally those whose code, reference (process number), title
    or a party's name has `search` (the header's search, FC6b step 1)."""
    query = visible_cases(db, principal)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        party = exists().where(Party.case_id == Case.id, Party.name.ilike(pattern, escape="\\"))
        query = query.filter(or_(party, *(column.ilike(pattern, escape="\\") for column in (Case.code, Case.reference, Case.title))))
    rows = query.order_by(Case.id.desc()).offset(offset).limit(limit + 1).all()
    return [_case_body(c) for c in rows[:limit]], len(rows) > limit


def case_run_ids(db: Session, project_id: int, entry_ids: list[int], case_id: int) -> list[int]:
    """The runs of a case: those started for its entries, and those started on it (roadmap ON5)."""
    on_entries = FlowRun.inputs[ENTRY_INPUT].as_string().in_([str(i) for i in entry_ids])
    return [run_id for (run_id,) in db.query(FlowRun.id).filter(
        FlowRun.project_id == project_id, or_(FlowRun.case_id == case_id, on_entries) if entry_ids else
        FlowRun.case_id == case_id).order_by(FlowRun.id)]


def case_page(db: Session, principal: Principal, case_id: int) -> dict | None:
    """A case the person may see: its parties, its entries with their documents, its drafts and sends. Its history is
    the office's events of the case (`GET /api/v1/cases/{id}/events`, roadmap EV5)."""
    case = visible_cases(db, principal).filter(Case.id == case_id).one_or_none()
    if case is None:
        return None
    entries = db.query(Entry).filter(Entry.case_id == case.id).order_by(Entry.received_at).all()
    entry_ids = [e.id for e in entries]
    documents = _documents(db, entry_ids)
    runs = case_run_ids(db, case.project_id, entry_ids, case.id)
    return _case_body(case) | {
        "parties": _parties(db, [case.id])[case.id],
        "entries": [_entry_summary(e, case) | {"documents": documents[e.id]} for e in entries],
        "deadlines": _deadlines(db, case.id, ("proposed", "active", "not_applicable", "superseded")),
        "drafts": [draft_view.draft_body(db, d) for d in db.query(Draft).filter(Draft.case_id == case.id).order_by(Draft.id)],
        "sends": draft_view.sends_of_case(db, case.id, template_settings(template_ref(db.get(Project, case.project_id)))),
        "run_ids": runs,
    }
