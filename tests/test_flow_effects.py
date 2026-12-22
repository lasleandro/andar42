"""Approvals bound to content, and effects with intent and receipt (roadmap FC3 step 5). Real database; the graph
runs with the in-memory checkpointer, its nodes on the database runtime."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.flows.catalog import Capability, Catalog
from backend.app.flows.compiler import compile_flow
from backend.app.flows.definition import parse_definition
from backend.app.flows.effects import CallResult, EffectUncertain, LookupUnsupported
from backend.app.models import (AccessGrant, AuditEvent, Connection, FlowEffect, FlowRun, FlowTask, FlowVersion, Project,
                                TenantMembership)
from backend.app.services.flow_runtime import DatabaseRuntime

pytestmark = pytest.mark.postgres
DEFINITION = parse_definition((Path(__file__).parent / "flows" / "send_reply.yaml").read_text(encoding="utf-8"))
CATALOG = Catalog(capabilities={"mail.send": Capability(connection="google_workspace", inputs={"draft": "ref<draft>"},
                                                        outputs={"message": "ref<message>"}, protected=True)})


class Crash(BaseException):
    """The worker dies: nothing after this line runs, as with a killed process."""


class FakeMail:
    """Drafts by reference, and the messages sent by idempotency key, as a provider would keep them."""

    def __init__(self, uncertain=False, crash_after_send=False, lookup=True):
        self.drafts = {"draft-1": b"Prezados, segue a resposta ao oficio."}
        self.sent: dict[str, bytes] = {}
        self.calls = 0
        self.uncertain, self.crash_after_send, self.can_look_up = uncertain, crash_after_send, lookup

    def fingerprint(self, tenant_id, inputs):
        return hashlib.sha256(self.drafts[inputs["draft"]]).hexdigest()

    def execute(self, tenant_id, key, inputs):
        self.calls += 1
        if self.uncertain:
            raise EffectUncertain()
        self.sent[key] = self.drafts[inputs["draft"]]
        if self.crash_after_send:
            self.crash_after_send = False
            raise Crash()
        return CallResult("ok", {"message": f"msg-{key}"}, reference=f"msg-{key}")

    def lookup(self, tenant_id, key):
        if not self.can_look_up:
            raise LookupUnsupported()
        return CallResult("ok", {"message": f"msg-{key}"}, reference=f"msg-{key}") if key in self.sent else None


@pytest.fixture
def run_setup(pg_engine, make_member):
    """A run of `send_reply` in a new tenant whose Workspace connection is usable; the run waits on its approval. The
    member holds the approver function, which the send checks again."""
    tenant_id, user_id, _ = make_member(())
    sessions = sessionmaker(bind=pg_engine)
    with sessions() as db:
        set_tenant_context(db, tenant_id)
        project = Project(tenant_id=tenant_id, project_key=uuid.uuid4().hex[:8], name="Ofícios", template_key="oficios",
                          template_version="1")
        db.add(project)
        db.flush()
        db.add(Connection(tenant_id=tenant_id, project_id=project.id, kind="google_workspace",
                          operator_subject="andar42@escritorio.test", mailboxes=[], state="ok", checks={}))
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user_id))
        db.add(AccessGrant(tenant_id=tenant_id, membership_id=membership, role="operator", project_id=project.id,
                           function_key="approver"))
        version = FlowVersion(tenant_id=tenant_id, project_id=project.id, flow_key=DEFINITION.id, version=1,
                              title=DEFINITION.title, definition=DEFINITION.model_dump(mode="json"), digest="0" * 64)
        db.add(version)
        db.flush()
        run = FlowRun(tenant_id=tenant_id, project_id=project.id, flow_version_id=version.id, inputs={})
        db.add(run)
        db.flush()
        ids = {"tenant": tenant_id, "user": user_id, "run": run.id}
        db.commit()
    return ids


class Run:
    def __init__(self, pg_engine, setup, mail: FakeMail):
        self.sessions = sessionmaker(bind=pg_engine)
        self.setup, self.mail = setup, mail
        runtime = DatabaseRuntime(self.sessions, setup["tenant"], CATALOG, {"mail.send": mail})
        self.graph = compile_flow(DEFINITION, CATALOG, runtime, InMemorySaver())
        self.config = {"configurable": {"thread_id": f"run-{setup['run']}"}}

    def start(self):
        values = {"inputs.case_ref": "case-1", "inputs.draft_ref": "draft-1"}
        return self.graph.invoke({"run_id": self.setup["run"], "values": values}, self.config, durability="sync")

    def approve(self):
        with self.sessions() as db:
            set_tenant_context(db, self.setup["tenant"])
            db.execute(update(FlowTask).where(FlowTask.run_id == self.setup["run"], FlowTask.node == "approve")
                       .values(status="decided", decision="approved", decided_by=self.setup["user"]))
            db.commit()
        return self.graph.invoke(Command(resume="wake"), self.config, durability="sync")

    def continue_after_crash(self):
        return self.graph.invoke(None, self.config, durability="sync")

    def effect(self) -> FlowEffect:
        with self.sessions() as db:
            set_tenant_context(db, self.setup["tenant"])
            return db.scalars(select(FlowEffect).where(FlowEffect.run_id == self.setup["run"])).one()

    def actions(self) -> list[str]:
        with self.sessions() as db:
            set_tenant_context(db, self.setup["tenant"])
            return list(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == self.setup["tenant"])))


def test_effect_with_the_approved_content_is_executed_once_with_its_receipt(pg_engine, run_setup):
    run = Run(pg_engine, run_setup, FakeMail())
    run.start()

    final = run.approve()

    assert final["outcome"] == "sent"
    assert run.mail.calls == 1
    effect = run.effect()
    assert effect.status == "done"
    assert effect.receipt["matches_approval"] is True
    assert effect.receipt["approved_by"] == run_setup["user"]
    assert effect.receipt["reference"] == effect.receipt["outputs"]["message"]
    assert run.actions() == ["flow.effect_executed"]


def test_effect_content_changed_by_one_byte_after_approval_is_denied_without_a_call(pg_engine, run_setup):
    run = Run(pg_engine, run_setup, FakeMail())
    run.start()
    run.mail.drafts["draft-1"] = run.mail.drafts["draft-1"].replace(b".", b"!")

    final = run.approve()

    assert final["outcome"] == "escalated"
    assert run.mail.calls == 0
    effect = run.effect()
    assert (effect.status, effect.receipt["refusal"], effect.receipt["matches_approval"]) == (
        "denied", "changed_after_approval", False)
    assert run.actions() == ["flow.effect_denied"]


def test_effect_timeout_ends_unknown_and_is_never_called_again(pg_engine, run_setup):
    run = Run(pg_engine, run_setup, FakeMail(uncertain=True))
    run.start()

    final = run.approve()
    runtime = DatabaseRuntime(sessionmaker(bind=pg_engine), run_setup["tenant"], CATALOG, {"mail.send": run.mail})
    again = runtime.call(run_setup["run"], "send", 1, DEFINITION.nodes["send"], {"draft": "draft-1"})

    assert final["outcome"] == "unknown"
    assert again == ("unknown", {})
    assert run.mail.calls == 1
    assert run.effect().status == "unknown"


@pytest.mark.parametrize("lookup,outcome,status", [(True, "sent", "done"), (False, "unknown", "unknown")],
                         ids=["provider finds the key", "provider cannot look up"])
def test_effect_after_a_crash_between_call_and_receipt_is_settled_without_a_second_call(pg_engine, run_setup, lookup,
                                                                                        outcome, status):
    run = Run(pg_engine, run_setup, FakeMail(crash_after_send=True, lookup=lookup))
    run.start()
    with pytest.raises(Crash):
        run.approve()
    assert run.effect().status == "intended"

    final = run.continue_after_crash()

    assert final["outcome"] == outcome
    assert run.mail.calls == 1
    assert (run.effect().status, run.effect().receipt["settled_by_lookup"]) == (status, True)
