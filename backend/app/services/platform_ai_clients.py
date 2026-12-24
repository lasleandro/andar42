"""The AI assistants the platform knows, as the platform console manages them (roadmap CA).

An assistant is an OAuth public client (`OAuthClient` with no tenant): its id, its name, its exact return addresses
and its uses (`scopes`): `andar42:read`, offered to the offices, and `andar42:build`, the template builder. A new one
holds no use until one is given. An office's own client (issued on the office's page) is never reached from here.

The return addresses are the one change that can send every office's sign-in codes elsewhere, so changing them asks
for the assistant's name typed (the route also asks for a recent sign-in), and every operator is told for seven days
(`notices`, read from the trail). Disabling, or taking `andar42:read` away, from an assistant with reach asks for the
name too. Nothing is deleted: tokens, consents and the trail name the assistant.

The console's routes and `scripts/register_ai_client.py` call this module; every change is a platform event.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlsplit

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from ..models import OAuthClient, PlatformEvent, User
from .oauth_server import ALL_SCOPES, SCOPE
from .platform_console import record

CLIENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{2,254}$")
MAX_NAME = 150
MAX_REDIRECTS = 10
MAX_REDIRECT_LENGTH = 512
NOTICE_DAYS = 7
REDIRECTS_CHANGED = "ai_client.redirects_changed"
_LOOPBACK = {"127.0.0.1", "localhost", "[::1]", "::1"}


class AiClientRefused(ValueError):
    """A refused change: `invalid` (with the `field` at fault), `conflict` (the id is taken), `not_found`, or
    `confirm` (the typed name does not match)."""

    def __init__(self, reason: str, field: str | None = None):
        super().__init__(reason)
        self.reason, self.field = reason, field


def valid_redirect(uri: str) -> bool:
    """An exact return address: https, or plain http to a loopback address for an assistant on the person's
    computer; no fragment."""
    if not uri or len(uri) > MAX_REDIRECT_LENGTH:
        return False
    parts = urlsplit(uri)
    if parts.fragment or not parts.hostname:
        return False
    return parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in _LOOPBACK)


def _redirects(uris: Iterable[str]) -> list[str]:
    cleaned = [uri.strip() for uri in uris]
    if not cleaned or len(cleaned) > MAX_REDIRECTS or len(set(cleaned)) != len(cleaned):
        raise AiClientRefused("invalid", "redirect_uris")
    for line, uri in enumerate(cleaned):
        if not valid_redirect(uri):
            raise AiClientRefused("invalid", f"redirect_uris.{line}")
    return cleaned


def scope_set(scopes: Iterable[str]) -> str:
    """The scopes as the column keeps them: known ones, in `ALL_SCOPES` order, space-separated."""
    wanted = set(scopes)
    if not wanted <= set(ALL_SCOPES):
        raise AiClientRefused("invalid", "scopes")
    return " ".join(scope for scope in ALL_SCOPES if scope in wanted)


def _name(name: str) -> str:
    name = name.strip()
    if not 0 < len(name) <= MAX_NAME:
        raise AiClientRefused("invalid", "name")
    return name


def _confirm(client: OAuthClient, confirm_name: str | None) -> None:
    if (confirm_name or "").strip().casefold() != client.client_name.casefold():
        raise AiClientRefused("confirm", "confirm_name")


def platform_client(db: Session, client_id: str) -> OAuthClient:
    """A platform assistant, active or not; an office's own client is not found here."""
    client = db.scalars(select(OAuthClient).where(OAuthClient.client_id == client_id,
                                                  OAuthClient.tenant_id.is_(None))).one_or_none()
    if client is None:
        raise AiClientRefused("not_found")
    return client


def reach(db: Session, client_id: str) -> dict[str, int]:
    """How many offices allow the assistant and how many connections it has open, counted by `ai_client_reach`
    without reading which offices."""
    row = db.execute(text("SELECT offices, connections FROM ai_client_reach(:client_id)"),
                     {"client_id": client_id}).one()
    return {"offices": row.offices, "connections": row.connections}


def _reaches(counts: dict[str, int]) -> bool:
    return counts["offices"] > 0 or counts["connections"] > 0


def body(client: OAuthClient, counts: dict[str, int]) -> dict[str, Any]:
    return {"client_id": client.client_id, "name": client.client_name, "status": client.status,
            "scopes": client.scopes.split(), "redirect_uris": list(client.redirect_uris), "reach": counts,
            "created_at": client.created_at.isoformat()}


