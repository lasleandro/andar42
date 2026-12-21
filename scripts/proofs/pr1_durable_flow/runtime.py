"""Proof PR1 (throwaway): LangGraph with the PostgreSQL checkpointer, a timer table and a recovery worker.

Not product code. It answers one question for decision D-02: can LangGraph's open-source checkpointer, plus a few
tables of our own, give durable human tasks, timers and exactly-once effects, without a workflow server?

The design under test:
- Our tables are the truth for tasks, timers and effects. A node that waits first reads its row: when the task is
  decided or the timer has fired it returns at once; otherwise it calls `interrupt()`. The resume value is only a
  wake-up, so a decision that arrives before the run reaches its wait is never lost.
- Every wake-up is a `wakeups` row, written in the same transaction as the decision or the timer firing. Workers claim
  wake-ups with a lease (`FOR UPDATE SKIP LOCKED`); a worker that dies leaves a lease that expires and is claimed again.
- An effect writes an intent before the external call and a receipt after it. A node that re-runs after a crash and
  finds an intent without a receipt asks the provider by the idempotency key instead of calling it again.
- Each published flow version is its own compiled graph; a run keeps the version it started with.
"""

from __future__ import annotations

import os
import socket
import time
from typing import TypedDict

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row

from backend.app.config import get_settings

LEASE_SECONDS = 4
SCHEMA = """
CREATE SCHEMA IF NOT EXISTS lg;
CREATE TABLE IF NOT EXISTS runs (id serial PRIMARY KEY, version int NOT NULL, status text NOT NULL DEFAULT 'running',
    path text[] NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS tasks (id serial PRIMARY KEY, run_id int NOT NULL, node text NOT NULL,
    status text NOT NULL DEFAULT 'open', decision text, UNIQUE (run_id, node));
CREATE TABLE IF NOT EXISTS timers (id serial PRIMARY KEY, run_id int NOT NULL, node text NOT NULL, due_at timestamptz NOT NULL,
    fired_at timestamptz, UNIQUE (run_id, node));
CREATE TABLE IF NOT EXISTS wakeups (id serial PRIMARY KEY, run_id int NOT NULL, reason text NOT NULL,
    status text NOT NULL DEFAULT 'pending', lease_owner text, lease_until timestamptz);
CREATE TABLE IF NOT EXISTS effect_intents (key text PRIMARY KEY, run_id int NOT NULL, receipt text);
CREATE TABLE IF NOT EXISTS provider_calls (key text PRIMARY KEY, called_at timestamptz NOT NULL DEFAULT now());
"""


def conninfo(search_path: str = "public") -> str:
    settings = get_settings()
    return make_conninfo(host=settings.pg_local_host, port=settings.pg_local_port, user=settings.pg_local_user,
                         password=settings.pg_local_password, dbname=f"{settings.andar42_local_database}_proofs",
                         options=f"-c search_path={search_path}")


def connect() -> psycopg.Connection:
    return psycopg.connect(conninfo(), autocommit=True, row_factory=dict_row)


def reset_database() -> None:
    with connect() as db:
        db.execute("DROP SCHEMA IF EXISTS lg CASCADE")
        db.execute("DROP TABLE IF EXISTS runs, tasks, timers, wakeups, effect_intents, provider_calls")
        db.execute(SCHEMA)
    with checkpointer() as saver:
        saver.setup()


def checkpointer():
    """LangGraph's checkpoint tables live in their own schema (`lg`), apart from the domain tables."""
    return PostgresSaver.from_conn_string(conninfo("lg"))


# ── Nodes ────────────────────────────────────────────────────────────────────

class State(TypedDict, total=False):
    run_id: int
    decision: str


def _record(run_id: int, node: str) -> None:
    with connect() as db:
        db.execute("UPDATE runs SET path = array_append(path, %s) WHERE id = %s", (node, run_id))


def _crash_if(point: str) -> None:
    """Test hook: the first worker of a scenario dies here, as a killed process would (no cleanup, no commit)."""
    if os.environ.get("PROOF_CRASH_AT") == point:
        os._exit(17)


def intake(state: State) -> State:
    _record(state["run_id"], "intake")
    return {}


def review(state: State) -> State:
    """A human task. Reads its row first; waits only while the task is open."""
    run_id = state["run_id"]
    with connect() as db:
        db.execute("INSERT INTO tasks (run_id, node) VALUES (%s, 'review') ON CONFLICT DO NOTHING", (run_id,))
        task = db.execute("SELECT status, decision FROM tasks WHERE run_id = %s AND node = 'review'", (run_id,)).fetchone()
    _crash_if("before_review_wait")
    if task["status"] == "open":
        interrupt({"wait": "task", "run_id": run_id})
        with connect() as db:  # woken up: the decision is in the table
            task = db.execute("SELECT decision FROM tasks WHERE run_id = %s AND node = 'review'", (run_id,)).fetchone()
    _record(run_id, "review")
    return {"decision": task["decision"]}


def wait_reply(state: State) -> State:
    """A timer. The timer row is created once; the run waits until the worker has fired it."""
    run_id = state["run_id"]
    delay = float(os.environ.get("PROOF_TIMER_SECONDS", "2"))
    with connect() as db:
        db.execute("INSERT INTO timers (run_id, node, due_at) VALUES (%s, 'wait_reply', now() + make_interval(secs => %s)) "
                   "ON CONFLICT DO NOTHING", (run_id, delay))
        fired = db.execute("SELECT fired_at FROM timers WHERE run_id = %s AND node = 'wait_reply'", (run_id,)).fetchone()
    if fired["fired_at"] is None:
        interrupt({"wait": "timer", "run_id": run_id})
    _record(run_id, "wait_reply")
    return {}


