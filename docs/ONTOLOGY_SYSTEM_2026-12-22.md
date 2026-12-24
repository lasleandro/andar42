# The ontology system

**Date:** 2026-12-22
**For:** developers who change the platform, and the Andar 42 team who write templates and install them for offices.
**Code:** `backend/app/ontology/`, `backend/app/flows/object_capabilities.py`, `backend/app/services/objects.py`,
`object_*.py`, `policy_check.py`, `case_plan.py`, `provenance.py`, and each template's folder under `templates/`.
**History:** built by the [ontology lego pieces roadmap](FINISHED_ROADMAPS/ROADMAP_ONTOLOGY_LEGO_PIECES_2026-12-22.md),
whose Progress section records where the build departs from the plan.

Andar 42 runs an office's work as flows over the tools the office already uses. The ontology is what lets that work
be any company's, not only the founder customer's: a law office answering ofícios and an accounts payable desk paying
invoices run on the same platform code, and differ only by the files of their template.

The [discussion document](Andar-42-Ontologia-e-Workflows.md) names eight concepts. Each has one home:

| Concept | What it is here | Owned by | Where |
| --- | --- | --- | --- |
| System | Where an action happens: Gmail, Drive, Sheets, Docs, the office's AI model, Andar 42's own records. A closed list. | The platform | `flows/catalog.py` (`SYSTEMS_BY_CONNECTION`) |
| Object | Something with its own identity. **Kernel types** (entry, case, document, task, ...) live in their own tables; **declared types** (an ofício, an invoice, a supplier) are written in the template's `ontology.yaml` and live in one generic table. | Kernel: the platform. Declared: the template. | `ontology/kernel.py`, `ontology/declaration.py`, `models/objects.py` |
| Relation | A typed link between two objects, with a cardinality. | The template declares it; the platform enforces it. | `ontology.yaml` (`links`), `services/objects.py` |
| Actor | Who acts: a member (by their access role and function), a desk's agent, an external party, the system. | The platform (roles); the template (functions and desks). | `core/access.py`, `office.yaml` |
| Action | A **capability**: typed inputs and outputs, the system it touches, whether it is protected. Some are parametrized by a declared type, so one capability serves every template. | The platform | `flows/catalog.py`, `flows/registry.py`, `flows/object_capabilities.py` |
| Event | A fact about the work, told in the office's words. The platform owns the verbs; the template brings the nouns. Events also start flows (triggers). | Verbs: the platform. Words and triggers: the template. | `services/office_events.py`, `vocabulary.yaml`, `plan.yaml` |
| Policy | A condition that narrows what roles allow: forbid a decision, or require more approvals. Never widens access. | The template declares it; the office sets its parameters. | `policies.yaml`, `ontology/policies.py`, `services/policy_check.py` |
| Workflow | A flow definition (nodes, routes, tasks, waits, effects), and the case plan that starts several flows on one case and says when the case is done. | The template | `flows/*.yaml`, `plan.yaml` |

The rule under the table: **the platform owns verbs and systems; the template owns words and types.** A new company's
work needs new words, new types, new flows and new policies, all of them files. It never needs a new table, a new
verb or a new screen. When it does, that is a gap of the platform, closed in the platform before the template is
merged (§12).

## 1. Kernel types and declared types

The platform keeps a closed set of **kernel types**: what every company's work has and what the runtime itself needs.
Each keeps its own table and columns, and a template never adds one (`ontology/kernel.py`, `KERNEL_TYPES`):

| Kernel type | What it is | Table | Identified by |
| --- | --- | --- | --- |
| `entry` | Something that arrived: a message or a released spreadsheet row. | `entries` | id |
| `case` | The container of the work about one matter. | `cases` | code (`CP-2026-0001`) |
| `document` | A file kept for a case, with its digest. | `document_references` | id |
| `task` | A decision asked of a person in a run. | `flow_tasks` | id |
| `deadline` | A date a case must meet, confirmed by a person. | `deadlines` | id |
| `alert` | A notice that a deadline or a case needs attention. | `alerts` | id |
| `message` | A message sent outside, known by its receipt. | none | the provider's reference |
| `run` | One run of a published flow version. | `flow_runs` | id |
| `draft` | A message or document being prepared, approved before it leaves. | `drafts` | id |

The relations between kernel types are columns, listed in `KERNEL_LINKS` (an entry belongs to a case, a task to a
run, a deadline and a draft to a case, an alert to a case and a deadline). The event object types are the kernel
types plus one more, `object`, which stands for any declared type (§9).

Everything a business adds is a **declared type**, written in the template's `ontology.yaml`: an ofício, a party, an
invoice, a supplier, a contract, an employee. A declared type never needs a migration. Its objects are rows of one
generic table (`objects`), their values kept as revisions validated against the type (§3). A declared type relates to
a kernel type only through a link; it never adds a column to a kernel table.

**What is a kernel type and what is declared.** A type belongs in the kernel when the runtime acts on it by itself,
whatever the template: it opens cases, files documents, assigns tasks, fires alerts, sends messages. Anything that
only a business talks about is declared. `deadline` is in the kernel because the alert worker reads it, whatever the
template. One table sits on the line: `parties`, the parties of a case, matched by name and tax id when an entry
arrives. It is a platform table that is not a kernel type, because linking reads it directly; the ofícios template
also declares `party` as a type, so its words and schema exist, while its rows stay in `parties` (decision D-ON3,
§14).

## 2. Declaring types: `ontology.yaml`

