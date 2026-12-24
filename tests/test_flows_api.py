"""Publishing flow versions and starting runs through the API; version pinning (H14) and simulation (roadmap FC3
steps 7 and 8). The Andar 42 team publishes flows, from the platform console (roadmap WB4 step 6); the tenant's
administrator starts runs. Real database; runs are moved by the flow worker."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.flow_worker import FlowWorker
from backend.app.flows.catalog import Capability, Catalog
from backend.app.models import (AccessGrant, AuditEvent, FlowTask, FlowTimer, FlowVersion, FlowWakeup, Project,
                                Tenant, TenantMembership)

pytestmark = pytest.mark.postgres
FLOWS = Path(__file__).parent / "flows"
SYNTHETIC = (FLOWS / "synthetic_review.yaml").read_text(encoding="utf-8")


def _key() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


def _yaml(change=None, name="synthetic_review") -> str:
    data = yaml.safe_load((FLOWS / f"{name}.yaml").read_text(encoding="utf-8"))
    if change:
        change(data)
    return yaml.safe_dump(data)


@pytest.fixture
def admin_project(pg_engine, make_member, operator):
    tenant_id, user_id, headers = make_member(("tenant_admin",))
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_id)
        project = Project(tenant_id=tenant_id, project_key=uuid.uuid4().hex[:8], name="Ofícios", template_key="oficios",
                          template_version="1")
        db.add(project)
        db.flush()
        project_id = project.id
        tenant_name = db.get(Tenant, tenant_id).display_name
        db.commit()
    return {"tenant": tenant_id, "user": user_id, "headers": headers, "project": project_id,
            "tenant_name": tenant_name, "operator": operator[2],
            "publish": f"/api/v1/platform/tenants/{tenant_id}/projects/{project_id}/flows",
            "flows": f"/api/v1/projects/{project_id}/flows", "runs": f"/api/v1/projects/{project_id}/runs"}


def _publish(api_client, setup, text):
    """Published by a platform operator, who confirms the tenant's name."""
    return api_client.post(setup["publish"], json={"definition": text, "tenant_name": setup["tenant_name"]},
                           headers=setup["operator"])


def _start(api_client, setup, **body):
    body = {"flow_key": "synthetic_review", "inputs": {"case_ref": "doc-1"}} | body
    return api_client.post(setup["runs"], json=body, headers={**setup["headers"], **_key()})


def _db(pg_engine, setup):
    db = sessionmaker(bind=pg_engine)()
    set_tenant_context(db, setup["tenant"])
    return db


def test_flow_publication_by_the_tenant_administrator_is_retired(api_client, admin_project):
    response = api_client.post(admin_project["flows"], json={"definition": SYNTHETIC},
                               headers={**admin_project["headers"], **_key()})

    assert response.status_code == 403


def test_flow_publication_names_the_tenant_as_the_operator_confirmed_it(api_client, admin_project):
    response = _publish(api_client, admin_project | {"tenant_name": "Outro escritório"}, SYNTHETIC)

    assert response.status_code == 400


def test_flow_published_is_listed_immutable_and_audited(api_client, pg_engine, admin_project):
    response = _publish(api_client, admin_project, SYNTHETIC)

    assert response.status_code == 201
    assert [(v["flow_key"], v["version"]) for v in api_client.get(admin_project["flows"],
                                                                   headers=admin_project["headers"]).json()["data"]] == [
        ("synthetic_review", 1)]
    with _db(pg_engine, admin_project) as db:
        assert db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == admin_project["tenant"])).all() == [
            "flow.published"]


@pytest.mark.parametrize("change,status_code,rules", [
    (lambda d: d["nodes"]["cool_off"].pop("owner"), 422, ["wait_without_owner"]),
    (lambda d: d["nodes"].update(cool_off={"type": "connector.call", "capability": "mail.send",
                                           "routes": {"ok": "done", "unknown": "done", "denied": "done"}}),
     422, ["missing_reference"]),
    (lambda d: d.update(version=2), 409, ["version"]),
    (lambda d: d["nodes"]["review"].update(due="tomorrow"), 422, ["schema"]),
], ids=["breaks a rule", "capability the product does not offer", "skips a version", "not a definition"])
def test_flow_publication_refused_lists_its_problems(api_client, admin_project, change, status_code, rules):
    response = _publish(api_client, admin_project, _yaml(change))

    assert response.status_code == status_code
    assert [problem["rule"] for problem in response.json()["detail"]["problems"]] == rules


def test_flow_run_started_on_the_latest_version_queues_its_start(api_client, pg_engine, admin_project):
    _publish(api_client, admin_project, SYNTHETIC)

    response = _start(api_client, admin_project)

    assert response.status_code == 201
    run = response.json()["data"]
    assert (run["version"], run["status"], run["simulation"]) == (1, "running", False)
    with _db(pg_engine, admin_project) as db:
        assert db.scalars(select(FlowWakeup.reason).where(FlowWakeup.run_id == run["id"])).all() == ["start"]


@pytest.mark.parametrize("body,status_code", [
    ({"inputs": {}}, 400),
    ({"flow_key": "unknown_flow"}, 404),
    ({"version": 7}, 404),
    ({"carteira_id": 999999}, 404),
], ids=["inputs do not match", "unknown flow", "unknown version", "carteira of no project here"])
def test_flow_run_start_refused(api_client, admin_project, body, status_code):
    _publish(api_client, admin_project, SYNTHETIC)

    assert _start(api_client, admin_project, **body).status_code == status_code


