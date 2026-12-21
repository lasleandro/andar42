"""Register an AI assistant the platform knows (an OAuth public client of `/mcp/`), or disable one.

Clients are registered by the platform, never by themselves (no dynamic registration). A tenant admin then allows the
client for their tenant on the administration page; only then can a person of that tenant connect it. Every return
address must be https, or a loopback address for an assistant running on the person's machine.

    conda activate andar42
    python scripts/register_ai_client.py --client-id gemini-cli --name "Gemini CLI" \\
        --redirect-uri http://127.0.0.1:7777/oauth2callback
    python scripts/register_ai_client.py --client-id gemini-cli --disable
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from backend.app.core.database import get_session_factory  # noqa: E402
from backend.app.models import OAuthClient  # noqa: E402

_CLIENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,254}$")
_LOOPBACK = {"127.0.0.1", "localhost", "[::1]", "::1"}


def _valid_redirect(uri: str) -> bool:
    parts = urlsplit(uri)
    return not parts.fragment and (parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in _LOOPBACK))


def register(db: Session, *, client_id: str, name: str, redirect_uris: list[str]) -> OAuthClient:
    """Add or update the client in `db`; the caller commits. Raises ValueError on invalid input."""
    if not _CLIENT_ID.fullmatch(client_id) or not name.strip() or not redirect_uris:
        raise ValueError("invalid client id, name or return addresses")
    if not all(_valid_redirect(uri) for uri in redirect_uris):
        raise ValueError("every return address must be https or a loopback address")
    client = db.scalars(select(OAuthClient).where(OAuthClient.client_id == client_id)).one_or_none()
    if client is None:
        client = OAuthClient(client_id=client_id)
        db.add(client)
    client.client_name, client.redirect_uris, client.status = name.strip(), redirect_uris, "active"
    return client


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--name", help="the name the consent page shows")
    parser.add_argument("--redirect-uri", action="append", default=[], help="an exact return address; repeat for more")
    parser.add_argument("--disable", action="store_true", help="refuse the client everywhere from now on")
    args = parser.parse_args(argv)
    with get_session_factory()() as db:
        if args.disable:
            client = db.scalars(select(OAuthClient).where(OAuthClient.client_id == args.client_id)).one_or_none()
            if client is None:
                print("no such client", file=sys.stderr)
                return 1
            client.status = "disabled"
        else:
            try:
                register(db, client_id=args.client_id, name=args.name or "", redirect_uris=args.redirect_uri)
            except ValueError as exc:
                print(exc, file=sys.stderr)
                return 2
        db.commit()
    print(f"{args.client_id}: {'disabled' if args.disable else 'registered'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
