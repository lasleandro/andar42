"""The flow worker on the real database and the PostgreSQL checkpointer (roadmap FC3 steps 3 and 6)."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import set_tenant_context
from backend.app.flow_worker import RUN_LOCK_CLASS, FlowWorker, open_checkpointer
from backend.app.flows.definition import FlowDefinition, parse_definition
from backend.app.models import AuditEvent, OfficeEvent, FlowRun, FlowTask, FlowTimer, FlowVersion, FlowWakeup, NodeActivation, Project

pytestmark = pytest.mark.postgres
SYNTHETIC = parse_definition((Path(__file__).parent / "flows" / "synthetic_review.yaml").read_text(encoding="utf-8"))
PAST = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def checkpointer(flow_checkpointer):
    return flow_checkpointer


class Tenant:
    """One tenant with the synthetic flow published; reads and writes as that tenant."""

    def __init__(self, pg_engine, make_member, definition=SYNTHETIC):
        self.id, self.user, _ = make_member(())
        self.sessions = sessionmaker(bind=pg_engine)
        with self.db() as db:
            project = Project(tenant_id=self.id, project_key=uuid.uuid4().hex[:8], name="Ofícios", template_key="oficios",
                              template_version="1")
            db.add(project)
            db.flush()
            version = FlowVersion(tenant_id=self.id, project_id=project.id, flow_key=definition.id, version=1,
                                  title=definition.title, definition=definition.model_dump(mode="json"), digest="0" * 64)
            db.add(version)
            db.flush()
            self.project, self.version = project.id, version.id
            db.commit()

    def db(self):
        db = self.sessions()
        set_tenant_context(db, self.id)
        return db

    def start_run(self) -> int:
        with self.db() as db:
            run = FlowRun(tenant_id=self.id, project_id=self.project, flow_version_id=self.version,
                          inputs={"inputs.case_ref": "doc-1"})
            db.add(run)
            db.flush()
            db.add(FlowWakeup(tenant_id=self.id, run_id=run.id, reason="start"))
            run_id = run.id
            db.commit()
            return run_id

    def decide(self, run_id: int, node: str, decision: str) -> None:
        """What `flow_tasks.decide` writes: the decision and the run's wake-up, in one transaction."""
        with self.db() as db:
            db.execute(update(FlowTask).where(FlowTask.run_id == run_id, FlowTask.node == node)
                       .values(status="decided", decision=decision, decided_by=self.user))
            db.add(FlowWakeup(tenant_id=self.id, run_id=run_id, reason="decision"))
            db.commit()

    def make_timers_due(self, run_id: int) -> None:
        with self.db() as db:
            db.execute(update(FlowTimer).where(FlowTimer.run_id == run_id).values(due_at=PAST))
            db.commit()

    def run(self, run_id: int) -> FlowRun:
        with self.db() as db:
            return db.get(FlowRun, run_id)

    def path(self, run_id: int) -> list[str]:
        with self.db() as db:
            return list(db.scalars(select(NodeActivation.node).where(NodeActivation.run_id == run_id)
                                   .order_by(NodeActivation.id)))

    def wakeups(self, run_id: int) -> list[tuple[str, str]]:
        with self.db() as db:
            return [(w.reason, w.status) for w in db.scalars(select(FlowWakeup).where(FlowWakeup.run_id == run_id)
                                                            .order_by(FlowWakeup.id))]

    def actions(self) -> list[str]:
        with self.db() as db:
            return list(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == self.id).order_by(AuditEvent.id)))


def _drain(worker: FlowWorker) -> None:
    """Pass until there is nothing to do: other tests' runs are in the same queue."""
    while worker.tick():
        pass


def test_worker_run_survives_a_worker_restart_during_a_wait(pg_engine, make_member, checkpointer):
    tenant = Tenant(pg_engine, make_member)
    run_id = tenant.start_run()
    _drain(FlowWorker(pg_engine, checkpointer, tenant_id=tenant.id))
    assert tenant.path(run_id) == ["review"]

    tenant.decide(run_id, "review", "approved")
    restarted = open_checkpointer(pg_engine.url)  # a new process: its own connection, nothing kept in memory
    try:
        worker = FlowWorker(pg_engine, restarted, tenant_id=tenant.id)
        _drain(worker)
        assert tenant.path(run_id) == ["review", "cool_off"]
        tenant.make_timers_due(run_id)
        _drain(worker)
    finally:
        restarted.conn.close()

    run = tenant.run(run_id)
    assert (run.status, run.outcome) == ("done", "finished")
    assert tenant.path(run_id) == ["review", "cool_off", "done"]
    assert tenant.wakeups(run_id) == [("start", "done"), ("decision", "done"), ("timer", "done")]
    assert tenant.actions() == ["flow.run_finished"]


