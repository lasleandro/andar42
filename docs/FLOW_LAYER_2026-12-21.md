# The flow layer

**Date:** 2026-12-21
**For:** developers and the implementation team who write, publish and run flows.
**Code:** `backend/app/flows/`, `backend/app/services/flow_*.py`, `backend/app/flow_worker.py`.

A flow is a typed definition, written in YAML, that one generic compiler turns into a LangGraph graph. The founder
customer's ofícios flow will be one such definition; nothing in the layer knows about ofícios. The design is the one
proof PR1 passed (`scripts/proofs/pr1_durable_flow/RESULT.md`): LangGraph keeps a run's position, and the product's
own tables keep the truth about its tasks, timers and effects.

The path from a text to a running flow:

1. **Parse.** `flows/definition.py` reads the YAML into typed models. Its published JSON Schema is
   `backend/app/flows/flow_definition.schema.json` (regenerate it with `scripts/export_flow_schema.py`).
2. **Validate.** `flows/validator.py` applies the publication rules of the project document. A definition with a
   problem is not published.
3. **Publish.** `POST /api/v1/projects/{id}/flows` stores the next immutable version of the flow in the project.
4. **Run.** `POST /api/v1/projects/{id}/runs` starts a run on a version. The worker compiles that version's graph
   (`flows/compiler.py`) and moves the run on each time something happens: the start, a decision, a timer.

## Writing a definition

A definition names the flow (`id`), its `version`, a `title`, the typed `inputs` a run starts with, the `start` node,
and its `nodes`. Names are lower snake case, without a double underscore (inlined subflows use it as a separator).

| Node type | What it does | Leaves by |
| --- | --- | --- |
| `human.task` | A task for whoever holds `role` in the run's project and carteira, answered with one of `decisions`, due after `due`. `bind` lists the values the decision is about; `separate_from` names tasks whose deciders may not decide this one. `automation` lets a rule decide it (see [Decisions by rule](#decisions-by-rule)). | `routes`: one target per decision |
| `decision` | A rule: the first condition of `when` that holds names the next node. A condition is one comparison of a `ref` (`equals`, `in` a list, `above` or `below` a number, money or date, `present`), or `all` of 2 to 10 comparisons. | `then` of a condition, or `otherwise` |
| `wait.timer` | Waits for `duration`. `owner` is the role that answers for the wait when it runs late. | `next` |
| `connector.call` | An operation (`capability`) on a connected system, with `inputs`. A protected capability needs `approval`: the `human.task` whose `approved` decision authorizes it. A step that works with the model may name `model`, a model profile of its template, which each project maps to one of the tenant's models. | `routes.ok`, `routes.unknown`, `routes.denied` |
| `subflow` | Another published flow (`flow`, `version`), run in place, with `inputs` mapped from this flow. With `library`, a library's flow: `version` names the library's published version, whose flow is copied into the template. | `routes`: one target per outcome of the subflow |
| `native.step` | A registered Python `function` with typed inputs and outputs, for what the node types do not express. | `next` |
| `conclusion` | Ends the run with its `outcome`. | |

Every node but a conclusion may carry `max_visits` with `on_limit`: past that many visits, the run leaves by
`on_limit` instead of running the node again.

**Values.** Nodes pass values by reference: `inputs.<name>` for an input of the run, `<node>.<output>` for an output
of a node. A human task sets `<node>.decision`; a subflow sets `<node>.outcome`; a connector call sets its
capability's outputs, on its `ok` route only; a native step sets its function's outputs. A run's state holds these
references and short values, never document content: a document is a `reference` to where it is kept.

The synthetic flows the tests use are short examples of each feature: `tests/flows/synthetic_review.yaml` (a task, a
timer, a conclusion) and `tests/flows/send_reply.yaml` (an approval kept apart from the revision, a bounded loop,
a protected effect with its three outcomes).

## Publication rules

Publishing answers 422 with every problem found, each with its rule, its node and a short reason. The rules, from
the project document's "Validações de publicação":