A template's types and links are one YAML file, read by `ontology/declaration.py`. Its shape is a strict subset of
[LinkML](https://linkml.io/)'s (classes as `types`, slots as `attributes` with a `range`, enums as `choice`), so
LinkML tools can read it, but Andar 42 reads it with its own loader of under 200 lines and no dependency (D-ON1). The
accounts payable template declares:

```yaml
types:
  invoice:
    description: A supplier's invoice to be paid.
    container: case
    identifier: number
    attributes:
      number: {range: text, required: true, description: "Número da nota fiscal, no formato NF-NNNN"}
      supplier_tax_id: {range: text, required: true, description: "CNPJ do fornecedor emitente"}
      supplier_name: {range: text, required: true, description: "Razão social do fornecedor emitente"}
      amount: {range: money, required: true, description: "Valor total da nota, em reais, com duas casas decimais"}
      due_on: {range: date, required: true, description: "Data de vencimento, no formato AAAA-MM-DD"}
    states: [received, approved, paid]
    initial: received
    transitions: {received: [approved], approved: [paid]}
  supplier:
    description: A company the office pays.
    container: project
    identifier: tax_id
    attributes:
      tax_id: {range: text, required: true, description: "CNPJ"}
      name: {range: text, required: true, description: "Razão social"}
links:
  invoice_supplier: {from: invoice, to: supplier, cardinality: many_to_one}
```

**A type** has:

| Key | Meaning |
| --- | --- |
| `description` | What it is. It is also what the model is told when it reads the type from a document, unless `template.yaml` gives extraction instructions. |
| `container` | `case` (the default): its objects belong to one case. `project`: they live across the project's cases, as a supplier or a client does. |
| `identifier` | Optional. The attribute that makes an object unique in its project (a supplier's tax id, an invoice's number). It must be a required `text` or `number`. A type without one is identified only by its objects' ids, as an ofício is, since nothing printed on it is reliable enough. `object.find` and `sheet.write_object` need it. |
| `attributes` | At least one. Each has a `range`, and optionally `required`, `description` (also told to the model), `pattern` (a regular expression, for `text` only) and `values` (for `choice` only). |
| `states`, `initial` | Optional, together. The life cycle of its objects; a new object starts in `initial`. |
| `transitions` | Optional. The moves allowed from each state, as Frappe's workflow states. Without it, any declared state may follow any other. |
| `restricted_to` | Optional. Access roles or functions that may see its objects; without it, whoever sees the case sees them (D-ON7). |

**Ranges.** The scalar ranges are `text` (up to 2,000 characters), `number`, `date` (ISO), `flag` (true or false),
`money` (a decimal string with up to two decimals, `"7500.00"`, never a float) and `choice` (one of `values`). The
range `ref<type>` points to an object of another type, kernel or declared: `ref<case>`, `ref<supplier>`. Its value is
the target's id, as a string of digits, and the object service checks that the target exists in the same project and
is of that type.

**A link** has a source (`from`, a declared type), a target (`to`, a declared or kernel type), a `cardinality`
(`one_to_one`, `one_to_many`, `many_to_one`, `many_to_many`) and an optional `description`. `many_to_one` reads
"many sources, one target each": many invoices of one supplier.

**A choice list** (`choices`) is a closed list of values, each with what it means, which `entry.classify` puts a
message in (§6). It has a `description` and 2 to 50 `values`:

```yaml
choices:
  message_intent:
    description: O que a mensagem pede
    values:
      invoice: Uma nota fiscal a pagar
      other: Qualquer outra mensagem
```

**What the loader refuses.** An unknown key anywhere; a type with a kernel type's name; a `ref<...>` or a link that
names no type; an identifier that is not a required text or number; repeated states, `states` without `initial` or the
reverse, an `initial` or a transition naming a state the type does not have; a `pattern` on a non-text attribute or
one that is not a regular expression; `values` on anything but a `choice`. A refusal is an `OntologyError` listing
every problem, read when the template loads, so a broken template never reaches a project.

**One declaration, three outputs** (`ontology/schemas.py`), so nothing restates a type:

- **JSON Schema** of each type, the form the model's structured output and any form builder read. `money` becomes a
  string with a decimal pattern, `ref<type>` a string of digits marked `x-ref`. The template's whole declaration is
  exported to `templates/<key>/ontology.schema.json` by `scripts/export_ontology_schema.py`; a test fails when the
  file is not in step with `ontology.yaml`, and another validates the template's `samples/objects.yaml` against it.
- **A Pydantic model** of each type's attributes, built once per declaration, with which the object service
  validates every revision before it is written.
- **The flow value type** of each attribute: its range, as flows and the validator read it (§4).

## 3. Where objects live: objects, revisions and links

Three tables hold every declared type's objects (`models/objects.py`, migration `c1d3e5f7a9b2`). Each is under forced
row-level security by tenant, like every product table: a session sees only its own tenant's rows, whatever the
query says.

- **`objects`**: one row per object. Its project, its case (none for a `container: project` type), its `type_key`,
  its `identifier` value, its `state`, the number of its `current_revision`, who created it and in which run. Unique
  on (tenant, project, type, identifier), so a supplier with a given tax id exists once per project.
- **`object_revisions`**: the object's attribute values, one row per version, **append-only**: the application's
  database role may not update or delete a row. A revision says:
  - `basis`: `declared` (given as a fact by a person or an action), `proposed` (suggested by the model, waiting for
    a person) or `confirmed` (a person confirmed or corrected a proposal). Kirya labels facts the same way.
  - `derived_from`: an `extraction`, a previous `revision`, or an `entry`.
  - `evidence`: for each attribute, the id of the `evidence` row (an exact excerpt of the original, with its page)
    that holds its value.
  - the template version it was validated under, the actor, the run and the node.
- **`object_links`**: a link of a declared kind from an object to another object or to a kernel record. A removed
  link keeps its row, with when and by whom it was removed.

**The service** (`services/objects.py`) is the only writer. Each operation works in the caller's tenant transaction,
validates before it writes, and records its audit event (`object.created`, `object.revised`, `object.transitioned`,
`object.linked`, `object.unlinked`), with the type, the revision number and the names of the attributes changed,
never their values. Its operations:

| Operation | Does |
| --- | --- |
| `create` | A new object and its first revision. Its state is the type's `initial`. |
| `revise` | A new revision: the current values with the changes; an attribute set to nothing is removed. A value that did not change keeps its evidence. |
| `transition` | Moves the object to a state the type allows from the current one. Moving to the state it is in does nothing. |
| `link`, `unlink` | Adds or removes a link of a declared kind. Linking twice to the same record returns the existing link. |
| `find`, `of_case`, `current`, `links_of` | Reads. |

**Validation.** A `declared` or `confirmed` revision must satisfy the type: every required attribute, every value in
its range, nothing undeclared. A `proposed` revision may be partial, since the model may find only some values: it
keeps each value that fits and leaves the rest out, and the person who confirms it completes them. In both, a
`ref<type>` must point to a record of that type in the same project. A refusal is `OBJECT_INVALID` naming the
attributes, never their values.

**Cardinality** is checked when a link is added, under two locks taken on PostgreSQL: a row lock on the source
object and a transaction-scoped advisory lock on the target of that link kind. Two sessions linking at once cannot
both pass. A second target for a `many_to_one` link, or a second source for a `one_to_many`, is refused
with `OBJECT_CONFLICT`.

**Reading.** `GET /api/v1/cases/{id}/objects` returns the case's objects, paginated, each with its current revision,
its links and the evidence of each value, in the reader's language. It answers under the case's visibility: a person
who may not see the case gets 404, not an empty list. A type with `restricted_to` is shown only to the office's
administrators and to members whose grant names one of those roles or functions (`services/object_view.py`).

## 4. Typed values in flows

A flow passes values from node to node: its `inputs`, and the outputs of the nodes before. Every value has a type
(`flows/definition.py`, `ValueType`):

| Type | What it holds |
| --- | --- |
| `text`, `number`, `date`, `flag`, `choice` | Scalars. |
| `money` | A decimal string, as in an attribute. |
| `ref<type>` | The id of a record of a kernel or declared type: `ref<entry>`, `ref<case>`, `ref<invoice>`. |
| `external` | A pointer the ontology does not type: content outside Andar 42 (a Drive folder, a file before it is filed) or a platform record that is not a kernel type (an extraction). |

`reference`, the untyped reference of the versions published before typed references, is still read so that a run on
such a version ends normally, but publication refuses it.

**What publication checks** (`flows/validator.py`), beside the rules of the [flow layer](FLOW_LAYER_2026-12-21.md):

- **`unknown_type`**: a `ref<...>` to a type that is neither a kernel type nor declared by the project's template, or
  an untyped `reference`.
- **`incompatible_types`**: an input given a value of another type. Types match exactly: a `ref<case>` cannot feed an
  input of `ref<invoice>`, a kernel reference cannot stand for a declared one or the reverse, and `external` is not a
  reference. A decision may not compare a reference with a literal, nor a value with a literal it can never equal (a
  `choice` with a value it does not list). A `wait.timer` with `until` must be given a `date`.

The project's catalog for these checks (`flows/registry.py`, `project_catalog`) is the platform's capabilities plus
what the project's template brings: its declared types, its policies, and the roles its office seats.

A stored run input stays an id in every case, so typing a reference changed the definitions and the validator, never
the shape of what runs store: runs that were in progress when the ofícios flows moved to typed references resumed.

## 5. The lego pieces: capabilities

A flow is built from seven kinds of node: `human.task`, `decision`, `wait.timer`, `connector.call`, `subflow`,
`native.step` and `conclusion` (the [flow layer](FLOW_LAYER_2026-12-21.md) describes each). The pieces that act on the
world are **capabilities**, called by `connector.call` nodes. The platform registers them, and a template only
chooses which to call and in what order.

**What a capability declares** (`flows/catalog.py`, `Capability`):

| Field | Meaning |
| --- | --- |
| `connection` | The kind of connection the project must have: `andar42` (the platform's own records, always there) or `google_workspace`. |
| `inputs`, `outputs`, `optional` | Its typed signature. |
| `parameters`, `derive` | For a parametrized capability: the parameters a node names in `params`, and how its signature follows from them and the template's types. |
| `protected` | An effect outside that only an approval authorizes. The node names its `approval` task, publication checks that every path reaches it through that task's `approved`, and the approval covers the exact content the effect sends. |
| `reads` | It changes nothing outside, so a simulated run runs it for real. |
| `verb`, `object` | What it does in the office's events, from the platform's closed vocabularies (§9). |
| `touches` | The systems it works in, and whether it reads or writes each, for the office's actor network and data center. |

**Parametrized capabilities.** A capability with `parameters` is one piece for every template. A node names the
type, link or state it acts on, and the catalog derives the signature from the template's declaration
(`Catalog.signature`):

```yaml
  register_supplier:
    type: connector.call
    capability: object.create
    params: {type: supplier}
    inputs: {tax_id: read.supplier_tax_id, name: read.supplier_name}
```

Here `object.create` with `type: supplier` takes the supplier's attributes as inputs, its required ones required, and
gives `object: ref<supplier>`. A parameter that names nothing (`type: vendor`, which the template does not declare)
is a publication problem, not a run-time failure.

**The generic capabilities on declared objects** (`flows/object_capabilities.py`, connectors in
`services/object_actions.py`):

| Capability | Parameters | Takes | Gives | Does |
| --- | --- | --- | --- | --- |
| `object.create` | `type` | the type's attributes (required ones required) | `object: ref<type>` | Creates an object in the run's case (or project, for a project type), `declared`. |
| `object.find` | `type` | `identifier` | `found: flag`, `object: ref<type>` | Finds an object by its identifier. Reads only. The type needs an identifier. |
| `object.read` | `type` | `object: ref<type>` | each required attribute, with its type | Gives the object's values to the flow, to route on them or pass them on. `denied` while a required value is missing. Reads only. |
| `object.revise` | `type` | `object`, and any attributes | | Writes a `declared` revision with the attributes given; the others keep their values and evidence. |
| `object.transition` | `type`, `state` | `object` | | Moves the object to the state, if the type allows the move. |
| `object.link` | `link` | `object: ref<from>`, `target: ref<to>` | | Links two records by a declared link. |
| `object.extract` | `type` | | `outcome: text`, `extraction: external`, `object: ref<type>` | Reads the case's documents with the office's model and proposes the type's attributes as a new object (§6). Reads only, outside. |
| `sheet.write_object` | `type` | `object` | | Protected. Writes the object's current values as its row of the project's register spreadsheet, keyed by its identifier, each attribute in the column the sheet binding maps it to. |

Two rules make these safe to give to any flow. **The case comes from the run**: an object capability acts in the
case of the run that calls it, never in a case a flow value names, so a flow cannot write into a case it is not
about. **A refusal is `denied`, with nothing written**: a value out of range, a link of the wrong kind, a move the
type does not allow. They are not recorded by key, so a call repeated after a crash finds what the first one did (an
identifier, a link that exists, a state already reached). `sheet.write_object` writes under the same advisory lock as
the intake's spreadsheet writes, and its fingerprint covers the object's values: a change after the approval makes
the effect refuse to write, as a changed draft makes a send refuse.

**The product's own capabilities.** Nineteen more serve the work that every office has: the intake (`entry.attach`,
`entry.propose_link`, `entry.block`, `entry.discard`), the case (`case.reserve`, `case.open`, `drive.file_case`,
`sheet.register_case`, `followup.create`), deadlines and alerts (`deadline.suggest`, `deadline.activate`,
`alert.urgent`), drafts (`draft.prepare`, `draft.write`, `draft.check`) and messages (`mail.send_approved`, protected;
`mail.confirm_sent`, `mail.record_manual`), plus `case.extract`, the fixed-field reading that `object.extract` replaced
in the ofícios flow. All of them take and give typed references to kernel types.

A capability is platform code: adding one is a change to `backend/app`, reviewed with its connector, its systems and
its event verb. A template that needs one has found a gap (§12).

## 6. Proposed and confirmed: reading documents and reviewing values

The discussion document's point about generalization ("the extraction action receives a document and a schema of
fields") is `object.extract`. One capability reads an ofício and an invoice; only the declared type changes.

**Reading** (`object.extract`, `services/extraction.py`). The capability takes the case of its run, reads the case's
released documents, and asks the office's own model (with the office's key) for every attribute of the type except
references, each described by its `description`, with the template's `extraction.instructions` (or the type's
description) as context. The model answers with a value, the exact excerpt it came from, the document and the page.
A value counts only when its excerpt contains it and the excerpt is found in the original, on a page; anything else
is kept as a doubt, never as a value. The outcome of the reading is:

