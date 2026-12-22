"""The flow worker: fires due timers and moves runs forward on their wake-ups (roadmap §4.5, FC3 step 6).

It reaches across tenants only through the two database functions of migration 5c4912d44206: one fires due timers
(queuing their wake-ups), one leases a pending wake-up and returns its tenant and run. With those ids it binds the
tenant and works under row-level security, like the API.

Recovery needs no separate pass: a worker that dies leaves its wake-up leased; when the lease runs out, another worker
claims it and moves the run on from wherever its checkpoint is (first start, a pending wait, or a step cut short).
Only one worker advances a run at a time (a session advisory lock on the run); a wake-up whose run is busy goes back to
the queue for a few seconds. A run whose next step needs a connection that is not usable is `suspended`: its wake-up
comes back every few minutes, without using an attempt, until the connection is usable again. Logs carry ids and error
types, never content.
"""

from __future__ import annotations

import logging
import os
import socket
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Mapping, Sequence

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from sqlalchemy import text
from sqlalchemy.engine import URL, Engine
from sqlalchemy.orm import Session, sessionmaker

from .core.database import set_tenant_context
from .flows.catalog import Catalog
from .flows.compiler import compile_flow
from .flows.definition import FlowDefinition
from .flows.effects import ConnectionSuspended, Connector
from .flows.registry import PRODUCT_CATALOG, project_catalog
from .models import FlowRun, FlowVersion, FlowWakeup, NodeActivation
from .services.audit import record_event
from .services.office_events import SYSTEM, record_office_event, run_scope
from .services.flow_runtime import DatabaseRuntime

log = logging.getLogger("andar42.flow_worker")

#: First key of the advisory lock that keeps a run to one worker at a time (the second is the run id).
RUN_LOCK_CLASS = 4243
#: Seconds a wake-up waits when its run is being advanced by another worker.
BUSY_RUN_DELAY_SECONDS = 5
TIMERS_PER_PASS = 100
#: Advisory lock held while LangGraph creates or migrates its checkpoint tables.
CHECKPOINT_SETUP_LOCK = 4244
CHECKPOINT_SETUP_POLL_SECONDS = 0.1
#: Seconds a suspended run waits before it tries its connection again.
SUSPENDED_RETRY_SECONDS = 300


def _last_node(db: Session, run_id: int) -> str | None:
    """The node the run stands on: its last activation."""
    return db.query(NodeActivation.node).filter(NodeActivation.run_id == run_id).order_by(
        NodeActivation.entered_at.desc(), NodeActivation.id.desc()).limit(1).scalar()


def _run_event(db: Session, run: FlowRun, verb: str, audit, outcome: str | None = None) -> None:
    """The office's event of a run paused, resumed, failed or completed (roadmap EV1 step 4). A pause or a failure
    carries the step where the run stopped (roadmap RA0 step 5), so it counts against that step's agent and system."""
    scope = run_scope(db, run)
    node = _last_node(db, run.id) if verb in ("paused", "failed") else None
    record_office_event(db, tenant_id=run.tenant_id, **scope.fields(), actor=SYSTEM, verb=verb, object_type="run",
                        object_id=run.id, outcome=outcome, node=node, details=scope.details(), audit_event=audit)


def thread_id(run_id: int) -> str:
    """The run's LangGraph thread."""
    return f"run-{run_id}"


def checkpoint_conninfo(url: URL) -> str:
    """The checkpointer's connection, on the database of `url` (the application role's), with the `lg` schema first
    on its search path."""
    return make_conninfo(host=url.host, port=url.port, user=url.username, password=url.password, dbname=url.database,
                         sslmode=url.query.get("sslmode") or None, options="-c search_path=lg")


def open_checkpointer(url: URL) -> PostgresSaver:
    """A PostgreSQL checkpointer with its tables in place. The caller closes `saver.conn`.

    LangGraph's setup creates and migrates its tables; two processes starting together (two worker instances) would
    race on it, so it runs under an advisory lock. The lock is polled, not waited for: the setup creates indexes
    CONCURRENTLY, which waits for every running statement, and a statement waiting on the lock would deadlock it."""
    connection = psycopg.connect(checkpoint_conninfo(url), autocommit=True, prepare_threshold=0, row_factory=dict_row)
    saver = PostgresSaver(connection)
    while not connection.execute("SELECT pg_try_advisory_lock(%s) AS taken", (CHECKPOINT_SETUP_LOCK,)).fetchone()["taken"]:
        time.sleep(CHECKPOINT_SETUP_POLL_SECONDS)
    try:
        saver.setup()
    finally:
        connection.execute("SELECT pg_advisory_unlock(%s)", (CHECKPOINT_SETUP_LOCK,))
    return saver


@dataclass(frozen=True)
class Claim:
    wakeup_id: int
    tenant_id: int
    run_id: int
    reason: str
    attempts: int