def _run_waiting_on_its_timer(pg_engine, make_member, checkpointer) -> tuple[Tenant, int]:
    tenant = Tenant(pg_engine, make_member)
    run_id = tenant.start_run()
    worker = FlowWorker(pg_engine, checkpointer, tenant_id=tenant.id)
    _drain(worker)
    tenant.decide(run_id, "review", "approved")
    _drain(worker)
    return tenant, run_id


def test_worker_timer_set_for_the_past_fires_once(pg_engine, make_member, checkpointer):
    tenant, run_id = _run_waiting_on_its_timer(pg_engine, make_member, checkpointer)
    tenant.make_timers_due(run_id)
    worker = FlowWorker(pg_engine, checkpointer, tenant_id=tenant.id)

    worker.fire_due_timers()
    worker.fire_due_timers()

    assert tenant.wakeups(run_id)[-1] == ("timer", "pending")
    assert [reason for reason, _ in tenant.wakeups(run_id)].count("timer") == 1


def test_worker_two_copies_fire_a_due_timer_once(pg_engine, make_member, checkpointer):
    tenant, run_id = _run_waiting_on_its_timer(pg_engine, make_member, checkpointer)
    tenant.make_timers_due(run_id)
    copies = [FlowWorker(pg_engine, checkpointer, name=f"copy-{n}", tenant_id=tenant.id) for n in range(2)]
    start = threading.Barrier(2)

    def fire(worker):
        start.wait()
        worker.fire_due_timers()

    threads = [threading.Thread(target=fire, args=(worker,)) for worker in copies]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert [reason for reason, _ in tenant.wakeups(run_id)].count("timer") == 1


def test_worker_dead_worker_lease_expires_and_another_worker_moves_the_run(pg_engine, make_member, checkpointer):
    tenant = Tenant(pg_engine, make_member)
    run_id = tenant.start_run()
    _drain(FlowWorker(pg_engine, checkpointer, tenant_id=tenant.id))
    dead, survivor = (FlowWorker(pg_engine, checkpointer, name=name, tenant_id=tenant.id) for name in ("dead", "survivor"))
    tenant.decide(run_id, "review", "rejected")
    claimed = dead.claim()  # and dies before handling it
    assert claimed.run_id == run_id
    assert survivor.claim() is None

    with tenant.db() as db:
        db.execute(update(FlowWakeup).where(FlowWakeup.id == claimed.wakeup_id).values(lease_until=PAST))
        db.commit()
    again = survivor.claim()
    survivor.handle(again)

    assert (again.wakeup_id, again.attempts) == (claimed.wakeup_id, 2)
    assert (tenant.run(run_id).status, tenant.run(run_id).outcome) == ("done", "finished")


def test_worker_wakeup_of_a_run_another_worker_holds_goes_back_to_the_queue(pg_engine, make_member, checkpointer):
    tenant = Tenant(pg_engine, make_member)
    run_id = tenant.start_run()
    worker = FlowWorker(pg_engine, checkpointer, tenant_id=tenant.id)
    with pg_engine.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:k, :run)"), {"k": RUN_LOCK_CLASS, "run": run_id})
        worker.handle(worker.claim())
        other.execute(text("SELECT pg_advisory_unlock(:k, :run)"), {"k": RUN_LOCK_CLASS, "run": run_id})

    with tenant.db() as db:
        wakeup = db.scalars(select(FlowWakeup).where(FlowWakeup.run_id == run_id)).one()
        assert (wakeup.status, wakeup.attempts, wakeup.lease_owner) == ("pending", 0, None)
        assert wakeup.available_at > datetime.now(timezone.utc)
    assert tenant.path(run_id) == []


def test_worker_run_that_keeps_failing_is_marked_failed_after_its_last_attempt(pg_engine, make_member, checkpointer):
    data = SYNTHETIC.model_dump(mode="json")
    data["nodes"]["cool_off"] = {"type": "native.step", "function": "not_registered", "next": "done"}
    tenant = Tenant(pg_engine, make_member, definition=FlowDefinition.model_validate(data))
    run_id = tenant.start_run()
    worker = FlowWorker(pg_engine, checkpointer, max_attempts=1, tenant_id=tenant.id)
    _drain(worker)
    tenant.decide(run_id, "review", "approved")

    _drain(worker)

    assert tenant.run(run_id).status == "failed"
    assert ("decision", "failed") in tenant.wakeups(run_id)
    assert tenant.actions() == ["flow.run_failed"]
    with tenant.db() as db:  # roadmap RA0 step 5: the failure says where the run stopped
        assert db.scalars(select(OfficeEvent.node).where(OfficeEvent.verb == "failed")).all() == ["cool_off"]


def test_worker_queue_functions_are_the_application_roles_only_way_across_tenants(pg_engine):
    """Without a tenant, the application role reads no queue row directly; it may only call the functions."""
    with pg_engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(FlowWakeup)) == 0
        assert connection.scalar(select(func.count()).select_from(FlowTimer)) == 0
        allowed = connection.scalar(
            text("SELECT has_function_privilege('flow_claim_wakeup(text, integer, integer)', 'EXECUTE')"))
    assert allowed is True
