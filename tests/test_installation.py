"""Installing templates in tenants, by the Andar 42 team (roadmap WB4, D-WB1): install, upgrade, undo and withdraw,
each in the tenant's trail and history and told to its administrators; the comparison of two versions; and the
simulation of a draft in the platform's sandbox."""

from __future__ import annotations

import uuid

import pytest
import yaml
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_platform_context, set_tenant_context
from backend.app.flow_worker import FlowWorker
from backend.app.models import (AuditEvent, Connection, FlowRun, FlowVersion, OfficeMessage, Project, Tenant,
                                TemplateVersion)
from backend.app.services import flow_runs, installation, template_diff, template_store
from backend.app.services.sandbox import SANDBOX_KEY
from backend.app.services.templates import TEMPLATES

pg = pytest.mark.postgres
TRIAGE = {"id": "triage", "version": 1, "title": "Triagem", "inputs": {"entry": "ref<entry>"}, "start": "look",
          "nodes": {"look": {"type": "human.task", "role": "conferente", "decisions": ["keep", "drop"],
                             "routes": {"keep": "kept", "drop": "discard"}, "due": "P1D", "bind": ["inputs.entry"]},
                    "discard": {"type": "connector.call", "capability": "entry.discard", "inputs": {"entry": "inputs.entry"},
                                "routes": {"ok": "dropped", "unknown": "dropped", "denied": "dropped"}},
                    "kept": {"type": "conclusion", "outcome": "kept"},
                    "dropped": {"type": "conclusion", "outcome": "dropped"}}}


def _files(key: str, version: str, flow: dict) -> dict[str, str]:
    """A bare template: the starter's settings and office, without its starter parts, and the one flow given."""
    starter = template_store._starter_files(key, "Compras")
    settings = starter["template.yaml"].replace("version: '1'", f"version: '{version}'").replace("intake_flow: intake\n", "")
    return {"template.yaml": settings, "office.yaml": starter["office.yaml"], "flows/triage.yaml": yaml.safe_dump(flow, sort_keys=False)}


def _template(pg_engine, operator_id: int, private_for: int | None = None, versions: int = 1) -> str:
    """A template with `versions` published versions; version 2 swaps where `keep` and `drop` go."""
    key = f"t_{uuid.uuid4().hex[:10]}"
    with sessionmaker(bind=pg_engine)() as db:
        template_store.create_template(db, key=key, name="Compras", visibility="private" if private_for else "public",
                                       for_tenant_id=private_for, actor_user_id=operator_id)
        template_store.stored_version(db, key, "1").bundle = {"files": _files(key, "1", TRIAGE)}
        template_store.publish(db, key, "1", "Primeira versão.", operator_id)
        if versions > 1:
            template_store.start_draft(db, key, "1", operator_id)
            changed = yaml.safe_load(yaml.safe_dump(TRIAGE))
            changed["nodes"]["look"]["routes"] = {"keep": "discard", "drop": "kept"}
            template_store.stored_version(db, key, "2").bundle = {"files": _files(key, "2", changed)}
            template_store.publish(db, key, "2", "Tudo vai para o descarte.", operator_id)
        db.commit()
    return key


def _tenant_name(pg_engine, tenant_id: int) -> str:
    with sessionmaker(bind=pg_engine)() as db:
        return db.get(Tenant, tenant_id).display_name


def _install(api_client, pg_engine, headers, tenant_id, key, version="1", **extra):
    body = {"template_key": key, "version": version, "project_key": f"p-{uuid.uuid4().hex[:8]}", "name": "Compras",
            "tenant_name": _tenant_name(pg_engine, tenant_id), "notes": "Instalado na reunião."} | extra
    return api_client.post(f"/api/v1/platform/tenants/{tenant_id}/projects", json=body, headers=headers)


def _step(api_client, pg_engine, headers, tenant_id, project_id, step, **body):
    return api_client.post(f"/api/v1/platform/tenants/{tenant_id}/projects/{project_id}/{step}",
                           json={"tenant_name": _tenant_name(pg_engine, tenant_id)} | body, headers=headers)


# ── Install (steps 4 and 6) ─────────────────────────────────────────────────


@pg
def test_installation_in_tenant_a_is_seen_by_its_administrator_and_by_no_one_in_tenant_b(api_client, pg_engine, operator,
                                                                                          make_member):
    _, operator_id, operator_headers = operator
    tenant_a, _, admin_a = make_member(("tenant_admin",))
    _, _, admin_b = make_member(("tenant_admin",))
    key = _template(pg_engine, operator_id)

    installed = _install(api_client, pg_engine, operator_headers, tenant_a, key)
    seen_by_a = api_client.get("/api/v1/projects", headers=admin_a).json()["data"]

    assert installed.status_code == 201 and installed.json()["data"]["status"] == "active"
    assert [(p["template_key"], p["template_version"], [h["action"] for h in p["history"]]) for p in seen_by_a] == [
        (key, "1", ["installed"])]
    assert api_client.get("/api/v1/projects", headers=admin_b).json()["data"] == []
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant_a)
        trail = db.scalars(select(AuditEvent).where(AuditEvent.tenant_id == tenant_a,
                                                    AuditEvent.action == "project.template_installed")).one()
        told = db.scalars(select(OfficeMessage.body).where(OfficeMessage.tenant_id == tenant_a)).all()
        flows = db.scalars(select(FlowVersion.flow_key).where(FlowVersion.tenant_id == tenant_a)).all()
    assert (trail.actor_user_id, trail.details["by"], trail.details["notes"]) == (operator_id, "platform",
                                                                                   "Instalado na reunião.")
    assert told == ["A equipe Andar 42 instalou Compras no projeto Compras (versão 1). Notas: Instalado na reunião."]
    assert flows == ["triage"]


