# Roadmap: The Ontology's Lego Pieces, from One Template to Any Company's Work

**Date:** 2026-12-22
**Status:** ON0 to ON7 built on 2026-12-22 (see Progress). D-ON2 and D-ON6 decided on 2026-12-22; the other defaults in §5 were built as written and wait for the product lead's confirmation. ON4 step 5 waits for the office.
**Related:** [ontology and workflows discussion](../Andar-42-Ontologia-e-Workflows.md) (the eight concepts this
roadmap completes), [flow layer](../FLOW_LAYER_2026-12-21.md) (definitions, capabilities, effects, office events),
[intake and cases](../INTAKE_AND_CASES_2026-12-21.md) (entries, cases, documents), [access map
roadmap](../ROADMAPS/ROADMAP_ACCESS_MAP_2026-12-22.md) (AM0's resource slots, which this roadmap's object types sit beside),
[project document v2.0](../Andar-42-Projeto-v2-0_2026-12-21.md) (§Escolha do motor de execução, §Ontologia, trilha e
conversa com os dados), [visual flow builder roadmap](../ROADMAPS/ROADMAP_VISUAL_FLOW_BUILDER_AND_TENANT_LABELS_2026-12-22.md)
(which builds on ON0 to ON3).
**Effort:** 7 to 9 weeks for one backend engineer, with about 1 week of frontend in ON3 and ON5. Indicative.
**Afterwards:** the reference document on the ontology system (item 3 of the request of 2026-12-22) is written from
the code this roadmap leaves, not before.

## Summary

The discussion document of 2026-12-22 names eight concepts that should let Andar 42 describe most companies' work:
**system, object, relation, actor, action, event, policy and workflow**. Comparing it with the code shows that six of
them already generalize:

- **Systems** are a closed list per connection kind (`flows/catalog.py`, `SYSTEMS_BY_CONNECTION`).
- **Actions** are capabilities with typed inputs and outputs, a verb, an object and the systems they touch.
- **Actors** are members, agents, external senders and the system (`models/events.py`), with roles, desks and
  assignment.
- **Events** have generic verbs owned by the platform and nouns owned by the template (`vocabulary.yaml`).
- **Workflows** are typed YAML definitions, validated, versioned and run on LangGraph. Proof PR1 passed.
- **Extraction** already takes its fields from the template (`template.yaml`, `extraction.fields`).

Two concepts do not generalize, and a third does so only partly:

| Concept | Today | What it costs a second company |
| --- | --- | --- |
| **Object** | Fixed tables: `entries`, `cases`, `parties`, `deadlines`, `drafts`, `document_references`. | An invoice, an employee or a contract needs a migration and new models in `backend/app`. |
| **Relation** | Implicit in foreign keys. A flow value is a bare `reference`, with no target type. | Nothing checks that a step given a document is not handed a case. The ontology cannot be asked "what is linked to this?". |
| **Policy** | Rules in code and in the validator (`effect_without_approval`, `separate_from`, row-level security, access grants). | A company cannot declare "only the case holder may authorize this send" or "an invoice above X needs a second approver" without code. |

On top of these, **the capability catalog is the ofícios catalog** (`flows/registry.py`, `PRODUCT_CATALOG`:
`case.*`, `deadline.*`, `draft.*`, `mail.*`). A second template needs new capabilities in platform code, which is the
"lego" claim failing at its first test.

**Objective.** A template declares its own object types, their relations, their states and its policies. Generic
capabilities act on any declared type. Flows pass typed references that the validator checks. Then a second,
non-legal template runs from intake to an approved effect **without a line changed in `backend/app`**, and an
architecture test keeps it that way.

The roadmap borrows ideas, not runtimes, from open standards and projects (§3): LinkML for declaring types, CMMN for
case management, Frappe's DocType for objects with states, W3C PROV-O for provenance, Zanzibar-style relation checks
and Cedar-style policies. It adds **no new service**.