def list_clients(db: Session) -> list[dict[str, Any]]:
    """The platform's assistants, by name; a handful, so no page."""
    clients = db.scalars(select(OAuthClient).where(OAuthClient.tenant_id.is_(None)).order_by(OAuthClient.client_name))
    return [body(client, reach(db, client.client_id)) for client in clients]


def register(db: Session, *, client_id: str, name: str, redirect_uris: Iterable[str], scopes: Iterable[str],
             actor_user_id: int | None) -> OAuthClient:
    """A new assistant, active, with the uses given (none by default). The caller commits."""
    if not CLIENT_ID.fullmatch(client_id):
        raise AiClientRefused("invalid", "client_id")
    client = OAuthClient(client_id=client_id, client_name=_name(name), redirect_uris=_redirects(redirect_uris),
                         scopes=scope_set(scopes), status="active", created_by=actor_user_id)
    if db.scalar(select(OAuthClient.id).where(OAuthClient.client_id == client_id)) is not None:
        raise AiClientRefused("conflict", "client_id")
    db.add(client)
    db.flush()
    record(db, "ai_client.registered", actor_user_id, details={
        "client_id": client_id, "name": client.client_name, "redirect_uris": client.redirect_uris,
        "scopes": client.scopes.split()})
    return client


def change(db: Session, client_id: str, *, name: str, scopes: Iterable[str], confirm_name: str | None,
           actor_user_id: int | None) -> OAuthClient:
    """A new name and uses. Taking the offices' use away from an assistant with reach needs its name typed."""
    client = platform_client(db, client_id)
    new_name, new_scopes = _name(name), scope_set(scopes)
    before = set(client.scopes.split())
    added, removed = set(new_scopes.split()) - before, before - set(new_scopes.split())
    if SCOPE in removed and _reaches(reach(db, client_id)):
        _confirm(client, confirm_name)
    if new_name == client.client_name and not added and not removed:
        return client
    details = {"client_id": client_id, "scopes_added": sorted(added), "scopes_removed": sorted(removed)}
    if new_name != client.client_name:
        details |= {"name": new_name, "previous_name": client.client_name}
    client.client_name, client.scopes = new_name, new_scopes
    record(db, "ai_client.changed", actor_user_id, details=details)
    return client


def set_redirects(db: Session, client_id: str, redirect_uris: Iterable[str], *, confirm_name: str | None,
                  actor_user_id: int | None, signed_in_at: datetime | None) -> OAuthClient:
    """Replace the return addresses, with the name typed. The console's route has already asked for a recent
    sign-in (`signed_in_at`, kept in the trail); the script, run on the server, has none."""
    client = platform_client(db, client_id)
    _confirm(client, confirm_name)
    uris = _redirects(redirect_uris)
    added = [uri for uri in uris if uri not in client.redirect_uris]
    removed = [uri for uri in client.redirect_uris if uri not in uris]
    if not added and not removed:
        return client
    client.redirect_uris = uris
    record(db, REDIRECTS_CHANGED, actor_user_id, details={
        "client_id": client_id, "name": client.client_name, "added": added, "removed": removed,
        "signed_in_at": signed_in_at.isoformat() if signed_in_at else None})
    return client


def set_status(db: Session, client_id: str, status: str, *, confirm_name: str | None,
               actor_user_id: int | None) -> OAuthClient:
    """Disable (every connection is refused at its next call) or enable again (every office's choice comes back).
    Disabling an assistant with reach needs its name typed."""
    client = platform_client(db, client_id)
    if status == client.status:
        return client
    if status == "disabled" and _reaches(reach(db, client_id)):
        _confirm(client, confirm_name)
    client.status = status
    action = "ai_client.disabled" if status == "disabled" else "ai_client.enabled"
    record(db, action, actor_user_id, details={"client_id": client_id, "name": client.client_name})
    return client


def notices(db: Session, now: datetime | None = None) -> list[dict[str, Any]]:
    """The return-address changes of the last `NOTICE_DAYS`, newest first, for every operator to see."""
    since = (now or datetime.now(timezone.utc)) - timedelta(days=NOTICE_DAYS)
    rows = db.execute(select(PlatformEvent, User.email).outerjoin(User, User.id == PlatformEvent.actor_user_id)
                      .where(PlatformEvent.action == REDIRECTS_CHANGED, PlatformEvent.created_at >= since)
                      .order_by(PlatformEvent.id.desc()).limit(50))
    return [{"id": event.id, "client_id": event.details.get("client_id"), "name": event.details.get("name"),
             "added": event.details.get("added", []), "removed": event.details.get("removed", []),
             "actor_email": email, "created_at": event.created_at.isoformat()} for event, email in rows]
