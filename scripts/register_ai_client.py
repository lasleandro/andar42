"""Register an AI assistant the platform knows (an OAuth public client), change it, or disable it.

The platform console's Assistentes tab does the same (roadmap CA); this script is for a new environment and for
automation, and calls the same service (`services/platform_ai_clients.py`), so the rules and the trail are the same.
Clients are registered by the platform, never by themselves (no dynamic registration). Every return address must be
https, or a loopback address for an assistant running on the person's machine.

An assistant's uses are its scopes: `andar42:read` offers it to the offices (each office's administrator still allows
it), `andar42:build` lets it use the template builder (`/mcp-build/`, a platform operator only). A new assistant has no
use until one is given. Changing return addresses here, on the server, is not asked for a recent sign-in.

    conda activate andar42
    python scripts/register_ai_client.py --client-id gemini-cli --name "Gemini CLI" \\
        --redirect-uri http://127.0.0.1:7777/oauth2callback --scope andar42:read
    python scripts/register_ai_client.py --client-id gemini-cli --disable
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session  # noqa: E402

from backend.app.core.database import get_session_factory  # noqa: E402
from backend.app.models import OAuthClient  # noqa: E402
from backend.app.services import platform_ai_clients  # noqa: E402
from backend.app.services.oauth_server import ALL_SCOPES  # noqa: E402


def register(db: Session, *, client_id: str, name: str, redirect_uris: list[str],
             scopes: list[str] | None = None) -> OAuthClient:
    """Add the assistant, or update the one with this id (name, addresses and uses when given), active. The caller
    commits. Raises `AiClientRefused` on invalid input."""
    try:
        client = platform_ai_clients.platform_client(db, client_id)
    except platform_ai_clients.AiClientRefused:
        return platform_ai_clients.register(db, client_id=client_id, name=name, redirect_uris=redirect_uris,
                                            scopes=scopes or [], actor_user_id=None)
    keep = client.client_name
    platform_ai_clients.change(db, client_id, name=name or keep, actor_user_id=None, confirm_name=keep,
                               scopes=client.scopes.split() if scopes is None else scopes)
    if redirect_uris:
        platform_ai_clients.set_redirects(db, client_id, redirect_uris, confirm_name=client.client_name,
                                          actor_user_id=None, signed_in_at=None)
    return platform_ai_clients.set_status(db, client_id, "active", confirm_name=None, actor_user_id=None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--name", help="the name the consent page shows")
    parser.add_argument("--redirect-uri", action="append", default=[], help="an exact return address; repeat for more")
    parser.add_argument("--scope", action="append", choices=ALL_SCOPES,
                        help="a use of the assistant; repeat for both. Omitted: a new one has none, one that exists keeps its own")
    parser.add_argument("--disable", action="store_true", help="refuse the client everywhere from now on")
    args = parser.parse_args(argv)
    with get_session_factory()() as db:
        try:
            if args.disable:
                client = platform_ai_clients.platform_client(db, args.client_id)
                platform_ai_clients.set_status(db, args.client_id, "disabled", confirm_name=client.client_name,
                                               actor_user_id=None)
            else:
                register(db, client_id=args.client_id, name=args.name or "", redirect_uris=args.redirect_uri,
                         scopes=args.scope)
        except platform_ai_clients.AiClientRefused as refused:
            print(f"refused: {refused.reason} {refused.field or ''}".rstrip(), file=sys.stderr)
            return 1 if refused.reason == "not_found" else 2
        db.commit()
    print(f"{args.client_id}: {'disabled' if args.disable else 'registered'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
