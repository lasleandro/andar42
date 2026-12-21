"""Invitations through the API, and the idempotency keys of creation (roadmap FC2 steps 7 and 8). Real database."""

import threading
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.models import AuditEvent, Project, UserInvitation

pytestmark = pytest.mark.postgres
URL = "/api/v1/invitations"


def _key() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def _project(pg_engine, tenant_id: int) -> int:
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        project = Project(tenant_id=tenant_id, project_key=uuid.uuid4().hex[:8], name="Ofícios", template_key="oficios",
                          template_version="1")
        db.add(project)
        db.flush()
        project_id = project.id  # read before the commit ends the tenant binding
        db.commit()
        return project_id


def _invitations(pg_engine, tenant_id: int) -> list[UserInvitation]:
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        return list(db.scalars(select(UserInvitation).where(UserInvitation.tenant_id == tenant_id)))


def _actions(pg_engine, tenant_id: int) -> list[str]:
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        return list(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == tenant_id).order_by(AuditEvent.id)))


def test_invitation_created_with_grants_is_listed_and_audited(api_client, pg_engine, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    project = _project(pg_engine, tenant)
    body = {"email": "Bia@Escritorio.test", "grants": [{"role": "operator", "project_id": project, "function_key": "controladoria"}]}
    created = api_client.post(URL, json=body, headers={**admin, **_key()})
    assert created.status_code == 201 and created.json()["data"]["email"] == "bia@escritorio.test"
    listed = api_client.get(URL, headers=admin).json()["data"]
    assert [(row["email"], row["status"], row["grants"][0]["function_key"]) for row in listed] == [
        ("bia@escritorio.test", "pending", "controladoria")]
    assert _actions(pg_engine, tenant) == ["invitation.created"]


def test_invitation_retried_with_the_same_key_is_created_once(api_client, pg_engine, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    headers, body = {**admin, **_key()}, {"email": "bia@escritorio.test"}
    first, retry = api_client.post(URL, json=body, headers=headers), api_client.post(URL, json=body, headers=headers)
    assert retry.status_code == 201 and retry.json() == first.json() and retry.headers["Idempotent-Replayed"] == "true"
    assert len(_invitations(pg_engine, tenant)) == 1


@pytest.mark.parametrize("headers, status_code, code", [
    ({}, 400, "IDEMPOTENCY_KEY_REQUIRED"),
    ({"Idempotency-Key": "short"}, 400, "IDEMPOTENCY_KEY_REQUIRED"),
], ids=["missing", "too-short"])
def test_invitation_without_a_valid_idempotency_key_is_refused(api_client, make_member, headers, status_code, code):
    _, _, admin = make_member(("tenant_admin",))
    response = api_client.post(URL, json={"email": "bia@escritorio.test"}, headers={**admin, **headers})
    assert response.status_code == status_code and response.json()["detail"]["code"] == code


def test_invitation_key_reused_for_another_request_is_refused(api_client, make_member):
    _, _, admin = make_member(("tenant_admin",))
    headers = {**admin, **_key()}
    api_client.post(URL, json={"email": "bia@escritorio.test"}, headers=headers)
    response = api_client.post(URL, json={"email": "caio@escritorio.test"}, headers=headers)
    assert response.status_code == 409 and response.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REUSED"


@pytest.mark.parametrize("grant", [
    {"role": "tenant_admin", "project_id": 999999},
    {"role": "operator", "project_id": 999999, "function_key": "controladoria"},
    {"role": "operator", "project_id": None},
], ids=["tenant-admin-with-project", "unknown-project", "operator-without-project"])
def test_invitation_with_a_grant_that_breaks_a_rule_is_refused_and_frees_the_key(api_client, make_member, grant):
    _, _, admin = make_member(("tenant_admin",))
    headers = {**admin, **_key()}
    refused = api_client.post(URL, json={"email": "bia@escritorio.test", "grants": [grant]}, headers=headers)
    assert refused.status_code == 400 and refused.json()["detail"]["code"] == "VALIDATION_FAILED"
    # the refusal rolled the key back with everything else: the corrected request may use it
    assert api_client.post(URL, json={"email": "bia@escritorio.test"}, headers=headers).status_code == 201


def test_invitation_for_an_address_already_invited_is_a_conflict(api_client, make_member):
    _, _, admin = make_member(("tenant_admin",))
    api_client.post(URL, json={"email": "bia@escritorio.test"}, headers={**admin, **_key()})
    response = api_client.post(URL, json={"email": "BIA@escritorio.test"}, headers={**admin, **_key()})
    assert response.status_code == 409 and response.json()["detail"]["code"] == "CONFLICT"


def test_invitation_revoked_is_no_longer_pending_and_cannot_be_revoked_again(api_client, pg_engine, make_member):
    tenant, _, admin = make_member(("tenant_admin",))
    invitation = api_client.post(URL, json={"email": "bia@escritorio.test"}, headers={**admin, **_key()}).json()["data"]
    assert api_client.delete(f"{URL}/{invitation['id']}", headers=admin).status_code == 204
    assert api_client.get(URL, headers=admin).json()["data"] == []
    assert api_client.get(f"{URL}?state=all", headers=admin).json()["data"][0]["status"] == "revoked"
    assert api_client.delete(f"{URL}/{invitation['id']}", headers=admin).status_code == 409
    assert _actions(pg_engine, tenant)[-1] == "invitation.revoked"


def test_invitation_of_another_tenant_cannot_be_revoked(api_client, make_member):
    _, _, owner = make_member(("tenant_admin",))
    _, _, stranger = make_member(("tenant_admin",))
    invitation = api_client.post(URL, json={"email": "bia@escritorio.test"}, headers={**owner, **_key()}).json()["data"]
    assert api_client.delete(f"{URL}/{invitation['id']}", headers=stranger).status_code == 404


def test_invitations_are_refused_to_a_member_who_is_not_an_administrator(api_client, make_member):
    _, _, member = make_member(())
    assert api_client.get(URL, headers=member).status_code == 403
    assert api_client.post(URL, json={"email": "bia@escritorio.test"}, headers={**member, **_key()}).status_code == 403


def test_invitation_from_a_cookie_session_needs_the_csrf_token(api_client, make_member):
    _, _, admin = make_member(("tenant_admin",))
    api_client.cookies.set("access_token", admin["Authorization"].removeprefix("Bearer "))
    response = api_client.post(URL, json={"email": "bia@escritorio.test"}, headers=_key())
    assert response.status_code == 403 and response.json()["detail"]["code"] == "CSRF_TOKEN_INVALID"


def test_invitation_concurrent_retries_create_once(api_client, pg_engine, make_member):
    """Two requests with one key at the same moment: the second waits on the key's unique index, then replays."""
    tenant, _, admin = make_member(("tenant_admin",))
    headers, body, answers = {**admin, **_key()}, {"email": "bia@escritorio.test"}, []
    start = threading.Barrier(2)

    def send():
        start.wait()
        answers.append(api_client.post(URL, json=body, headers=headers))

    threads = [threading.Thread(target=send) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(answer.status_code for answer in answers) == [201, 201]
    assert len(_invitations(pg_engine, tenant)) == 1
