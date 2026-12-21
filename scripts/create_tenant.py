"""Create a tenant mapped to a Google Workspace domain, with an invitation for its first administrator.

The administrator becomes a member, with the `tenant_admin` role, the first time they sign in with Google using the
invited address. Runs against the database in `.env`, as the application role, and writes both events to the trail.

    conda activate andar42
    python scripts/create_tenant.py --key escritorio --name "Escritorio" --domain escritorio.com.br \\
        --admin-email socia@escritorio.com.br
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session  # noqa: E402

from backend.app.core.database import get_session_factory, set_tenant_context  # noqa: E402
from backend.app.models import Tenant, UserInvitation  # noqa: E402
from backend.app.services.audit import record_event  # noqa: E402

INVITATION_DAYS = 14
_DOMAIN = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_KEY = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")


def create_tenant(db: Session, *, key: str, name: str, domain: str, admin_email: str,
                  jit: bool = False) -> tuple[Tenant, UserInvitation]:
    """Add the tenant and the invitation to `db`; the caller commits. Raises ValueError on invalid input."""
    domain, admin_email = domain.strip().lower(), admin_email.strip().lower()
    if not _KEY.fullmatch(key) or not name.strip() or not _DOMAIN.fullmatch(domain):
        raise ValueError("invalid key, name or domain")
    if admin_email.rpartition("@")[2] != domain:
        raise ValueError("the administrator's address must be in the tenant's domain")
    tenant = Tenant(tenant_key=key, display_name=name.strip(), status="active", google_hosted_domain=domain,
                    google_jit_enabled=jit, configuration={})
    db.add(tenant)
    db.flush()
    set_tenant_context(db, tenant.id)
    invitation = UserInvitation(tenant_id=tenant.id, normalized_recipient=admin_email,
                                initial_grants=[{"role": "tenant_admin"}],
                                expires_at=datetime.now(timezone.utc) + timedelta(days=INVITATION_DAYS))
    db.add(invitation)
    db.flush()
    record_event(db, tenant_id=tenant.id, actor_user_id=None, action="tenant.created", resource_type="tenant",
                 resource_id=tenant.id, details={"domain": domain, "jit": jit})
    record_event(db, tenant_id=tenant.id, actor_user_id=None, action="invitation.created", resource_type="invitation",
                 resource_id=invitation.id, details={"grants": 1})
    return tenant, invitation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--key", required=True, help="short tenant key, e.g. escritorio")
    parser.add_argument("--name", required=True, help="display name")
    parser.add_argument("--domain", required=True, help="the Google Workspace domain (the `hd` claim)")
    parser.add_argument("--admin-email", required=True, help="address of the first administrator, in that domain")
    parser.add_argument("--jit", action="store_true", help="admit any account of the domain, with no roles")
    args = parser.parse_args(argv)
    with get_session_factory()() as db:
        try:
            tenant, _ = create_tenant(db, key=args.key, name=args.name, domain=args.domain,
                                      admin_email=args.admin_email, jit=args.jit)
        except ValueError as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2
        db.commit()
        print(f"tenant {tenant.id} ({tenant.tenant_key}) created; the administrator is invited for {INVITATION_DAYS} days")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
