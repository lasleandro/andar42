"""Tasks of flow runs, for the people who decide them (`/api/v1/tasks`).

A person sees and decides only the tasks their grants cover (`services/flow_tasks.py`); any other task answers 404.
A decision needs an `Idempotency-Key`; a retry with the same key gets the first answer.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import FlowTask
from ..services import assignment, flow_tasks, panel, projection, team
from ..services.idempotency import run_once
from .guards import member_write, work_scope

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])

MAX_PAGE = 100
_REFUSALS = {
    error_codes.TASK_NOT_OPEN: (status.HTTP_409_CONFLICT, "This task is no longer open."),
    error_codes.TASK_STALE: (status.HTTP_409_CONFLICT, "This task changed since you opened it. Open it again."),
    error_codes.VALIDATION_FAILED: (status.HTTP_400_BAD_REQUEST, "This task does not offer that decision."),
    error_codes.TASK_SEPARATION_OF_DUTIES: (status.HTTP_403_FORBIDDEN,
                                            "Someone else must decide this task: you decided an earlier step of it."),
    error_codes.CONFLICT: (status.HTTP_409_CONFLICT, "This entry is already linked to another case."),
    error_codes.TASK_ASSIGNED_TO_OTHER: (status.HTTP_403_FORBIDDEN, "This task is assigned to someone else."),
}
_ASSIGNMENT_REFUSALS = {
    error_codes.TASK_NOT_OPEN: _REFUSALS[error_codes.TASK_NOT_OPEN],
    error_codes.TASK_ALREADY_ASSIGNED: (status.HTTP_409_CONFLICT, "Someone else took this task first."),
    error_codes.ACCESS_DENIED: (status.HTTP_403_FORBIDDEN, "Only a manager assigns a task to someone else."),
    error_codes.TASK_ASSIGNEE_NOT_ELIGIBLE: (status.HTTP_400_BAD_REQUEST,
                                             "This person cannot hold this task in this project."),
}
_DRAFT_REFUSALS = {
    error_codes.TASK_NOT_OPEN: _REFUSALS[error_codes.TASK_NOT_OPEN],
    error_codes.VALIDATION_FAILED: (status.HTTP_400_BAD_REQUEST, "That is not a Google Docs link."),
    error_codes.CONFLICT: (status.HTTP_409_CONFLICT, "This draft was already sent."),
}


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: str = Field(min_length=1, max_length=63)
    #: The task's `bound_digest` as the person saw it.
    bound_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


def _task_body(task: FlowTask) -> dict:
    return {"id": task.id, "run_id": task.run_id, "node": task.node, "title": task.title, "role": task.role,
            "decisions": task.decisions, "bound": task.bound, "bound_digest": task.bound_digest,
            "due_at": task.due_at.isoformat(), "status": task.status, "decision": task.decision,
            "assignee_user_id": task.assignee_user_id, "assignment_reason": task.assignment_reason}


@router.get("")
def list_tasks(state: str = Query("open", pattern="^(open|all)$"), after: int | None = Query(None, ge=1),
               limit: int = Query(50, ge=1, le=MAX_PAGE), principal: Principal = Depends(get_principal),
               db: Session = Depends(get_db)) -> dict:
    """The tasks the person may decide, oldest first; `after` is the last id of the previous page."""
    query = flow_tasks.decidable_tasks(db, principal)
    if state == "open":
        query = query.filter(FlowTask.status == "open")
    if after is not None:
        query = query.filter(FlowTask.id > after)
    tasks = query.order_by(FlowTask.id).limit(limit + 1).all()
    page = tasks[:limit]
    return {"data": [_task_body(task) for task in page], "next": page[-1].id if len(tasks) > limit else None}


@router.get("/queue")
def task_queue(project_id: int | None = Query(None, ge=1), offset: int = Query(0, ge=0, le=projection.MAX_ITEMS),
               limit: int = Query(50, ge=1, le=MAX_PAGE), scope: str = Depends(work_scope),
               principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The person's open tasks, the riskiest first, each with the entry it is about: the shared projection's items,
    with its revision and total, as the virtual office counts them. A manager's `scope=office` is the whole team's
    (roadmap MR0), each item saying whether they may decide it."""
    view = projection.projection(db, principal, datetime.now(timezone.utc), project_id, scope)
    items = view["items"]
    return {"data": items[offset:offset + limit], "next": offset + limit if len(items) > offset + limit else None,
            "revision": view["revision"], "scope": scope, "total": len(items), "stalled": len(view["stalled"])}


