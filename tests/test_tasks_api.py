"""Tasks of flow runs through the API (roadmap FC3 step 4). Real database."""

from __future__ import annotations

import hashlib
import threading
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.flows.definition import parse_definition
from backend.app.models import (
    AccessGrant,
    AuditEvent,
    Carteira,
    FlowRun,
    FlowTask,
    FlowVersion,
    FlowWakeup,
    Project,
    TenantMembership,
)
from backend.app.services.flow_tasks import open_task

pytestmark = pytest.mark.postgres
URL = "/api/v1/tasks"
SYNTHETIC = (Path(__file__).parent / "flows" / "synthetic_review.yaml").read_text(encoding="utf-8")


#: Backends waiting on the lock `:pid` holds, directly or queued behind another waiter (a second row-lock waiter waits
#: on the first waiter's tuple lock, not on the holder).
WAITING_BEHIND = text(
    "WITH RECURSIVE waiting(pid) AS ("
    " SELECT pid FROM pg_stat_activity WHERE :pid = ANY(pg_blocking_pids(pid))"
    " UNION SELECT a.pid FROM pg_stat_activity a JOIN waiting w ON w.pid = ANY(pg_blocking_pids(a.pid)))"
    " SELECT count(*) FROM waiting")


def _key() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def _session(pg_engine, tenant_id: int) -> Session:
    db = sessionmaker(bind=pg_engine)()
    set_tenant_context(db, tenant_id)
    return db


@pytest.fixture
def task_setup(pg_engine, make_member):
    """A tenant with two carteiras and one run waiting on a `controladoria` task in the first carteira."""
    tenant_id, _, _ = make_member(())
    definition = parse_definition(SYNTHETIC)
    spec = definition.nodes["review"].model_copy(update={"role": "controladoria"})
    with _session(pg_engine, tenant_id) as db:
        project = Project(tenant_id=tenant_id, project_key=uuid.uuid4().hex[:8], name="Ofícios", template_key="oficios",
                          template_version="1")
        db.add(project)
        db.flush()
        carteiras = [Carteira(tenant_id=tenant_id, project_id=project.id, name=name, model_restrictions={})
                     for name in ("Bancos", "Varejo")]
        version = FlowVersion(tenant_id=tenant_id, project_id=project.id, flow_key=definition.id, version=1,
                              title=definition.title, definition=definition.model_dump(mode="json"), digest="0" * 64)
        db.add_all([*carteiras, version])
        db.flush()
        run = FlowRun(tenant_id=tenant_id, project_id=project.id, flow_version_id=version.id, carteira_id=carteiras[0].id,
                      inputs={"inputs.case_ref": "doc-1"})
        db.add(run)
        db.flush()
        task = open_task(db, run, "review", 1, spec, {"inputs.case_ref": "doc-1"})
        ids = {"tenant": tenant_id, "project": project.id, "carteiras": [c.id for c in carteiras], "run": run.id,
               "task": task.id, "digest": task.bound_digest}
        db.commit()
    return ids


def _person(pg_engine, make_member, setup, role="operator", function_key="controladoria", carteira=None) -> dict:
    """A member of the setup's tenant with one grant in its project; their headers."""
    _, user_id, headers = make_member((), tenant_id=setup["tenant"])
    if role is None:
        return headers
    with _session(pg_engine, setup["tenant"]) as db:
        membership = db.scalars(select(TenantMembership.id).where(TenantMembership.user_id == user_id)).one()
        db.add(AccessGrant(tenant_id=setup["tenant"], membership_id=membership, role=role, project_id=setup["project"],
                           carteira_id=carteira, function_key=function_key if role == "operator" else None))
        db.commit()
    return headers


def _decide(api_client, setup, headers, decision="approved", digest=None):
    body = {"decision": decision, "bound_digest": digest or setup["digest"]}
    return api_client.post(f"{URL}/{setup['task']}/decisions", json=body, headers={**headers, **_key()})


def _wakeups(pg_engine, setup) -> list[str]:
    with _session(pg_engine, setup["tenant"]) as db:
        return list(db.scalars(select(FlowWakeup.reason).where(FlowWakeup.run_id == setup["run"])))


def test_tasks_are_listed_only_to_who_holds_the_role_in_the_carteira(api_client, pg_engine, make_member, task_setup):
    operator = _person(pg_engine, make_member, task_setup, carteira=task_setup["carteiras"][0])
    other_function = _person(pg_engine, make_member, task_setup, function_key="redacao")
    other_carteira = _person(pg_engine, make_member, task_setup, carteira=task_setup["carteiras"][1])
    no_grant = _person(pg_engine, make_member, task_setup, role=None)

    listed = api_client.get(URL, headers=operator).json()
    assert [(t["id"], t["role"], t["decisions"]) for t in listed["data"]] == [
        (task_setup["task"], "controladoria", ["approved", "rejected"])]
    for headers in (other_function, other_carteira, no_grant):
        assert api_client.get(URL, headers=headers).json()["data"] == []


