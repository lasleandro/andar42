"""The development administrator: a local account from `.env` (`PLATFORM_ADMIN_EMAIL`, `PLATFORM_ADMIN_PASSWORD`).

It lets a developer use the platform without a Google client. The settings refuse it outside development. Signing in
makes sure the person, a development office and their administrator grant there exist, and starts the session in
that office. The same address signing in with Google later is the same person.
"""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import get_settings
from ..core import crypto
from ..core.database import set_tenant_context, set_user_context
from ..models import AccessGrant, Tenant, TenantMembership, User
from .audit import record_event
from .identity import SignedIn

DEV_TENANT_KEY = "andar42-dev"
DEV_TENANT_NAME = "Andar 42 (desenvolvimento)"


def enabled() -> bool:
    settings = get_settings()
    return settings.environment.strip().lower() == "development" and bool(settings.platform_admin_password)


def credentials_match(email: str, password: str) -> bool:
    """Constant-time comparison with the configured account. False whenever the account is not enabled."""
    settings = get_settings()
    if not enabled():
        return False
    same_email = crypto.tokens.equal(email.strip().lower(), settings.platform_admin_email.strip().lower())
    same_password = crypto.tokens.equal(password, settings.platform_admin_password)
    return same_email and same_password


def _get_or_add(db: Session, model, filters: list, **values):
    row = db.query(model).filter(*filters).one_or_none()
    if row is None:
        row = model(**values)
        db.add(row)
        db.flush()
    return row


def sign_in(db: Session) -> SignedIn:
    """The session of the development administrator, creating what is missing. The caller commits."""
    email = get_settings().platform_admin_email.strip().lower()
    user = _get_or_add(db, User, [func.lower(User.email) == email], username=email, email=email)
    user.platform_operator = True  # development only (`enabled()`): the console is there to try locally
    set_user_context(db, user.id)
    tenant = _get_or_add(db, Tenant, [Tenant.tenant_key == DEV_TENANT_KEY], tenant_key=DEV_TENANT_KEY,
                         display_name=DEV_TENANT_NAME, status="active", configuration={})
    set_tenant_context(db, tenant.id)
    membership = _get_or_add(db, TenantMembership, [TenantMembership.tenant_id == tenant.id, TenantMembership.user_id == user.id],
                             tenant_id=tenant.id, user_id=user.id, status="active")
    membership.status = "active"
    _get_or_add(db, AccessGrant, [AccessGrant.membership_id == membership.id, AccessGrant.role == "tenant_admin"],
                tenant_id=tenant.id, membership_id=membership.id, role="tenant_admin")
    record_event(db, tenant_id=tenant.id, actor_user_id=user.id, action="auth.signed_in", resource_type="session",
                 resource_id=user.id, details={"provider": "development_admin"})
    db.flush()
    return SignedIn(user_id=user.id, tenant_id=tenant.id, session_version=user.session_version or 0)