@pg
def test_installation_private_template_installs_only_in_its_tenant(api_client, pg_engine, operator, make_member):
    _, operator_id, headers = operator
    tenant_a, _, _ = make_member(())
    tenant_b, _, _ = make_member(())
    key = _template(pg_engine, operator_id, private_for=tenant_a)

    assert _install(api_client, pg_engine, headers, tenant_b, key).status_code == 404
    assert _install(api_client, pg_engine, headers, tenant_a, key).status_code == 201


@pg
def test_installation_refused_when_the_confirmed_name_is_not_the_tenants(api_client, pg_engine, operator, make_member):
    _, operator_id, headers = operator
    tenant, _, _ = make_member(())
    key = _template(pg_engine, operator_id)

    assert _install(api_client, pg_engine, headers, tenant, key, tenant_name="Outro").status_code == 400


@pg
def test_installation_needing_a_connection_waits_for_it_then_becomes_active(api_client, pg_engine, operator, make_member):
    _, _, headers = operator
    tenant, user_id, _ = make_member(())
    with sessionmaker(bind=pg_engine)() as db:
        template_store.seed(db)
        db.commit()

    installed = _install(api_client, pg_engine, headers, tenant, "oficios").json()["data"]
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant)
        db.add(Connection(tenant_id=tenant, project_id=installed["id"], kind="google_workspace",
                          operator_subject="ops@a.test", mailboxes=[], state="unchecked", checks={}, paused=False,
                          created_by=user_id))
        project = db.get(Project, installed["id"])
        installation.activate_when_ready(db, project, user_id)
        status = project.status
        db.commit()

    assert (installed["status"], installed["missing"]) == ("awaiting_connection", ["google_workspace"])
    assert status == "active"


@pg
@pytest.mark.parametrize("method, path", [
    ("get", "/projects"), ("post", "/projects"), ("post", "/projects/1/upgrade"), ("post", "/projects/1/undo"),
    ("post", "/projects/1/withdraw"), ("post", "/projects/1/flows")])
def test_installation_routes_do_not_exist_for_a_tenant_administrator(api_client, make_member, method, path):
    tenant, _, admin = make_member(("tenant_admin",))
    sent = {} if method == "get" else {"json": {}}

    assert getattr(api_client, method)(f"/api/v1/platform/tenants/{tenant}{path}", headers=admin, **sent).status_code == 404


# ── Upgrade, undo, withdraw (steps 4 and 5) ─────────────────────────────────


@pg
def test_installation_upgrade_keeps_a_waiting_run_on_its_version_and_new_runs_follow_the_new_one(
        api_client, pg_engine, operator, make_member):
    _, operator_id, headers = operator
    tenant, _, _ = make_member(())
    key = _template(pg_engine, operator_id, versions=2)
    project = _install(api_client, pg_engine, headers, tenant, key).json()["data"]["id"]
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant)
        first = db.scalars(select(FlowVersion).where(FlowVersion.project_id == project)).one()
        first_id = first.id
        waiting = flow_runs.open_run(db, tenant, None, first, None, {"entry": "1"}, False, None).id
        db.commit()

    upgraded = _step(api_client, pg_engine, headers, tenant, project, "upgrade", version="2", notes="Nova rota.")
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant)
        newest = db.scalars(select(FlowVersion).where(FlowVersion.project_id == project)
                            .order_by(FlowVersion.version.desc())).first()
        run = db.get(FlowRun, waiting)

    assert upgraded.json()["data"]["template_version"] == "2"
    assert run.flow_version_id == first_id
    assert (newest.version, newest.definition["nodes"]["look"]["routes"]["keep"]) == (2, "discard")


@pg
def test_installation_undo_follows_the_previous_version_again_and_the_trail_shows_both(api_client, pg_engine, operator,
                                                                                       make_member):
    _, operator_id, headers = operator
    tenant, _, _ = make_member(())
    key = _template(pg_engine, operator_id, versions=2)
    project = _install(api_client, pg_engine, headers, tenant, key).json()["data"]["id"]

    _step(api_client, pg_engine, headers, tenant, project, "upgrade", version="2")
    undone = _step(api_client, pg_engine, headers, tenant, project, "undo", notes="Voltamos.")
    again = _step(api_client, pg_engine, headers, tenant, project, "undo")
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant)
        newest = db.scalars(select(FlowVersion).where(FlowVersion.project_id == project)
                            .order_by(FlowVersion.version.desc())).first()
        trail = db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == tenant,
                                                           AuditEvent.action.like("project.template_%"))
                           .order_by(AuditEvent.id)).all()

    assert undone.json()["data"]["template_version"] == "1" and again.status_code == 409
    assert [h["action"] for h in undone.json()["data"]["history"]] == ["installed", "upgraded", "undone"]
    assert (newest.version, newest.definition["nodes"]["look"]["routes"]["keep"]) == (3, "kept")
    assert trail == ["project.template_installed", "project.template_upgraded", "project.template_undone"]