def send(state: State) -> State:
    """An external effect, exactly once: intent, call, receipt; an intent without receipt is reconciled."""
    run_id = state["run_id"]
    key = f"run-{run_id}-send"
    with connect() as db:
        db.execute("INSERT INTO effect_intents (key, run_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (key, run_id))
        intent = db.execute("SELECT receipt FROM effect_intents WHERE key = %s", (key,)).fetchone()
        if intent["receipt"] is None:
            already = db.execute("SELECT 1 FROM provider_calls WHERE key = %s", (key,)).fetchone()  # reconcile
            if already is None:
                db.execute("INSERT INTO provider_calls (key) VALUES (%s)", (key,))  # the fake provider's own record
                _crash_if("after_provider_call")
            db.execute("UPDATE effect_intents SET receipt = %s WHERE key = %s", (f"receipt-{key}", key))
    _record(run_id, "send")
    return {}


def archive(state: State) -> State:
    _record(state["run_id"], "archive")
    return {}


def build_graph(version: int, saver):
    """Version 1: intake, review, wait, send. Version 2 adds an archive step after send."""
    graph = StateGraph(State)
    for name, node in (("intake", intake), ("review", review), ("wait_reply", wait_reply), ("send", send)):
        graph.add_node(name, node)
    graph.add_edge(START, "intake")
    graph.add_edge("intake", "review")
    graph.add_edge("review", "wait_reply")
    graph.add_edge("wait_reply", "send")
    if version >= 2:
        graph.add_node("archive", archive)
        graph.add_edge("send", "archive")
        graph.add_edge("archive", END)
    else:
        graph.add_edge("send", END)
    return graph.compile(checkpointer=saver, name=f"proof_flow_v{version}")


# ── API side: start a run, decide a task ────────────────────────────────────

def start_run(version: int) -> int:
    with connect() as db, db.transaction():
        run_id = db.execute("INSERT INTO runs (version) VALUES (%s) RETURNING id", (version,)).fetchone()["id"]
        db.execute("INSERT INTO wakeups (run_id, reason) VALUES (%s, 'start')", (run_id,))
    return run_id


def decide(run_id: int, decision: str) -> bool:
    """Record a decision and its wake-up in one transaction. False when the task is not open (already decided)."""
    with connect() as db, db.transaction():
        db.execute("INSERT INTO tasks (run_id, node) VALUES (%s, 'review') ON CONFLICT DO NOTHING", (run_id,))
        updated = db.execute("UPDATE tasks SET status = 'decided', decision = %s "
                             "WHERE run_id = %s AND node = 'review' AND status = 'open'", (decision, run_id)).rowcount
        if updated == 0:
            return False
        db.execute("INSERT INTO wakeups (run_id, reason) VALUES (%s, 'decision')", (run_id,))
    return True


# ── Worker ───────────────────────────────────────────────────────────────────

def fire_due_timers(db: psycopg.Connection) -> int:
    with db.transaction():
        fired = db.execute("UPDATE timers SET fired_at = now() WHERE id IN (SELECT id FROM timers WHERE fired_at IS NULL "
                           "AND due_at <= now() FOR UPDATE SKIP LOCKED) RETURNING run_id").fetchall()
        for row in fired:
            db.execute("INSERT INTO wakeups (run_id, reason) VALUES (%s, 'timer')", (row["run_id"],))
    return len(fired)


def claim_wakeup(db: psycopg.Connection, owner: str) -> dict | None:
    with db.transaction():
        return db.execute(
            "UPDATE wakeups SET lease_owner = %s, lease_until = now() + make_interval(secs => %s) WHERE id = ("
            " SELECT id FROM wakeups WHERE status = 'pending' AND (lease_until IS NULL OR lease_until < now())"
            " ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING id, run_id, reason", (owner, LEASE_SECONDS)).fetchone()


def advance(run_id: int, saver) -> None:
    """Move a run forward from wherever its checkpoint is: first start, a pending wait, or a step cut by a crash."""
    with connect() as db:
        version = db.execute("SELECT version FROM runs WHERE id = %s", (run_id,)).fetchone()["version"]
    graph = build_graph(version, saver)
    config = {"configurable": {"thread_id": f"run-{run_id}"}}
    snapshot = graph.get_state(config)
    if not snapshot.values:
        graph.invoke({"run_id": run_id}, config, durability="sync")
    elif snapshot.interrupts:
        graph.invoke(Command(resume="wake"), config, durability="sync")
    elif snapshot.next:
        graph.invoke(None, config, durability="sync")
    snapshot = graph.get_state(config)
    if not snapshot.next:
        with connect() as db:
            db.execute("UPDATE runs SET status = 'done' WHERE id = %s", (run_id,))


def work(stop_after_idle_seconds: float) -> None:
    """Fire due timers and handle wake-ups until nothing has happened for the given time."""
    owner = f"{socket.gethostname()}-{os.getpid()}"
    idle_since = time.monotonic()
    with connect() as db, checkpointer() as saver:
        while time.monotonic() - idle_since < stop_after_idle_seconds:
            fired = fire_due_timers(db)
            wakeup = claim_wakeup(db, owner)
            if wakeup is None:
                if fired == 0:
                    time.sleep(0.2)
                continue
            advance(wakeup["run_id"], saver)
            db.execute("UPDATE wakeups SET status = 'done' WHERE id = %s", (wakeup["id"],))
            idle_since = time.monotonic()


if __name__ == "__main__":
    work(float(os.environ.get("PROOF_IDLE_SECONDS", "3")))