@router.get("/{task_id}")
def task_detail(task_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """A task the person may decide, with its entry, the link proposed and the cases it may be about."""
    detail = panel.task_detail(db, principal, task_id, datetime.now(timezone.utc))
    if detail is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Task not found.")
    return {"data": detail}


class CaseChoiceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: int = Field(ge=1)


@router.post("/{task_id}/case", status_code=status.HTTP_201_CREATED)
def choose_case(task_id: int, body: CaseChoiceIn, request: Request, principal: Principal = Depends(member_write),
                db: Session = Depends(get_db)) -> JSONResponse:
    """Link the task's entry to an existing case, before deciding that the entry is about it."""

    def create() -> tuple[int, dict]:
        try:
            entry = panel.choose_case(db, principal, task_id, body.case_id)
        except panel.PanelRefused as refused:
            status_code, message = _REFUSALS[refused.code]
            raise api_error(status_code, refused.code, message) from None
        if entry is None:
            raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Task or case not found.")
        return status.HTTP_201_CREATED, {"data": {"entry_id": entry.id, "case_id": entry.case_id}}

    return run_once(db, principal, request, {"task_id": task_id, **body.model_dump()}, create)


class DeadlineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(min_length=1, max_length=63)
    due_at: AwareDatetime | None = None
    not_applicable_reason: str | None = Field(default=None, min_length=3, max_length=500)

    @model_validator(mode="after")
    def one_of(self) -> "DeadlineIn":
        if (self.due_at is None) == (self.not_applicable_reason is None):
            raise ValueError("give a date or the reason it does not apply")
        return self


EMAIL = r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$"


class DraftIn(BaseModel):
    """A Google Docs link the person wrote the draft in, the recipients, or both."""

    model_config = ConfigDict(extra="forbid")
    document_url: str | None = Field(default=None, min_length=20, max_length=512)
    recipients: list[Annotated[str, StringConstraints(pattern=EMAIL, max_length=320)]] | None = Field(
        default=None, min_length=1, max_length=10)

    @model_validator(mode="after")
    def something(self) -> "DraftIn":
        if self.document_url is None and self.recipients is None:
            raise ValueError("give a document link or the recipients")
        return self


class DeadlinesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deadlines: list[DeadlineIn] = Field(min_length=1, max_length=10)


@router.put("/{task_id}/deadlines")
def set_deadlines(task_id: int, body: DeadlinesIn, principal: Principal = Depends(member_write),
                  db: Session = Depends(get_db)) -> dict:
    """Set the proposals of the task's case (a date, or why a kind does not apply) before confirming them."""
    try:
        case = panel.set_deadlines(db, principal, task_id, [d.model_dump() for d in body.deadlines])
    except panel.PanelRefused as refused:
        status_code, message = _REFUSALS[refused.code]
        raise api_error(status_code, refused.code, message) from None
    if case is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Task not found.")
    db.commit()
    principal.bind(db)
    return {"data": panel.task_detail(db, principal, task_id, datetime.now(timezone.utc))}


@router.put("/{task_id}/draft")
def set_draft(task_id: int, body: DraftIn, principal: Principal = Depends(member_write),
              db: Session = Depends(get_db)) -> dict:
    """Link the document the person wrote the draft in (when it could not be written for them), or set its
    recipients. A change after an approval sends the draft back to review."""
    try:
        found = panel.set_draft(db, principal, task_id, body.document_url, body.recipients)
    except panel.PanelRefused as refused:
        status_code, message = _DRAFT_REFUSALS[refused.code]
        raise api_error(status_code, refused.code, message) from None
    if not found:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Task not found.")
    db.commit()
    principal.bind(db)
    return {"data": panel.task_detail(db, principal, task_id, datetime.now(timezone.utc))}


@router.post("/{task_id}/decisions", status_code=status.HTTP_201_CREATED)
def decide_task(task_id: int, body: DecisionIn, request: Request, principal: Principal = Depends(member_write),
                db: Session = Depends(get_db)) -> JSONResponse:
    """Decide a task. 409 when it is already decided or changed since the person saw it."""

    def create() -> tuple[int, dict]:
        try:
            task = flow_tasks.decide(db, principal, task_id, body.decision, body.bound_digest)
        except flow_tasks.TaskRefused as refused:
            status_code, message = _REFUSALS[refused.code]
            raise api_error(status_code, refused.code, message) from None
        if task is None:
            raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Task not found.")
        return status.HTTP_201_CREATED, {"data": _task_body(task)}

    return run_once(db, principal, request, {"task_id": task_id, **body.model_dump()}, create)


class AssigneeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: int = Field(ge=1)


@router.put("/{task_id}/assignee")
def set_assignee(task_id: int, body: AssigneeIn, principal: Principal = Depends(member_write),
                 db: Session = Depends(get_db)) -> dict:
    """Take an unassigned task (yourself) or, as a manager, assign or reassign it to an eligible member (roadmap
    EV2). 409 when someone else took it first."""
    try:
        task = assignment.set_assignee(db, principal, task_id, body.user_id)
    except assignment.AssignmentRefused as refused:
        status_code, message = _ASSIGNMENT_REFUSALS[refused.code]
        raise api_error(status_code, refused.code, message) from None
    if task is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Task not found.")
    body_out = _task_body(task)
    db.commit()
    return {"data": body_out}


@router.get("/{task_id}/eligible")
def eligible_people(task_id: int, principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """For a manager, the members the task can be assigned to, with their names and characters."""
    people = assignment.eligible_people(db, principal, task_id)
    if people is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Task not found.")
    return {"data": team.people_by_id(db, people)}
