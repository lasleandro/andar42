"""Grant or remove the platform operator role (roadmap FC7 step 0): who reaches the platform console.

The person must have signed in once. Runs against the database in `.env`; the change goes to the console's trail.

    conda activate andar42
    python scripts/platform_operator.py --grant pessoa@kognita.ai
    python scripts/platform_operator.py --remove pessoa@kognita.ai
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.core.database import get_session_factory  # noqa: E402
from backend.app.services.platform_console import ConsoleRefused, set_operator  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--grant", metavar="EMAIL", help="make this person a platform operator")
    action.add_argument("--remove", metavar="EMAIL", help="take the role away")
    args = parser.parse_args(argv)
    with get_session_factory()() as db:
        try:
            user = set_operator(db, args.grant or args.remove, operator=bool(args.grant))
        except ConsoleRefused:
            print("refused: no person with this address has signed in yet", file=sys.stderr)
            return 2
        db.commit()
        print(f"user {user.id} is {'now' if user.platform_operator else 'no longer'} a platform operator")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