class FlowWorker:
    def __init__(self, engine: Engine, checkpointer, *, catalog: Catalog | None = None,
                 connectors: Mapping[str, Connector] | None = None, name: str | None = None, lease_seconds: int = 300,
                 max_attempts: int = 5, tenant_id: int | None = None):
        """`tenant_id` keeps the worker to one tenant's wake-ups; None takes every tenant's."""
        self.engine = engine
        self.sessions: Callable[[], Session] = sessionmaker(bind=engine)
        self.checkpointer = checkpointer
        self.catalog = catalog or PRODUCT_CATALOG
        self.connectors = connectors or {}
        self.name = name or f"{socket.gethostname()}-{os.getpid()}-{threading.get_ident()}"
        self.lease_seconds = lease_seconds
        self.max_attempts = max_attempts
        self.tenant_id = tenant_id

    # ── The queue ───────────────────────────────────────────────────────────

    def fire_due_timers(self) -> int:
        with self.sessions() as db:
            fired = db.scalar(text("SELECT flow_fire_due_timers(:batch)"), {"batch": TIMERS_PER_PASS})
            db.commit()
            return fired

    def claim(self) -> Claim | None:
        with self.sessions() as db:
            row = db.execute(text("SELECT * FROM flow_claim_wakeup(:worker, :lease, :tenant)"),
                             {"worker": self.name, "lease": self.lease_seconds, "tenant": self.tenant_id}).first()
            db.commit()
        return Claim(*row) if row else None

    def lag(self) -> tuple[float, float]:
        """Seconds the oldest due timer and the oldest pending wake-up have been waiting."""
        with self.sessions() as db:
            timers, wakeups = db.execute(text("SELECT * FROM flow_queue_lag()")).one()
            return float(timers), float(wakeups)

    def tick(self) -> bool:
        """One pass: fire due timers, then handle one wake-up. True when there was something to do."""
        fired = self.fire_due_timers()
        claim = self.claim()
        if claim is not None:
            self.handle(claim)
        return fired > 0 or claim is not None

    # ── One wake-up ─────────────────────────────────────────────────────────

    def _tx(self, tenant_id: int) -> Session:
        db = self.sessions()
        set_tenant_context(db, tenant_id)
        return db

    def handle(self, claim: Claim) -> None:
        with self.engine.connect() as lock:
            if not lock.scalar(text("SELECT pg_try_advisory_lock(:k, :run)"), {"k": RUN_LOCK_CLASS, "run": claim.run_id}):
                self._release(claim, delay=BUSY_RUN_DELAY_SECONDS, attempt_used=False)
                return
            try:
                self.advance(claim.tenant_id, claim.run_id)
            except ConnectionSuspended as suspended:
                self._suspend(claim, suspended.kind)
            except Exception as exc:  # the run stays where its checkpoint is; the wake-up is tried again or fails it
                log.warning("flow run %s: wake-up %s failed (%s)", claim.run_id, claim.wakeup_id, type(exc).__name__)
                self._failed(claim, type(exc).__name__)
            else:
                self._done(claim)
            finally:
                lock.execute(text("SELECT pg_advisory_unlock(:k, :run)"), {"k": RUN_LOCK_CLASS, "run": claim.run_id})
                lock.commit()

    def _wakeup(self, db: Session, claim: Claim) -> FlowWakeup:
        return db.get(FlowWakeup, claim.wakeup_id)

    def _done(self, claim: Claim) -> None:
        with self._tx(claim.tenant_id) as db:
            wakeup = self._wakeup(db, claim)
            wakeup.status, wakeup.lease_until = "done", None
            db.commit()

    def _release(self, claim: Claim, delay: float, attempt_used: bool, error: str | None = None) -> None:
        with self._tx(claim.tenant_id) as db:
            wakeup = self._wakeup(db, claim)
            wakeup.lease_owner, wakeup.lease_until = None, None
            wakeup.available_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
            if not attempt_used:
                wakeup.attempts -= 1
            if error:
                wakeup.last_error = error
            db.commit()

    def _suspend(self, claim: Claim, kind: str) -> None:
        with self._tx(claim.tenant_id) as db:
            run = db.get(FlowRun, claim.run_id)
            if run.status == "running":
                run.status = "suspended"
                audit = record_event(db, tenant_id=claim.tenant_id, actor_user_id=None, action="flow.run_suspended",
                                     resource_type="flow_run", resource_id=claim.run_id, cause=f"run:{claim.run_id}",
                                     details={"connection": kind})
                _run_event(db, run, "paused", audit, outcome=kind)
                db.commit()
        self._release(claim, delay=SUSPENDED_RETRY_SECONDS, attempt_used=False, error="ConnectionSuspended")

    def _failed(self, claim: Claim, error: str) -> None:
        if claim.attempts < self.max_attempts:
            self._release(claim, delay=min(10 * 2 ** claim.attempts, 600), attempt_used=True, error=error)
            return
        with self._tx(claim.tenant_id) as db:
            wakeup = self._wakeup(db, claim)
            wakeup.status, wakeup.lease_until, wakeup.last_error = "failed", None, error
            run = db.get(FlowRun, claim.run_id)
            run.status, run.finished_at = "failed", datetime.now(timezone.utc)
            audit = record_event(db, tenant_id=claim.tenant_id, actor_user_id=None, action="flow.run_failed",
                                 resource_type="flow_run", resource_id=claim.run_id, cause=f"run:{claim.run_id}",
                                 details={"error": error, "attempts": claim.attempts})
            _run_event(db, run, "failed", audit)
            db.commit()

    # ── Moving a run ────────────────────────────────────────────────────────

    def advance(self, tenant_id: int, run_id: int) -> None:
        """Move a run on from wherever its checkpoint is: first start, a pending wait, or a step cut short."""
        with self._tx(tenant_id) as db:
            run = db.get(FlowRun, run_id)
            if run.status not in ("running", "suspended"):
                return
            definition = FlowDefinition.model_validate(db.get(FlowVersion, run.flow_version_id).definition)
            catalog, inputs, simulation = project_catalog(db, run.project_id, self.catalog), dict(run.inputs), run.simulation
        runtime = DatabaseRuntime(self.sessions, tenant_id, catalog, self.connectors, simulation=simulation)
        graph = compile_flow(definition, catalog, runtime, self.checkpointer)
        config = {"configurable": {"thread_id": thread_id(run_id)}}
        snapshot = graph.get_state(config)
        if not snapshot.values:
            graph.invoke({"run_id": run_id, "values": inputs}, config, durability="sync")
        elif snapshot.interrupts:
            graph.invoke(Command(resume="wake"), config, durability="sync")
        elif snapshot.next:
            graph.invoke(None, config, durability="sync")
        self._resume(tenant_id, run_id)
        snapshot = graph.get_state(config)
        if not snapshot.next:
            self._finish(tenant_id, run_id, snapshot.values.get("outcome"))

    def _resume(self, tenant_id: int, run_id: int) -> None:
        """A suspended run that moved again is running."""
        with self._tx(tenant_id) as db:
            run = db.get(FlowRun, run_id)
            if run.status == "suspended":
                run.status = "running"
                audit = record_event(db, tenant_id=tenant_id, actor_user_id=None, action="flow.run_resumed",
                                     resource_type="flow_run", resource_id=run_id, cause=f"run:{run_id}", details={})
                _run_event(db, run, "resumed", audit)
                db.commit()

    def _finish(self, tenant_id: int, run_id: int, outcome: str | None) -> None:
        with self._tx(tenant_id) as db:
            run = db.get(FlowRun, run_id)
            run.status, run.outcome, run.finished_at = "done", outcome, datetime.now(timezone.utc)
            audit = record_event(db, tenant_id=tenant_id, actor_user_id=None, action="flow.run_finished",
                                 resource_type="flow_run", resource_id=run_id, cause=f"run:{run_id}",
                                 details={"outcome": outcome})
            _run_event(db, run, "completed", audit, outcome=outcome)
            db.commit()

    # ── The loop ────────────────────────────────────────────────────────────

    def run(self, stop: threading.Event, poll_seconds: float, heartbeat: Callable[[float, float], None],
            jobs: Sequence[Callable[[], bool]] = ()) -> None:
        """Work until `stop` is set. While there is work, pass after pass; otherwise one pass every `poll_seconds`.
        Each pass also runs `jobs` (the intake), each returning whether it found work. `heartbeat(timer_lag,
        wakeup_lag)` is called after every pass that reached the database."""
        while not stop.is_set():
            busy = False
            for job in jobs:
                try:
                    busy = job() or busy
                except Exception as exc:  # one job's failure does not stop the flows
                    log.warning("worker job failed (%s)", type(exc).__name__)
            try:
                busy = self.tick() or busy
                heartbeat(*self.lag())
            except Exception as exc:  # the database may be away for a moment; the next pass tries again
                log.warning("flow worker pass failed (%s)", type(exc).__name__)
            if not busy:
                stop.wait(poll_seconds)


#: Seconds between two heartbeat log lines; the alert rules look for at least one in each of their windows.
HEARTBEAT_LOG_SECONDS = 60


def heartbeat_logger(state: dict) -> Callable[[float, float], None]:
    """Records the time of the last heartbeat in `state` (the health check reads it) and, at most once a minute,
    logs the queue's lag, which the alert rules read."""

    def beat(timer_lag: float, wakeup_lag: float) -> None:
        now = time.monotonic()
        state["heartbeat"] = now
        if now - state.get("logged", float("-inf")) >= HEARTBEAT_LOG_SECONDS:
            state["logged"] = now
            log.info("flow_worker.heartbeat timer_lag_seconds=%.0f wakeup_lag_seconds=%.0f", timer_lag, wakeup_lag)

    return beat
