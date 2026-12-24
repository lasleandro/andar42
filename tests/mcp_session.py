"""An assistant's way into Andar 42, as a real client goes (roadmap FC6 step 4, MR5): the app with MCP on, `/authorize`,
the consent page's API, `/token`, then `/mcp/`. Shared by the MCP tests."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
from contextlib import contextmanager
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.app import main
from backend.app.api import guards
from backend.app.config import Settings
from backend.app.core.database import get_db
from backend.app.mcp_adapter import builder_pipeline, oauth_routes, pipeline

BASE = "http://localhost"
REDIRECT = "http://127.0.0.1:8765/callback"
#: The template builder's scope and address (roadmap BM1).
BUILD = ("andar42:build", f"{BASE}/mcp-build/")


@contextmanager
def mcp_app(pg_engine, builder: bool = False):
    """A test client of the app with the MCP server on, every rate bucket empty; with the template builder too when
    `builder` (roadmap BM1), answering the assistants given `andar42:build` (roadmap CA1)."""
    factory = sessionmaker(bind=pg_engine)

    def test_db():
        with factory() as db:
            yield db

    app = main.create_app(Settings(_env_file=None, pg_local_user="u", pg_local_password="p", mcp_enabled=True,
                                   public_base_url=BASE, frontend_url=BASE, frontend_dist="/nonexistent-andar42-bundle",
                                   mcp_builder_enabled=builder),
                          sessions=factory)
    app.dependency_overrides[get_db] = test_db
    for buckets in (guards._ADMIN_WRITE_BUCKETS, guards._MEMBER_WRITE_BUCKETS, oauth_routes._BUCKETS, pipeline._BUCKETS,
                    builder_pipeline._BUCKETS):
        buckets.clear()
    with TestClient(app, base_url=BASE) as client:
        yield client


def allow(client: TestClient, admin: dict, client_id: str) -> None:
    """The office turns assistants on and allows this one, acknowledging that answers leave the platform."""
    assert client.put("/api/v1/ai-client-policy", json={"mode": "allowlist"}, headers=admin).status_code == 200
    allowed = client.put(f"/api/v1/ai-clients/{client_id}", json={"allowed": True, "acknowledge_egress": True},
                         headers=admin)
    assert allowed.status_code == 200, allowed.text


def request(client: TestClient, client_id: str, redirect: str = REDIRECT,
            target: tuple[str, str] = ("andar42:read", f"{BASE}/mcp/")) -> tuple[str, str]:
    """An assistant's authorization request for `target` (scope, resource): its id and the PKCE verifier."""
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    sent = client.get("/authorize", follow_redirects=False, params={
        "response_type": "code", "client_id": client_id, "redirect_uri": redirect, "code_challenge": challenge,
        "code_challenge_method": "S256", "state": "s1", "scope": target[0], "resource": target[1]})
    assert sent.status_code == 302, sent.text
    return parse_qs(urlsplit(sent.headers["location"]).query)["request_id"][0], verifier


def consent(client: TestClient, client_id: str, headers: dict, redirect: str = REDIRECT,
            target: tuple[str, str] = ("andar42:read", f"{BASE}/mcp/")) -> tuple[str, str]:
    """Authorize and approve: the code and the PKCE verifier that goes with it."""
    request_id, verifier = request(client, client_id, redirect, target)
    decided = client.post(f"/api/v1/oauth/requests/{request_id}/decision", json={"approve": True}, headers=headers)
    assert decided.status_code == 200, decided.text
    back = parse_qs(urlsplit(decided.json()["data"]["redirect_to"]).query)
    assert back["state"] == ["s1"]
    return back["code"][0], verifier


def connect(client: TestClient, client_id: str, headers: dict, redirect: str = REDIRECT,
            target: tuple[str, str] = ("andar42:read", f"{BASE}/mcp/")) -> str:
    """The assistant's sign-in: authorize, the person approves, the code is traded for an access token."""
    code, verifier = consent(client, client_id, headers, redirect, target)
    token = client.post("/token", data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect,
                                         "client_id": client_id, "code_verifier": verifier})
    assert token.status_code == 200, token.text
    return token.json()["access_token"]


def rpc(client: TestClient, token: str, method: str, params: dict | None = None, path: str = "/mcp/"):
    return client.post(path, headers={"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"},
                       json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


def call(client: TestClient, token: str, tool: str, arguments: dict | None = None) -> dict:
    answer = rpc(client, token, "tools/call", {"name": tool, "arguments": arguments or {}})
    assert answer.status_code == 200, answer.text
    return answer.json()["result"]


def answer_of(result: dict):
    """A tool call's payload."""
    return json.loads(result["content"][0]["text"])


def tool_names(client: TestClient, token: str) -> list[str]:
    answer = rpc(client, token, "tools/list")
    assert answer.status_code == 200, answer.text
    tools = answer.json()["result"]["tools"]
    # Every tool only reads, and says so: Gemini Enterprise asks the person to confirm each call of any other.
    assert all(tool["annotations"]["readOnlyHint"] is True for tool in tools)
    return [tool["name"] for tool in tools]
