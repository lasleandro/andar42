"""Members of the session's tenant and their access grants, for its administrators.

`/api/v1/members` lists members with their grants, changes a member's status and adds grants;
`/api/v1/access-grants/{id}` removes one, and its `/function` moves a person to another station of the office room
(the administrator only). An administrator cannot deactivate themselves, and the tenant's last
administrator grant cannot be removed, so a tenant never locks itself out. The gestor de configuração manages members
too, short of an administrator's power (`services/access_grants.refuse_escalation`).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import AccessGrant, Project, TenantMembership, User
from ..services import assignment, stations
from ..services.access_grants import GrantRefused, checked_grants
from ..services.audit import record_event
from ..services.idempotency import run_once
from .guards import no_escalation, settings_admin, settings_write, tenant_admin_write
from .invitations import GrantIn

router = APIRouter(prefix="/api/v1", tags=["members"])

DEFAULT_PAGE = 50
MAX_PAGE = 200


class MemberUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["active", "inactive"]


def _grant_body(grant: AccessGrant) -> dict:
    return {"id": grant.id, "role": grant.role, "project_id": grant.project_id, "carteira_id": grant.carteira_id,
            "function_key": grant.function_key}


def _membership(db: Session, principal: Principal, membership_id: int) -> TenantMembership:
    membership = db.query(TenantMembership).filter(TenantMembership.tenant_id == principal.tenant_id,
                                                   TenantMembership.id == membership_id).one_or_none()
    if membership is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Member not found.")
    return membership


@router.get("/members")
def list_members(before: int | None = Query(None, gt=0), limit: int = Query(DEFAULT_PAGE, ge=1, le=MAX_PAGE),
                 principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    """Newest first, each with their grants; `next_cursor` is the `before` of the next page."""
    query = (db.query(TenantMembership, User.email).join(User, User.id == TenantMembership.user_id)
             .filter(TenantMembership.tenant_id == principal.tenant_id))
    if before is not None:
        query = query.filter(TenantMembership.id < before)
    rows = query.order_by(TenantMembership.id.desc()).limit(limit + 1).all()
    page = rows[:limit]
    grants: dict[int, list[dict]] = defaultdict(list)
    for grant in db.query(AccessGrant).filter(AccessGrant.membership_id.in_([m.id for m, _ in page])).order_by(AccessGrant.id):
        grants[grant.membership_id].append(_grant_body(grant))
    return {"data": [{"id": membership.id, "user_id": membership.user_id, "email": email, "status": membership.status,
                      "is_me": membership.user_id == principal.user_id, "grants": grants[membership.id],
                      "profession": membership.profession, "seniority": membership.seniority,
                      "created_at": membership.created_at.isoformat()} for membership, email in page],
            "next_cursor": str(page[-1][0].id) if len(rows) > limit else None}


@router.patch("/members/{membership_id}")
def update_member(membership_id: int, body: MemberUpdate, principal: Principal = Depends(settings_write),
                  db: Session = Depends(get_db)) -> dict:
    """Deactivate or reactivate a member. A deactivated member's sessions stop working at their next request."""
    membership = _membership(db, principal, membership_id)
    if membership.user_id == principal.user_id:
        raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "You cannot change your own membership.")
    no_escalation(db, principal, target_membership_id=membership.id)
    if membership.status != body.status:
        membership.status = body.status
        record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="membership.updated",
                     resource_type="membership", resource_id=membership.id, details={"status": body.status})
        assignment.release_lost_access(db, principal.tenant_id, membership.user_id, principal.user_id)
        db.commit()
    return {"data": {"id": membership_id, "status": body.status}}


