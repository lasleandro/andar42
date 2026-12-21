# Proof PR1: durable flow on LangGraph and PostgreSQL

**Date:** 2026-12-21
**Closes:** D-02 (durable layer under LangGraph)
**Result:** passed. Candidate 1 is enough for the founder customer: LangGraph 1.3.5 with `langgraph-checkpoint-postgres`
3.3.0, plus our own tables for tasks, timers, wake-ups and effects, and a worker process. No workflow server.

## What was run

`python -m scripts.proofs.pr1_durable_flow.run_proof` (about 35 s), against a local PostgreSQL 16 database used only
by the proofs. Workers are separate processes, killed with SIGKILL or made to exit at a chosen line, as a crash would.

```
PASS  run waits on its task                               [{'status': 'open'}]
PASS  a duplicate decision is refused                     first=True second=False
PASS  worker killed during the wait                       timer row=True, run=running
PASS  resumes without touching the database by hand       {'status': 'done', 'path': ['intake', 'review', 'wait_reply', 'send']}
PASS  the old version finishes on its own graph           path=['intake', 'review', 'wait_reply', 'send']
PASS  a new run follows the new version                   path=['intake', 'review', 'wait_reply', 'send', 'archive']
PASS  one effect, after a crash between call and receipt  crash exit=17, provider calls=1, receipt=receipt-run-1-send
PASS  a decision before the wait is not lost              crash exit=17, accepted=True, run=done, decision=approve
```

## The design that passed

1. **Our tables are the truth; the checkpoint is the position.** A node that waits reads its row first (task decided,
   timer fired) and calls `interrupt()` only while it must wait. The resume value is a plain wake-up. This is what
   makes a decision that arrives before the wait safe, and what makes LangGraph's re-execution of a node on resume
   harmless.
2. **Wake-ups are rows.** A decision or a fired timer writes a `wakeups` row in the same transaction. Workers claim
   them with `FOR UPDATE SKIP LOCKED` and a lease. A dead worker's lease expires and another worker claims the
   wake-up; it moves the run from whatever its checkpoint says: first start, pending interrupt, or a step cut short.
3. **Effects: intent, call, receipt.** The intent is written before the call with an idempotency key. A node re-run
   after a crash that finds an intent without receipt asks the provider by that key. The real connectors (Gmail
   send in FC5) must offer such a lookup, or the outcome becomes "unknown result" for a person to reconcile.
4. **One compiled graph per published version**, named with the version. The run row keeps its version; the worker
   builds that graph to resume it. LangGraph itself would apply the newest graph to every thread.
5. **Checkpoint tables in their own schema** (`lg`), with `durability="sync"`, so a step is on disk before the next.

## What it did not show

- Throughput and many concurrent runs; one worker at a time ran here. Two workers claiming the same wake-up is
  prevented by `SKIP LOCKED`, but was not exercised under load.
- The checkpoint schema on a separate database credential (the proof used one role for both schemas).
- Timer precision under load. Due timers were polled every 0.2 s here; the product polls every 30 s (§4.5).
- Upgrade of LangGraph's checkpoint format between versions. Pin both packages, and test a pinned upgrade against
  checkpoints of waiting runs before changing them.

## What FC3 takes from it

The `wakeups` table becomes the step queue ported from Kirya (§4.5), with a due time added. Tasks, timers, effect
intents and receipts become product tables under row-level security, keyed by tenant.
