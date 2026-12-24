"""The template builder over MCP (roadmap BM): an assistant of the Andar 42 team drafts templates in plain language.

The scope rules and the guide are tested without a database. Through PostgreSQL: the whole way a real client goes
(`mcp_session`) for the access rules of BM1, then the builder's pipeline called directly for the tools of BM2 to BM4
(the studio's rules are tested on the services; these test the wiring, the operator check and the trail).
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

import pytest
import yaml
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from backend.app.flows import validator
from backend.app.mcp_adapter import builder_guide, builder_pipeline
from backend.app.mcp_adapter.builder_tools import TOOLS
from backend.app.models import OAuthClient, PlatformEvent, Tenant, User
from backend.app.services import oauth_server, template_drafts, template_store
from mcp_session import BASE, BUILD, REDIRECT, allow, answer_of, connect, mcp_app, request, rpc

pg = pytest.mark.postgres
APP = Path(__file__).resolve().parents[1] / "backend" / "app"
OFFICES = f"{BASE}/mcp/"
TRIAGE = {"id": "triage", "version": 1, "title": "Triagem", "inputs": {"entry": "ref<entry>"}, "start": "look",
          "nodes": {"look": {"type": "human.task", "role": "conferente", "decisions": ["keep", "drop"],
                             "routes": {"keep": "kept", "drop": "discard"}, "due": "P1D", "bind": ["inputs.entry"]},
                    "discard": {"type": "connector.call", "capability": "entry.discard", "inputs": {"entry": "inputs.entry"},
                                "routes": {"ok": "dropped", "unknown": "dropped", "denied": "dropped"}},
                    "kept": {"type": "conclusion", "outcome": "kept"},
                    "dropped": {"type": "conclusion", "outcome": "dropped"}}}


# ── Without a database ──────────────────────────────────────────────────────


@pytest.mark.parametrize(("scopes", "resource", "builder", "expected"), [
    ([], f"{BASE}/mcp-build/", True, "andar42:build"),
    ([], None, True, "andar42:read"),
    (["andar42:read"], OFFICES, True, "andar42:read"),
    (["andar42:build"], OFFICES, True, "invalid_scope"),
    (["andar42:read", "andar42:build"], None, True, "invalid_scope"),
    (["andar42:build"], None, False, "invalid_scope"),
    ([], f"{BASE}/mcp-build/", False, "invalid_target"),
])
def test_oauth_requested_scope_one_per_token_and_the_builders_only_where_it_is_on(scopes, resource, builder, expected):
    try:
        found = oauth_server._requested_scope(scopes, resource, OFFICES, f"{BASE}/mcp-build/" if builder else None)
    except oauth_server.OAuthServerError as refused:
        found = refused.code
    assert found == expected


def test_builder_guide_describes_every_file_a_draft_holds():
    named = re.search(r"\(\?:\(\?:(.*?)\)\\\.yaml\|\(\?:(.*?)\)/", template_drafts.PATH.pattern)
    files = [f"{name}.yaml" for name in named.group(1).split("|")] + [f"{folder}/" for folder in named.group(2).split("|")]
    overview = builder_guide.overview()

    assert len(files) == 8 and [f for f in files if f"`{f}" not in overview] == []


def test_builder_guide_lists_every_rule_a_drafts_problems_answer():
    rules = set(re.findall(r'^[A-Z_]+ = "([a-z_]+)"$', Path(validator.__file__).read_text(), re.M)) - {validator.APPROVED}
    for module in ("services/template_store.py", "services/template_drafts.py"):
        rules |= set(re.findall(r'_(?:problem|refuse)\("([a-z_]+)"', (APP / module).read_text()))
    listed = set(re.findall(r"^- `([a-z_]+)`: ", builder_guide.overview(), re.M))

    assert len(rules) > 15 and rules - listed == set()


def test_builder_guide_parts_are_the_formats_of_the_running_platform():
    assert "nodes" in builder_guide.part("flow_schema")["schema"]["properties"]
    assert "types" in builder_guide.part("ontology_schema")["schema"]["properties"]
    assert "model_profiles" in builder_guide.part("template_schema")["schema"]["properties"]


def test_builder_tools_none_publishes_installs_deletes_or_sets_the_audience():
    names = {spec.name for spec in TOOLS}
    writes = {spec.name for spec in TOOLS if not spec.read_only}

    assert not {name for name in names if re.search(r"publish|install|audience|delete|layout", name)}
    assert writes == {"create_template", "start_draft", "save_file", "remove_file", "simulate", "decide_simulated_task"}
    assert {spec.name for spec in TOOLS if spec.destructive} == {"save_file", "remove_file"}


# ── Who gets in (BM1) ───────────────────────────────────────────────────────


@pytest.fixture
def client_id(pg_engine):
    client_id = f"claude-{uuid.uuid4().hex[:8]}"
    with sessionmaker(bind=pg_engine)() as db:
        db.add(OAuthClient(client_id=client_id, client_name="Claude Code", redirect_uris=[REDIRECT],
                           scopes="andar42:read andar42:build"))
        db.commit()
    return client_id


@pytest.fixture
def builder_client(pg_engine, auth_settings, client_id):
    with mcp_app(pg_engine, builder=True) as client:
        yield client


def _approve(client, request_id: str, headers: dict):
    return client.post(f"/api/v1/oauth/requests/{request_id}/decision", json={"approve": True}, headers=headers)


@pg
def test_builder_operator_connects_lists_the_tools_and_reads_the_guide(builder_client, operator, client_id):
    """About 1 s: the OAuth exchange and the MCP calls go through the HTTP stack."""
    _, _, headers = operator
    token = connect(builder_client, client_id, headers, target=BUILD)

    listed = rpc(builder_client, token, "tools/list", path="/mcp-build/").json()["result"]["tools"]
    guide = rpc(builder_client, token, "resources/read", {"uri": builder_guide.GUIDE_URI}, path="/mcp-build/")
    called = rpc(builder_client, token, "tools/call", {"name": "read_guide", "arguments": {}}, path="/mcp-build/")

    assert {tool["name"] for tool in listed} == {spec.name for spec in TOOLS}
    assert guide.json()["result"]["contents"][0]["text"] == builder_guide.overview()
    assert answer_of(called.json()["result"])["part"] == "overview"
    # The builder's token opens the builder only.
    assert rpc(builder_client, token, "tools/list").status_code in (401, 403)


@pg
def test_builder_offices_token_is_refused_and_a_member_cannot_approve_the_builder(builder_client, operator, make_member,
                                                                                  client_id):
    tenant_id, _, operator_headers = operator
    _, _, admin = make_member(("tenant_admin",), tenant_id=tenant_id)
    allow(builder_client, admin, client_id)
    offices = connect(builder_client, client_id, operator_headers)
    _, _, member = make_member((), tenant_id=tenant_id)
    request_id, _ = request(builder_client, client_id, target=BUILD)

    shown = builder_client.get(f"/api/v1/oauth/requests/{request_id}", headers=member).json()["data"]
    refused = _approve(builder_client, request_id, member)

    assert rpc(builder_client, offices, "tools/list", path="/mcp-build/").status_code in (401, 403)
    assert (shown["builder"], shown["allowed"]) == (True, False)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (403, "AI_CLIENT_NOT_ALLOWED")


@pg
def test_builder_use_taken_away_on_the_console_refuses_the_next_call_and_request(builder_client, operator, client_id,
                                                                                 pg_engine):
    """Roadmap CA1: the client's scopes replace `MCP_BUILDER_CLIENTS`, read at every call, so no restart is needed."""
    _, _, headers = operator
    token = connect(builder_client, client_id, headers, target=BUILD)
    with sessionmaker(bind=pg_engine)() as db:
        db.execute(update(OAuthClient).where(OAuthClient.client_id == client_id).values(scopes="andar42:read"))
        db.commit()

    called = rpc(builder_client, token, "tools/list", path="/mcp-build/")
    asked = builder_client.get("/authorize", follow_redirects=False, params={
        "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT, "code_challenge": "c" * 43,
        "code_challenge_method": "S256", "scope": BUILD[0], "resource": BUILD[1]})

    assert called.status_code in (401, 403)
    assert "error=invalid_scope" in asked.headers["location"]


