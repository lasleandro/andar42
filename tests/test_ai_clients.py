"""Every member through their assistant (roadmap MR5 steps 1 and 2): the office's policy and its acknowledgment, the
office's own Gemini Enterprise client at `/token`, a tool switched off for every assistant, and the connections a person
and an administrator see and end. Through the HTTP stack, as an assistant goes (`mcp_session`): about 0.5 s a test."""

from __future__ import annotations

import base64

import pytest
from sqlalchemy import select

from backend.app import error_codes
from backend.app.api import auth
from backend.app.core.database import set_tenant_context
from backend.app.models import AccessGrant, AuditEvent, TenantMembership
from backend.app.services import sessions
from mcp_session import BASE, allow, call, connect, consent, mcp_app, rpc, tool_names
from report_shop import Shop

postgres = pytest.mark.postgres
CLAUDE = "https://claude.ai/api/mcp/auth_callback"
CHATGPT = "https://chatgpt.com/connector_platform_oauth_redirect"
GOOGLE = "https://vertexaisearch.cloud.google.com/oauth-redirect"


@pytest.fixture
def shop(pg_engine, make_member):
    return Shop(pg_engine, make_member)


@pytest.fixture
def app(pg_engine, auth_settings):
    with mcp_app(pg_engine) as client:
        yield client


def _trail(shop: Shop, action: str) -> list[AuditEvent]:
    with shop.db() as db:
        return list(db.scalars(select(AuditEvent).where(AuditEvent.action == action).order_by(AuditEvent.id)))


def _code(answer) -> tuple[int, str]:
    return answer.status_code, answer.json()["detail"]["code"]


def _basic(client_id: str, secret: str) -> dict:
    return {"Authorization": "Basic " + base64.b64encode(f"{client_id}:{secret}".encode()).decode()}


def _token(app, client_id: str, code: str, verifier: str | None, secret: str):
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": GOOGLE}
    if verifier:
        form["code_verifier"] = verifier
    return app.post("/token", data=form, headers=_basic(client_id, secret))


@postgres
def test_ai_clients_an_assistant_connects_only_once_the_office_allows_it_and_acknowledges(shop, app):
    _, ana = shop.person("operator", function_key="conflitos")

    refused = app.put("/api/v1/ai-clients/claude-ai", json={"allowed": True}, headers=shop.admin_headers)
    assert _code(refused) == (400, error_codes.AI_CLIENT_EGRESS_ACK_REQUIRED)
    allowed = app.put("/api/v1/ai-clients/claude-ai", json={"allowed": True, "acknowledge_egress": True},
                      headers=shop.admin_headers)
    assert {a["key"]: a["allowed"] for a in allowed.json()["data"]["assistants"]}["claude-ai"] is True
    sent = app.get("/authorize", follow_redirects=False, params={
        "response_type": "code", "client_id": "claude-ai", "redirect_uri": CLAUDE, "code_challenge": "x" * 43,
        "code_challenge_method": "S256", "scope": "andar42:read"})
    request_id = sent.headers["location"].split("request_id=")[1]
    off = app.post(f"/api/v1/oauth/requests/{request_id}/decision", json={"approve": True}, headers=ana)
    assert _code(off) == (403, error_codes.AI_CLIENT_NOT_ALLOWED)  # assistants are still off for the office

    on = app.put("/api/v1/ai-client-policy", json={"mode": "allowlist"}, headers=shop.admin_headers)
    assert on.json()["data"]["policy"]["mode"] == "allowlist" and on.json()["data"]["policy"]["egress_acknowledged_at"]
    assert tool_names(app, connect(app, "claude-ai", ana, CLAUDE))
    [allowed_event] = _trail(shop, "oauth.client_allowed")
    assert allowed_event.details == {"egress_acknowledged": True}
    assert [e.details["mode"] for e in _trail(shop, "oauth.policy_updated")] == ["allowlist"]