| Outcome | Means |
| --- | --- |
| `complete` | Every required attribute was found and located. |
| `incomplete` | Some were not; a person completes them. |
| `unreadable` | No released document could be read. |
| `unavailable` | The model could not be called (no key, the key refused, the provider down). |

The values found become a new object of the type, with a `proposed` revision derived from the extraction, each value
pointing to its evidence row. A flow routes on `outcome` and passes `object` on. Nothing is created when nothing was
found; the flow's review then starts from an empty form.

**Reviewing** (`services/object_review.py`). A `human.task` that lists an object in its `bind` shows that object for
review:

```yaml
  review:
    type: human.task
    role: conferente
    decisions: [confirmed, rejected]
    bind: [extract.object]
```

- `GET /api/v1/tasks/{id}/objects?locale=`, for a task the person may decide, returns each bound object of a declared type the person may see, with
  every attribute: its label, range, whether it is required, its choices, its current value, and its evidence (the
  excerpt and the page) or `doubt: true` when nothing backs it.
- The panel's **Valores a confirmar** form (`frontend/src/panel/ObjectReview.tsx`) shows each value beside its
  excerpt, a missing source as "Sem fonte encontrada: confira este valor", and is completed with the keyboard alone.
- `PUT /api/v1/tasks/{id}/objects/{object_id}` with `{revision, attributes}` writes the person's values as a
  `confirmed` revision derived from the revision they saw. Only the values that changed are written as changes, so an
  unchanged value keeps its evidence, and a confirmed value can still show the excerpt the reviewer saw. A confirmed
  revision is validated in full, so the person must complete the required values the model did not find.
