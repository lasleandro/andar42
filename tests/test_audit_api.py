"""The trail reader (roadmap FC2 step 5): who may read it, its filters and its cursor paging. Real database."""

import pytest
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.services.audit import record_event

pytestmark = pytest.mark.postgres


def _events(pg_engine, tenant_id: int, actor_id: int, actions: list[str]) -> None:
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        for index, action in enumerate(actions):
            record_event(db, tenant_id=tenant_id, actor_user_id=actor_id, action=action, resource_type="session",
                         resource_id=index)
        db.commit()


def test_audit_reader_lists_newest_first_only_the_sessions_tenant(api_client, pg_engine, make_member):
    tenant, admin, headers = make_member(("tenant_admin",))
    other, other_admin, _ = make_member(("tenant_admin",))
    _events(pg_engine, tenant, admin, ["auth.signed_in", "auth.signed_out"])
    _events(pg_engine, other, other_admin, ["auth.signed_in"])
    body = api_client.get("/api/v1/audit/events", headers=headers).json()
    assert [event["action"] for event in body["data"]] == ["auth.signed_out", "auth.signed_in"]
    assert body["data"][0]["actor_email"].endswith("@a.test") and body["next_cursor"] is None
    assert set(body["data"][0]["actor_avatar"]) == {"body", "skin", "hair", "hair_color", "shirt", "pants", "shoes"}


def test_audit_reader_pages_with_the_cursor(api_client, pg_engine, make_member):
    tenant, admin, headers = make_member(("tenant_admin",))
    _events(pg_engine, tenant, admin, ["auth.signed_in"] * 3)
    first = api_client.get("/api/v1/audit/events?limit=2", headers=headers).json()
    second = api_client.get(f"/api/v1/audit/events?limit=2&before={first['next_cursor']}", headers=headers).json()
    ids = [event["id"] for event in first["data"] + second["data"]]
    assert len(ids) == 3 and ids == sorted(ids, reverse=True) and second["next_cursor"] is None


@pytest.mark.parametrize("query, expected", [
    ("action=auth", ["auth.signed_out", "auth.signed_in"]),
    ("action=auth.signed_in", ["auth.signed_in"]),
    ("action=access_grant", ["access_grant.created"]),
    ("resource_id=0", ["auth.signed_in"]),
], ids=["family", "action", "family-with-underscore", "resource"])
def test_audit_reader_filters(api_client, pg_engine, make_member, query, expected):
    tenant, admin, headers = make_member(("tenant_admin",))
    _events(pg_engine, tenant, admin, ["auth.signed_in", "auth.signed_out", "access_grant.created"])
    with sessionmaker(bind=pg_engine)() as db:  # outside the vocabulary on purpose: `_` must not match any character
        set_tenant_context(db, tenant)
        db.execute(text("INSERT INTO audit_events (tenant_id, action, resource_type, resource_id, details, created_at) "
                        "VALUES (:t, 'accessxgrant.created', 'session', 'x', '{}', now())"), {"t": tenant})
        db.commit()
    assert [event["action"] for event in api_client.get(f"/api/v1/audit/events?{query}", headers=headers).json()["data"]] == expected


def test_audit_reader_refuses_a_member_without_an_audit_role(api_client, pg_engine, make_member):
    _, _, headers = make_member(())
    response = api_client.get("/api/v1/audit/events", headers=headers)
    assert response.status_code == 403 and response.json()["detail"]["code"] == "ACCESS_DENIED"


def test_audit_reader_rejects_a_malformed_filter(api_client, pg_engine, make_member):
    _, _, headers = make_member(("tenant_admin",))
    assert api_client.get("/api/v1/audit/events?action=AUTH%25", headers=headers).status_code == 422