@pg
def test_installation_withdrawn_only_before_any_run(api_client, pg_engine, operator, make_member):
    _, operator_id, headers = operator
    tenant, _, _ = make_member(())
    key = _template(pg_engine, operator_id)
    unused = _install(api_client, pg_engine, headers, tenant, key).json()["data"]["id"]
    used = _install(api_client, pg_engine, headers, tenant, key).json()["data"]["id"]
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, tenant)
        published = db.scalars(select(FlowVersion).where(FlowVersion.project_id == used)).one()
        flow_runs.open_run(db, tenant, None, published, None, {"entry": "1"}, False, None)
        db.commit()

    withdrawn = _step(api_client, pg_engine, headers, tenant, unused, "withdraw")
    refused = _step(api_client, pg_engine, headers, tenant, used, "withdraw")

    assert withdrawn.json()["data"]["status"] == "archived" and refused.status_code == 409


# ── Compare (step 2) ────────────────────────────────────────────────────────


def test_template_diff_one_route_changed_shows_exactly_that_route():
    before = dict(TEMPLATES["oficios"].files)
    flow = yaml.safe_load(before["flows/oficio_intake.yaml"])
    node, label = next((name, label) for name, body in flow["nodes"].items() if body["type"] == "human.task"
                       for label in body["routes"])
    old_target = flow["nodes"][node]["routes"][label]
    flow["nodes"][node]["routes"][label] = flow["start"]
    after = before | {"flows/oficio_intake.yaml": yaml.safe_dump(flow, allow_unicode=True)}

    found = template_diff.compare(before, after)

    assert found["files_changed"] == []
    assert found["flows"] == [{"flow": "oficio_intake", "status": "changed", "nodes_added": [], "nodes_removed": [],
                               "nodes_changed": [], "words": [],
                               "routes": [{"node": node, "label": label, "from": old_target, "to": flow["start"]}]}]


def test_template_diff_same_files_rewritten_without_comments_is_no_difference():
    before = dict(TEMPLATES["oficios"].files)
    after = {name: yaml.safe_dump(yaml.safe_load(text), allow_unicode=True) for name, text in before.items()}

    assert template_diff.compare(before, after) == {"flows": [], "files_changed": []}


# ── Simulate in the sandbox (step 1) ────────────────────────────────────────


@pg
def test_sandbox_simulation_records_its_effects_and_leaves_nothing_in_a_customer_tenant(
        api_client, pg_engine, operator, flow_checkpointer):
    customer, operator_id, headers = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    base = f"/api/v1/platform/templates/{key}"
    api_client.post("/api/v1/platform/templates", json={"key": key, "name": "Compras", "visibility": "public"},
                    headers=headers)
    api_client.put(f"{base}/drafts/1/files/flows/triage.yaml", json={"content": TRIAGE},
                   headers=headers | {"If-Match": "1"})

    started = api_client.post(f"{base}/drafts/1/simulate", json={"flow": "triage", "entry": {"summary": "Nota 12"}},
                              headers=headers)
    run = started.json()["data"]
    with sessionmaker(bind=pg_engine)() as db:
        sandbox = db.scalars(select(Tenant).where(Tenant.tenant_key == SANDBOX_KEY)).one()
    worker = FlowWorker(pg_engine, flow_checkpointer, tenant_id=sandbox.id)
    while worker.tick():
        pass
    task = api_client.get(f"/api/v1/platform/sandbox/runs/{run['id']}", headers=headers).json()["data"]["tasks"][0]
    decided = api_client.post(f"/api/v1/platform/sandbox/tasks/{task['id']}/decision",
                              json={"decision": "drop", "digest": task["digest"]}, headers=headers)
    while worker.tick():
        pass
    finished = api_client.get(f"/api/v1/platform/sandbox/runs/{run['id']}", headers=headers).json()["data"]

    assert started.status_code == 201 and run["simulation"] is True and decided.status_code == 200
    assert (finished["status"], finished["outcome"]) == ("done", "dropped")
    assert [(e["capability"], e["receipt"]["simulated"]) for e in finished["effects"]] == [("entry.discard", True)]
    assert sandbox.sandbox and sandbox.id not in {t["id"] for t in
                                                  api_client.get("/api/v1/platform/tenants", headers=headers).json()["data"]}
    with sessionmaker(bind=pg_engine)() as db:
        set_tenant_context(db, customer)
        assert db.scalars(select(Project.id).where(Project.template_key == key)).all() == []
        set_platform_context(db)
        snapshot = db.scalars(select(TemplateVersion).where(TemplateVersion.template_key == key,
                                                            TemplateVersion.status == "snapshot")).one()
    assert snapshot.version == "1.r2"