@pg
def test_builder_person_who_loses_the_operator_role_is_refused_at_the_next_call(builder_client, operator, client_id,
                                                                                pg_engine):
    _, user_id, headers = operator
    token = connect(builder_client, client_id, headers, target=BUILD)
    with sessionmaker(bind=pg_engine)() as db:
        db.execute(update(User).where(User.id == user_id).values(platform_operator=False))
        db.commit()

    called = rpc(builder_client, token, "tools/call", {"name": "read_guide", "arguments": {}}, path="/mcp-build/")
    listed = rpc(builder_client, token, "tools/list", path="/mcp-build/").json()["result"]["tools"]

    assert called.json()["result"]["isError"] is True and listed == []
    with sessionmaker(bind=pg_engine)() as db:
        refused = db.scalars(select(PlatformEvent).where(PlatformEvent.action == "builder.tool_refused",
                                                         PlatformEvent.actor_user_id == user_id)).all()
    assert [(e.details["tool"], e.details["client_id"]) for e in refused] == [("read_guide", client_id)]


# ── The tools (BM2 to BM4), through the builder's pipeline ──────────────────


class Builder:
    """An operator's assistant calling the builder's tools, as `/mcp-build/` would."""

    def __init__(self, pg_engine, tenant_id: int, user_id: int, client_id: str = "claude-code"):
        self.sessions = sessionmaker(bind=pg_engine)
        self.tenant_id, self.user_id, self.client_id = tenant_id, user_id, client_id

    def __call__(self, tool: str, **arguments):
        outcome = builder_pipeline.call(self.sessions, self.tenant_id, self.user_id, self.client_id, tool, arguments)
        assert outcome is not None, tool
        return outcome