@postgres
def test_ai_clients_the_offices_gemini_client_proves_its_secret_and_pkce(shop, app, make_member):
    _, ana = shop.person("operator", function_key="conflitos")
    app.put("/api/v1/ai-client-policy", json={"mode": "allowlist"}, headers=shop.admin_headers)
    assert _code(app.post("/api/v1/ai-clients/gemini-enterprise/office-clients", json={},
                          headers=shop.admin_headers)) == (400, error_codes.AI_CLIENT_EGRESS_ACK_REQUIRED)
    issued = app.post("/api/v1/ai-clients/gemini-enterprise/office-clients", json={"acknowledge_egress": True},
                      headers=shop.admin_headers)
    assert issued.status_code == 201
    client_id, secret = issued.json()["data"]["client_id"], issued.json()["data"]["client_secret"]
    assert secret.startswith("a42cs_") and secret not in app.get("/api/v1/ai-clients", headers=shop.admin_headers).text

    code, verifier = consent(app, client_id, ana, GOOGLE)
    assert _token(app, client_id, code, verifier, "wrong").status_code == 401
    assert _token(app, client_id, code, None, secret).status_code == 400  # PKCE stays required
    assert _token(app, client_id, code, verifier, secret).status_code == 200  # the client named in the Basic header only
    stray = app.get("/authorize", follow_redirects=False, params={
        "response_type": "code", "client_id": client_id, "redirect_uri": CLAUDE, "code_challenge": "x" * 43,
        "code_challenge_method": "S256"})
    assert stray.status_code == 400  # Google's return address only

    other_tenant, _, other_admin = make_member(("tenant_admin",))
    app.put("/api/v1/ai-client-policy", json={"mode": "allowlist"}, headers=other_admin)
    sent = app.get("/authorize", follow_redirects=False, params={
        "response_type": "code", "client_id": client_id, "redirect_uri": GOOGLE, "code_challenge": "x" * 43,
        "code_challenge_method": "S256"})
    elsewhere = app.post(f"/api/v1/oauth/requests/{sent.headers['location'].split('request_id=')[1]}/decision",
                         json={"approve": True}, headers=other_admin)
    assert _code(elsewhere) == (403, error_codes.AI_CLIENT_NOT_ALLOWED)

    rotated = app.post(f"/api/v1/office-clients/{client_id}/secret", headers=shop.admin_headers).json()["data"]["client_secret"]
    code, verifier = consent(app, client_id, ana, GOOGLE)
    assert _token(app, client_id, code, verifier, secret).status_code == 401
    assert _token(app, client_id, code, verifier, rotated).status_code == 200
    assert app.delete(f"/api/v1/office-clients/{client_id}", headers=shop.admin_headers).status_code == 204
    screen = app.get("/api/v1/ai-clients", headers=shop.admin_headers).json()["data"]
    assert {a["key"]: a["allowed"] for a in screen["assistants"]}["gemini-enterprise"] is False
    assert [e.action for e in _trail(shop, "oauth.office_client_issued") + _trail(shop, "oauth.office_client_rotated")
            + _trail(shop, "oauth.office_client_revoked")] == [
        "oauth.office_client_issued", "oauth.office_client_rotated", "oauth.office_client_revoked"]


@postgres
def test_ai_clients_a_tool_switched_off_leaves_every_assistants_list(shop, app):
    _, ana = shop.person("operator", function_key="conflitos")
    allow(app, shop.admin_headers, "claude-ai")
    allow(app, shop.admin_headers, "chatgpt")
    claude, chatgpt = connect(app, "claude-ai", ana, CLAUDE), connect(app, "chatgpt", ana, CHATGPT)
    catalogue = app.get("/api/v1/mcp-tools", headers=shop.admin_headers).json()["data"]
    mine = next(tool for tool in catalogue if tool["name"] == "list_my_tasks")
    assert (mine["family"], mine["action"], mine["read_only"], mine["enabled"]) == ("my_work", "assistant.work", True, True)
    assert "operator" in mine["roles"] and len(catalogue) == len({tool["name"] for tool in catalogue})

    switched = app.put("/api/v1/mcp-tools/list_my_tasks", json={"enabled": False}, headers=shop.admin_headers)
    assert {t["name"]: t["enabled"] for t in switched.json()["data"]}["list_my_tasks"] is False
    assert "list_my_tasks" not in tool_names(app, chatgpt) and "list_my_tasks" not in tool_names(app, claude)
    assert call(app, chatgpt, "list_my_tasks")["isError"] is True
    assert _trail(shop, "mcp.tool_refused")[-1].resource_id == "list_my_tasks"
    assert _trail(shop, "mcp.tool_switched")[-1].details == {"enabled": False}
    screen = app.get("/api/v1/ai-clients", headers=shop.admin_headers).json()["data"]
    assert screen["tools"] == {"enabled": len(catalogue) - 1, "total": len(catalogue)}
    assert app.put("/api/v1/mcp-tools/list_my_tasks", json={"enabled": True}, headers=shop.admin_headers).status_code == 200
    assert "list_my_tasks" in tool_names(app, claude)
    assert app.put("/api/v1/mcp-tools/no_such_tool", json={"enabled": False}, headers=shop.admin_headers).status_code == 404
    _, operator_headers = shop.person("operator", function_key="conflitos")
    assert app.get("/api/v1/mcp-tools", headers=operator_headers).status_code == 403


