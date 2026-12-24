"""The tenants a person can work in, with their roles in each (roadmap TS0), and whether sign-in shows them the
tenant selection page (TS1).

Grants sit under row-level security by tenant, so the roles of each membership are read with that tenant bound; the
caller's tenant is bound again before returning. Memberships are readable in every tenant once the person is bound
(`set_user_context`), as for sign-in and the tenant switch.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..core.database import set_tenant_context, set_user_context
from ..models import AccessGrant, Tenant, TenantMembership, User


def _usable_tenants(db: Session, user_id: int, limit: int) -> list[tuple[int, str, bool, int]]:
    """(tenant id, name, whether it is the platform's sandbox, membership id) of the person's active memberships in
    active tenants, by name."""
    set_user_context(db, user_id)
    return (db.query(Tenant.id, Tenant.display_name, Tenant.sandbox, TenantMembership.id)
            .join(TenantMembership, TenantMembership.tenant_id == Tenant.id)
            .filter(TenantMembership.user_id == user_id, TenantMembership.status == "active", Tenant.status == "active")
            .order_by(Tenant.display_name, Tenant.id).limit(limit).all())


def tenant_choices(db: Session, user_id: int, current_tenant_id: int, limit: int) -> list[dict[str, Any]]:
    """Each tenant the person can switch to: id, name, whether it is the current one, their roles there, and whether
    it is the platform's sandbox (roadmap PH4), which is not a customer."""
    choices = []
    try:
        for tenant_id, name, sandbox, membership_id in _usable_tenants(db, user_id, limit):
            set_tenant_context(db, tenant_id)
            roles = sorted({role for (role,) in db.query(AccessGrant.role).filter(AccessGrant.membership_id == membership_id)})
            choices.append({"id": tenant_id, "display_name": name, "current": tenant_id == current_tenant_id, "roles": roles,
                            "sandbox": bool(sandbox)})
    finally:
        set_tenant_context(db, current_tenant_id)
    return choices


def lands_on_selection(db: Session, user_id: int) -> bool:
    """Sign-in opens the tenant selection page for a platform operator and for a member of more than one tenant."""
    user = db.get(User, user_id)
    if user is not None and user.platform_operator:
        return True
    return len(_usable_tenants(db, user_id, limit=2)) > 1