| Rule | Refused when |
| --- | --- |
| `missing_reference` | A route, `approval` or `separate_from` names no node of the right kind; a capability, function or subflow version does not exist; an input is missing or extra; a value is read before it is set on every path to the node that reads it. |
| `incompatible_types` | A value of one type feeds an input of another, or a condition compares a value with something it can never be (an order on a value that has none, a reference with anything but `present`). |
| `unreachable_node` | No path from `start` reaches the node. |
| `condition_without_alternative` | A `decision` has no `otherwise` and its conditions do not cover every value of the one choice they test. |
| `loop_without_limit` | A cycle passes through no node with `max_visits`. |
| `wait_without_owner` | A `wait.timer` has no `owner`. |
| `effect_without_approval` | A protected effect has no approval task with an `approved` decision, a path reaches it without that decision, or it sends a value the approval does not `bind`. |
| `unsafe_automation` | A rule could approve a protected effect without a condition (`when`), or refuse one alone (the level `never`). |
| `missing_connection` | The tenant has no connection of the kind the capability needs (H17). |
| `vocabulary` | The template's `vocabulary.yaml` names a node the flow does not have, a decision a task does not offer, or a term it does not declare, or places a node in a system its capability does not touch (see [Office events](#office-events)). |

A version number must be the next one of that flow in the project (409 otherwise). Until the connectors of FC4
register their capabilities, the product's catalog (`flows/registry.py`) is empty: only flows without connector
calls can be published. Rules still hold at run time: the server checks every decision and every effect again.

## How a run moves

**The tables are the truth; the checkpoint is the position.** A run's tasks (`flow_tasks`), timers (`flow_timers`),
path (`flow_node_activations`) and effects (`flow_effects`) are product tables under row-level security. LangGraph's
checkpoint, in the schema `lg`, only says where the run is. A node that waits first reads its row: a task already
decided or a timer already fired lets it go on at once, so a decision that arrives before the run reaches its wait is
never lost. Only while it must wait does the node call `interrupt()`.

**Wake-ups.** Anything that should move a run (its start, a decision, a fired timer) writes a `flow_wakeups` row in
the same transaction. The worker claims one, binds its tenant, takes the run's lock, and moves the run on from wherever
its checkpoint is: the first step, a pending wait, or a step cut short by a crash.

**Across tenants, narrowly.** Every table is under forced row-level security, so a session sees one tenant. The
worker reaches the others through two `SECURITY DEFINER` functions only: `flow_fire_due_timers` (marks due timers
fired and queues their wake-ups) and `flow_claim_wakeup` (leases one pending wake-up and returns its ids). With those
ids it works as that tenant, like the API. `flow_queue_lag` reports how late the queue is.

**Recovery.** A claimed wake-up is leased (`FLOW_WAKEUP_LEASE_SECONDS`). A worker that dies leaves its lease to run
out; another worker then claims the wake-up and moves the run on. A wake-up that keeps failing is tried again with a
growing delay, and after `FLOW_MAX_ATTEMPTS` the run is marked `failed` for a person to look at.

**The worker process.** `backend/app/worker_app.py` runs the loop in a thread behind `/health/live`, which answers
503 when the loop has not reached the database for three poll intervals. On Azure it is the worker Web App
(`APP_ROLE=worker`); locally, `start_server.py` starts it. Once a minute it logs a heartbeat with the queue's lag;
two Azure Monitor rules read that line and e-mail Kognita when it stops or when a timer is more than five minutes
late (`deploy/terraform`, `alert_email`).

## Effects and approvals

An external effect (sending a message, writing a sheet) goes through a connector that offers three operations
(`flows/effects.py`): `fingerprint` (a digest of the exact content the inputs point at), `execute`, and `lookup` by
idempotency key.

1. When an approval task opens, the content of each effect it approves is fingerprinted and kept on the task; the
   digest the person decides on covers it.
2. Before the call, the content is fingerprinted again. If one byte changed since the approval, the effect is
   `denied` and nothing is called.
3. An intent row with the idempotency key is committed before the call; the receipt is written after it.
4. A call that ends without an answer (a timeout) is `unknown`, a first-class outcome a person reconciles. It is never
   called again.
5. A run that finds an intent without a receipt (the worker died between the two) asks the provider by the key. If the
   provider cannot say, the effect is `unknown`.

Separation of duties is per task: whoever decided a task named in `separate_from` is refused (403) on this one.

## Decisions by rule