@pytest.fixture
def builder(pg_engine, operator):
    builder_pipeline._BUCKETS.clear()
    tenant_id, user_id, _ = operator
    return Builder(pg_engine, tenant_id, user_id)


def _office_key(pg_engine, tenant_id: int) -> str:
    with sessionmaker(bind=pg_engine)() as db:
        return db.get(Tenant, tenant_id).tenant_key


@pg
def test_builder_drafts_a_template_private_to_its_office_and_reads_problems_after_each_save(builder, operator,
                                                                                            pg_engine):
    tenant_id, user_id, _ = operator
    key = f"t_{uuid.uuid4().hex[:10]}"

    created = builder("create_template", key=key, name="Compras", tenant=_office_key(pg_engine, tenant_id))
    draft = builder("read_draft", key=key, version="1").payload
    saved = builder("save_file", key=key, version="1", path="flows/triage.yaml", revision=draft["revision"],
                    text=yaml.safe_dump(TRIAGE | {"nodes": TRIAGE["nodes"] | {
                        "orphan": {"type": "conclusion", "outcome": "kept"}}}, sort_keys=False))
    fixed = builder("save_file", key=key, version="1", path="flows/triage.yaml", revision=saved.payload["revision"],
                    text=yaml.safe_dump(TRIAGE, sort_keys=False))
    stale = builder("save_file", key=key, version="1", path="flows/triage.yaml", revision=saved.payload["revision"],
                    text=yaml.safe_dump(TRIAGE, sort_keys=False))
    removed = builder("remove_file", key=key, version="1", path="flows/triage.yaml", revision=fixed.payload["revision"])

    assert (created.payload["visibility"], created.payload["for_tenant_id"]) == ("private", tenant_id)
    assert "layout" not in draft and set(draft["files"]) >= {"template.yaml", "flows/intake.yaml"}
    assert [(p["rule"], p["node"]) for p in saved.payload["problems"]] == [("unreachable_node", "orphan")]
    assert fixed.payload["problems"] == [] and fixed.payload["revision"] == draft["revision"] + 2
    assert stale.error and stale.payload["reason_code"] == "TEMPLATE_DRAFT_STALE" and "read_draft" in stale.payload["next_step"]
    assert removed.payload["revision"] == fixed.payload["revision"] + 1
    with sessionmaker(bind=pg_engine)() as db:
        trail = db.execute(select(PlatformEvent.details).where(PlatformEvent.action == "builder.tool_called",
                                                               PlatformEvent.actor_user_id == user_id)
                           .order_by(PlatformEvent.id)).scalars().all()
    saves = [t for t in trail if t["tool"] == "save_file"]
    assert [(t["client_id"], t["path"], t.get("revision"), t["status"]) for t in saves] == [
        ("claude-code", "flows/triage.yaml", draft["revision"] + 1, "ok"),
        ("claude-code", "flows/triage.yaml", draft["revision"] + 2, "ok"),
        ("claude-code", "flows/triage.yaml", None, "invalid")]


@pg
def test_builder_refusals_name_what_to_do(builder, operator, pg_engine):
    tenant_id, _, _ = operator
    key = f"t_{uuid.uuid4().hex[:10]}"

    unknown_office = builder("create_template", key=key, name="Compras", tenant="no-such-office")
    builder("create_template", key=key, name="Compras", tenant=_office_key(pg_engine, tenant_id))
    bad_path = builder("save_file", key=key, version="1", path="../secrets.yaml", revision=1, text="a: 1")
    moved_key = builder("save_file", key=key, version="1", path="template.yaml", revision=1,
                        text="key: other\nversion: '1'\nname: Compras\n")
    palette = builder("read_palette", key=key, version="1")

    assert unknown_office.payload["status"] == "not_found"
    assert bad_path.payload["reason_code"] == "VALIDATION_FAILED"
    assert moved_key.payload["reason_code"] == "TEMPLATE_INVALID" and moved_key.payload["problems"][0]["rule"] == "template"
    assert not palette.error and {"capabilities", "node_types"} <= set(palette.payload)


