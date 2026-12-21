"""Run proof PR1 and print one line per pass criterion of the roadmap (§5.3).

    /path/to/envs/andar42/bin/python -m scripts.proofs.pr1_durable_flow.run_proof

Workers are separate processes, killed with SIGKILL or made to exit at a chosen point, as a crash would. Uses its
own local database (`<ANDAR42_LOCAL_DATABASE>_proofs`), which it resets.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

from scripts.proofs.pr1_durable_flow import runtime

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
RESULTS: list[tuple[str, bool, str]] = []


def worker(idle_seconds: float, **env: str) -> subprocess.Popen:
    environment = {**os.environ, "PROOF_IDLE_SECONDS": str(idle_seconds), **env}
    return subprocess.Popen([sys.executable, "-m", "scripts.proofs.pr1_durable_flow.runtime"], cwd=PROJECT_ROOT,
                            env=environment)


def until(condition, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.2)
    return False


def query(sql: str, *params):
    with runtime.connect() as db:
        return db.execute(sql, params).fetchall()


def check(name: str, passed: bool, detail: str) -> None:
    RESULTS.append((name, passed, detail))


def run_state(run_id: int) -> dict:
    with runtime.checkpointer() as saver:
        version = query("SELECT version FROM runs WHERE id = %s", run_id)[0]["version"]
        return runtime.build_graph(version, saver).get_state({"configurable": {"thread_id": f"run-{run_id}"}}).values


def main() -> int:
    runtime.reset_database()

    # A run on version 1 reaches its human task.
    old = runtime.start_run(1)
    worker(1.5).wait()
    waiting = query("SELECT status FROM tasks WHERE run_id = %s", old)
    check("run waits on its task", waiting == [{"status": "open"}], str(waiting))

    # Version 2 is published while the old run waits; a new run starts on it.
    new = runtime.start_run(2)

    # Duplicate decision.
    first, second = runtime.decide(old, "approve"), runtime.decide(old, "reject")
    check("a duplicate decision is refused", first and not second, f"first={first} second={second}")

    # Worker killed (SIGKILL) while the run waits on its timer.
    w1 = worker(60, PROOF_TIMER_SECONDS="4")
    reached = until(lambda: query("SELECT 1 FROM timers WHERE run_id = %s", old))
    time.sleep(0.5)  # let the interrupt checkpoint be written
    os.kill(w1.pid, signal.SIGKILL)
    w1.wait()
    status = query("SELECT status FROM runs WHERE id = %s", old)[0]["status"]
    check("worker killed during the wait", reached and status == "running", f"timer row={reached}, run={status}")

    # The next worker dies right after the provider call, before the receipt.
    crashed = worker(30, PROOF_CRASH_AT="after_provider_call").wait(timeout=60)
    calls_after_crash = query("SELECT count(*) AS n FROM provider_calls")[0]["n"]

    # A plain worker finishes everything, after the dead worker's lease expires.
    runtime.decide(new, "approve")
    worker(runtime.LEASE_SECONDS + 4).wait(timeout=90)

    done = query("SELECT status, path FROM runs WHERE id = %s", old)[0]
    check("resumes without touching the database by hand", done["status"] == "done", str(done))
    check("the old version finishes on its own graph", done["path"] == ["intake", "review", "wait_reply", "send"],
          f"path={done['path']}")
    new_path = query("SELECT path FROM runs WHERE id = %s", new)[0]["path"]
    check("a new run follows the new version", new_path == ["intake", "review", "wait_reply", "send", "archive"],
          f"path={new_path}")
    calls = query("SELECT count(*) AS n FROM provider_calls WHERE key = %s", f"run-{old}-send")[0]["n"]
    receipt = query("SELECT receipt FROM effect_intents WHERE key = %s", f"run-{old}-send")[0]["receipt"]
    check("one effect, after a crash between call and receipt",
          crashed == 17 and calls_after_crash == 1 and calls == 1 and receipt is not None,
          f"crash exit={crashed}, provider calls={calls}, receipt={receipt}")

    # A decision that arrives before the run reaches its wait.
    early = runtime.start_run(1)
    exit_code = worker(5, PROOF_CRASH_AT="before_review_wait").wait(timeout=30)
    accepted = runtime.decide(early, "approve")
    worker(runtime.LEASE_SECONDS + 4, PROOF_TIMER_SECONDS="1").wait(timeout=90)
    early_run = query("SELECT status FROM runs WHERE id = %s", early)[0]["status"]
    decision = run_state(early).get("decision")
    check("a decision before the wait is not lost", exit_code == 17 and accepted and early_run == "done"
          and decision == "approve", f"crash exit={exit_code}, accepted={accepted}, run={early_run}, decision={decision}")

    width = max(len(name) for name, _, _ in RESULTS)
    for name, passed, detail in RESULTS:
        print(f"{'PASS' if passed else 'FAIL'}  {name:<{width}}  {detail}")
    return 0 if all(passed for _, passed, _ in RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