A task's `automation` (`flows/automation.py`) names the `decision` a rule takes, the model step it follows (`after`,
a step that works with the model and says how its reading went) and comparisons (`when`, whose operand may be
`param.<name>`, a policy parameter the tenant sets). The rule decides when the reading ended without a doubt and every
comparison holds; otherwise a person does, or, at the level `never`, the rule takes `doubt_decision`. The author
ships a `level` and the `levels` the tenant may choose instead, per project, in `settings.automation_levels`.

A task decided by rule has no person: `flow_tasks.decided_by_rule` is set and `decided_by` is empty, the objects it
accepted get a revision with the basis `accepted` (never `confirmed`), and the trail and the office's events name the
system. An approval given by rule authorizes its effect like a person's, and the effect's receipt says
`approved_by_rule`. Why and where this applies is in the
[model steps roadmap](FINISHED_ROADMAPS/ROADMAP_MODEL_STEPS_AND_SHARED_SUBFLOWS_2026-12-24.md) (§5).

## Versions and simulation

A published version never changes; the application role cannot update or delete it. A run keeps the version it
started on, and the worker builds that version's graph to move it, so publishing version 2 changes only the runs
started after it (H14).

A run started with `simulation: true` runs the same graph with recording connectors: nothing is called, timers are
due at once, and the run's effect rows (`GET /api/v1/runs/{id}`) are the list of what it would have done. People still
decide its tasks.

## Office events

Besides the audit trail, a run writes **office events** (`office_events`, append-only): what happened in the work,
for the people who do it, shown by the office's **Eventos** view and each case's history. The
[office events roadmap](FINISHED_ROADMAPS/ROADMAP_OFFICE_EVENTS_AND_ASSIGNMENT_2026-12-21.md) has the decisions.

The contract splits the words in two:

- **The platform owns the verbs** (`models/events.py`): a closed list of generic verbs (`received`, `routed`,
  `decided`, `stored`, `produced`, ...) and object types (`entry`, `case`, `task`, `document`, ...). Each capability
  of the catalog declares its verb and object, so a connector call writes its event with no code in the template.
- **The template owns the nouns** (`templates/<key>/vocabulary.yaml`): its terms with their article ("o ofício"), the
  term of each intake source, and, per node and per decision, the phrase that tells it in the office's words
  ("arquivou o ofício na pasta do caso", "aprovou a continuidade"), in each language.

An event stores keys and ids only, never names or text: the sentence is written when it is read, in the reader's
language, with members' names as they are now. A new template brings its `vocabulary.yaml`; publication checks it
(rule `vocabulary`). `services/office_events.py` keeps `AUDIT_COVERAGE`, which says for every work audit action the
event it writes or why it writes none; a test fails when an action is added without that line.

**Where each action happens.** The office's actor network (the Rede) draws each action on the system it touches,
so the contract names the systems too
([actor network roadmap](FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md)):

- **The platform closes the systems** (`flows/catalog.py`, `SYSTEMS_BY_CONNECTION`): one list per connection kind
  (`andar42` for internal capabilities; `gmail`, `drive`, `sheets` and `docs` for Google Workspace), plus `model`,
  allowed beside either. Each capability declares its `touches`: a tuple of `Touch(system, access)`, where access is
  `read` or `write`. The catalog refuses a system outside the capability's connection, an unknown access, and a write
  from a capability marked `reads=True`.
- **The template names the place** (`vocabulary.yaml`, `where` on a node): a place term, written without an article
  so it reads on a system's card ("pasta do caso"), or one term per system when the node touches two
  (`extract: {where: {drive: pasta_caso, model: modelo_escritorio}}`). Publication refuses a place in a system the
  node's capability does not touch.

Pause and failure events carry the node where the run stopped, so the network counts a failure against that step's
first touch.

Tasks carry their person as well as their function: `services/assignment.py` picks the member who already follows
the case, or leaves the task in the department's queue, or distributes it when the station's `assignment` in
`office.yaml` says so. A manager can reassign it, and a member who loses access gives their tasks back.

## Not done yet

- LangGraph's checkpoint tables have their own schema but not their own database credential; the application role
  creates and uses them.
- Simulation is a property of each run. Making a whole project run in simulation waits for intake (FC4), which starts
  the runs.
- The product catalog has no capability before FC4, and a tenant's connections are not recorded yet.
