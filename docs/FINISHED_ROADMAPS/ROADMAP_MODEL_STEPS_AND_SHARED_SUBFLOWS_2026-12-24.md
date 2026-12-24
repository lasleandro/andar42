# Roadmap: Model Steps, Automation Levels, a Model per Step and Shared Subflows

**Date:** 2026-12-24
**Status:** Built on 2026-12-24 (phases 1 to 6, MS1 to MS6). Written from a design discussion with the product lead,
who accepted the recommendations of §8 on 2026-12-24. Departures from the plan are in §10.
**Related:** [workflow studio](../WORKFLOW_STUDIO_2026-12-23.md) (where the steps below would be drawn; its §11 "New
capabilities come from code"), [flow layer](../FLOW_LAYER_2026-12-21.md) (the definition format, capabilities, effects
and the publication rules), [ontology system](../ONTOLOGY_SYSTEM_2026-12-22.md) (the declared types whose attributes
`object.extract` reads), [intake and cases](../INTAKE_AND_CASES_2026-12-21.md) (how a message becomes an entry and a
case is opened).

## Summary

A template author wants to describe work such as: *a new e-mail arrives; read its text and its attachments; classify
what it is about; extract the fields A, B and C if they are there; if they are, do X.* Part of this the flow layer
already does, part of it is missing, and part of it should never be a step of a flow at all.

This document records:

