"""Members and their access grants through the API (roadmap FC2 step 8). Real database."""

import uuid

import pytest

pytestmark = pytest.mark.postgres


def _key() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def _member_row(api_client, admin, user_id: int) -> dict:
    return next(row for row in api_client.get("/api/v1/members", headers=admin).json()["data"] if row["user_id"] == user_id)


def test_members_lists_each_member_with_their_grants(api_client, make_member):
    tenant, admin_id, admin = make_member(("tenant_admin",))
    _, member_id, _ = make_member((), tenant_id=tenant)
    rows = {row["user_id"]: row for row in api_client.get("/api/v1/members", headers=admin).json()["data"]}
    assert set(rows) == {admin_id, member_id}
    assert [grant["role"] for grant in rows[admin_id]["grants"]] == ["tenant_admin"] and rows[admin_id]["is_me"]
    assert rows[member_id]["grants"] == [] and not rows[member_id]["is_me"]


def test_members_deactivated_member_loses_access_at_once(api_client, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    _, member_id, member = make_member(("tenant_admin",), tenant_id=tenant)
    membership = _member_row(api_client, admin, member_id)["id"]
    assert api_client.patch(f"/api/v1/members/{membership}", json={"status": "inactive"}, headers=admin).status_code == 200
    assert api_client.get("/api/v1/members", headers=member).status_code == 401


def test_members_administrator_cannot_change_their_own_membership(api_client, make_member):
    _, admin_id, admin = make_member(("tenant_admin",))
    membership = _member_row(api_client, admin, admin_id)["id"]
    response = api_client.patch(f"/api/v1/members/{membership}", json={"status": "inactive"}, headers=admin)
    assert response.status_code == 409


def test_members_grant_added_once_per_key_and_refused_when_duplicate(api_client, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    _, member_id, _ = make_member((), tenant_id=tenant)
    url = f"/api/v1/members/{_member_row(api_client, admin, member_id)['id']}/grants"
    headers = {**admin, **_key()}
    first = api_client.post(url, json={"role": "tenant_admin"}, headers=headers)
    assert first.status_code == 201 and api_client.post(url, json={"role": "tenant_admin"}, headers=headers).json() == first.json()
    duplicate = api_client.post(url, json={"role": "tenant_admin"}, headers={**admin, **_key()})
    assert duplicate.status_code == 409 and duplicate.json()["detail"]["code"] == "CONFLICT"


def test_members_last_administrator_grant_cannot_be_removed(api_client, make_member):
    tenant, admin_id, admin = make_member(("tenant_admin",))
    grant = _member_row(api_client, admin, admin_id)["grants"][0]["id"]
    assert api_client.delete(f"/api/v1/access-grants/{grant}", headers=admin).status_code == 409
    make_member(("tenant_admin",), tenant_id=tenant)
    assert api_client.delete(f"/api/v1/access-grants/{grant}", headers=admin).status_code == 204
    assert api_client.get("/api/v1/members", headers=admin).status_code == 403  # no longer an administrator


def test_members_of_another_tenant_are_out_of_reach(api_client, make_member):
    _, _, admin = make_member(("tenant_admin",))
    _, other_admin_id, other_admin = make_member(("tenant_admin",))
    membership = _member_row(api_client, other_admin, other_admin_id)["id"]
    assert api_client.patch(f"/api/v1/members/{membership}", json={"status": "inactive"}, headers=admin).status_code == 404
    assert all(row["user_id"] != other_admin_id for row in api_client.get("/api/v1/members", headers=admin).json()["data"])
