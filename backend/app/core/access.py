"""Who is calling, in which tenant, with which roles, and the route guards built on that.

Every route declares its guard: `require_access(...)` for a role, `get_principal` for any signed-in member, or
`public` for the few that need no session (health, the sign-in flow itself). A test walks the routes and fails on one
that declares none.

`get_principal` binds the request's transaction to the person and to the tenant of their token. The binding is local
to the transaction: an endpoint that commits and then reads again calls `bind(db)` on the principal first.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable

from fastapi import Depends, Request, status
from sqlalchemy.orm import Session

from .. import error_codes
from ..error_responses import api_error
from ..models import AccessGrant, Tenant, TenantMembership, User
from ..services import sessions
from .database import get_db, set_tenant_context, set_user_context


@dataclass(frozen=True)
class Principal:
    user_id: int
    tenant_id: int
    membership_id: int
    session_version: int
    roles: frozenset[str]
    #: When the person last signed in (the token's `auth_time`, roadmap CA2); 0 when not known.
    signed_in_at: int = 0

    def bind(self, db: Session) -> None:
        set_user_context(db, self.user_id)
        set_tenant_context(db, self.tenant_id)


def public() -> None:
    """Marks a route that needs no session. Declared on purpose, never by omission."""


def _credential(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        request.state.auth_source = "bearer"
        return header[7:].strip()
    request.state.auth_source = "cookie"
    return request.cookies.get(sessions.ACCESS_COOKIE)


def _unauthenticated():
    return api_error(status.HTTP_401_UNAUTHORIZED, error_codes.AUTH_REQUIRED, "Sign in to continue.")


def load_principal(db: Session, user_id: int, tenant_id: int, session_version: int) -> Principal | None:
    """The principal of a token's claims, if the person, their session and their membership are all still valid."""
    set_user_context(db, user_id)
    set_tenant_context(db, tenant_id)
    user = db.get(User, user_id)
    if user is None or not user.is_active or user.status != "active" or user.session_version != session_version:
        return None
    membership = db.query(TenantMembership).filter(
        TenantMembership.tenant_id == tenant_id, TenantMembership.user_id == user_id,
        TenantMembership.status == "active").one_or_none()
    if membership is None:
        return None
    tenant = db.get(Tenant, tenant_id)
    if tenant is None or tenant.status != "active":  # a suspended tenant (FC7 step 0): no one of it gets in
        return None
    roles = {role for (role,) in db.query(AccessGrant.role).filter(AccessGrant.membership_id == membership.id)}
    return Principal(user_id, tenant_id, membership.id, session_version, frozenset(roles))


def get_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    token = _credential(request)
    claims = sessions.verify_token(token, "access") if token else None
    if claims is None:
        raise _unauthenticated()
    principal = load_principal(db, int(claims["sub"]), claims["tid"], claims["session_version"])
    if principal is None:
        raise _unauthenticated()
    return replace(principal, signed_in_at=sessions.signed_in_at(claims))


def require_access(*roles: str) -> Callable[..., Principal]:
    """A guard that admits a member holding at least one of `roles` in the token's tenant."""
    wanted = frozenset(roles)

    def guard(principal: Principal = Depends(get_principal)) -> Principal:
        if not principal.roles & wanted:
            raise api_error(status.HTTP_403_FORBIDDEN, error_codes.ACCESS_DENIED, "You do not have access to this.")
        return principal

    return guard
