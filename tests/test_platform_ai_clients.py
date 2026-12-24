"""The platform's AI assistants on the console (roadmap CA): their rules without a database, then through PostgreSQL
the service (uses offered, reach counted, the name typed) and the routes (who reaches them, the recent sign-in, the
refused field, the trail and the notices)."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.app.models import OAuthClient, PlatformEvent
from backend.app.services import ai_client_policy, platform_ai_clients, sessions
from backend.app.services.platform_ai_clients import AiClientRefused

pg = pytest.mark.postgres
CALLBACK = "https://assistant.example/callback"


@pytest.mark.parametrize(("uri", "valid"), [
    ("https://claude.ai/api/mcp/auth_callback", True),
    ("http://127.0.0.1:7777/oauth2callback", True),
    ("http://localhost:33418/callback", True),
    ("http://example.com/callback", False),          # plain http off the loopback
    ("https://example.com/cb#fragment", False),
    ("javascript:alert(1)", False),
    ("https:///no-host", False),
    ("", False),
])
def test_platform_ai_clients_return_address_is_https_or_loopback_without_fragment(uri, valid):
    assert platform_ai_clients.valid_redirect(uri) is valid


def test_platform_ai_clients_scopes_are_kept_in_one_order_and_unknown_ones_refused():
    assert platform_ai_clients.scope_set(["andar42:build", "andar42:read"]) == "andar42:read andar42:build"
    assert platform_ai_clients.scope_set([]) == ""
    with pytest.raises(AiClientRefused) as refused:
        platform_ai_clients.scope_set(["andar42:admin"])
    assert refused.value.field == "scopes"


# ── The service ─────────────────────────────────────────────────────────────


@pytest.fixture
def db(pg_engine):
    with sessionmaker(bind=pg_engine)() as session:
        yield session


def _new_id() -> str:
    return f"assistant-{uuid.uuid4().hex[:8]}"


def _register(db, client_id: str, scopes=(), redirects=(CALLBACK,)) -> OAuthClient:
    client = platform_ai_clients.register(db, client_id=client_id, name="Assistente", redirect_uris=list(redirects),
                                          scopes=list(scopes), actor_user_id=None)
    db.commit()
    return client


@pg
def test_platform_ai_clients_new_assistant_is_offered_to_the_offices_only_once_given_that_use(db):
    client_id = _new_id()
    _register(db, client_id)
    offered_before = client_id in {c.client_id for c in ai_client_policy.platform_clients(db)}
    platform_ai_clients.change(db, client_id, name="Assistente", scopes=["andar42:read"], confirm_name=None,
                               actor_user_id=None)
    db.commit()

    assert offered_before is False
    assert client_id in {c.client_id for c in ai_client_policy.platform_clients(db)}


@pg
def test_platform_ai_clients_register_refuses_a_taken_id_and_names_the_bad_address_line(db):
    client_id = _new_id()
    _register(db, client_id)
    with pytest.raises(AiClientRefused) as taken:
        _register(db, client_id)
    with pytest.raises(AiClientRefused) as unsafe:
        _register(db, _new_id(), redirects=(CALLBACK, "http://example.com/cb"))

    assert (taken.value.reason, unsafe.value.field) == ("conflict", "redirect_uris.1")


@pg
def test_platform_ai_clients_office_client_cannot_be_given_the_builder(db, make_member):
    tenant_id, _, _ = make_member(())
    db.add(OAuthClient(client_id=_new_id(), client_name="Gemini", redirect_uris=[], tenant_id=tenant_id,
                       host="gemini-enterprise", secret_digest="x" * 64, scopes="andar42:read andar42:build"))
    with pytest.raises(IntegrityError):
        db.commit()


# ── The routes ──────────────────────────────────────────────────────────────


@pytest.fixture
def recent(operator):
    """The operator, with a session signed in a moment ago."""
    tenant_id, user_id, _ = operator
    token = sessions.create_access_token(user_id, tenant_id, 0, sessions.now_timestamp())
    return {"Authorization": f"Bearer {token}"}


def _allow(api_client, admin: dict, client_id: str) -> None:
    assert api_client.put("/api/v1/ai-client-policy", json={"mode": "allowlist"}, headers=admin).status_code == 200
    allowed = api_client.put(f"/api/v1/ai-clients/{client_id}", json={"allowed": True, "acknowledge_egress": True},
                             headers=admin)
    assert allowed.status_code == 200, allowed.text


def _actions(pg_engine, client_id: str) -> list[str]:
    with sessionmaker(bind=pg_engine)() as session:
        events = session.scalars(select(PlatformEvent).order_by(PlatformEvent.id))
        return [e.action for e in events if (e.details or {}).get("client_id") == client_id]


@pg
def test_platform_ai_clients_register_list_and_reach_counted_without_naming_the_office(api_client, operator,
                                                                                         make_member):
    _, _, headers = operator
    client_id = _new_id()
    created = api_client.post("/api/v1/platform/ai-clients", headers=headers, json={
        "client_id": client_id, "name": "Assistente", "redirect_uris": [CALLBACK], "scopes": ["andar42:read"]})
    _, _, admin = make_member(("tenant_admin",))
    _allow(api_client, admin, client_id)

    screen = api_client.get("/api/v1/platform/ai-clients", headers=headers).json()["data"]
    listed = {c["client_id"]: c for c in screen["assistants"]}

    assert created.status_code == 201 and created.json()["data"]["reach"] == {"offices": 0, "connections": 0}
    assert listed[client_id]["reach"] == {"offices": 1, "connections": 0}
    assert listed[client_id]["scopes"] == ["andar42:read"]
    assert screen["setup"]["mcp_url"].endswith("/mcp/") and screen["setup"]["builder_url"] is None


@pg
def test_platform_ai_clients_disable_with_reach_needs_the_name_and_enable_keeps_the_offices_choice(api_client, operator,
                                                                                                    make_member, db,
                                                                                                    pg_engine):
    _, _, headers = operator
    client_id = _new_id()
    _register(db, client_id, scopes=["andar42:read"])
    admin_tenant, _, admin = make_member(("tenant_admin",))
    _allow(api_client, admin, client_id)
    path = f"/api/v1/platform/ai-clients/{client_id}/status"

    unconfirmed = api_client.put(path, json={"status": "disabled"}, headers=headers)
    disabled = api_client.put(path, json={"status": "disabled", "confirm_name": "assistente"}, headers=headers)
    offered_while_disabled = client_id in {c.client_id for c in ai_client_policy.platform_clients(db)}
    enabled = api_client.put(path, json={"status": "active"}, headers=headers)

    assert (unconfirmed.status_code, unconfirmed.json()["detail"]["field"]) == (400, "confirm_name")
    assert disabled.json()["data"]["status"] == "disabled" and offered_while_disabled is False
    assert enabled.json()["data"]["reach"]["offices"] == 1
    assert _actions(pg_engine, client_id)[-2:] == ["ai_client.disabled", "ai_client.enabled"]


@pg
def test_platform_ai_clients_return_addresses_need_a_recent_sign_in_and_the_name_then_every_operator_is_told(
        api_client, operator, recent, db, pg_engine):
    _, _, old_session = operator
    client_id = _new_id()
    _register(db, client_id, scopes=["andar42:read"])
    path = f"/api/v1/platform/ai-clients/{client_id}/redirect-uris"
    moved = {"redirect_uris": ["https://elsewhere.example/cb"], "confirm_name": "Assistente"}

    stale = api_client.put(path, json=moved, headers=old_session)
    wrong_name = api_client.put(path, json=moved | {"confirm_name": "Outro"}, headers=recent)
    changed = api_client.put(path, json=moved, headers=recent)
    notices = api_client.get("/api/v1/platform/ai-clients/notices", headers=old_session).json()["data"]

    assert (stale.status_code, stale.json()["detail"]["code"]) == (403, "RECENT_SIGN_IN_REQUIRED")
    assert wrong_name.json()["detail"]["field"] == "confirm_name"
    assert changed.json()["data"]["redirect_uris"] == ["https://elsewhere.example/cb"]
    notice = next(n for n in notices if n["client_id"] == client_id)
    assert (notice["added"], notice["removed"]) == (["https://elsewhere.example/cb"], [CALLBACK])
    assert _actions(pg_engine, client_id)[-1] == "ai_client.redirects_changed"


@pg
def test_platform_ai_clients_office_own_client_is_not_found_on_the_console(api_client, operator, make_member, db,
                                                                            recent):
    _, _, headers = operator
    tenant_id, _, _ = make_member(())
    client_id = _new_id()
    db.add(OAuthClient(client_id=client_id, client_name="Gemini", redirect_uris=[], tenant_id=tenant_id,
                       host="gemini-enterprise", secret_digest="x" * 64, scopes="andar42:read"))
    db.commit()

    screen = api_client.get("/api/v1/platform/ai-clients", headers=headers).json()["data"]
    listed = {c["client_id"] for c in screen["assistants"]}
    status = api_client.put(f"/api/v1/platform/ai-clients/{client_id}/status", json={"status": "disabled"},
                            headers=headers)
    moved = api_client.put(f"/api/v1/platform/ai-clients/{client_id}/redirect-uris", headers=recent,
                           json={"redirect_uris": [CALLBACK], "confirm_name": "Gemini"})

    assert client_id not in listed and (status.status_code, moved.status_code) == (404, 404)