def test_task_decided_wakes_the_run_and_is_audited(api_client, pg_engine, make_member, task_setup):
    operator = _person(pg_engine, make_member, task_setup)

    response = _decide(api_client, task_setup, operator)

    assert response.status_code == 201
    assert (response.json()["data"]["status"], response.json()["data"]["decision"]) == ("decided", "approved")
    assert _wakeups(pg_engine, task_setup) == ["decision"]
    with _session(pg_engine, task_setup["tenant"]) as db:
        events = db.scalars(select(AuditEvent).where(AuditEvent.tenant_id == task_setup["tenant"]).order_by(AuditEvent.id)).all()
        # deciding an unassigned task takes it first, in the same transaction (roadmap EV2, D-EV3)
        assert [(e.action, e.cause) for e in events] == [("task.assigned", f"run:{task_setup['run']}"),
                                                         ("task.decided", f"run:{task_setup['run']}")]
    assert api_client.get(URL, headers=operator).json()["data"] == []


def test_task_decision_without_the_role_is_not_found(api_client, pg_engine, make_member, task_setup):
    outsider = _person(pg_engine, make_member, task_setup, carteira=task_setup["carteiras"][1])

    response = _decide(api_client, task_setup, outsider)

    assert (response.status_code, response.json()["detail"]["code"]) == (404, "NOT_FOUND")
    assert _wakeups(pg_engine, task_setup) == []


@pytest.mark.parametrize("decision,digest,status_code,code", [
    ("approved", hashlib.sha256(b"what the person saw before a change").hexdigest(), 409, "TASK_STALE"),
    ("maybe", None, 400, "VALIDATION_FAILED"),
], ids=["values changed", "decision not offered"])
def test_task_decision_refused_leaves_the_task_open(api_client, pg_engine, make_member, task_setup, decision, digest,
                                                    status_code, code):
    operator = _person(pg_engine, make_member, task_setup)

    response = _decide(api_client, task_setup, operator, decision=decision, digest=digest)

    assert (response.status_code, response.json()["detail"]["code"]) == (status_code, code)
    assert [t["status"] for t in api_client.get(URL, headers=operator).json()["data"]] == ["open"]


def test_task_two_simultaneous_decisions_make_one_decision_and_one_conflict(api_client, pg_engine, make_member, task_setup):
    """Both requests are held on the task's row lock, then released together: one decides, the other finds it decided."""
    first, second = (_person(pg_engine, make_member, task_setup) for _ in range(2))
    answers: list = []
    with _session(pg_engine, task_setup["tenant"]) as holder:
        holder.execute(select(FlowTask.id).where(FlowTask.id == task_setup["task"]).with_for_update())
        pid = holder.execute(text("SELECT pg_backend_pid()")).scalar_one()
        threads = [threading.Thread(target=lambda h=h, d=d: answers.append(_decide(api_client, task_setup, h, decision=d)))
                   for h, d in ((first, "approved"), (second, "rejected"))]
        for thread in threads:
            thread.start()
        deadline = time.monotonic() + 10
        while holder.execute(WAITING_BEHIND, {"pid": pid}).scalar_one() < 2:
            holder.execute(text("SELECT pg_stat_clear_snapshot()"))  # the view is a snapshot kept for the transaction
            assert time.monotonic() < deadline, "the two decisions never reached the task's lock"
        holder.commit()
    for thread in threads:
        thread.join()

    assert sorted((a.status_code, a.json().get("detail", {}).get("code")) for a in answers) == [
        (201, None), (409, "TASK_NOT_OPEN")]
    assert _wakeups(pg_engine, task_setup) == ["decision"]


def test_task_kept_apart_from_one_the_person_decided_is_refused_to_them(api_client, pg_engine, make_member, task_setup):
    """Separation of duties: whoever decided the revision may not approve it; someone else may."""
    reply = parse_definition((Path(__file__).parent / "flows" / "send_reply.yaml").read_text(encoding="utf-8"))
    approve = reply.nodes["approve"].model_copy(update={"role": "controladoria"})
    writer, approver = (_person(pg_engine, make_member, task_setup) for _ in range(2))
    with _session(pg_engine, task_setup["tenant"]) as db:
        run = db.get(FlowRun, task_setup["run"])
        db.execute(text("UPDATE flow_tasks SET node = 'revise' WHERE id = :id"), {"id": task_setup["task"]})
        approval = open_task(db, run, "approve", 1, approve, {"inputs.draft_ref": "draft-1"})
        approval_id, approval_digest = approval.id, approval.bound_digest
        db.commit()
    assert _decide(api_client, task_setup, writer).status_code == 201
    approval_setup = {**task_setup, "task": approval_id, "digest": approval_digest}

    refused = _decide(api_client, approval_setup, writer)
    accepted = _decide(api_client, approval_setup, approver)

    assert (refused.status_code, refused.json()["detail"]["code"]) == (403, "TASK_SEPARATION_OF_DUTIES")
    assert accepted.status_code == 201