- how each of those actions maps to what exists today (§1);
- the line between a **step of a flow** (a macro action, drawn on the canvas, recorded in the trail) and the **work
  inside a step** (a micro action, such as reading a message's body into memory), and why it stays where it is (§2);
- what to add so that model-based steps cover the example (§3, §4);
- how a step runs **without a person** when the author, or the tenant within what the author allows, decides it may
  (§5);
- how the author chooses **which model** each model step uses, for cost and quality (§6);
- how a group of steps becomes a **shared subflow**, built once by the Andar 42 team and used by several templates (§7).

## 1. The example against what exists today

| Action in the example | Today | Where |
|---|---|---|
| A new e-mail arrives and is opened | **A trigger, not a step.** The intake worker reads the watched mailboxes, records each new message as an `entry`, and starts the template's `intake_flow` with `inputs.entry`. | `backend/app/intake_worker.py`; `intake_flow` in `template.yaml` |
| Read the message's text into memory | **Inside a step.** The capability that needs the text reads it itself; no node does only this. | `backend/app/services/extraction.py` |
| Read the attachments into memory | Inside a step, as above, with one constraint: extraction reads the documents **filed in the case folder**, so a flow must run `case.open` and `drive.file_case` before it. Only a simulation, where nothing was filed, reads from the message. | `backend/app/services/extraction.py` (docstring) |
| Classify what the message is about | **Missing.** The nearest is `entry.propose_link`, a rule without a model (the CNJ process number, or a party name already on a case), followed by a person's triage task. | `templates/juridico_oficios/flows/oficio_intake.yaml` |
| Extract the fields A, B and C, if present | **Exists:** `object.extract` with `params: {type: <type>}`. The fields are the type's attributes in `ontology.yaml`; each attribute's `description` is what the model is told to look for. Every value comes with its excerpt, or as a doubt (null and its reason). | `backend/app/flows/object_capabilities.py`; `templates/contas_a_pagar/ontology.yaml` |
| If they are present, do X | **Partly.** A `decision` node only compares a value with `equals`: there is no "present", "one of" or comparison of numbers. The extracted values are read with `object.read`, which the invoice flow runs after a person has confirmed them. | `backend/app/flows/definition.py` (`Condition`, `Decision`) |

Two more facts frame the rest:

- **One model per tenant.** `model_credentials` holds one row per tenant (provider `gemini` only, one `model`
  string). Every model call of the tenant uses it. Each call is recorded in `model_calls` with its purpose, model,
  tokens, time, case and run, but not the node that made it.
- **The model proposes, a person confirms.** `extraction.py` states it: "the model chooses no action". Every
  extracted value goes to a person before it counts.

## 2. Steps and the work inside them

A **node** of a flow is a step that leaves a trace a person would want to see: an action on a system, a rule's
decision, a person's task, a wait, or another flow. Each capability declares the verb and object of its office event
and the systems it touches (`catalog.py`): that is what the trail, the office's events and the actor network are made
of, and what a simulation and an approval act on.

The **work inside a step** (fetching the message, decoding a PDF, holding the text in memory, building the prompt,
checking that an excerpt is really in the page) is how a capability does its job. It stays in code and off the
canvas:

- a tenant's people read the drawing and the trail; "read the body into memory" means nothing to them;
- such work changes nothing and decides nothing, so a node for it would add events with no meaning and checks with
  nothing to check;
- the guarantees of a capability (content treated as data and never as instructions, evidence found in the original,
  no content in the logs) hold only if the reading and the use of what was read happen in the same place.

So the example becomes five steps: **classify**, **decide**, **extract**, **decide**, **act**. Reading the message
and its attachments is part of *classify* and of *extract*. A group of steps that recurs across templates (for
example, "Triagem de e-mail": classify, decide, extract) is a **subflow** (§7).

## 3. Model steps: classify, and read an entry before its case

### 3.1 Classify

A new capability, `entry.classify`, puts an entry in one class of a closed list the template declares.

- **The classes are declared in `ontology.yaml`**, as a named list with one description per class. The ontology
  already has closed lists (`range: choice` with `values`, after LinkML's enums, decision D-ON1); a top-level list
  with descriptions (LinkML's `enums` with `permissible_values`) lets an attribute and a classify step share it. The
  description is what the model is told each class means, as an attribute's description is for extraction.
- **The step names the list:** `params: {classes: message_intent}`. Its signature follows from it (the `derive`
  mechanism of the parametrized capabilities): input `entry`; outputs `class` (one of the list's values, or none),
  `excerpt` (the passage the class was read from) and `outcome` (`classified`, `doubt`, `unreadable`,
  `unavailable`, as extraction's outcomes).
- **An answer outside the list is a doubt**, never a new class. An excerpt not found in the original is a doubt, as
  in extraction.

Example:

```yaml
classify:
  type: connector.call
  title: Classificar a mensagem
  capability: entry.classify
  params: {classes: message_intent}
  inputs: {entry: inputs.entry}
  routes: {ok: by_intent, unknown: triage, denied: triage}
by_intent:
  type: decision
  title: Assunto da mensagem
  when:
    - {ref: classify.class, equals: invoice, then: extract}
    - {ref: classify.class, in: [complaint, cancellation], then: triage}
  otherwise: triage
```

### 3.2 Read an entry before its case

Today extraction reads what was filed in the case folder, so a flow must open a case and file the documents before it
can read them. Classifying, and deciding whether there is a case at all, has to happen before that.

- **The entry's material** (the message's text and its attachments) is fetched from the mailbox when the step runs,
  held in memory for the call, and not stored. What is stored is what is stored today: the result, its excerpts as
  evidence, and the model call.
- **`entry.extract`** reads the fields of a declared type from the entry's material, before any case exists. Its
  outputs are the type's attributes as flow values (each one possibly empty), not an object: an object needs its
  container, the case. A later `object.create` makes the object from those values once the case is open.
  `object.extract` stays as it is, for what was filed.
- **The attachment's digest** is recorded with each excerpt, so when the file is later filed in the case folder its
  evidence still points at the same bytes (the check extraction already does).

### 3.3 Content is data, also here

A message from outside is the most direct way to put instructions in front of the model. A classification is riskier
than an extraction, because its answer chooses a route. The rules extraction keeps apply unchanged (content between
source markers, told to the model as data; excerpts checked against the original; no content in the logs). Three
more limits are proper to classifying:

- the answer is one value of a closed list, or a doubt;
- a route chosen by a class can only lead where §5 allows a step without a person to lead;
- the model's own "confidence" is not trusted as a reason to skip a person: a doubt comes from the checks above, not
  from the model's opinion of itself.

## 4. Decisions: more than `equals`

A `decision` node only compares one value with `equals`. The example needs "if A, B and C are present". Four
operators and one way to combine them cover it:

| Operator | Meaning | Value types |
|---|---|---|
| `equals` | as today | scalars |
| `present: true` / `present: false` | the value exists (an extracted field was found) | any |
| `in: [...]` | one of a list | text, choice |
| `above` / `below` | greater or smaller than | number, money, date |
| `all: [conditions]` | every condition holds | (combines the others) |

The validator checks that an operator fits the type of the value it reads (an `above` on a text is a publication
problem), and that an `in` on a choice lists only that choice's values. The studio's inspector offers only the
operators that fit the value chosen.

```yaml
by_fields:
  type: decision
  title: Campos encontrados
  when:
    - all:
        - {ref: extract.supplier_tax_id, present: true}
        - {ref: extract.amount, present: true}
        - {ref: extract.due_on, present: true}
      then: register
  otherwise: review
```

## 5. Automation levels: when a step runs without a person

Direction from the product lead: a person is not always in the loop. The tenants should be able to automate actions
and whole flows; a person is needed only for the decisions that the template's author, or the tenant, considers
critical.

### 5.1 Where the person is today

- **A review is a drawn step.** `object.extract` writes its values as a `proposed` revision; a person's review task
  writes the `confirmed` one (`services/object_review.py`). Nothing in the code forces the review: the person is there
  because the author drew the task.
- **An approval is a rule.** A protected capability (an external effect such as sending a message) needs an
  `approval` task with an `approved` decision, or the flow cannot be published (`effect_without_approval`,
  `flows/validator.py`). The template's policies can ask for more (two distinct people above `large_amount`).

### 5.2 Proposal: a review that can step aside

A review task gets an **automation level**, chosen by the author:

| Level | The person sees the task |
|---|---|
| `always` | every time (today's behaviour, the default) |
| `on_doubt` | only when the step before it ended with a doubt: a field not found, an excerpt not found in the original, a class outside the list, `unreadable` |
| `never` | never; a doubt follows the step's doubt route instead |

When a review steps aside, its decision is taken by the rule, not by a person, and it is recorded as such:

- the revision's basis is `accepted` (by the rule), not `confirmed` (by a person), so the object's history, the trail
  and the evidence pane never present an automatic acceptance as a person's;
- the trail names the level and who set it, as for any other setting;
- the office's panel counts, per step, how many were accepted by the rule, how many went to a person, and how many
  accepted values a person later corrected: the number that tells the tenant whether the level is right.

### 5.3 Who chooses

The Andar 42 team builds and installs templates; a tenant only renames words and sets parameters (decision D-WB1).
The automation level follows that line:

- the **author** sets each review's level and whether the tenant may change it (`tenant_may_change`), and down to
  which level;
- the **tenant's administrator** changes it among the levels the author allowed, in the project's settings, recorded
  in the audit trail;
- a level is a parameter of the installation, never a change of the flow's structure: the published version is the
  same for every tenant.

### 5.4 What stays with a person

Protected effects keep their approval: the publication rule does not change. To automate them as well, the
template's policies can let a **rule approve** below a limit the tenant sets (for example, pay without a person below
an amount; the policies already express "above `large_amount`, two people"). The rule's approval is recorded as the
rule's, with the limit it applied. Whether a protected effect may ever run without a person or a rule approving it is
open (D-2, §8).

## 6. A model per step

Direction from the product lead: whoever builds a flow chooses, for each step that uses a model, which of the
registered models it uses, to balance cost and quality (a cheap model to classify, a stronger one to read an
invoice).

### 6.1 The constraint

A template is shared by several tenants, and the keys are each tenant's own: there is no platform key
(`services/model_calls.py`). A template therefore cannot name "the tenant's model X": a tenant may not have it, and
the template's author does not see the tenant's keys.

### 6.2 Proposal: profiles in the template, models in the tenant

- **The tenant registers several models.** The "Modelo de IA" tab becomes a list: provider, model, key, state, one
  of them the default. Today it holds one Gemini key and one model (`model_credentials`, one row per tenant,
  `MODEL_PROVIDERS = ("gemini",)`). Adding other providers is a separate piece of work: each is a connector
  (`connectors/model.py`) and a new value of `MODEL_PROVIDERS`.
- **The template declares model profiles** in `template.yaml`, each with a name in the template's words and what it
  is for:

  ```yaml
  model_profiles:
    quick: {description: "Classificar mensagens: rápido e barato"}
    careful: {description: "Ler notas fiscais: mais preciso"}
  ```

- **Each model step names a profile:** `model: careful` on an `entry.classify`, `entry.extract` or `object.extract`
  node. A step without one uses the tenant's default model. The validator refuses a profile the template does not
  declare.
- **The installation maps each profile to one of the tenant's registered models.** The operator sets the mapping
  when installing; the tenant's administrator may change it later, among their registered models, recorded in the
  audit trail. A profile not mapped uses the default model.
- **The studio** shows the profile in the step's inspector; a simulation in the sandbox tenant runs with the
  sandbox's mapping, so the author can try a profile on two models before publishing.

The alternative, a step naming a concrete model (`gemini-2.5-flash`), is simpler but ties every template to one
provider and one model name: a tenant without that model cannot install it, and a retired model forces a new version
of every template that names it.

### 6.3 When the mapped model fails

As today: the step ends `unavailable` and the flow takes its manual path (H11); the credential turns `failing` with
its reason. A failing model is not silently replaced by another, which could cost more or read worse than what the
tenant chose. A declared fallback per profile is possible later if offices ask for it.

### 6.4 Cost per step

`model_calls` records the purpose, model, tokens, case and run of every call, but not the step. Adding the flow and
the node lets the office's panel show tokens, and with a price per model the cost, per step and per profile: the
number that tells the author and the tenant whether a profile's model is worth its price.

## 7. Shared subflows

### 7.1 Today

A `subflow` node runs another flow in place: `flow` and `version` name it, `inputs` and `routes` connect it
(`flows/definition.py`). The flow it names is one of the same template's flows (`version_catalog` in
`services/template_store.py`) or one the same project published (`project_catalog` in `flows/registry.py`). At
compile time its nodes are inlined, prefixed with the node's key and `__`. A group of steps cannot be shared across
templates: each template copies it by hand.

### 7.2 Proposal: libraries, copied when a template is published

- **A library** is a template kind the Andar 42 team builds in the studio: flows only, with the declarations they
  read (choice lists, types, model profiles). It is versioned, checked and published like a template, and never
  installed on its own.
- **A template uses a library's flow** by name and version:

  ```yaml
  triage:
    type: subflow
    title: Triagem de e-mail
    library: email_triage
    flow: triage
    version: 1
    inputs: {entry: inputs.entry}
    routes: {invoice: extract, other: set_aside, doubt: review}
  ```

- **When the template is published, the library's flow is copied into its bundle**, at the version named. The
  published version stays self-contained and frozen (its digest covers what runs); installing it needs nothing else;
  a new version of the library reaches a template only through a new version of the template, which the comparison
  shows like any other change.
- **The declarations a library's flow reads must be in the template**, or be copied with it: the check at
  publication says which one is missing ("the subflow `triage` reads the list `message_intent`").
- **The studio** offers the libraries' flows in the palette; one is drawn as a single step, and opens read-only.

The alternative, a reference resolved when the flow runs (one change of the library reaches every office at once), is
rejected: it would change what a running office does without a new version, without simulation and without the
comparison, against the rule that a published version is frozen.

## 8. Decisions

| # | Decision | Status |
|---|---|---|
| D-1 | A person is in the loop only where the author, or the tenant within what the author allows, says so (§5). | Decided by the product lead |
| D-2 | Whether a protected effect (sending, paying) may run with neither a person nor a rule approving it. Recommendation: no; a rule set by the tenant may approve below a limit (§5.4). | Decided by the product lead (2026-12-24) |
| D-3 | Model profiles in the template, mapped to the tenant's registered models at installation (§6.2), rather than steps naming a concrete model. | Decided by the product lead (2026-12-24) |
| D-4 | Whether the tenant may change a step's model profile mapping without the Andar 42 team. Recommendation: yes, as a parameter, recorded in the trail. | Decided by the product lead (2026-12-24) |
| D-5 | Shared subflows are copied into a template when it is published, not resolved when the flow runs (§7.2). | Decided by the product lead (2026-12-24) |
| D-6 | The model's self-reported confidence is not a reason to skip a person; a doubt comes from the checks (§3.3). | Decided by the product lead (2026-12-24) |
| D-7 | Which providers besides Gemini, and in which order. | Open; outside this roadmap's phases |

## 9. Phases

Each phase is usable on its own; the order follows what the example needs first.

1. **Decision operators** (§4): `present`, `in`, `above`, `below`, `all`; the validator's type checks; the
   inspector's fields. Small, and needed by every other phase.
2. **Read an entry before its case** (§3.2): `entry.extract` on the entry's material, held in memory; evidence with
   the attachment's digest.
3. **Classify** (§3.1, §3.3): choice lists with descriptions in `ontology.yaml`; `entry.classify`; its simulation in
   the sandbox.
4. **Automation levels** (§5): the level on review tasks, the `accepted` basis, the parameter and its page, the
   panel's counts. Then, after D-2, rule approval of protected effects.
5. **Model profiles** (§6): several registered models per tenant, profiles in `template.yaml`, the mapping at
   installation, the step and flow on `model_calls`, cost per step on the panel.
6. **Libraries** (§7): the library kind, the `library` subflow, the copy at publication, the palette.

## 10. As built

Built on 2026-12-24, phases 1 to 6, with D-2 to D-6 as recommended. Departures from §3 to §7 are marked
**Departure**.

- **MS1, decision operators.** `Comparison` and `Condition` in `backend/app/flows/definition.py` (`equals`, `in`,
  `above`, `below`, `present`, and `all` of 2 to 10 comparisons); `holds` in `backend/app/flows/comparisons.py`. The
  validator checks each operator against the type of the value read (`above`/`below` only on number, money and date;
  a reference only with `present`), and a decision is exhaustive only through `equals`/`in` on one value. A
  definition without the new operators dumps as before, so published digests do not change. Studio:
  `frontend/src/platform/builder/DecisionFields.tsx` and `conditions.ts`.
- **MS2, read an entry before its case.** `entry.extract` (`object_capabilities.py`, `EntryExtractAction` in
  `services/object_actions.py`, `extract_entry` in `services/extraction.py`): the entry's message and attachments,
  read in memory; the extraction and its evidence belong to the entry (`extractions.entry_id`, migration
  `c5e7a9b1d3f4`).
- **MS3, classify.** Choice lists in `ontology.yaml` (`choices`, each value with what it means); `entry.classify`
  and `services/classification.py`. A class outside the list, or an excerpt not found in the original, is a doubt
  (D-6). The studio's ontology form edits the lists. A simulation in the sandbox runs the step like any other: no
  specific work was needed.
- **MS4, automation levels.** `automation` on a human task (`Automation` in `definition.py`, rules in
  `flows/automation.py`); a decision by rule (`flow_tasks.decided_by_rule`, the revision basis `accepted`, migration
  `d6f8b0c2e4a5`); the tenant's level per task in `settings.automation_levels` (`services/automation_levels.py`,
  `GET/PUT /api/v1/projects/{id}/automation`). D-2: a rule approves a protected effect only under a condition, never
  refuses one alone, and the receipt says `approved_by_rule`. **Departure:** the counts (decided by the rule, by a
  person, corrected later) are on the project's settings page (`AutomationSection.tsx`), not on the office's panel.
- **MS5, model profiles.** Several models under the tenant's key, one the default (`model_credentials.is_default`,
  migration `e7a9c1d3f5b6`; `POST/DELETE /api/v1/model-credential/models`); `model_profiles` in `template.yaml` and
  `model:` on a model step (`ConnectorCall.model`); the project's mapping in `settings.model_profiles`
  (`services/model_profiles.py`, `GET/PUT /api/v1/projects/{id}/model-profiles`, audited as
  `project.model_profile_set`). Every model call records its flow, node and profile; the project page sums the tokens
  per step for 30 days. A profile mapped to a model the tenant no longer has is `not_configured`, never another
  model; a model a profile uses cannot be removed. **Departures:** the installation does not map the profiles: they
  start on the default model and the tenant's administrator maps them (D-4); there is no price per model yet, so
  the project page shows tokens, not cost. The sandbox tenant maps its projects like any tenant.
- **MS6, libraries.** `kind: library` in `template.yaml` (never installed: `installation.published` refuses it);
  `library:` on a subflow, whose `version` then names the library's published version. Saving a draft's flow copies
  the library's flow into `libraries/<library>/<version>/<flow>.yaml` and drops the copies no flow calls; publishing
  copies again and freezes them (`with_libraries` in `services/template_store.py`). The catalog holds a copy as
  `<library>/<flow>`; the check validates it against the calling template's own declarations, and the runtime
  catalog reads the copies of every version the project installed (`project_catalog`). The palette lists the
  public libraries' flows: a private template describes one tenant's work, so it is neither offered nor copied.
  **Departures:** a library's flow calls no subflow (checked); the studio does not open
  a library's flow read-only: it is drawn and edited as one step, and the draft API refuses a write to a copy.
- **Tests.** `tests/test_flow_definition.py`, `test_flow_validator.py`, `test_flow_compiler.py` (operators);
  `test_extraction.py`, `test_object_actions.py` (MS2); `test_classification.py` (MS3); `test_automation.py` (MS4,
  with two runs of the "Contas a pagar" office); `test_model_profiles.py` (MS5, with an invoice read by its mapped
  model); `test_libraries.py` (MS6). Frontend: `conditions.test.ts`, `AutomationFields.test.tsx`,
  `NodeInspector.test.tsx`, the ontology form in `parts.test.tsx`, and the projects and AI model sections of
  `admin.test.tsx`.