- If the object changed since the person opened it, the answer is `OBJECT_CONFLICT` and the form reloads; if the task
  is no longer open, `TASK_NOT_OPEN`.

**Before a case exists** (roadmap MS2, MS3). Two capabilities read one entry, its message and attachments, held in
memory, and keep their extraction and evidence on the entry: `entry.extract` (`params: {type: ...}`) gives each
attribute found, with its excerpt, as an output of the flow, and `entry.classify` (`params: {classes: ...}`) gives
the `class` of a declared choice list with its excerpt. A class outside the list, or an excerpt not found in the
original, is a doubt (`outcome: doubt`): the model's own confidence never counts as one. A decision on `class` then
routes the entry before any case is opened.

**Accepted by rule** (roadmap MS4). When a review task's `automation` lets a rule take `confirmed` after a reading
without a doubt, the object gets an `accepted` revision, apart from a person's `confirmed`; a person who corrects it
later writes a `confirmed` revision over it, which the project's automation page counts.

**Which model reads** (roadmap MS5). A reading step may name a model profile of `template.yaml` (`model: careful`);
each project maps the profile to one of the tenant's registered models, and a step without one uses the tenant's
default model. Every call records the flow, node and profile that made it.

Then `object.read` gives the confirmed values to the rest of the flow: in accounts payable, the supplier's tax id
to `object.find` and its name to `object.create`; the watch flow reads the due date the same way. It refuses an object that still lacks a
required value, so nothing downstream runs on a half-filled object.

