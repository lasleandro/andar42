"""The platform console (roadmap FC7 step 0): operators list, create, suspend and resume tenants; no one else sees it."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.models import AuditEvent, PlatformEvent, Tenant, User

pg = pytest.mark.postgres

ROUTES = [("get", "/api/v1/platform/tenants"), ("post", "/api/v1/platform/tenants"),
          ("put", "/api/v1/platform/tenants/1/status"), ("get", "/api/v1/platform/events"),
          ("get", "/api/v1/platform/operators"), ("put", "/api/v1/platform/operators"), ("delete", "/api/v1/platform/operators/1"),
          ("get", "/api/v1/platform/ai-clients"), ("post", "/api/v1/platform/ai-clients"),
          ("put", "/api/v1/platform/ai-clients/claude-ai"), ("put", "/api/v1/platform/ai-clients/claude-ai/redirect-uris"),
          ("put", "/api/v1/platform/ai-clients/claude-ai/status"), ("get", "/api/v1/platform/ai-clients/notices")]


def _new_tenant(api_client, headers, **overrides):
    domain = f"{uuid.uuid4().hex[:10]}.test"
    body = {"key": domain.split(".")[0], "name": "Escritório Novo", "domain": domain, "admin_email": f"socia@{domain}"}
    return api_client.post("/api/v1/platform/tenants", json=body | overrides, headers=headers)


@pg
@pytest.mark.parametrize("roles", [(), ("tenant_admin",), ("settings_admin",)])
def test_platform_console_does_not_exist_for_anyone_else(api_client, make_member, roles):
    """An office administrator included: every console route answers 404."""
    _, _, headers = make_member(roles)
    for method, path in ROUTES:
        assert getattr(api_client, method)(path, headers=headers, **({} if method in ("get", "delete") else {"json": {}})).status_code == 404


@pg
def test_platform_console_creates_a_tenant_and_trails_it_in_both_trails(api_client, operator, pg_engine):
    _, operator_id, headers = operator
    created = _new_tenant(api_client, headers)
    again = _new_tenant(api_client, headers, key=created.json()["data"]["key"])
    outside = _new_tenant(api_client, headers, admin_email="socia@outro.test")

    assert created.status_code == 201 and created.json()["data"]["status"] == "active"
    assert (again.status_code, outside.status_code) == (409, 400)
    tenant_id = created.json()["data"]["id"]
    listed = api_client.get("/api/v1/platform/tenants", headers=headers).json()["data"]
    assert tenant_id in {t["id"] for t in listed} and set(listed[0]) == {"id", "key", "name", "status", "domain", "created_at"}
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        tenant_trail = db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == tenant_id).order_by(AuditEvent.id)).all()
        console = db.scalars(select(PlatformEvent).where(PlatformEvent.tenant_id == tenant_id)).all()
    assert tenant_trail == ["tenant.created", "invitation.created"]
    assert [(e.action, e.actor_user_id) for e in console] == [("tenant.created", operator_id)]


@pg
def test_platform_console_suspends_a_tenant_whose_people_lose_access_until_resumed(api_client, operator, make_member,
                                                                                    pg_engine):
    operator_tenant, _, headers = operator
    tenant_id, _, member = make_member(("tenant_admin",))
    url = f"/api/v1/platform/tenants/{tenant_id}/status"

    assert api_client.put(url, json={"status": "suspended"}, headers=headers).json()["data"]["status"] == "suspended"
    assert api_client.get("/api/v1/auth/session", headers=member).status_code == 401
    assert api_client.put(url, json={"status": "active"}, headers=headers).status_code == 200
    assert api_client.get("/api/v1/auth/session", headers=member).status_code == 200
    own = api_client.put(f"/api/v1/platform/tenants/{operator_tenant}/status", json={"status": "suspended"}, headers=headers)
    assert own.status_code == 409  # the console cannot lock its operator out
    with sessionmaker(bind=pg_engine)() as db:
        db.execute(update(Tenant).where(Tenant.id == tenant_id).values(status="retired"))
        db.commit()
    assert api_client.put(url, json={"status": "active"}, headers=headers).status_code == 409  # retired stays retired

    with sessionmaker(bind=pg_engine)() as db:
        name = db.get(Tenant, tenant_id).display_name
    trail = api_client.get("/api/v1/platform/events?limit=200", headers=headers).json()["data"]
    assert [e["action"] for e in trail if e["tenant"] == name][:2] == ["tenant.resumed", "tenant.suspended"]
    assert api_client.get("/api/v1/platform/events?limit=1", headers=headers).json()["next_cursor"]


@pg
def test_platform_operators_grant_and_remove_one_another_with_the_trail(api_client, operator, make_member, pg_engine):
    _, operator_id, headers = operator
    _, colleague_id, _ = make_member(())
    with sessionmaker(bind=pg_engine)() as db:
        email = db.get(User, colleague_id).email

    granted = api_client.put("/api/v1/platform/operators", json={"email": email.upper()}, headers=headers)
    listed = api_client.get("/api/v1/platform/operators", headers=headers).json()["data"]
    removed = api_client.delete(f"/api/v1/platform/operators/{colleague_id}", headers=headers)

    assert granted.json()["data"] == {"user_id": colleague_id, "email": email}
    assert {"user_id": colleague_id, "email": email} in listed and operator_id in {o["user_id"] for o in listed}
    assert removed.status_code == 204
    with sessionmaker(bind=pg_engine)() as db:
        assert db.get(User, colleague_id).platform_operator is False
        trail = db.scalars(select(PlatformEvent).where(PlatformEvent.details["user_id"].as_integer() == colleague_id)
                           .order_by(PlatformEvent.id)).all()
    assert [(e.action, e.actor_user_id) for e in trail] == [("operator.granted", operator_id), ("operator.removed", operator_id)]


@pg
def test_platform_operators_refuse_an_unknown_person_and_removing_oneself(api_client, operator):
    _, operator_id, headers = operator
    unknown = api_client.put("/api/v1/platform/operators", json={"email": "ninguem@nunca.test"}, headers=headers)
    own = api_client.delete(f"/api/v1/platform/operators/{operator_id}", headers=headers)
    assert (unknown.status_code, own.status_code) == (400, 409)
