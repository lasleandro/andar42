"""A task's person beside its department (roadmap EV2 and EV6): continuity, the queue, taking, a manager's
assignment, distribution, and the release when access changes.

About 1 to 3 s each: the runs go through the ofícios graph with the Postgres checkpointer, which is the behaviour."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app import error_codes
from backend.app.models import AccessGrant, Carteira, Draft, FlowTask, OfficeEvent, TenantMembership
from backend.app.services import assignment, flow_tasks
from oficios_office import Office, arrive, oficio_pdf, reading_office

pytestmark = pytest.mark.postgres


def _grant(office: Office, user_id: int, **grant) -> int:
    with office.db() as db:
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user_id))
        row = AccessGrant(tenant_id=office.tenant, membership_id=membership, project_id=office.project, **grant)
        db.add(row)
        db.flush()
        grant_id = row.id
        db.commit()
    return grant_id


def _task(office: Office, node: str) -> FlowTask:
    [task] = office.open_tasks(node)
    return task


def _decide(office: Office, task: FlowTask, decision: str, principal) -> None:
    with office.db() as db:
        flow_tasks.decide(db, principal, task.id, decision, task.bound_digest)
        db.commit()
    office.settle()


def test_answer_task_continuity_assigns_the_writer_again_and_keeps_the_author_off_the_approval(
        pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    office = reading_office(pg_engine, make_member, service_account_key, flow_checkpointer)
    author, other = office.member("redacao"), office.member("redacao")
    _grant(office, author[0], role="external_approver")  # the author could approve, but not their own draft
    approver = office.member("external_approver")
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    office.decide_all("confirm_deadlines", "confirmed")

    first = _task(office, "write_draft")
    assert first.assignee_user_id is None  # no one of Redação acted on the case yet: the department's queue
    _decide(office, first, "ready", author[2])  # deciding takes it; the marker is left, so it comes back

    again = _task(office, "write_draft")
    assert (again.visit, again.assignee_user_id, again.assignment_reason) == (2, author[0], "continuity")
    with office.db() as db, pytest.raises(flow_tasks.TaskRefused) as refused:
        flow_tasks.decide(db, other[2], again.id, "ready", again.bound_digest)
    assert refused.value.code == error_codes.TASK_ASSIGNED_TO_OTHER

    with office.db() as db:
        draft = db.scalars(select(Draft)).one()
    text = office.workspace.documents[draft.document_id][0]
    office.workspace.write_document(draft.document_id, text.replace("[PREENCHER: numero_oficio]", "77/2026"))
    _decide(office, again, "ready", author[2])
    review = _task(office, "review_send")
    with office.db() as db:
        assert assignment.eligible_members(db, review) == [approver[0]]
        assert db.scalars(select(OfficeEvent.verb).where(OfficeEvent.task_id == first.id)
                          .order_by(OfficeEvent.id)).all() == ["routed", "taken", "decided"]


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _assign(api_client, task_id: int, user_id: int, headers: dict):
    return api_client.put(f"/api/v1/tasks/{task_id}/assignee", json={"user_id": user_id}, headers=headers)


def test_conflict_task_taken_once_assigned_by_a_manager_and_released_by_a_move(office, api_client, make_member):
    first, second = office.member("conflitos"), office.member("conflitos")
    writer = office.member("redacao")
    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    _, _, stranger = make_member(("tenant_admin",))
    with office.db() as db:
        carteira = Carteira(tenant_id=office.tenant, project_id=office.project, name=f"c-{uuid.uuid4().hex[:6]}")
        db.add(carteira)
        db.flush()
        carteira_id = carteira.id
        db.commit()
    elsewhere = office.member("redacao")[0]
    _grant(office, elsewhere, role="operator", function_key="conflitos", carteira_id=carteira_id)
    office.release("new_matter")
    office.settle()
    task = _task(office, "conflict")
    assert task.assignee_user_id is None

    assert _assign(api_client, task.id, first[0], first[1]).status_code == 200
    taken = _assign(api_client, task.id, second[0], second[1])
    assert (taken.status_code, taken.json()["detail"]["code"]) == (409, error_codes.TASK_ALREADY_ASSIGNED)
    pushed = _assign(api_client, task.id, second[0], first[1])
    assert (pushed.status_code, pushed.json()["detail"]["code"]) == (403, error_codes.ACCESS_DENIED)
    assert _assign(api_client, task.id, first[0], stranger).status_code == 404

    eligible = api_client.get(f"/api/v1/tasks/{task.id}/eligible", headers=admin).json()["data"]
    assert {p["user_id"] for p in eligible} == {office.user, first[0], second[0]}  # not the other carteira's
    assert api_client.get(f"/api/v1/tasks/{task.id}/eligible", headers=first[1]).status_code == 404
    refused = _assign(api_client, task.id, writer[0], admin)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (400, error_codes.TASK_ASSIGNEE_NOT_ELIGIBLE)
    moved = _assign(api_client, task.id, second[0], admin).json()["data"]
    assert (moved["assignee_user_id"], moved["assignment_reason"]) == (second[0], "manager")

    with office.db() as db:
        grant_id = db.scalar(select(AccessGrant.id).join(TenantMembership, TenantMembership.id == AccessGrant.membership_id)
                             .where(TenantMembership.user_id == second[0]))
    response = api_client.put(f"/api/v1/access-grants/{grant_id}/function", json={"to": "controladoria"},
                              headers={**admin, "Idempotency-Key": uuid.uuid4().hex})
    assert response.status_code == 200
    assert _task(office, "conflict").assignee_user_id is None
    with office.db() as db:
        assert [(e.verb, e.actor_kind, e.to_user_id, e.outcome) for e in db.scalars(
            select(OfficeEvent).where(OfficeEvent.task_id == task.id, OfficeEvent.verb != "routed").order_by(OfficeEvent.id))] == [
            ("taken", "member", first[0], "taken"), ("reassigned", "member", second[0], "manager"),
            ("reassigned", "system", None, "access_changed")]


def test_distribution_gives_each_new_task_to_the_least_loaded_member(office, monkeypatch):
    monkeypatch.setattr(assignment, "policy", lambda template_key, role: assignment.DISTRIBUTION)
    colleague = office.member("conflitos")
    office.release("new_matter")
    office.release("oficio_1234")
    office.settle()

    tasks = sorted(office.open_tasks("conflict"), key=lambda t: t.id)
    assert [t.assignee_user_id for t in tasks] == [office.user, colleague[0]]  # tie on the lowest id, then the least loaded
    assert {t.assignment_reason for t in tasks} == {"distribution"}


def test_policy_reads_the_station_and_defaults_to_the_queue():
    assert assignment.policy("oficios", "conflitos") == assignment.QUEUE
    assert assignment.policy("oficios", "no_such_function") == assignment.QUEUE
    assert assignment.policy(None, "conflitos") == assignment.QUEUE