## 7. Policies: `policies.yaml`

Roles, grants and row-level security decide who may act. A policy can only **narrow** that: it forbids a decision
someone could otherwise take, or requires more approvals before an action. Nothing in a policy permits; a `permits`
key is refused when the file loads. The shape is [Cedar](https://www.cedarpolicy.com/)'s (forbid wins, conditions
analysable before they run), in the template's YAML and evaluated by Andar 42's own code (`ontology/policies.py`,
`services/policy_check.py`; D-ON4):

```yaml
parameters:
  large_amount:
    range: money
    default: "5000.00"
    description: Above this amount, an invoice needs two approvals by different people.
policies:
  - id: second_approval_for_large_invoices
    requires: {approvals: 2, separate_from: [creator]}
    on: {action: object.transition, type: invoice, to_state: approved}
    when: {attribute: amount, gt: param.large_amount}
```

**Two kinds of policy:**

| Kind | Guards | Effect |
| --- | --- | --- |
| `requires: {approvals: n, separate_from: [creator]}` | A call: `on: {action: capability, type, to_state}`. `type` and `to_state` narrow a parametrized capability to one type and one target state. | The call runs only after `n` approvals (1 to 5) by different people in the run, leaving out whoever created the object or wrote its values when `separate_from` says `creator`. Takes `when`, not `unless`. |
| `forbids: decide` | An approval task: `on: {task_approves: capability}`, the task a call of that capability names as its `approval`. | The task may not be decided by the person, `when` the condition holds and `unless` the exception holds. |

**Conditions are closed** (one fact each):

- `attribute` of the guarded object, compared with one of `eq`, `gt`, `lt` or `in` against a literal or a declared
  parameter (`param.large_amount`). `gt` and `lt` need an ordered attribute: `money`, `number` or `date`.
- `state` of the object.
- `principal`, a relation-following principal in the Zanzibar sense:
  - `holder_of(case)`: the person who follows the case, that is, a holder of the template's case-holder role
    (`alerts.holder_role` in `template.yaml`) on the case's project or carteira;
  - `creator`: whoever created the object or wrote one of its revisions;
  - `role_in(carteira, role)`: a holder of that access role or function on the run's carteira.

**When a value is not known yet** (the amount before the model read it), a condition is taken at its worst case: a
`when` is taken to hold, and an `unless` not to. Publication reasons the same way, so a flow must carry the
approvals a policy may require on every path, whatever the amount turns out to be.

**Where policies are checked:**

1. **At publication.** The rule `policy_unmet` refuses a flow in which a guarded call can be reached with fewer
   approvals than a `requires` asks. It counts, on every path from the start, the approval tasks left by `approved`,
   and an approval counts only if the project's office seats its role (someone can hold it) and `separate_from`
   keeps whoever gave the approvals already counted from giving it too. The run counts people, not tasks, so two
   approvals one person could give would block every run. The problem names the policy and the node:
   `second_approval_for_large_invoices needs 2 approvals by different people before it; a path has 1`.
2. **At a decision.** Deciding a task (`flow_tasks.decide`) evaluates the policies with the object's current
   revision and the deciding person. A refusal is 403 `POLICY_FORBIDS`; the panel tells the person a rule of the
   office does not let them take this decision.
3. **At the effect.** Before a guarded call runs, the runtime counts the distinct approvers of the run's approved
   tasks. Too few, and the call is `denied` with the receipt's refusal `policy_unmet`.

Every refusal is in the trail with the policy's id and the **facts** it used: ids and the outcome of each
comparison (`{"attribute": "amount", "op": "gt", "outcome": true}`), never the amount itself. A refused decision is
the line `policy.refused`; a denied effect is the effect's own line, `flow.effect_denied`, with the refusal `policy_unmet`, the policy and
the facts.

**Parameters** are the office's to set, per project: `GET` and `PUT /api/v1/projects/{id}/policy-parameters`, for
the office's administrator and configuration manager (`settings_write`; role catalog action `policies.parameters`).
Only declared parameters are accepted, each validated by its range (`money` with two decimals, `number`, or `text` up
to 200 characters), and every change is recorded as `policy.parameters_set` with the old and new values. A change
applies to decisions taken after it. A policy itself is the template's: the office changes the threshold, never the
rule.

## 8. Case plans: `plan.yaml`

