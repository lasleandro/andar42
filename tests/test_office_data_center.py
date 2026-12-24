"""The room's data center (roadmap DC0): a rack per outside system the project's agents work in and per AI assistant
the office allows, and the agents' trips to them, under the reader's visibility.

The ofício tests take about 1 s each (an ofício goes through the intake graph with the Postgres checkpointer); the
assistants' racks are read on the service, with two bare offices."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.models import AuditEvent, OAuthClient, TenantAiClient, TenantAiClientPolicy
from backend.app.services import data_center
from oficios_office import Office

pytestmark = pytest.mark.postgres
T0 = datetime(2026, 12, 22, 14, 0, tzinfo=timezone.utc)


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _reading(api_client, office: Office, headers: dict | None = None, **params):
    return api_client.get(f"/api/v1/office/{office.project}/data-center", params=params, headers=headers or office.headers)


def test_data_center_first_reading_racks_systems_and_walks_nothing(office, api_client, make_member):
    response = _reading(api_client, office)

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    systems = {rack["key"]: rack["state"] for rack in data["racks"] if rack["kind"] == "system"}
    assert {"drive", "sheets", "model"} <= set(systems) and "andar42" not in systems
    assert systems["drive"] == "ok"
    assert data["trips"] == [] and data["cursor"] >= 0
    _, _, outsider = make_member(("tenant_admin",))
    assert _reading(api_client, office, outsider).status_code == 404
    assert _reading(api_client, office, after=-1).status_code == 422


def test_data_center_trips_are_the_agents_steps_outside_since_the_cursor(office, api_client):
    cursor = _reading(api_client, office).json()["data"]["cursor"]
    office.message("oficio_1234")
    office.settle()
    office.decide_all("conflict", "cleared")

    data = _reading(api_client, office, after=cursor).json()["data"]

    trips = {(trip["desk"], trip["system"]) for trip in data["trips"]}
    assert ("arquivo", "drive") in trips
    assert all(trip["system"] != "andar42" and trip["outcome"] for trip in data["trips"])
    assert data["cursor"] > cursor
    assert _reading(api_client, office, after=data["cursor"]).json()["data"]["trips"] == []


def _bare_office(make_member, sessions, mode: str):
    tenant, user, _ = make_member(("tenant_admin",))
    db = sessions()
    set_tenant_context(db, tenant)
    db.add(TenantAiClientPolicy(tenant_id=tenant, mode=mode, updated_at=T0))
    return tenant, user, db


def _call(db, tenant: int, user: int, client_id: str, at: datetime) -> None:
    db.add(AuditEvent(tenant_id=tenant, actor_user_id=user, action="mcp.tool_called", resource_type="mcp_tool",
                      resource_id="my_work", details={}, client_id=client_id, created_at=at))


def test_data_center_assistant_racks_one_per_provider_with_its_latest_call(pg_engine, make_member):
    sessions = sessionmaker(bind=pg_engine)
    other, stranger, theirs = _bare_office(make_member, sessions, "allowlist")
    with theirs:
        theirs.add(TenantAiClient(tenant_id=other, client_id="claude-ai"))
        _call(theirs, other, stranger, "claude-ai", T0 + timedelta(hours=5))
        theirs.commit()
    tenant, user, db = _bare_office(make_member, sessions, "allowlist")
    with db:
        db.add(TenantAiClient(tenant_id=tenant, client_id="claude-ai"))
        for n in (1, 2):
            db.add(OAuthClient(client_id=f"ge-{tenant}-{n}", client_name="Gemini", redirect_uris=[], tenant_id=tenant,
                               host="gemini-enterprise", secret_digest="x" * 64, scopes="andar42:read"))
        _call(db, tenant, user, "claude-ai", T0)
        _call(db, tenant, user, f"ge-{tenant}-1", T0 + timedelta(minutes=1))
        _call(db, tenant, user, f"ge-{tenant}-2", T0 + timedelta(minutes=2))
        db.commit()
        set_tenant_context(db, tenant)

        racks = {rack["key"]: rack for rack in data_center.assistant_racks(db, tenant)}

    assert set(racks) == {"claude-ai", "gemini-enterprise"}
    assert racks["claude-ai"]["last_call_at"] == T0.isoformat()
    assert racks["gemini-enterprise"]["last_call_at"] == (T0 + timedelta(minutes=2)).isoformat()
    assert racks["gemini-enterprise"]["label"] == "Gemini Enterprise"
    assert all(set(rack) == {"key", "kind", "label", "state", "last_call_at"} for rack in racks.values())


def test_data_center_assistant_racks_none_when_the_office_turned_assistants_off(pg_engine, make_member):
    tenant, _, db = _bare_office(make_member, sessionmaker(bind=pg_engine), "off")
    with db:
        db.add(TenantAiClient(tenant_id=tenant, client_id="claude-ai"))
        db.commit()
        set_tenant_context(db, tenant)

        assert data_center.assistant_racks(db, tenant) == []
