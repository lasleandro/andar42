"""Invitations of the session's tenant, for its administrator and its gestor de configuração (`/api/v1/invitations`).

An invitation names an e-mail address and the grants the person receives. It is redeemed when that address signs in
with Google (`services/identity.py`); it can be revoked while pending.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import ACCESS_ROLES, TenantMembership, User, UserInvitation
from ..services.access_grants import GrantRefused, checked_grants
from ..services.audit import record_event
from ..services.idempotency import run_once
from .guards import no_escalation, settings_admin, settings_write

router = APIRouter(prefix="/api/v1/invitations", tags=["invitations"])

INVITATION_DAYS = 14
DEFAULT_PAGE = 50
MAX_PAGE = 200
EMAIL_PATTERN = r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$"


class GrantIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal[ACCESS_ROLES]  # type: ignore[valid-type]
    project_id: int | None = Field(None, gt=0)
    carteira_id: int | None = Field(None, gt=0)
    function_key: str | None = Field(None, max_length=64)


class InvitationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=255, pattern=EMAIL_PATTERN)
    grants: list[GrantIn] = Field(default_factory=list, max_length=20)


def _status(invitation: UserInvitation, now: datetime) -> str:
    if invitation.redeemed_at:
        return "redeemed"
    if invitation.revoked_at:
        return "revoked"
    return "expired" if invitation.expires_at <= now else "pending"


def _body(invitation: UserInvitation, now: datetime) -> dict:
    return {"id": invitation.id, "email": invitation.normalized_recipient, "grants": invitation.initial_grants,
            "status": _status(invitation, now), "created_at": invitation.created_at.isoformat(),
            "expires_at": invitation.expires_at.isoformat()}


def _pending(db: Session, tenant_id: int, now: datetime):
    return db.query(UserInvitation).filter(UserInvitation.tenant_id == tenant_id, UserInvitation.redeemed_at.is_(None),
                                           UserInvitation.revoked_at.is_(None), UserInvitation.expires_at > now)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_invitation(body: InvitationIn, request: Request, principal: Principal = Depends(settings_write),
                      db: Session = Depends(get_db)) -> JSONResponse:
    """Invite an address with its grants. Needs an `Idempotency-Key`."""
    email = body.email.strip().lower()

    def create() -> tuple[int, dict]:
        now = datetime.now(timezone.utc)
        no_escalation(db, principal, granted_roles=tuple(grant.role for grant in body.grants))
        try:
            grants = checked_grants(db, principal.tenant_id, [grant.model_dump() for grant in body.grants])
        except GrantRefused as refusal:
            raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, str(refusal)) from None
        member = (db.query(TenantMembership.id).join(User, User.id == TenantMembership.user_id)
                  .filter(TenantMembership.tenant_id == principal.tenant_id, func.lower(User.email) == email).first())
        invited = _pending(db, principal.tenant_id, now).filter(UserInvitation.normalized_recipient == email).first()
        if member is not None or invited is not None:
            raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "This address is already a member or invited.")
        invitation = UserInvitation(tenant_id=principal.tenant_id, normalized_recipient=email, initial_grants=grants,
                                    created_by=principal.user_id, expires_at=now + timedelta(days=INVITATION_DAYS))
        db.add(invitation)
        db.flush()
        record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="invitation.created",
                     resource_type="invitation", resource_id=invitation.id, details={"grants": len(grants)})
        return status.HTTP_201_CREATED, {"data": _body(invitation, now)}

    return run_once(db, principal, request, body.model_dump(), create)


@router.get("")
def list_invitations(state: Literal["pending", "all"] = "pending", before: int | None = Query(None, gt=0),
                     limit: int = Query(DEFAULT_PAGE, ge=1, le=MAX_PAGE), principal: Principal = Depends(settings_admin),
                     db: Session = Depends(get_db)) -> dict:
    """Newest first; `next_cursor` is the `before` of the next page."""
    now = datetime.now(timezone.utc)
    query = (_pending(db, principal.tenant_id, now) if state == "pending"
             else db.query(UserInvitation).filter(UserInvitation.tenant_id == principal.tenant_id))
    if before is not None:
        query = query.filter(UserInvitation.id < before)
    rows = query.order_by(UserInvitation.id.desc()).limit(limit + 1).all()
    page = rows[:limit]
    return {"data": [_body(invitation, now) for invitation in page],
            "next_cursor": str(page[-1].id) if len(rows) > limit else None}


@router.delete("/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invitation(invitation_id: int, principal: Principal = Depends(settings_write),
                      db: Session = Depends(get_db)) -> Response:
    """Revoke a pending invitation; it can no longer be redeemed."""
    now = datetime.now(timezone.utc)
    invitation = db.query(UserInvitation).filter(UserInvitation.tenant_id == principal.tenant_id,
                                                 UserInvitation.id == invitation_id).one_or_none()
    if invitation is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Invitation not found.")
    if _status(invitation, now) != "pending":
        raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "Only a pending invitation can be revoked.")
    invitation.revoked_at = now
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="invitation.revoked",
                 resource_type="invitation", resource_id=invitation.id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