- **ON0:** the contract: `ontology.yaml`, the kernel types and the declared types (about 1 week).
- **ON1:** storage: objects, links and revisions under row-level security (about 1.5 weeks).
- **ON2:** typed references in flows (about 1 week).
- **ON3:** generic capabilities on any object type (about 1.5 weeks).
- **ON4:** declared policies (about 1.5 weeks).
- **ON5:** case plans: triggers, milestones and parallel flows on one case (about 1 week).
- **ON6:** provenance export (about 0.5 week).
- **ON7:** the proof: a second template with no platform change (about 1 week).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| Templates | One, on disk: `templates/juridico_oficios/` with `template.yaml`, `flows/*.yaml`, `office.yaml`, `vocabulary.yaml`. The registry is a dict in code. | `services/templates.py` (`TEMPLATES`) |
| Work objects | `Entry` (what arrived), `Case` (with code, reference, status, restricted, Drive folder), `DocumentReference`, `Party`, `Deadline` (revisions never change in place), `Draft` and `DraftVersion`, `FollowUp`, `Alert`. Tenant-scoped, row-level security. | `models/cases.py`, `models/drafts.py`, `models/alerts.py` |
| Extracted values | `Extraction` and `Evidence`: per field, the value, the source, the page and an exact excerpt, checked against the original. | `models/ai.py`, `services/extraction.py` |
| Flow values | `ValueType = text, number, date, flag, reference, choice`. A `reference` says nothing about what it points to. | `flows/definition.py` |
| Capabilities | `Capability(connection, inputs, outputs, protected, reads, verb, object, touches)`. The 19 of the product are the ofícios capabilities. | `flows/catalog.py`, `flows/registry.py` |
| Effects | Fingerprint, execute, lookup; intent before the call, receipt after, `unknown` as an outcome. | `flows/effects.py`, `models/flows.py` (`FlowEffect`) |
| Events | Closed verbs (30) and object types (8: `entry`, `case`, `task`, `document`, `message`, `deadline`, `alert`, `run`). Keys and ids only. | `models/events.py`, `services/office_events.py` |
| Policies | Publication rules (`effect_without_approval`, `separate_from`, `loop_without_limit`, ...), access roles and grants per carteira, forced row-level security, rechecked at run time. | `flows/validator.py`, `core/access.py`, `services/access_grants.py` |
| Starting a flow | One `intake_flow` per template, started for every new entry. Deadline alerts run beside the flow, in their own worker. | `template.yaml`, `intake_worker.py`, `alert_worker.py` |
| Resources | The access map roadmap (AM0) proposes the template's **resource slots** (a mailbox to read, a spreadsheet, a folder per case), filled by the installation. | [ROADMAP_ACCESS_MAP](../ROADMAPS/ROADMAP_ACCESS_MAP_2026-12-22.md) |

What is already right and stays: the tables are the truth and the checkpoint is the position; effects are bound to
content; the platform owns verbs and systems and the template owns words; events hold keys, never content. This
roadmap extends that split to objects, relations and policies.

## 2. Principles

- **Kernel types in the platform, business types in the template.** The platform keeps a small set of **kernel
  types** that every company's work has and that the runtime needs: `entry`, `case`, `document`, `task`,
  `deadline`, `alert`, `message`, `run`. They keep their tables. Everything a business adds (an ofício, a party, an
  invoice, a supplier, an employee) is a **declared type** in the template's `ontology.yaml`. A declared type never
  needs a migration.
- **A case is the container.** As in CMMN, a case holds the work about one matter: its objects, its documents, its
  tasks, its deadlines and the runs of several flows at once. A declared object belongs to one case, or to the
  project when it lives across cases (a client, a supplier).
- **Declared once, checked everywhere.** One declaration of a type gives its JSON Schema (for forms and the model's
  structured output), its Pydantic model (for the API), its event term and its validator types. Nothing restates it.
- **No change in place.** An object's attributes change by revision, as deadlines do today: the previous revision is
  kept, with who changed it and from which evidence. A value proposed by the model is a proposal until a person
  confirms it.
- **Relations are data, and they are typed.** A link has a declared kind, a source type, a target type and a
  cardinality. A flow step that expects `ref<invoice>` cannot be given a `ref<case>`, and publication says so.
- **Policies are declared, evaluated by the platform, and never widen access.** A template or tenant policy can only
  add conditions to what roles and grants already allow. Row-level security and the access roles stay the floor.
- **Keys, never content, outside the object's own row.** Events, receipts and exports carry type keys, ids and
  digests. Attribute values stay in the object's revisions, under the case's visibility.
- **Borrow ideas, not runtimes.** No new service, no Java, no second workflow definition. A library comes in only if
  it replaces code we would otherwise write and test (§5, D-ON1).
- **The test of the lego is a second template.** Every phase states what the second template (ON7) needs from it.

## 3. What we borrow, and from whom

