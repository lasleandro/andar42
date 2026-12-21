"""The tenant's model (roadmap FC5 step 1; H11): the Gemini provider over a mock transport, the call service with
each tenant's own key, and the key's API."""

from __future__ import annotations

import json
import uuid

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.api import model_credential
from backend.app.connectors.gemini import GeminiProvider
from backend.app.connectors.model import Completion, ModelError, Request
from backend.app.core.database import set_tenant_context
from backend.app.models import ModelCall, ModelCredential
from backend.app.services import model_calls

ANSWER = {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}, "finishReason": "STOP"}],
          "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 8}, "modelVersion": "gemini-2.5-flash-001"}


def _gemini(handler) -> GeminiProvider:
    return GeminiProvider("k" * 39, "gemini-2.5-flash", "https://gemini.test/v1beta", 5, transport=httpx.MockTransport(handler))


def test_gemini_complete_sends_the_key_in_a_header_and_reads_the_tokens():
    seen = []
    provider = _gemini(lambda request: seen.append(request) or httpx.Response(200, json=ANSWER))

    completion = provider.complete(Request("Extraia.", system="Regras.", json_schema={"type": "object"}))

    assert completion == Completion('{"ok": true}', "gemini-2.5-flash-001", 120, 8)
    [request] = seen
    assert request.headers["x-goog-api-key"] == "k" * 39 and "k" * 39 not in str(request.url)
    assert str(request.url) == "https://gemini.test/v1beta/models/gemini-2.5-flash:generateContent"
    body = json.loads(request.content)
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert body["systemInstruction"] == {"parts": [{"text": "Regras."}]}


@pytest.mark.parametrize("response, category", [
    (httpx.Response(400, json={"error": {"status": "INVALID_ARGUMENT", "details": [{"reason": "API_KEY_INVALID"}]}}),
     "authentication_failed"),
    (httpx.Response(403, json={"error": {"status": "PERMISSION_DENIED"}}), "authentication_failed"),
    (httpx.Response(429, json={"error": {"status": "RESOURCE_EXHAUSTED"}}), "quota_exhausted"),
    (httpx.Response(503, text="unavailable"), "provider_unavailable"),
    (httpx.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}}), "content_blocked"),
    (httpx.Response(200, json={"candidates": [{"finishReason": "SAFETY"}]}), "content_blocked"),
    (httpx.Response(200, json={"candidates": [{"finishReason": "MAX_TOKENS"}]}), "output_limit"),
    (httpx.Response(200, json={"candidates": []}), "output_invalid"),
])
def test_gemini_failure_is_told_apart_by_category(response, category):
    with pytest.raises(ModelError) as failed:
        _gemini(lambda request: response).complete(Request("PROMPT-TEXT"))
    assert failed.value.category == category and "PROMPT-TEXT" not in str(failed.value)


def test_gemini_network_failure_is_provider_unavailable():
    def refuse(request):
        raise httpx.ConnectError("no route")

    with pytest.raises(ModelError) as failed:
        _gemini(refuse).check()
    assert failed.value.category == "provider_unavailable"


class FakeModel:
    """A provider per key: answers, or fails with `failures[key]`."""

    def __init__(self):
        self.keys: list[str] = []
        self.failures: dict[str, str] = {}

    def __call__(self, key: str, model: str):
        self.keys.append(key)
        fake = self

        class Provider:
            model_id = model

            def complete(self, request):
                if key in fake.failures:
                    raise ModelError(fake.failures[key])
                return Completion("{}", model, 10, 2)

            def check(self):
                self.complete(None)

        return Provider()


@pytest.fixture
def tenants(pg_engine, make_member, memory_secrets):
    sessions = sessionmaker(bind=pg_engine)
    made = []
    for _ in range(2):
        tenant, user, headers = make_member(("tenant_admin",))
        key = f"key-{uuid.uuid4().hex}"
        with sessions() as db:
            set_tenant_context(db, tenant)
            model_calls.set_key(db, tenant, user, key, "gemini-2.5-flash")
            db.commit()
        made.append((tenant, key, headers))
    return sessions, made


@pytest.mark.postgres
def test_model_call_uses_only_the_tenants_own_key_and_records_tokens_per_case(tenants):
    sessions, [(tenant_a, key_a, _), (tenant_b, key_b, _)] = tenants
    fake = FakeModel()

    model_calls.complete(sessions, tenant_b, Request("x"), purpose="extraction", provider_for=fake, case_id=7)
    model_calls.complete(sessions, tenant_b, Request("x"), purpose="extraction", provider_for=fake, case_id=7)

    assert fake.keys == [key_b, key_b]
    with sessions() as db:
        set_tenant_context(db, tenant_b)
        assert model_calls.case_tokens(db, 7) == (20, 4)
        set_tenant_context(db, tenant_a)
        assert db.scalars(select(ModelCall)).all() == []


@pytest.mark.postgres
def test_model_call_revoked_key_turns_the_credential_failing_until_a_call_works(tenants):
    sessions, [(tenant, key, _), _] = tenants
    fake = FakeModel()
    fake.failures[key] = "authentication_failed"

    with pytest.raises(ModelError):
        model_calls.complete(sessions, tenant, Request("x"), purpose="extraction", provider_for=fake)
    with sessions() as db:
        set_tenant_context(db, tenant)
        found = db.scalars(select(ModelCredential)).one()
        assert (found.state, found.last_error) == ("failing", "authentication_failed")
        assert db.scalars(select(ModelCall.outcome)).all() == ["authentication_failed"]

    del fake.failures[key]
    assert model_calls.check(sessions, tenant, fake) == "ok"
    with sessions() as db:
        set_tenant_context(db, tenant)
        assert db.scalars(select(ModelCredential.state)).one() == "ok"


@pytest.mark.postgres
def test_model_call_without_a_key_is_not_configured(pg_engine, make_member, memory_secrets):
    tenant, _, _ = make_member(())
    with pytest.raises(ModelError) as failed:
        model_calls.complete(sessionmaker(bind=pg_engine), tenant, Request("x"), purpose="extraction",
                             provider_for=FakeModel())
    assert failed.value.category == "not_configured"


@pytest.mark.postgres
def test_model_credential_api_sets_checks_and_never_returns_the_key(api_client, make_member, memory_secrets):
    _, _, admin = make_member(("tenant_admin",))
    fake = FakeModel()
    api_client.app.dependency_overrides[model_credential.provider_for] = lambda: fake
    key = "A" * 39

    put = api_client.put("/api/v1/model-credential", json={"api_key": key, "model": "gemini-2.5-pro"}, headers=admin)
    checked = api_client.post("/api/v1/model-credential/checks", headers=admin)
    read = api_client.get("/api/v1/model-credential", headers=admin)

    assert put.status_code == 200 and key not in put.text and key not in read.text
    assert checked.json()["data"]["outcome"] == "ok" and fake.keys == [key]
    assert {k: read.json()["data"][k] for k in ("configured", "model", "state")} == \
        {"configured": True, "model": "gemini-2.5-pro", "state": "ok"}
    assert api_client.delete("/api/v1/model-credential", headers=admin).status_code == 204
    assert api_client.get("/api/v1/model-credential", headers=admin).json()["data"]["configured"] is False


@pytest.mark.postgres
def test_model_credential_api_refuses_a_member_who_is_not_an_administrator(api_client, make_member):
    _, _, member = make_member(())
    assert api_client.get("/api/v1/model-credential", headers=member).status_code == 403
    assert api_client.put("/api/v1/model-credential", json={"api_key": "A" * 39, "model": "m"}, headers=member).status_code == 403
