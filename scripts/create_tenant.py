"""Create a tenant mapped to a Google Workspace domain, with an invitation for its first administrator.

The administrator becomes a member, with the `tenant_admin` role, the first time they sign in with Google using the
invited address. Runs against the database in `.env`, as the application role, and writes both events to the trail.
The platform console (FC7 step 0) does the same through `services/platform_console.py`, which this script calls.

    conda activate andar42
    python scripts/create_tenant.py --key escritorio --name "Escritorio" --domain escritorio.com.br \\
        --admin-email socia@escritorio.com.br
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.core.database import get_session_factory  # noqa: E402
from backend.app.services.platform_console import INVITATION_DAYS, ConsoleRefused, create_tenant  # noqa: E402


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
        except ConsoleRefused as refused:
            print(f"refused: {refused.reason} (check the key, the domain and the administrator's address)", file=sys.stderr)
            return 2
        db.commit()
        print(f"tenant {tenant.id} ({tenant.tenant_key}) created; the administrator is invited for {INVITATION_DAYS} days")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