Licenses and project facts below are as remembered on 2026-12-22 and must be checked again before any of them becomes
a dependency (the project document's "Controle de dependências").

| Source | Idea taken | Where it lands | What we do not take |
| --- | --- | --- | --- |
| [LinkML](https://linkml.io/) · Apache 2.0 / CC0 | Classes, slots with ranges, enums, `identifier`, `multivalued`, `required`, inheritance by `is_a`; one YAML that generates JSON Schema and Pydantic. | ON0: the shape of `ontology.yaml` is a strict subset of LinkML, so a file can be read by LinkML tools. | Its full metamodel (mixins, rules, RDF mappings) and, unless D-ON1 says otherwise, the package itself. |
| [CMMN](https://www.omg.org/cmmn/) (OMG) | A case as a container of plans; **sentries** (an event plus a condition starts or completes something); **milestones**; several plan items active at once. | ON5: case plans with triggers and milestones. | The XML, the diagram notation, discretionary items and a CMMN engine. |
| [Frappe](https://frappeframework.com/) DocType and Workflow · MIT | An object type defined by metadata, with a status field whose transitions are allowed per role and state. | ON0 (`states`), ON3 (`object.transition`), ON4 (who may move a state). | Tables created per type, its form builder and its ORM. |
| W3C [PROV-O](https://www.w3.org/TR/prov-o/) | Entity, Activity, Agent; `wasGeneratedBy`, `used`, `wasAssociatedWith`, `wasDerivedFrom`, `wasAttributedTo`. | ON1 (revisions record their derivation), ON6 (a case's trail exported as PROV JSON-LD for auditors). | An RDF store and SPARQL. |
| Google Zanzibar, as in [OpenFGA](https://openfga.dev/) and [SpiceDB](https://authzed.com/spicedb) · Apache 2.0 | Permissions that follow relations ("the holder of the case this invoice belongs to"). | ON4: a policy condition may follow a declared link to a role holder. | A separate authorization service: row-level security and grants stay the floor. |
| [Cedar](https://www.cedarpolicy.com/) · Apache 2.0 | `permit` and `forbid` on principal, action, resource and context; forbid wins; policies analysable before they run. | ON4: the shape of declared policies. | The engine, unless D-ON4 chooses it. |
| [Schema.org](https://schema.org/Action) `Action` | `agent`, `object`, `result`, `instrument`, `actionStatus`. | Already the shape of office events; ON0 names its fields after them in the glossary. | Its type hierarchy. |
| [CloudEvents](https://cloudevents.io/) (CNCF) | One envelope (`id`, `source`, `type`, `subject`, `time`) for an event that leaves the platform. | Out of scope until an event leaves Andar 42 (Kirya federation, webhooks). Recorded so the first one uses it. | Internally: office events keep their own table. |
| [Palantir Foundry Ontology](https://www.palantir.com/docs/foundry/ontology/overview/) (proprietary) | Object types, link types, action types, functions: the vocabulary the discussion document already mirrors. | The glossary of the reference document written after ON7. | Everything else. |
| Kirya's ontology (`kirya_core`, one graph, closed kinds and verbs) | A closed platform vocabulary with meaning added on top, facts labelled observed, inferred or declared. | ON0 (kernel types closed, declared types open); ON1 (a revision says whether it was declared, proposed by a model or confirmed). | Code and packages: no Kirya import, as the project document decided. |

## 4. Phases

### ON0. The contract: kernel types and `ontology.yaml`

1. **The kernel, closed in code** (`ontology/kernel.py`). The eight kernel types (`entry`, `case`, `document`,
   `task`, `deadline`, `alert`, `message`, `run`), each with the table it lives in, its identifier and the relations
   the platform itself keeps (an entry is linked to a case, a document belongs to a case, a task is in a run). It is
   the same list as the event object types (`models/events.py`, `OBJECT_TYPES`), which then read it from here.
   Check: a test fails when an event object type has no kernel type, or the reverse.

2. **The template's declaration** (`templates/<key>/ontology.yaml`), read into typed models by
   `ontology/declaration.py`, a strict subset of LinkML:

   ```yaml
   types:
     invoice:
       description: A supplier's invoice to be paid.
       container: case            # case | project
       identifier: number
       attributes:
         number:   {range: text, required: true}
         supplier: {range: ref<supplier>, required: true}
         amount:   {range: money, required: true}
         due_on:   {range: date}
       states: [received, approved, paid, cancelled]
       initial: received
     supplier:
       container: project
       identifier: tax_id
       attributes:
         tax_id: {range: text, required: true, pattern: '^\d{14}$'}
         name:   {range: text, required: true}
   links:
     invoice_of_case: {from: invoice, to: case, cardinality: many_to_one}
     paid_by_document: {from: invoice, to: document, cardinality: one_to_many}
   ```

   Ranges are the flow's value types plus `money`, `ref<type>` and enums (`choice: [a, b]`). A type may extend a
   kernel type only by linking to it, never by adding columns to it.
   Check: the loader refuses an unknown range, a link to an undeclared type, a state list without its initial state,
   an identifier that is not a required attribute, and a type named like a kernel type.

3. **One declaration, three outputs** (`ontology/schemas.py`): the JSON Schema of each type (for forms and the
   model's structured output), a Pydantic model built at load time (for the API), and the value types the validator
   uses (ON2). The files are generated by `scripts/export_ontology_schema.py`, as `export_flow_schema.py` does for
   flows.
   Check: the JSON Schema of each declared type validates the template's sample objects
   (`templates/<key>/samples/`), and refuses one with a missing required attribute.

4. **Words.** Each declared type, attribute, state and link gets its term in `vocabulary.yaml`, as nodes have
   today, in each locale. Publication refuses a type without a term (rule `vocabulary`).

5. **The ofícios template declares its own.** `templates/juridico_oficios/ontology.yaml` declares `oficio` (the
   extracted fields of `template.yaml`'s `extraction`, now attributes) and `party`. Nothing moves yet: `parties`
   stays as it is until D-ON3 decides.
   Check: loading the template gives the same extraction fields as today's `template.yaml`.

### ON1. Storage: objects, links and revisions

1. **Three tables** (migration, under forced row-level security like every product table):
   - `objects`: `tenant_id`, `project_id`, `case_id` (null for a project-level type), `type_key`, `identifier`,
     `state`, `current_revision`, `created_by_*`, `created_at`. Unique on (tenant, project, type, identifier).
   - `object_revisions`: append-only. `attributes` (JSONB, validated against the type's schema before insert),
     `basis` (`declared`, `proposed`, `confirmed`, as Kirya labels facts), `derived_from` (an extraction, a previous
     revision, an entry), `actor_*`, `run_id`, `node`, `created_at`. The application role may not update or delete a
     row, like `office_events`.
   - `object_links`: `link_key`, `from_kind`/`from_id`, `to_kind`/`to_id` (a kernel type or a declared object),
     `created_by_*`, `removed_at`. Cardinality is checked on insert, under a row lock on the source.
   Check: two tenants, one object each, a session of one sees nothing of the other; an update of a revision is
   refused by the database; a second `many_to_one` link from the same object is refused.

2. **The service** (`services/objects.py`): `create`, `revise`, `link`, `unlink`, `transition`, `get`, `list_by_case`,
   each in the caller's tenant transaction, each writing the audit trail (`object.created`, `object.revised`, ...) and
   its office event (ON3). A revision whose attributes do not match the type's schema is refused with
   `error_codes.OBJECT_INVALID`, listing the attributes, never their values.
   Check: unit tests per operation on SQLite; one PostgreSQL test for the cardinality lock under two sessions.

3. **Evidence follows the value.** A revision proposed from an extraction records, per attribute, the `Evidence` row
   that holds it, so a confirmed value can still show the excerpt it came from.
   Check: a confirmed attribute's evidence is the same row the reviewer saw.

4. **Reading on the case page.** `GET /api/v1/cases/{id}/objects` returns the case's declared objects, their current
   revision and links, under the case's visibility (a restricted case shows nothing to someone outside triage).
   Paginated. Labels come from `vocabulary.yaml` when read.
   Check: a member without the carteira's grant gets 404, not an empty list.

### ON2. Typed references in flows

1. **Value types** (`flows/definition.py`). `ValueType` gains `money` and `ref<type>`, where `type` is a kernel or
   declared type of the template. Plain `reference` stays only for a pointer to content outside Andar 42 (a Drive
   file before it is filed) and is renamed `external` so the two cannot be confused.
   Check: the JSON Schema of flow definitions (`flow_definition.schema.json`) is regenerated and accepts
   `ref<invoice>`; a definition with `ref<nothing>` is refused at parse time.

2. **The validator checks the target.** Rule `incompatible_types` covers references: a `ref<case>` cannot feed an
   input of `ref<invoice>`; a decision cannot compare a reference with a literal. A new rule `unknown_type` refuses a
   `ref<...>` to a type the template does not declare.
   Check: one parametrized test of the validator with the six cases (same type, other type, kernel to declared,
   declared to kernel, unknown type, `external` to `ref`).

3. **The ofícios flows move to typed references.** `oficio_intake.yaml` and the answer flow say `ref<entry>`,
   `ref<case>`, `ref<document>`; the 19 capabilities of `PRODUCT_CATALOG` declare the same. No behaviour changes.
   Check: the template's flows publish with no problem; the synthetic flows of `tests/flows/` still pass; a run's
   stored inputs are unchanged in shape (an id), so runs in progress resume.

### ON3. Generic capabilities on any object type

1. **Parametrized capabilities** (`flows/catalog.py`). A capability may declare `parameter: object_type`; a node
   that calls it names the type (`params: {type: invoice}`), and the catalog derives its inputs and outputs from the
   type's declaration. The validator checks the parameter is a declared type and the derived types match the flow.
   Check: `object.create` with `type: invoice` requires every required attribute of `invoice` as an input.

2. **The generic set** (`services/object_actions.py`, internal connection, system `andar42`):

   | Capability | Does | Verb, object |
   | --- | --- | --- |
   | `object.create` | Creates an object of the type in the run's case (or project) from inputs. | `created`, `object` |
   | `object.find` | Finds an object by identifier; outputs `found` and its reference. Reads only. | `proposed`, `object` |
   | `object.revise` | Writes a revision from inputs; `basis` says declared or confirmed. | `updated`, `object` |
   | `object.link` | Links two objects (or an object and a kernel record) by a declared link. | `linked`, `object` |
   | `object.transition` | Moves the object to a state, if the type allows it from the current one. | `updated`, `object` |
   | `object.extract` | Reads the case's released documents with the tenant's model, using the type's JSON Schema as structured output; writes a `proposed` revision with evidence per attribute. Outcomes as `case.extract` today (`ok`, `unreadable`, `unavailable`). | `extracted`, `document` |

   `object.extract` is `services/extraction.py` with the field list taken from the type instead of `template.yaml`;
   `case.extract` becomes this capability with `type: oficio`.
   Check: the ofícios intake flow, with `case.extract` replaced, produces the same extraction rows on the template's
   samples.

3. **Events for declared objects.** `OBJECT_TYPES` gains one value, `object`; the event's `details` carry the
   `type_key`, and the sentence reads the type's term from `vocabulary.yaml` ("registrou a nota fiscal").
   `AUDIT_COVERAGE` lists each new audit action.
   Check: the event of `object.create` with `type: invoice` reads "criou a nota fiscal" in pt-BR and "created the
   invoice" in en-US; an event stores no attribute value.

4. **Review of a proposed revision** (frontend, about 1 week). A `human.task` may `bind` an object revision; its
   form is generated from the type's JSON Schema, each value beside its evidence excerpt, each one confirmed or
   corrected. The forms library is the one D-WB2 of the visual builder roadmap chooses (JSON Forms or
   react-jsonschema-form); the server validates again.
   Check: a correction writes a `confirmed` revision derived from the proposed one; a value with no evidence shows
   as a doubt; keyboard-only completion of the form works.

5. **No new platform words.** A test (`tests/test_platform_vocabulary.py`) scans `backend/app` once per session for
   the template's business words (ofício, minuta, CNJ, controladoria, ...) and fails on any occurrence outside an
   allowlist of today's lines. The allowlist may only shrink.
   Check: adding "ofício" to a new platform string fails the test.

### ON4. Declared policies

1. **The shape** (`templates/<key>/policies.yaml`, read by `ontology/policies.py`), Cedar's idea in the template's
   YAML: a policy only **forbids** or **requires**; nothing permits beyond roles, grants and row-level security.

   ```yaml
   parameters:
     large_amount: {range: money, default: 50000}   # a tenant administrator may change it per project
   policies:
     - id: two_approvals_for_large_invoices
       requires: {approvals: 2, separate_from: [creator]}
       on: {action: object.transition, type: invoice, to_state: approved}
       when: {attribute: amount, gt: param.large_amount}
     - id: only_case_holder_sends
       forbids: decide
       on: {task_approves: mail.send_approved}
       unless: {principal: holder_of(case)}
   ```

   Conditions are closed: attribute comparisons (`eq`, `gt`, `lt`, `in`), state, role, and **relation-following
   principals** in the Zanzibar sense: `holder_of(case)` (the member who follows the case), `role_in(carteira, r)`,
   `creator` (who created the object or the effect's content). Forbid wins, as in Cedar.
   Check: the loader refuses an unknown action, a condition on an attribute the type does not have, a parameter
   used but not declared, and a `permits` key.

2. **At publication.** A new rule `policy_unmet`: a flow that reaches a guarded action without the approvals the
   policy requires on every path is refused, as `effect_without_approval` does today. A policy with a `when` on a
   runtime value is checked statically for its worst case (the condition may hold).
   Check: the second template's flow without a second approval task is refused, naming the policy and the node.

3. **At run time.** The decision endpoint and the effect step evaluate the policies with the current revision and
   the deciding principal. A refusal is 403 with `error_codes.POLICY_FORBIDS` and the policy id; the trail records
   the policy and the facts it used (ids and the comparison's outcome, not the amount).
   Check: an approval by the creator is refused; an approval by someone who is not the case holder is refused; the
   same decision by the holder passes; the trail line names the policy.

4. **Parameters per project.** `GET/PUT /api/v1/projects/{id}/policy-parameters`, `settings_write` guard, audited
   with old and new value. Only declared parameters, validated by range. A change applies to decisions after it, never
   to a decision already taken.
   Check: a tenant administrator sets `large_amount` to 10000; a 20000 invoice then needs two approvals.

5. **The ofícios rules become policies where they are policies.** `separate_from` stays in the flow (it is structure),
   while "only the case holder authorizes the send" moves into `policies.yaml` if the office confirms it (open point
   of the project document's "Quem prepara, revisa, altera e autoriza externamente").

### ON5. Case plans: triggers, milestones and parallel flows

1. **Runs belong to a case.** `flow_runs.case_id` (nullable, foreign key in the tenant), set when a run starts on a
   case or when its intake opens one. Several runs may be active on one case.
   Check: an answer flow and a monitoring flow run on the same case; each resumes on its own version.

2. **Triggers** (`templates/<key>/plan.yaml`), the CMMN sentry without the notation: `on` an office event (verb,
   object type, optional state) or an object entering a state, `start` a flow on that case, at most once per case
   unless `repeat: true`. `intake_flow` becomes the trigger `on: {verb: received, object: entry}`; the key in
   `template.yaml` keeps working as shorthand.
   Check: a trigger fires once for one event even when two workers see it (unique row per trigger and case); a
   trigger naming an unpublished flow refuses publication of the plan.

3. **Milestones**: named conditions on the case (`answered: a message sent and confirmed`; `paid: invoice in state
   paid`), computed when read from objects, events and effects. The case page and the panel show them; a case can
   declare `closes_when` a milestone is reached.
   Check: the ofícios case shows "respondido" after the confirmed send, in pt-BR and en-US, with nothing stored.

### ON6. Provenance export

1. **`GET /api/v1/cases/{id}/provenance`** returns the case as W3C PROV in JSON-LD: entities (documents with their
   digests, object revisions, sent messages with receipts), activities (node activations, decided tasks, effects),
   agents (members, desk agents, the tenant's model), and `used`, `wasGeneratedBy`, `wasDerivedFrom`,
   `wasAssociatedWith`. Ids and digests by default; attribute values only with `include=values`, for whoever may
   see the case, recorded in the trail as an export.
   Check: the export of a synthetic case lists every node activation of its runs once; a revision derived from an
   extraction points to it; a person without access gets 404.

### ON7. The proof: a second template with no platform change

1. **`templates/contas_a_pagar/`**, synthetic, Portuguese and English words: an invoice arrives by e-mail, its PDF is
   filed, `object.extract` proposes the invoice's attributes, `object.find` links the supplier (or a task creates
   it), a reviewer confirms, the policy asks a second approval above the parameter, and a protected effect writes the
   payment row in a spreadsheet. A trigger starts a second flow that watches `due_on` and alerts.
   Check: the template publishes with no problem; a synthetic invoice runs to the effect in simulation and, against
   test doubles of the Workspace connector, for real.

2. **The rule of the proof.** The branch that adds the template changes only `templates/`, `tests/` and `docs/`. CI
   fails the branch if `backend/app` or `frontend/src` changed (one script, run once, in the `Tests` workflow).
   Check: the `Tests` run on the pull request is green with that check on.

3. **What the proof did not need** is written down: any capability, word or screen that had to be added is a gap of
   this roadmap, fixed in the phase it belongs to before the proof is repeated.

### Order

ON0 comes first; ON1 and ON2 can run together after it; ON3 needs both. ON4 and ON5 need ON3 and are independent of
each other; ON6 needs ON1 and ON5 step 1. ON7 needs everything before it, and is the exit test of the roadmap. The
visual builder roadmap's WB1 catalog needs ON3, since its palette lists typed, parametrized capabilities; its WB0
and its labels track can start before.

The founder customer's pilot does not wait for this roadmap: the ofícios template keeps working at every phase, and
each phase's check includes "the template's flows still publish and the synthetic flows still pass".

## 5. Decisions

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-ON1 | LinkML as a package, or a subset of its format read by our own loader. | Our own loader of a strict subset (about 300 lines, Pydantic), so the file stays readable by LinkML tools without the dependency and its transitive packages. Revisit if templates need inheritance or imports between ontologies. | ON0 | Engineering |
| D-ON2 | Where declared objects are stored. | **Decided 2026-12-22.** One `objects` table with JSONB revisions validated against the type's schema, GIN-indexed on the identifier and the attributes used in policies. The alternative, a table per type (Frappe, Twenty), gives typed columns but a migration per template change, which breaks "no platform change". | ON1 | Engineering |
| D-ON3 | Whether today's `parties` table becomes a declared type. | Not in this roadmap. It works, its homonym rule (H02) is tested, and moving it would touch linking. Revisit after ON7, when the reference document is written. | ON0 | Engineering with product |
| D-ON4 | Our own policy evaluator, or Cedar. | Our own, over the closed conditions of ON4 (fewer than ten), with the policy shape kept Cedar-like. Cedar comes in only if tenants need to write policies, which this roadmap does not offer. | ON4 | Engineering |
| D-ON5 | Who may change policy parameters. | Tenant administrators and the gestor de configuração, per project, audited. Policies themselves are the template's: only platform operators change them (visual builder roadmap). | ON4 | Product |
| D-ON6 | The second template of ON7. | **Decided 2026-12-22.** Accounts payable (`contas_a_pagar`): far from law, uses the connectors that exist (Gmail, Drive, Sheets), has a natural threshold policy and a second flow (due-date watch). | ON7 | Product |
| D-ON7 | Who sees declared objects. | Whoever sees the case; a project-level object (a supplier) is seen by the project's members. A type may be marked `restricted`, visible only to named roles. | ON1 | Product |

## 6. Out of scope and risks

- **Out of scope.**
  - **Editing types, policies or plans on screen.** The visual builder roadmap does it, for platform operators.
  - **Tenants writing their own types or policies.** A tenant changes words and parameters, never structure.
  - **An RDF store, SPARQL or OWL reasoning.** PROV is an export format here, not a storage model.
  - **Federation with Kirya's ontology.** The declared types are written so they can be published to it later; no
    call to Kirya is made.
  - **CloudEvents.** Only once an event leaves the platform.
- **Risks.**
  - **JSONB without discipline becomes a dumping ground.** Every revision is validated against the type's schema on
    insert, and the schema is versioned with the template; a revision keeps the template version it was written
    under.
  - **Type changes between template versions.** A new version that removes or narrows an attribute could invalidate
    existing objects. Publication of a template version refuses a narrowing change while objects of the type exist,
    unless the version carries a declared migration (a rename or a default). Kept simple until a real case needs more.
  - **Policies that block work nobody can unblock.** Every `requires` must be satisfiable by the project's roles;
    publication checks that at least one function can decide each required approval.
  - **Performance of policy evaluation.** Evaluated only at decision and effect time, on one object; no list is
    filtered by policy (lists stay filtered by grants and row-level security).
  - **The allowlist of platform words never shrinks.** Each phase that touches a listed file removes its entries;
    the reference document reports the count.

## Progress

All phases built on 2026-12-22, in the order of §4. Each entry says what was built, where, and how it differs from
the phase's text; the test file named is the phase's check.

- **ON0.** `ontology/kernel.py` (nine kernel types: the eight of §4 plus `draft`, which the runtime already kept in
  its own table and the answer flow binds), `ontology/declaration.py` (our own loader, D-ON1) and `ontology/schemas.py`
  (JSON Schema, Pydantic model and flow value type from one declaration). `scripts/export_ontology_schema.py` writes
  each template's `ontology.schema.json`. The ofícios template declares `oficio` and `party`. Differences: the
  `identifier` is optional (an ofício has no number the office can rely on); a type's `states` come with its
  `transitions`, so `object.transition` checks the move, not only the target state; the `jsonschema` package is used
  only by the tests that check the exported schema, not at run time. Tests: `test_ontology_declaration.py`.
- **ON1.** Migration `c1d3e5f7a9b2` (`objects`, `object_revisions`, `object_links`, forced row-level security, no
  update or delete of a revision for the application role); `models/objects.py`, `services/objects.py`,
  `services/object_view.py` and `GET /api/v1/cases/{id}/objects`. Differences: no GIN index yet (no query filters on
  attributes; policies read one object at a time); a proposed revision may be partial (the model finds some
  attributes, a person completes them), and validation of required attributes waits for the confirmation. The case
  page does not list declared objects yet: they are shown where they are worked on, in the review of a task (ON3
  step 4). Tests: `test_objects.py`.
- **ON2.** `money`, `ref<type>` and `external` in `flows/definition.py`; rules `unknown_type` and typed
  `incompatible_types` in the validator; the ofícios flows and the 19 product capabilities moved to typed references.
  Difference: `reference` is still read (not published) so versions published before ON2 run to their end. Tests:
  `test_flow_definition.py`, `test_flow_validator.py`.
- **ON3.** `flows/object_capabilities.py` (`object.create`, `find`, `revise`, `transition`, `link`, `extract`, with
  `params` and `Catalog.signature`), `services/object_actions.py`, the `object` event type with the type's term
  (`services/event_vocabulary.py`), `services/object_review.py` with `GET` and `PUT /api/v1/tasks/{id}/objects` and
  `frontend/src/panel/ObjectReview.tsx`, and `tests/test_platform_vocabulary.py`. The ofícios intake reads with
  `object.extract` and `type: oficio`. Differences: an object capability takes its case from the run, never from a
  flow value, so a flow cannot write into a case it is not about; the review form is built from the type's attributes
  with the project's own components (no forms library, so D-WB2 stays open); a confirmation writes only the values
  that changed, and an unchanged value keeps its evidence. Tests: `test_object_actions.py`, `test_object_review.py`,
  the review test of `frontend/src/panel/panel.test.tsx`.
- **ON4.** `ontology/policies.py` (parameters, `forbids` and `requires`, closed conditions, forbid wins, `permits`
  refused as an unknown key), the publication rule `policy_unmet` (`flows/validator.py`: the fewest approvals on any
  path to the guarded node, counted over `approved` routes), `services/policy_check.py` (decision and effect checks,
  parameters) and `GET`/`PUT /api/v1/projects/{id}/policy-parameters` (role catalog action `policies.parameters`).
  A refusal is 403 `POLICY_FORBIDS`; the trail line is `policy.refused` with the policy and facts (ids and outcomes,
  never the amount), a denied effect's receipt says `policy_unmet`, and the panel tells the person a rule of the
  office refused the decision. Differences: `holder_of(case)` is the member
  holding the template's `alerts.holder_role` on the case, and `creator` is whoever created the object or wrote any of
  its revisions; a condition on a value not known yet holds for `when` and does not hold for `unless` (the worst case,
  as at publication). The publication risk of §6 is checked by the same rule: an approval task counts toward a
  `requires` only if the project's room seats its role and `separate_from` keeps it from whoever gave the approvals
  counted before it, since the run counts people, not tasks. Step 5 is not done: the ofícios rule "only the case holder authorizes the send" waits for the office's answer. Tests:
  `test_policies.py`.
- **ON5.** Migration `d2e4f6a8b0c1` (`flow_runs.case_id`, `flow_trigger_firings` unique per trigger, case and
  occurrence), `ontology/plan.py`, `services/case_plan.py` and the case page's milestones (`GET /api/v1/cases/{id}`
  with `locale`). The ofícios plan has the milestone `respondido` (the confirmed send); `intake_flow` in
  `template.yaml` stays as shorthand for the intake trigger. Differences: triggers fire inline, in the transaction of
  the event or the state change that fires them, not in a worker; a plan naming a flow the template does not have is
  refused when the template loads, and a trigger whose flow is not published yet does not fire (nothing is
  recorded, so it fires once the flow is published and the event repeats). Milestones show on the case page and,
  in the panel, beside the task being decided (`GET /api/v1/tasks/{id}/milestones`); not on every card of the board,
  which would compute them for each case listed. A state milestone stays reached once the object has entered the
  state (a paid invoice was approved), read from the trail's `object.transitioned`. Tests: `test_case_plan.py`, the
  milestone assertions of `test_contas_a_pagar.py`.
- **ON6.** `services/provenance.py` and `GET /api/v1/cases/{id}/provenance?include=ids|values`, under the case's
  visibility (404 otherwise); `include=values` is recorded as `case.provenance_exported`. Difference: the response is
  the JSON-LD document itself (`application/ld+json`), not the API's `{data}` envelope, so PROV tools read it as is.
  Tests: `test_provenance.py`.
- **ON7.** `templates/contas_a_pagar/` (invoice and supplier, two flows, plan, policy `large_amount`, office and
  words in pt-BR and en-US), `tests/invoices_office.py` and `tests/test_contas_a_pagar.py`: every template publishes
  with no problem, the flow without the second approval is refused with `policy_unmet`, and a synthetic invoice runs
  from arrival to the payment row and the closed case, in simulation and against the Workspace test double.
  `scripts/check_template_branch.py` is the rule of the proof, run once per pull request by the `template-proof` job
  of the `Tests` workflow (`tests/test_check_template_branch.py`).

### What the proof needed (ON7 step 3)

The accounts payable template was written against the platform of ON0 to ON6, and three pieces were missing. Each
was added to the phase it belongs to, and the proof was run again with them:

| Gap | What the template needed | Added in |
| --- | --- | --- |
| G1 | To read an object's confirmed attributes into the flow, to route on them and pass them on (the supplier's tax id to `object.find`, the amount to the policy). | ON3: `object.read`, internal and read-only; it refuses an object that lacks a required attribute. |
| G2 | To write the payment row in the office's spreadsheet from the invoice, not from fields a flow assembles. | ON3: `sheet.write_object`, protected (needs an approval), keyed by the object's identifier in the project's register sheet, under the same lock as the intake's writes. |
| G3 | To wait until a date the object holds (three days before `due_on`), not for a fixed duration. | ON5: `wait.timer` takes `until` (a `date` value) and `before` (a duration), as an alternative to `duration`. |

No new word, screen or migration was needed beyond ON0 to ON6. Two things the template works around, recorded for
the next template:

- **A decision cannot compare a value with a policy parameter.** The flow always asks for the second approval; the
  policy makes it required only above `large_amount`, and below it the second approver still decides. A
  `decision` on `param.<name>` would let a flow skip the task when the policy does not ask for it.
- **An alert on a date is a task.** The due-date watch ends in a payment task; the deadline alerts of the alert
  worker read only the kernel `deadline` type, not a declared object's date.

The local tree of 2026-12-22 holds the platform changes and the template together. To pass the rule of the proof,
they are merged in two pull requests: the platform (ON0 to ON6 and the three gaps) first, then
`templates/contas_a_pagar/` with its tests.