def _decide(pg_engine, setup, run_id, node, decision):
    with _db(pg_engine, setup) as db:
        db.execute(update(FlowTask).where(FlowTask.run_id == run_id, FlowTask.node == node)
                   .values(status="decided", decision=decision, decided_by=setup["user"]))
        db.add(FlowWakeup(tenant_id=setup["tenant"], run_id=run_id, reason="decision"))
        db.commit()


def _drain(worker):
    while worker.tick():
        pass


def _run(api_client, setup, run_id) -> dict:
    return api_client.get(f"/api/v1/runs/{run_id}", headers=setup["headers"]).json()["data"]


def _with_confirmation(d):
    d.update(version=2)
    d["nodes"]["review"]["routes"]["approved"] = "confirm"
    d["nodes"]["confirm"] = {"type": "human.task", "role": "operator", "decisions": ["confirmed"],
                             "routes": {"confirmed": "done"}, "due": "P1D"}
    del d["nodes"]["cool_off"]


def test_flow_run_waiting_on_version_1_finishes_on_it_while_a_new_run_follows_version_2(
        api_client, pg_engine, admin_project, flow_checkpointer):
    """H14: publishing version 2 changes only the runs started after it. About 0.5 s: two runs go through the worker
    and the PostgreSQL checkpointer, which is what the check is about."""
    worker = FlowWorker(pg_engine, flow_checkpointer, tenant_id=admin_project["tenant"])
    _publish(api_client, admin_project, SYNTHETIC)
    old = _start(api_client, admin_project).json()["data"]["id"]
    _drain(worker)
    assert [step["node"] for step in _run(api_client, admin_project, old)["path"]] == ["review"]

    assert _publish(api_client, admin_project, _yaml(_with_confirmation)).status_code == 201
    new = _start(api_client, admin_project).json()["data"]["id"]
    _drain(worker)
    for run_id in (old, new):
        _decide(pg_engine, admin_project, run_id, "review", "approved")
    _drain(worker)
    _decide(pg_engine, admin_project, new, "confirm", "confirmed")
    with _db(pg_engine, admin_project) as db:
        db.execute(update(FlowTimer).where(FlowTimer.run_id == old).values(due_at=FlowTimer.created_at))
        db.commit()
    _drain(worker)

    old_run, new_run = _run(api_client, admin_project, old), _run(api_client, admin_project, new)
    assert (old_run["version"], old_run["status"], [s["node"] for s in old_run["path"]]) == (
        1, "done", ["review", "cool_off", "done"])
    assert (new_run["version"], new_run["status"], [s["node"] for s in new_run["path"]]) == (
        2, "done", ["review", "confirm", "done"])


def test_flow_simulated_run_records_its_path_and_intended_effects_without_a_call(
        api_client, pg_engine, admin_project, flow_checkpointer):
    """Step 8: the same graph, with connectors that record; timers are due at once."""
    catalog = Catalog(capabilities={"mail.send": Capability(connection="google_workspace", inputs={"draft": "ref<draft>"},
                                                            outputs={"message": "ref<message>"}, protected=True)})
    definition = yaml.safe_load(_yaml(name="send_reply"))
    definition["nodes"]["approve"]["routes"]["approved"] = "wait"
    definition["nodes"]["wait"] = {"type": "wait.timer", "duration": "P30D", "owner": "approver", "next": "send"}
    with _db(pg_engine, admin_project) as db:  # published directly: the product offers no mail capability before FC4
        db.add(FlowVersion(tenant_id=admin_project["tenant"], project_id=admin_project["project"], flow_key="send_reply",
                           version=1, title="Send a reply", definition=definition, digest="0" * 64))
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == admin_project["user"]))
        db.add(AccessGrant(tenant_id=admin_project["tenant"], membership_id=membership, role="operator",
                           project_id=admin_project["project"], function_key="approver"))  # the send checks it again
        db.commit()
    called = []

    class NeverCalled:
        def __getattr__(self, name):
            called.append(name)
            raise AssertionError("a simulation called a real connector")

    worker = FlowWorker(pg_engine, flow_checkpointer, catalog=catalog, connectors={"mail.send": NeverCalled()},
                        tenant_id=admin_project["tenant"])
    run_id = _start(api_client, admin_project, flow_key="send_reply", simulation=True,
                    inputs={"case_ref": "case-1", "draft_ref": "draft-1"}).json()["data"]["id"]
    _drain(worker)
    _decide(pg_engine, admin_project, run_id, "approve", "approved")
    _drain(worker)

    run = _run(api_client, admin_project, run_id)
    assert (run["status"], run["outcome"], run["simulation"]) == ("done", "sent", True)
    assert [step["node"] for step in run["path"]] == ["approve", "wait", "send", "sent"]
    assert [(e["node"], e["capability"], e["status"], e["receipt"]["simulated"], e["receipt"]["matches_approval"])
            for e in run["effects"]] == [("send", "mail.send", "done", True, True)]
    assert called == []


def test_flow_publication_refused_when_the_template_vocabulary_names_a_missing_node(api_client, admin_project, monkeypatch):
    """Roadmap EV0 step 3: the template's words for a flow's events must name what the flow has."""
    from backend.app.services import event_vocabulary

    real = event_vocabulary.vocabulary("oficios")  # the declared types' words stay complete (ON0 step 4)
    words = {"terms": real["terms"], "sources": {}, "flows": {"synthetic_review": {"nodes": {"gone": {}}}},
             "objects": real["objects"], "milestones": real["milestones"]}
    monkeypatch.setattr(event_vocabulary, "vocabulary", lambda key: words)
    response = _publish(api_client, admin_project, SYNTHETIC)

    assert response.status_code == 422
    assert [problem["rule"] for problem in response.json()["detail"]["problems"]] == ["vocabulary"]