@postgres
def test_ai_clients_a_person_sees_their_connections_in_every_office_and_ends_one(shop, app, make_member, pg_engine):
    ana_id, ana = shop.person("operator", function_key="conflitos")
    other_tenant, _, other_admin = make_member(("tenant_admin",))
    with shop.sessions() as db:  # Ana administers a second office
        set_tenant_context(db, other_tenant)
        membership = TenantMembership(tenant_id=other_tenant, user_id=ana_id, status="active")
        db.add(membership)
        db.flush()
        db.add(AccessGrant(tenant_id=other_tenant, membership_id=membership.id, role="tenant_admin"))
        db.commit()
    ana_there = {"Authorization": f"Bearer {sessions.create_access_token(ana_id, other_tenant, 0)}"}
    for admin in (shop.admin_headers, other_admin):
        allow(app, admin, "claude-ai")
    here, there = connect(app, "claude-ai", ana, CLAUDE), connect(app, "claude-ai", ana_there, CLAUDE)

    mine = app.get("/api/v1/oauth/connected-apps", headers=ana).json()["data"]
    assert sorted(c["tenant_id"] for c in mine) == sorted([shop.tenant, other_tenant])
    assert {c["client_name"] for c in mine} == {"Claude"}
    elsewhere = next(c for c in mine if c["tenant_id"] == other_tenant)
    assert app.delete(f"/api/v1/oauth/connected-apps/{other_tenant}/{'0' * 32}", headers=ana).status_code == 404
    assert app.delete(f"/api/v1/oauth/connected-apps/{other_tenant}/{elsewhere['connection_id']}",
                      headers=ana).status_code == 204
    assert rpc(app, there, "tools/list").status_code == 401
    assert rpc(app, here, "tools/list").status_code == 200
    assert [c["tenant_id"] for c in app.get("/api/v1/oauth/connected-apps", headers=ana).json()["data"]] == [shop.tenant]


@postgres
def test_ai_clients_the_administrator_sees_who_is_connected_and_disconnects_them(shop, app):
    ana_id, ana = shop.person("operator", function_key="conflitos")
    allow(app, shop.admin_headers, "claude-ai")
    token = connect(app, "claude-ai", ana, CLAUDE)

    screen = app.get("/api/v1/ai-clients", headers=shop.admin_headers).json()["data"]
    claude = next(a for a in screen["assistants"] if a["key"] == "claude-ai")
    assert [p["user_id"] for p in claude["people"]] == [ana_id]
    assert screen["setup"]["mcp_url"] == f"{BASE}/mcp/"
    gone = app.delete(f"/api/v1/ai-clients/claude-ai/people/{ana_id}", headers=shop.admin_headers)
    assert next(a for a in gone.json()["data"]["assistants"] if a["key"] == "claude-ai")["people"] == []
    assert rpc(app, token, "tools/list").status_code == 401
    assert _trail(shop, "oauth.connection_revoked")[0].details == {"by": "admin", "user_id": ana_id}


@postgres
def test_ai_clients_a_member_reads_what_to_paste_in_their_assistant(shop, app):
    _, ana = shop.person("operator", function_key="conflitos")
    assert app.get("/api/v1/oauth/chat-clients", headers=ana).json()["data"]["clients"] == []

    allow(app, shop.admin_headers, "claude-ai")
    found = app.get("/api/v1/oauth/chat-clients", headers=ana).json()["data"]
    assert found["mcp_url"] == f"{BASE}/mcp/"
    assert [(c["client_id"], c["client_name"]) for c in found["clients"]] == [("claude-ai", "Claude")]


@pytest.mark.parametrize(("asked", "page"), [
    ("/oauth/consent?request_id=" + "a" * 32, "/oauth/consent?request_id=" + "a" * 32),
    ("//evil.example/oauth/consent?request_id=" + "a" * 32, "/"),
    ("/oauth/consent?request_id=" + "a" * 32 + "&next=https://evil.example", "/"),
    (None, "/"),
])
def test_ai_clients_sign_in_returns_only_to_a_consent_request(asked, page, auth_settings):
    assert auth._back_to_app(return_to=asked).headers["location"] == f"http://app.test{page}"
