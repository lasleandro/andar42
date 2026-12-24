"""The customer's AI assistant through MCP (roadmap FC6 step 4): H13, H12 through the assistant, and an approval
attempt refused. The whole way a real client goes (`mcp_session`): `/authorize`, the consent page's API, `/token`,
then `/mcp/`."""

from __future__ import annotations

import json
import uuid
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.models import AccessGrant, AuditEvent, Carteira, FlowRun, FlowTask, OAuthClient, TenantMembership
from mcp_session import REDIRECT, allow, call, connect, mcp_app
from oficios_office import Office


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


@pytest.fixture
def client_id(pg_engine):
    client_id = f"gemini-{uuid.uuid4().hex[:8]}"
    with sessionmaker(bind=pg_engine)() as db:
        db.add(OAuthClient(client_id=client_id, client_name="Gemini", redirect_uris=[REDIRECT], scopes="andar42:read"))
        db.commit()
    return client_id


@pytest.fixture
def mcp_client(pg_engine, auth_settings):
    with mcp_app(pg_engine) as client:
        yield client


def _connect(client: TestClient, client_id: str, headers: dict) -> str:
    return connect(client, client_id, headers)


def _call(client: TestClient, token: str, tool: str, arguments: dict | None = None) -> dict:
    return call(client, token, tool, arguments)


def _allow(client: TestClient, office: Office, make_member, client_id: str) -> None:
    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    allow(client, admin, client_id)


@pytest.mark.postgres
def test_mcp_assistant_reads_the_persons_tasks_and_runs_and_every_call_is_in_the_trail(office, mcp_client, make_member,
                                                                                       client_id):
    """H13: the assistant lists the person's tasks and explains a run, with the web's access. About 1.5 s: the runs
    go through the graph, and the OAuth exchange and MCP calls go through the HTTP stack."""
    office.release("new_matter")
    office.settle()
    _allow(mcp_client, office, make_member, client_id)
    token = _connect(mcp_client, client_id, office.headers)

    [task] = json.loads(_call(mcp_client, token, "list_my_tasks")["content"][0]["text"])["items"]
    assert (task["title"], task["desk"]) == ("Verificação de conflito", "cadastro")
    status = json.loads(_call(mcp_client, token, "get_run_status", {"run_id": task["run_id"]})["content"][0]["text"])
    assert status["waiting_for"][0]["task_id"] == task["task_id"]
    story = json.loads(_call(mcp_client, token, "explain_execution", {"run_id": task["run_id"]})["content"][0]["text"])
    assert story["steps"][0]["step"] == "Propor vínculo" and story["steps"][-1]["step"] == "Verificação de conflito"
    assert [w["flow"] for w in json.loads(_call(mcp_client, token, "list_workflows")["content"][0]["text"])] == ["oficio_intake"]

    with office.db() as db:
        calls = db.execute(select(AuditEvent.action, AuditEvent.resource_id, AuditEvent.client_id)
                           .where(AuditEvent.action == "mcp.tool_called").order_by(AuditEvent.id)).all()
    assert [(c.resource_id, c.client_id) for c in calls] == [
        ("list_my_tasks", client_id), ("get_run_status", client_id), ("explain_execution", client_id),
        ("list_workflows", client_id)]


@pytest.mark.postgres
def test_mcp_another_carteira_sees_nothing_and_an_approval_is_refused(office, mcp_client, make_member, client_id):
    """H12 through the assistant, and no way to decide: the tool does not exist, the call is recorded, nothing moves."""
    office.release("new_matter")
    office.settle()
    _allow(mcp_client, office, make_member, client_id)
    with office.db() as db:
        run_id = db.scalar(select(FlowRun.id))
    _, outsider_id, outsider = make_member((), tenant_id=office.tenant)
    with office.db() as db:  # Conflitos, on a carteira the run is not in
        carteira = Carteira(tenant_id=office.tenant, project_id=office.project, name="Outra")
        db.add(carteira)
        db.flush()
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == outsider_id))
        db.add(AccessGrant(tenant_id=office.tenant, membership_id=membership, role="operator", project_id=office.project,
                           carteira_id=carteira.id, function_key="conflitos"))
        db.commit()
    token = _connect(mcp_client, client_id, outsider)

    assert json.loads(_call(mcp_client, token, "list_my_tasks")["content"][0]["text"])["items"] == []
    hidden = _call(mcp_client, token, "get_run_status", {"run_id": run_id})
    assert hidden["isError"] is True and json.loads(hidden["content"][0]["text"])["status"] == "not_found"
    _, _, no_role = make_member((), tenant_id=office.tenant)
    assert _call(mcp_client, _connect(mcp_client, client_id, no_role), "list_my_tasks")["isError"] is True

    insider = _connect(mcp_client, client_id, office.headers)
    refused = _call(mcp_client, insider, "decide_task", {"task_id": 1, "decision": "cleared"})
    assert refused["isError"] is True
    with office.db() as db:
        assert db.scalar(select(FlowTask.status)) == "open"
        refusals = db.scalars(select(AuditEvent.resource_id).where(AuditEvent.action == "mcp.tool_refused")
                              .order_by(AuditEvent.id)).all()
        assert refusals == ["list_my_tasks", "decide_task"]  # a member without a role of the work, then an approval


@pytest.mark.postgres
def test_mcp_client_not_allowed_is_refused_at_consent_and_its_tokens_stop_when_disallowed(office, mcp_client,
                                                                                          make_member, client_id):
    verifier_headers = office.headers
    sent = mcp_client.get("/authorize", follow_redirects=False, params={
        "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT, "code_challenge": "x" * 43,
        "code_challenge_method": "S256", "scope": "andar42:read"})
    request_id = parse_qs(urlsplit(sent.headers["location"]).query)["request_id"][0]
    refused = mcp_client.post(f"/api/v1/oauth/requests/{request_id}/decision", json={"approve": True},
                              headers=verifier_headers)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (403, "AI_CLIENT_NOT_ALLOWED")

    _allow(mcp_client, office, make_member, client_id)
    token = _connect(mcp_client, client_id, office.headers)
    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    mcp_client.put(f"/api/v1/ai-clients/{client_id}", json={"allowed": False}, headers=admin)
    answer = mcp_client.post("/mcp/", headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                             json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert answer.status_code == 401