@pg
def test_builder_simulates_a_draft_and_compares_it_with_the_published_version(builder, operator, pg_engine,
                                                                              flow_checkpointer):
    """About 1.5 s: the simulated run goes through the graph in the sandbox."""
    from backend.app.flow_worker import FlowWorker
    from backend.app.services.sandbox import SANDBOX_KEY

    tenant_id, user_id, _ = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    builder("create_template", key=key, name="Compras", tenant=_office_key(pg_engine, tenant_id))
    builder("save_file", key=key, version="1", path="flows/triage.yaml", revision=1,
            text=yaml.safe_dump(TRIAGE, sort_keys=False))
    with sessionmaker(bind=pg_engine)() as db:  # a person publishes on the console
        template_store.publish(db, key, "1", "Primeira versão.", user_id)
        db.commit()
    draft = builder("start_draft", key=key, from_version="1").payload
    swapped = TRIAGE | {"nodes": TRIAGE["nodes"] | {"look": TRIAGE["nodes"]["look"] | {
        "routes": {"keep": "discard", "drop": "kept"}}}}
    builder("save_file", key=key, version=draft["version"], path="flows/triage.yaml", revision=draft["revision"],
            text=yaml.safe_dump(swapped, sort_keys=False))

    run = builder("simulate", key=key, version=draft["version"], flow="triage", entry={"summary": "Nota 12"}).payload
    with sessionmaker(bind=pg_engine)() as db:
        sandbox_id = db.scalars(select(Tenant.id).where(Tenant.tenant_key == SANDBOX_KEY)).one()
    worker = FlowWorker(pg_engine, flow_checkpointer, tenant_id=sandbox_id)
    while worker.tick():
        pass
    [task] = builder("read_simulation", run_id=run["id"]).payload["tasks"]
    builder("decide_simulated_task", task_id=task["id"], decision="keep", digest=task["digest"])
    while worker.tick():
        pass
    finished = builder("read_simulation", run_id=run["id"]).payload
    changed = builder("compare", key=key, from_version="1", to_version=draft["version"]).payload

    assert run["simulation"] is True
    assert (finished["status"], finished["outcome"]) == ("done", "dropped")  # keep now leads to discard
    assert [e["capability"] for e in finished["effects"]] == ["entry.discard"]
    assert [(f["flow"], f["status"]) for f in changed["flows"]] == [("triage", "changed")]


@pg
def test_builder_reads_a_published_version_and_lists_templates(builder, operator, pg_engine):
    tenant_id, _, _ = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    builder("create_template", key=key, name="Compras", tenant=_office_key(pg_engine, tenant_id))

    version = builder("read_version", key=key, version="1").payload
    template = builder("read_template", key=key).payload
    page = builder("list_templates", limit=50).payload

    assert version["status"] == "draft" and "template.yaml" in version["files"]
    assert [v["version"] for v in template["versions"]] == ["1"]
    assert isinstance(page["items"], list) and json.dumps(page)


@pg
def test_builder_writes_a_whole_template_in_the_guides_order_and_ends_with_no_problems(builder, operator, pg_engine):
    """The tools can carry a template from the starter draft to one a person can publish: the payables example,
    file by file in the order the guide gives, then the starter's flow removed."""
    from backend.app.services.templates import TEMPLATES

    tenant_id, _, _ = operator
    key = f"t_{uuid.uuid4().hex[:10]}"
    files = dict(TEMPLATES["contas_a_pagar"].files)
    files["template.yaml"] = files["template.yaml"].replace("key: contas_a_pagar", f"key: {key}")
    order = ["template.yaml", "ontology.yaml", "policies.yaml", "flows/invoice_intake.yaml", "flows/invoice_watch.yaml",
             "samples/objects.yaml", "plan.yaml", "office.yaml", "vocabulary.yaml"]
    builder("create_template", key=key, name="Contas a pagar", tenant=_office_key(pg_engine, tenant_id))
    revision = builder("read_draft", key=key, version="1").payload["revision"]

    for path in order:
        saved = builder("save_file", key=key, version="1", path=path, revision=revision, text=files[path])
        assert not saved.error, (path, saved.payload)
        revision = saved.payload["revision"]
    last = builder("remove_file", key=key, version="1", path="flows/intake.yaml", revision=revision)

    assert sorted(order) == sorted(files) and last.payload["problems"] == []
