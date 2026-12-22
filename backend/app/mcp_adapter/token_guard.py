"""The `/token` check the SDK does not make (roadmap MR5 step 1), copied and reduced from Kirya Core's
`mcp_adapter/oauth_routes.py` (`_TokenRequestGuard`).

An office's own client (Gemini Enterprise) proves its secret here, by digest in constant time: the SDK compares only
secrets it holds in plain text, and the platform keeps none. The secret comes in an `Authorization: Basic` header
(Google's default) or in the form. A client that named itself only in the Basic header is added to the form, since the
SDK reads the client from there. Then the SDK's handler runs as for any client, PKCE included.
"""

from __future__ import annotations

import base64
import binascii
from urllib.parse import parse_qs, quote, unquote

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from ..services import oauth_office_clients
from ..services.oauth_server import Sessions
from .oauth_provider import in_thread

MAX_BODY = 16 * 1024
#: RFC 6749 §3.2 forbids sending these twice; refusing it keeps this guard (first value) and the SDK (last value) from
#: reading two different clients.
_SINGLE_VALUED = ("client_id", "client_secret")


async def _read_body(receive: Receive) -> bytes | None:
    body = b""
    while True:
        message = await receive()
        body += message.get("body", b"")
        if len(body) > MAX_BODY:
            return None
        if not message.get("more_body", False):
            return body


def _replay(body: bytes) -> Receive:
    sent = False

    async def receive() -> dict:
        nonlocal sent
        if sent:
            return {"type": "http.disconnect"}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return receive


def _header(scope: Scope, name: str) -> str | None:
    for key, value in scope.get("headers", []):
        if key.decode("latin-1").lower() == name:
            return value.decode("latin-1")
    return None


def _basic(scope: Scope) -> tuple[str, str] | None | bool:
    """`(client_id, secret)` from a Basic header (both parts URL-encoded); None without one; False when unreadable."""
    header = _header(scope, "authorization")
    if header is None or not header.startswith("Basic "):
        return None
    try:
        decoded = base64.b64decode(header[6:], validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return False
    if ":" not in decoded:
        return False
    client_id, secret = decoded.split(":", 1)
    return unquote(client_id), unquote(secret)


async def _error(scope: Scope, receive: Receive, send: Send, error: str, description: str, status: int = 400) -> None:
    await JSONResponse({"error": error, "error_description": description}, status_code=status,
                       headers={"Cache-Control": "no-store"})(scope, receive, send)


class TokenGuard:
    def __init__(self, app: ASGIApp, sessions: Sessions):
        self.app, self.sessions = app, sessions

    def _authenticate(self, client_id: str, secret: str | None) -> bool | None:
        with self.sessions() as db:
            return oauth_office_clients.authenticate(db, client_id, secret)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") != "POST":
            await self.app(scope, receive, send)
            return
        body = await _read_body(receive)
        if body is None:
            await _error(scope, receive, send, "invalid_request", "The request is too large")
            return
        content_type = (_header(scope, "content-type") or "").split(";", 1)[0].strip().lower()
        if content_type != "application/x-www-form-urlencoded":
            await _error(scope, receive, send, "invalid_request", "The request must be application/x-www-form-urlencoded")
            return
        form = parse_qs(body.decode("latin-1"))
        basic = _basic(scope)
        if basic is False or any(len(form.get(name, [])) > 1 for name in _SINGLE_VALUED):
            await _error(scope, receive, send, "invalid_client", "Invalid client authentication", 401)
            return
        basic_id, basic_secret = basic or (None, None)
        form_id = (form.get("client_id") or [""])[0]
        if basic_id is not None and form_id and basic_id != form_id:
            await _error(scope, receive, send, "invalid_client", "Invalid client authentication", 401)
            return
        client_id = (form_id or basic_id or "")[:255]
        if client_id:
            secret = basic_secret if basic_secret is not None else (form.get("client_secret") or [None])[0]
            if await in_thread(self._authenticate, client_id, secret) is False:
                await _error(scope, receive, send, "invalid_client", "Invalid client authentication", 401)
                return
            if not form_id:
                body += (b"&" if body else b"") + f"client_id={quote(client_id, safe='')}".encode("ascii")
        await self.app(scope, _replay(body), send)