@router.post("/members/{membership_id}/grants", status_code=status.HTTP_201_CREATED)
def add_grant(membership_id: int, body: GrantIn, request: Request, principal: Principal = Depends(settings_write),
              db: Session = Depends(get_db)) -> JSONResponse:
    """Give a member one more role. Needs an `Idempotency-Key`."""

    def create() -> tuple[int, dict]:
        membership = _membership(db, principal, membership_id)
        no_escalation(db, principal, target_membership_id=membership.id, granted_roles=(body.role,))
        try:
            (grant,) = checked_grants(db, principal.tenant_id, [body.model_dump()])
        except GrantRefused as refusal:
            raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, str(refusal)) from None
        same = [getattr(AccessGrant, name).is_not_distinct_from(value) for name, value in grant.items()]  # NULL-safe
        existing = db.query(AccessGrant.id).filter(AccessGrant.membership_id == membership.id, *same).first()
        if existing is not None:
            raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "The member already has this role.")
        row = AccessGrant(tenant_id=principal.tenant_id, membership_id=membership.id, created_by=principal.user_id, **grant)
        db.add(row)
        db.flush()
        record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="access_grant.created",
                     resource_type="access_grant", resource_id=row.id, details={"membership_id": membership.id, **grant})
        return status.HTTP_201_CREATED, {"data": _grant_body(row)}

    return run_once(db, principal, request, body.model_dump(), create)


class SeatMove(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: The function, or the access role, that seats the person at the other station.
    to: str = Field(min_length=1, max_length=64)


@router.put("/access-grants/{grant_id}/function")
def move_grant(grant_id: int, body: SeatMove, request: Request, principal: Principal = Depends(tenant_admin_write),
               db: Session = Depends(get_db)) -> JSONResponse:
    """Seat a person at another station of the office room (roadmap OR3): the grant changes function in one step, in
    the same project and carteira. Only the office's administrator moves people (D-OR5). Needs an `Idempotency-Key`."""

    def move() -> tuple[int, dict]:
        grant = (db.query(AccessGrant).filter(AccessGrant.tenant_id == principal.tenant_id, AccessGrant.id == grant_id)
                 .with_for_update().one_or_none())
        project = None if grant is None or grant.project_id is None else db.query(Project).filter(
            Project.tenant_id == principal.tenant_id, Project.id == grant.project_id).one_or_none()
        if grant is None or project is None:
            raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Grant not found.")
        try:
            change = stations.move_seat(db, project, grant, body.to)
        except stations.AlreadySeated as refusal:
            raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, str(refusal)) from None
        except stations.MoveRefused as refusal:
            raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, str(refusal)) from None
        record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id,
                     action="access_grant.function_changed", resource_type="access_grant", resource_id=grant.id,
                     details=change)
        assignment.release_lost_access(db, principal.tenant_id, _member_user(db, grant.membership_id), principal.user_id)
        return status.HTTP_200_OK, {"data": _grant_body(grant)}

    return run_once(db, principal, request, {"grant_id": grant_id, **body.model_dump()}, move)


@router.delete("/access-grants/{grant_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_grant(grant_id: int, principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> Response:
    """Take a role away. The tenant's last administrator grant stays."""
    grant = db.query(AccessGrant).filter(AccessGrant.tenant_id == principal.tenant_id, AccessGrant.id == grant_id).one_or_none()
    if grant is None:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "Grant not found.")
    no_escalation(db, principal, target_membership_id=grant.membership_id)
    if grant.role == "tenant_admin":
        admins = (db.query(AccessGrant.id).join(TenantMembership, TenantMembership.id == AccessGrant.membership_id)
                  .filter(AccessGrant.tenant_id == principal.tenant_id, AccessGrant.role == "tenant_admin",
                          TenantMembership.status == "active").with_for_update().all())
        if len(admins) <= 1:
            raise api_error(status.HTTP_409_CONFLICT, error_codes.CONFLICT, "The tenant must keep one administrator.")
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="access_grant.deleted",
                 resource_type="access_grant", resource_id=grant.id, details={"membership_id": grant.membership_id,
                                                                              "role": grant.role})
    user_id = _member_user(db, grant.membership_id)
    db.delete(grant)
    assignment.release_lost_access(db, principal.tenant_id, user_id, principal.user_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _member_user(db: Session, membership_id: int) -> int:
    return db.get(TenantMembership, membership_id).user_id
