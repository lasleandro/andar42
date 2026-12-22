"""Messages left in the office room (roadmap EN1).

- `POST /api/v1/office/{project_id}/messages`: leave one for a person or an agent's desk of a project the sender sees.
- `GET /api/v1/messages`: the reader's messages, newest first, with the unread count for the header.
- `POST /api/v1/messages/{message_id}/read`: mark one read. A message the person may not read is the same 404 as a
  missing one.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import Project
from ..models.messages import MAX_BODY
from ..services import messages, projection
from ..services.idempotency import run_once
from .guards import member_write

router = APIRouter(prefix="/api/v1", tags=["messages"])


class RecipientIn(BaseModel):
    """A person (`user_id`) or an agent's desk (`desk`), exactly one."""

    model_config = ConfigDict(extra="forbid")
    user_id: int | None = Field(None, ge=1)
    desk: str | None = Field(None, pattern=r"^[a-z][a-z0-9_]{0,62}$")

    @model_validator(mode="after")
    def one(self) -> "RecipientIn":
        if (self.user_id is None) == (self.desk is None):
            raise ValueError("give a user_id or a desk")
        return self


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to: RecipientIn
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_BODY)]


@router.post("/office/{project_id}/messages", status_code=status.HTTP_201_CREATED)
def send_message(project_id: int, body: MessageIn, request: Request, principal: Principal = Depends(member_write),
                 db: Session = Depends(get_db)) -> JSONResponse:
    """Leave a message in the project's office."""

    def create() -> tuple[int, dict]:
        project = db.scalars(projection.visible_projects(principal).where(Project.id == project_id)).one_or_none()
        if project is None:
            raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Project not found.")
        try:
            sent = messages.send(db, principal, project, body=body.body, user_id=body.to.user_id, desk=body.to.desk)
        except messages.MessageRefused as refused:
            raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, str(refused)) from None
        return status.HTTP_201_CREATED, {"data": messages.bodies(db, [sent])[0]}

    return run_once(db, principal, request, {"project_id": project_id, **body.model_dump()}, create)


@router.get("/messages")
def my_messages(before: int | None = Query(None, ge=1, description="cursor: the next_cursor of the previous page"),
                limit: int = Query(50, ge=1, le=messages.MAX_PAGE), unread: bool = False,
                principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The person's messages and those left at the desks they read, newest first."""
    rows, cursor = messages.inbox(db, principal, before=before, limit=limit, unread=unread)
    return {"data": rows, "next_cursor": cursor, "unread": messages.unread_count(db, principal)}


@router.post("/messages/{message_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def read_message(message_id: int, principal: Principal = Depends(member_write), db: Session = Depends(get_db)) -> Response:
    """Mark a message read; reading it again changes nothing."""
    if messages.mark_read(db, principal, message_id) is None:
        db.rollback()
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Message not found.")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
