"""Pushes from the tenant's Workspace (roadmap FC4 step 2). Public routes: no session, the origin is checked instead.

- `POST /api/v1/hooks/gmail`: Gmail's push through Pub/Sub. The subscription's signed token is verified; the mailbox
  in the message names the channel, and the channel names the tenant.
- `POST /api/v1/hooks/drive`: a Drive channel's push. The channel id and its secret token are checked.

A handler stores and acknowledges, nothing more: the worker reads the mailbox or the sheet later. What fails a check
goes to the quarantine; nothing is asked of Google because of it (H09). Rate-limited per source address.
"""

from __future__ import annotations

import base64
import binascii
import json

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..core.access import public
from ..core.database import get_db
from ..services import channels, pubsub_push
from ..services.rate_limit import check_rate_limit
from ..services.request_context import current_client_address

router = APIRouter(prefix="/api/v1/hooks", tags=["hooks"])

MAX_BODY_BYTES = 64 * 1024
_BUCKETS: dict = {}
_ACCEPTED = Response(status_code=status.HTTP_204_NO_CONTENT)


class _PushMessage(BaseModel):
    data: str = Field(max_length=16_000)


class _Push(BaseModel):
    message: _PushMessage


class _MailboxChange(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    email_address: str = Field(alias="emailAddress", max_length=255)
    history_id: int = Field(alias="historyId", ge=1)


def _source(request: Request) -> str | None:
    address = current_client_address() or (request.client.host if request.client else None)
    check_rate_limit(_BUCKETS, address or "unknown", max_requests=get_settings().hook_requests_per_minute,
                     window_seconds=60)
    return address


def _quarantined(db: Session, kind: str, reason: str, claimed: str | None, address: str | None, code: int) -> Response:
    channels.quarantine(db, kind, reason, claimed, address)
    db.commit()
    return Response(status_code=code)


def _mailbox_change(raw: bytes) -> _MailboxChange | None:
    try:
        push = _Push.model_validate_json(raw)
        return _MailboxChange.model_validate_json(base64.b64decode(push.message.data, validate=True))
    except (ValidationError, ValueError, binascii.Error):
        return None


@router.post("/gmail", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(public)])
async def gmail_push(request: Request, db: Session = Depends(get_db)) -> Response:
    address = _source(request)
    if not pubsub_push.verified(request.headers.get("authorization")):
        return _quarantined(db, channels.GMAIL, "bad_signature", None, address, status.HTTP_403_FORBIDDEN)
    raw = await request.body()
    change = _mailbox_change(raw) if len(raw) <= MAX_BODY_BYTES else None
    if change is None:
        return _quarantined(db, channels.GMAIL, "malformed", None, address, status.HTTP_400_BAD_REQUEST)
    channels.accept(db, channels.GMAIL, change.email_address, {"history_id": change.history_id}, address)
    db.commit()
    return _ACCEPTED  # also for a mailbox no longer watched: Pub/Sub would otherwise deliver it again for days


@router.post("/drive", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(public)])
def drive_push(request: Request, db: Session = Depends(get_db)) -> Response:
    address = _source(request)
    headers = request.headers
    state = headers.get("x-goog-resource-state", "")[:32]
    if state == "sync":  # the handshake Google sends when a channel opens; there is nothing to read yet
        return _ACCEPTED
    channel_key = headers.get("x-goog-channel-id", "")[:64]
    number = headers.get("x-goog-message-number", "")
    payload = {"state": state, "message_number": int(number) if number.isdigit() else None}
    refused = channels.accept(db, channels.DRIVE, channel_key, payload, address, token=headers.get("x-goog-channel-token"))
    db.commit()
    return Response(status_code=status.HTTP_403_FORBIDDEN) if refused == "bad_token" else _ACCEPTED