A case is the container of the work about one matter, as in [CMMN](https://www.omg.org/cmmn/): it holds its objects,
documents, tasks and deadlines, and the runs of several flows at once. The case plan says which flows start on a case
and when the case is done. It takes CMMN's sentries and milestones, without its notation or engine
(`ontology/plan.py`, `services/case_plan.py`):

```yaml
triggers:
  - id: watch_due_date
    on: {type: invoice, state: approved}
    start: invoice_watch
milestones:
  approved: {type: invoice, state: approved}
  paid: {type: invoice, state: paid}
closes_when: paid
```

**Runs belong to a case.** A run carries its case (`flow_runs.case_id`), set when a trigger starts it on a case, or
when the entry its intake started on is linked to a case. Each run keeps its own position and resumes on its own
version, so an answer flow and a deadline watch can run side by side on one case.

**Triggers.** A trigger starts a published flow on a case, `on` one of:

- an office event: `{verb, object}`, narrowed by `type` for a declared object (`{verb: created, object: object,
  type: supplier}`);
- an object entering a state: `{type, state}`.

It fires at most once per case unless `repeat: true`. That holds even when two workers see the same event: each
firing is a row of `flow_trigger_firings`, unique per trigger, case and occurrence (`once`, or the event or revision
that fired it when it repeats). A trigger gives the flow it starts `case` (`ref<case>`), `entry` (`ref<entry>`, for
an event about an entry) and `object` (`ref<type>`, for an object's trigger); the plan is refused when a flow takes an
input its trigger does not give. Triggers fire inline, in the transaction of the event or the state change that sets
them off. A trigger whose flow has no published version yet does not fire, and records nothing.

**The intake** is the trigger `on: {verb: received, object: entry}`, which starts a flow for each new entry before any
case exists. `intake_flow` in `template.yaml` is its shorthand, and the intake worker starts it.

**Milestones** are named conditions on the case, computed when read, never stored:

- an object of a type that is, or was, in a state (`{type: invoice, state: approved}`). A milestone reached stays
  reached: a paid invoice was approved, which the trail's `object.transitioned` shows;
- an effect of a capability done in one of the case's runs (`{effect: mail.send_approved}`, the ofícios template's
  `respondido`).

The case page shows them in the office's words, and the panel shows the same ones beside the task being decided
(`GET /api/v1/tasks/{id}/milestones`). `closes_when` names the milestone that closes the case: when it is reached (an
object entering a state, or an effect done), the case's status becomes `closed` and the trail records `case.closed`.

**What the plan is checked against when the template loads:** every trigger's flow is one of the template's own,
and its types and states exist; there is at most one intake trigger; every milestone's state exists; `closes_when`
names a milestone. A broken plan never reaches a project.

## 9. Words: events and `vocabulary.yaml`

**The platform owns the verbs.** Office events are told with a closed list of 30 verbs (`models/events.py`, `VERBS`:
`received`, `proposed`, `created`, `linked`, `extracted`, `recorded`, `sent`, `confirmed`, `escalated`, ...) and the
event object types: the kernel types and `object`. A capability declares its verb and object type, never the tool's
own word: `object.create` is `created`, `sheet.write_object` is `recorded`, `object.extract` is `extracted`. An event
about a declared object carries its `type` in its details, never an attribute's value. Events hold keys and ids only;
their sentences are composed when read, in the reader's language.

**The template owns the nouns.** Its `vocabulary.yaml` says how each thing reads in this office, in pt-BR and en-US:

| Section | Says |
| --- | --- |
| `terms` | The nouns, each with its article: `nota_fiscal: {pt-BR: a nota fiscal, en-US: the invoice}`. |
| `sources` | Which term names each kind of entry (an e-mail, a spreadsheet row). |
| `flows` | Per flow, each node's term, where it acts (`where`, a term per system it touches) and an optional phrase; each task decision's phrase (`approve.approved: aprovou o pagamento`). |
| `objects` | Per declared type, its `term`, and a label for each attribute, state and link. |
| `milestones` | A label for each milestone of the plan. |
| `kernel` | The term a screen named after a kernel type shows: `draft: minuta` makes the draft panel, the case page's tab and the draft events say "Minuta". Without it the platform's word applies ("Rascunho"). |
| `functions`, `decisions`, `capabilities` | The names of the functions tasks are given to, the labels of the decision buttons, and the template's words for platform capabilities. The screens read them, with the office's own renames ("Nomes e rótulos"), from `GET /api/v1/words`. |

So the event of `object.create` with `type: supplier` reads "criou o fornecedor" in pt-BR and "created the
supplier" in en-US, from one stored row. The ofícios and accounts payable offices see the same platform in their own
words.

**Checked at publication.** A flow is not published while the template's words are incomplete: a node or decision
without words, a declared type without a term, an attribute, state, link or milestone without a label in every
locale, or words for something the ontology does not declare (`services/event_vocabulary.py`, `ontology_problems`).

**No business words in the platform.** `tests/test_platform_vocabulary.py` scans `backend/app` once per test session
for the business words of the first template (ofício, minuta, CNJ, controladoria, jurídico) and fails on any
occurrence beyond an allowlist of the lines that predate the rule. The allowlist may only shrink: a file that loses
an occurrence must lower its entry. Today it holds 7 occurrences in 5 files, all in docstrings and comments that
name the first template as an example, none of them in the ontology code.

## 10. Provenance: a case's trail for auditors

`GET /api/v1/cases/{id}/provenance` returns the case as [W3C PROV](https://www.w3.org/TR/prov-o/) in JSON-LD
(`services/provenance.py`), so an auditor's tools can answer "where did this value come from, and who acted on it"
without reading Andar 42's tables. The response is the JSON-LD document itself (`application/ld+json`, with
`@context` and `@graph`), not the API's `{data}` envelope, so PROV tools read it as is. Its vocabulary is PROV's
(`prov:`) and a small namespace of Andar 42's own fields (`a42:`).

| PROV | In a case |
| --- | --- |
| `prov:Entity` | The case; each document of its entries, with its SHA-256 digest and type; each extraction, `wasDerivedFrom` the documents it read and `wasAttributedTo` the office's model; each revision of the case's objects, `wasDerivedFrom` its extraction or previous revision and `wasAttributedTo` its author; what each effect done produced (its receipt's reference), `wasGeneratedBy` the effect. |
| `prov:Activity` | Each run of the case (its flow and version); each node activation; each decided task, `wasAssociatedWith` the member who decided it; each effect, `wasAssociatedWith` the desk's agent (and the model, for a capability that touches it) and `wasInformedBy` its approval task. Each extraction is `wasGeneratedBy` the reading effect of its run. |
| Agents | Members (`prov:Person`), the desks' agents and the office's model (`prov:SoftwareAgent`). |

By default the export carries **ids and digests only**: who did what, when, from which document, without any value.
With `?include=values`, each revision carries its attributes, and the export is recorded in the trail as
`case.provenance_exported`. Either way it answers under the case's visibility: a person who may not see the case gets
404. PROV here is an export format; nothing is stored as RDF, and there is no RDF store or SPARQL.

## 11. A template, file by file

A template is a set of files. The platform stores each version of it (`template_versions`; a published version is
frozen); a folder under `templates/` is the seed of a version, published by `scripts/seed_templates.py` and locked by
`templates/digests.json`, and the console's template builder edits a draft of the next one. Either way it holds only
files:

| File | Says |
| --- | --- |
| `template.yaml` | Its `key`, `version` and `name`; its `kind` (`project`, or `library`: flows other templates copy, never installed); the `model_profiles` its reading steps name; the case code prefix; the intake (`intake_flow`, the entry fields, how an entry is linked to a case by a reference pattern); the case folder's subfolders; the extraction instructions; and the settings of the platform's kernel features it uses (deadline kinds, alerts with the case-holder role, drafting, follow-ups, indicators). |
| `ontology.yaml` | Its declared types and links (§2). |
| `ontology.schema.json` | The JSON Schema exported from `ontology.yaml` (§2). Generated, never edited. |
| `samples/objects.yaml` | Synthetic objects of each type, which must validate against their types. |
| `flows/*.yaml` | Its flow definitions. Each is published into a project as an immutable version when a platform operator installs or upgrades the template, checked against the version's catalog. |
| `libraries/<library>/<version>/<flow>.yaml` | Copies of the library flows its subflows call, made by the template builder and frozen with the version. Never edited. |
| `plan.yaml` | Its case plan: triggers, milestones, `closes_when` (§8). Optional. |
| `policies.yaml` | Its parameters and policies (§7). Optional. |
| `office.yaml` | Its virtual office: the desks (which nodes each holds, and its agent), and the stations (which functions and roles sit there, and which must be different people). |
| `vocabulary.yaml` | Its words (§9). |

**The worked example: accounts payable** (`templates/contas_a_pagar/`, synthetic). A supplier's invoice arrives by
e-mail. Its intake flow, `invoice_intake`, chains the pieces:

1. `case.reserve`, `drive.file_case`, `case.open`: the kernel's intake opens the case `CP-2026-0001` and files the PDF.
2. `object.extract` with `type: invoice`: the office's model proposes the invoice's five values, each with its excerpt.
3. A `review` task for the `conferente`, binding the invoice: the reviewer confirms or corrects the values beside
   their evidence.
4. `object.read`: the confirmed values enter the flow.
5. `object.find` with `type: supplier` by the tax id; a `decision` on `found`; `object.create` of the supplier when it
   is new; `object.link` by `invoice_supplier` either way.
6. `approve` by the `financeiro`, then `second_approval` by the `diretoria`, `separate_from: [approve]`.
7. `object.transition` to `approved`, which the policy `second_approval_for_large_invoices` guards: above the
   office's `large_amount`, two different people, neither of them the invoice's author, must have approved.
8. `sheet.write_object`, protected by the second approval: the payment row in the office's register spreadsheet.

The invoice entering `approved` fires the plan's trigger `watch_due_date`, which starts `invoice_watch` on the same
case: `object.read` takes the due date, a `wait.timer` with `until: check_due.due_on` and `before: P3D` waits until
three days before it, a `pay` task asks the `financeiro` to pay, and `object.transition` to `paid` reaches the
milestone `paid`, which closes the case. The test `tests/test_contas_a_pagar.py` runs all of it, in simulation and
against the test double of the Google Workspace connector.

**Writing a new template**, in order:

1. List the business types: what has its own identity and its own life cycle. Write `ontology.yaml`, with an
   identifier only where something printed is reliable. Export the schema and write the samples.
2. Draw the flows from the pieces of §5. Each step that acts outside is a capability; each decision of a person is a
   `human.task`; each effect outside the office is protected by an approval.
3. Write the plan when more than one flow runs on a case, or when the case closes on its own.
4. Write the policies the office states as rules ("above this amount, two approvals"), with parameters for the
   numbers the office may change.
5. Lay out the office and write the words in both languages.
6. Publish every flow into a test project (`tests/invoices_office.py` is a harness to copy) and run a synthetic case
   end to end. Publication lists every problem at once: types, approvals, policies, words.

If a step cannot be written with the pieces that exist, stop: that is a gap, and it is closed in the platform first
(§12).

## 12. Templates change no platform code, and who installs them

**The rule.** A pull request that adds a template changes only `templates/`, `tests/` and `docs/`.
`scripts/check_template_branch.py`, run once per pull request by the `template-proof` job of the `Tests` workflow,
fails it when it adds a `templates/<key>/template.yaml` and also changes `backend/app` or `frontend/src`. A template
that needs a platform change has found a gap: the gap is closed in its own pull request, merged first, and the
template follows.

**The gaps the accounts payable template found**, closed in the platform before it:

| Gap | The template needed | Closed by |
| --- | --- | --- |
| G1 | To read an object's confirmed values into the flow, to route on them and pass them on. | `object.read` |
| G2 | To write the payment row from the invoice itself, not from fields a flow assembles. | `sheet.write_object`, protected, keyed by the identifier |
| G3 | To wait until a date the object holds, not for a fixed duration. | `wait.timer` with `until` (a `date` value) and `before` (a duration) |

Two needs are still met by workarounds, and are the next gaps to close when a template needs them:

- **A flow cannot compare a value with a policy parameter.** The accounts payable flow always asks for the second
  approval; the policy makes it required only above `large_amount`. Below it, the second approver still decides. A
  `decision` on `param.<name>` would let the flow skip the task when the policy does not ask for it.
- **An alert on a declared object's date is a task.** The deadline alerts read only the kernel `deadline` type, so the
  due-date watch ends in a payment task instead of an alert.

**Who installs a template.** The offices are not technical. The Andar 42 team writes templates, installs them in an
office and upgrades them; an office's people only rename words and set parameters (decision D-WB1 of the
[visual flow builder roadmap](FINISHED_ROADMAPS/ROADMAP_VISUAL_FLOW_BUILDER_AND_TENANT_LABELS_2026-12-22.md)). Templates are data: each
version is stored on the platform (the repository's folders are its seed, `scripts/seed_templates.py`), built in the
console's template builder, and installed, upgraded or undone in an office by a platform operator
(`/api/v1/platform/tenants/{id}/projects`). An office's administrators see each project's version and history, and
rename its words in "Nomes e rótulos".

## 13. Glossary

Each term of Andar 42's ontology, and its nearest equivalent in the projects whose ideas it borrows. The ideas were
taken, not the code: none of these projects is a dependency.

| Andar 42 | Means | Palantir Foundry | Other |
| --- | --- | --- | --- |
| Kernel type | A type the platform owns, with its own table. | (built-in object types) | Kirya's closed kinds |
| Declared type | A business type a template writes in `ontology.yaml`. | Object type | LinkML class; Frappe DocType |
| Attribute | A named, typed value of a declared type. | Property | LinkML slot |
| Range | An attribute's type: a scalar, `money`, or `ref<type>`. | Property base type | LinkML range |
| Identifier | The attribute that makes an object unique in its project. | Primary key | LinkML `identifier` |
| Object | One instance of a declared type. | Object | |
| Revision | One version of an object's values; `declared`, `proposed` or `confirmed`. | (edit history) | PROV Entity with `wasDerivedFrom`; Kirya's observed / inferred / declared facts |
| Evidence | The exact excerpt of the original that holds a value. | | |
| Link | A typed relation with a cardinality. | Link type | |
| State, transition | An object's life cycle, and the moves it allows. | | Frappe workflow states |
| Capability | A typed action on a system, possibly parametrized by a type. | Action type | Schema.org `Action` (`agent`, `object`, `result`, `instrument`) |
| Protected capability | An effect outside that only an approval authorizes. | | |
| Native function | A pure function a flow calls. | Function | |
| Office event | A fact about the work, a platform verb on an object type, told in the office's words. | | Schema.org `Action`; CloudEvents, once an event leaves the platform |
| Policy | A condition that forbids a decision or requires approvals; never permits. | | Cedar `forbid` and conditions |
| Relation-following principal | `holder_of(case)`, `creator`, `role_in(carteira, r)`. | | Google Zanzibar, OpenFGA, SpiceDB |
| Parameter | A value of a policy the office sets per project. | | |
| Case | The container of the work about one matter. | | CMMN case |
| Trigger | An event or a state that starts a flow on a case. | | CMMN sentry |
| Milestone | A named condition on a case, computed when read. | | CMMN milestone |
| Provenance export | The case's trail as PROV JSON-LD. | (lineage) | W3C PROV-O |
| Template | The files that make the platform one company's work. | (ontology plus applications) | |

## 14. Limits and open decisions

**Not built yet:**

- **Narrowing a type between template versions.** A revision records the template version it was validated under,
  but nothing yet refuses a new version that removes or narrows an attribute while objects of the type exist. Until it
  does, a template upgrade that changes a type needs a review of the objects it holds.
- **Declared objects on the case page.** `GET /api/v1/cases/{id}/objects` serves them, but the case page does not
  list them yet: they are shown where they are worked on, in the review of a task.
- **Milestones on the board's cards.** They show on the case page and beside the task being decided, not on every card
  of the Painel's board, which would compute them for each case listed.
- **An index on attributes.** No query filters objects by an attribute's value (policies read one object at a time),
  so the JSONB attributes have no index; one comes with the first query that needs it.
- **Tenants' own types or policies, and editing them on screen.** A tenant changes words and parameters, never
  structure. Editing types, plans and policies on screen, for platform operators, is the visual flow builder
  roadmap's.
- **CloudEvents and federation with Kirya's ontology.** No event leaves the platform yet, and no call is made to
  Kirya; the declared types are written so they can be published to it later.

**Open decisions:**

- **D-ON3, the `parties` table.** It stays as it is: it works, its homonym rule is tested, and moving it into declared
  objects would touch the intake's linking. The ofícios template declares `party` for its words and schema only.
  Revisit when a second template needs parties matched on arrival.
- **The ofícios rule "only the case holder authorizes the send".** It would be a `forbids: decide` on
  `task_approves: mail.send_approved`, `unless: {principal: holder_of(case)}`, in the ofícios `policies.yaml`. It waits
  for the office to confirm the rule (the project document's open point "Quem prepara, revisa, altera e autoriza
  externamente").
- **D-ON1, D-ON4, D-ON5, D-ON7.** Built as their defaults (our own loader of a LinkML subset; our own policy evaluator
  in Cedar's shape; parameters set by the office's administrator and configuration manager; objects seen by whoever
  sees the case, with `restricted_to` for named roles), waiting for the product lead's confirmation.
