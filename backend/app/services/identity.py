"""Who a verified Google account is, and in which tenant their session starts.

The person is found by the Google subject, which is stable; a first sign-in links by the verified e-mail. Their
pending invitations, in any tenant, are redeemed with the grants they carry. The tenant whose `google_hosted_domain`
is the signed `hd` claim admits the account just in time (with no grants) when it allows that. A person with no
membership, no invitation and no such tenant is refused, and nothing is created.

The session starts in the account's domain tenant when the person is a member there, otherwise in their oldest
membership; they switch tenant afterwards (`api/auth.py`).

The caller owns the transaction: it commits a sign-in, and after a refusal rolls back and calls `record_refusal`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core.database import set_email_context, set_tenant_context, set_user_context
from ..models import AccessGrant, GoogleIdentity, Tenant, TenantMembership, User, UserInvitation
from .audit import record_event

logger = logging.getLogger(__name__)

#: Why a sign-in was refused. The page shows one message per reason.
REFUSAL_REASONS = ("no_tenant", "not_invited", "inactive", "identity_conflict")


@dataclass(frozen=True)
class SignedIn:
    user_id: int
    tenant_id: int
    session_version: int


class SignInRefused(Exception):
    def __init__(self, reason: str, tenant_id: int | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.tenant_id = tenant_id


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _domain_tenant(db: Session, domain: str) -> Tenant | None:
    return db.query(Tenant).filter(Tenant.google_hosted_domain == domain, Tenant.status == "active").one_or_none()


def _known_user(db: Session, subject: str, email: str, tenant_id: int | None) -> tuple[User | None, GoogleIdentity | None]:
    """The person behind the account, if any: by subject, else by e-mail when that person has no Google account yet."""
    identity = db.query(GoogleIdentity).filter(GoogleIdentity.subject == subject).one_or_none()
    if identity is not None:
        return db.get(User, identity.user_id), identity
    user = db.query(User).filter(func.lower(User.email) == email).one_or_none()
    if user is not None and db.query(GoogleIdentity).filter(GoogleIdentity.user_id == user.id).count():
        raise SignInRefused("identity_conflict", tenant_id)
    return user, None


def _active_tenant_ids(db: Session) -> set[int]:
    return {tenant_id for (tenant_id,) in db.query(Tenant.id).filter(Tenant.status == "active")}


def _pending_invitations(db: Session, email: str, skip: set[int], active: set[int]) -> list[UserInvitation]:
    """The newest pending invitation of each active tenant the person is not a member of (read by recipient)."""
    newest: dict[int, UserInvitation] = {}
    for invitation in (db.query(UserInvitation)
                       .filter(UserInvitation.normalized_recipient == email, UserInvitation.redeemed_at.is_(None),
                               UserInvitation.revoked_at.is_(None), UserInvitation.expires_at > _now())
                       .order_by(UserInvitation.created_at)):
        if invitation.tenant_id in active and invitation.tenant_id not in skip:
            newest[invitation.tenant_id] = invitation
    return list(newest.values())


def _join(db: Session, tenant_id: int, user: User, invitation: UserInvitation | None) -> None:
    """Make the person a member of one tenant. Flushed before returning: row-level security checks each write
    against the tenant bound when it is flushed, and the next join binds another one."""
    set_tenant_context(db, tenant_id)
    membership = TenantMembership(tenant_id=tenant_id, user_id=user.id, status="active")
    db.add(membership)
    db.flush()
    record_event(db, tenant_id=tenant_id, actor_user_id=user.id, action="membership.created", resource_type="membership",
                 resource_id=membership.id, details={"via": "invitation" if invitation else "jit"})
    if invitation is not None:
        for grant in invitation.initial_grants:
            db.add(AccessGrant(tenant_id=tenant_id, membership_id=membership.id, role=grant["role"],
                               project_id=grant.get("project_id"), carteira_id=grant.get("carteira_id"),
                               function_key=grant.get("function_key"), created_by=invitation.created_by))
        invitation.redeemed_at = _now()
        invitation.user_id = user.id
        record_event(db, tenant_id=tenant_id, actor_user_id=user.id, action="invitation.redeemed",
                     resource_type="invitation", resource_id=invitation.id, details={"grants": len(invitation.initial_grants)})
    db.flush()


def sign_in_with_google(db: Session, claims: dict[str, Any]) -> SignedIn:
    """Resolve validated ID token claims (`google_signin.validate_id_token`) to a person and a starting tenant."""
    email = claims["email"].strip().lower()
    domain_tenant = _domain_tenant(db, claims["hd"].lower())
    trail_tenant = domain_tenant.id if domain_tenant else None
    user, identity = _known_user(db, claims["sub"], email, trail_tenant)
    if user is not None:
        set_user_context(db, user.id)
        if not user.is_active or user.status != "active":
            raise SignInRefused("inactive", trail_tenant)
    set_email_context(db, email)
    active = _active_tenant_ids(db)
    memberships = [] if user is None else db.query(TenantMembership).filter(TenantMembership.user_id == user.id).all()
    member_of = {membership.tenant_id for membership in memberships}
    usable = {m.tenant_id for m in memberships if m.status == "active" and m.tenant_id in active}
    invitations = _pending_invitations(db, email, member_of, active)
    jit = (domain_tenant is not None and domain_tenant.google_jit_enabled and domain_tenant.id not in member_of
           and all(invitation.tenant_id != domain_tenant.id for invitation in invitations))
    if not usable and not invitations and not jit:
        reason = "inactive" if member_of else ("not_invited" if domain_tenant else "no_tenant")
        raise SignInRefused(reason, trail_tenant)
    if user is None:
        user = User(username=email, email=email)
        db.add(user)
        db.flush()
        set_user_context(db, user.id)
    if identity is None:
        identity = GoogleIdentity(user_id=user.id, subject=claims["sub"], email=email)
        db.add(identity)
    identity.email, identity.hosted_domain, identity.last_sign_in_at = email, claims["hd"].lower(), _now()
    for invitation in invitations:
        _join(db, invitation.tenant_id, user, invitation)
        usable.add(invitation.tenant_id)
    if jit:
        _join(db, domain_tenant.id, user, None)
        usable.add(domain_tenant.id)
    tenant_id = domain_tenant.id if domain_tenant and domain_tenant.id in usable else min(usable)
    set_tenant_context(db, tenant_id)
    record_event(db, tenant_id=tenant_id, actor_user_id=user.id, action="auth.signed_in", resource_type="session",
                 resource_id=user.id, details={"provider": "google"})
    db.flush()
    return SignedIn(user_id=user.id, tenant_id=tenant_id, session_version=user.session_version or 0)


def record_refusal(db: Session, refusal: SignInRefused) -> None:
    """Write a refused sign-in to the tenant's trail, when the account's domain named a tenant. No address is kept."""
    logger.warning("google sign-in refused: %s", refusal.reason)
    if refusal.tenant_id is None:
        return
    set_tenant_context(db, refusal.tenant_id)
    record_event(db, tenant_id=refusal.tenant_id, actor_user_id=None, action="auth.sign_in_refused",
                 resource_type="session", resource_id="google", details={"reason": refusal.reason})
