# Roadmap: The Visual Flow Builder for Platform Operators, and Tenant Labels

**Date:** 2026-12-22
**Status:** WB0 to WB6 built on 2026-12-22 (see Progress). D-WB1 decided on 2026-12-22; D-WB2 decided on 2026-12-22 by engineering (no forms library, see WB2); the other defaults in §4 were built as written and wait for the product lead's confirmation.
**Related:** [ontology lego pieces roadmap](../FINISHED_ROADMAPS/ROADMAP_ONTOLOGY_LEGO_PIECES_2026-12-22.md) (object types, typed
references, generic capabilities, policies and plans: what this builder edits; WB1 needs its ON3), [flow
layer](../FLOW_LAYER_2026-12-21.md) (definitions, publication rules, versions, simulation, office events),
[project document v2.0](../Andar-42-Projeto-v2-0_2026-12-21.md) (§Editor, formulários e escritório: React Flow
adopted, Workflow Builder as reference only, layout kept apart from the definition; §Da edição à execução de um
fluxo), [office actor network roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md) (desks,
agents, the `where` of each node).
**Effort:** 9 to 11 weeks for one frontend and one backend engineer. Indicative.

## Summary

Today a new company's work reaches Andar 42 only through a developer: a template is a folder in the repository
(`templates/juridico_oficios/`), registered in a dict in code (`services/templates.py`), and its flows are YAML files
published into a project by a tenant administrator's API call. The only flow screen is read-only: it draws a run's
path on React Flow (`panel/FlowPage.tsx`).

Two things are asked:

1. **Platform operators** (Kognita's own staff, not a tenant's administrators) build the workflows of companies other
   than the founder customer **on screen**: drag nodes, connect their outcomes, configure each step, simulate, and
   publish a template version, and **install it in the company's tenant themselves**: the platform's customers are
   not technical, so installing and upgrading is a service of the Andar 42 team, not a task of the tenant.
2. **Tenants personalize the words** the product shows, so that the screens speak their reality: "notificação"
   instead of "ofício", "Financeiro" instead of "Controladoria", "Aprovar pagamento" instead of "Aprovar envio".
   They change words, never structure.

There is a prerequisite between the two: **a template's words are not all in the template yet**. The UI catalog
(`frontend/src/i18n/panel.*.json`) still holds 36 template-specific labels (`panel.capability.*` for the 19 ofícios
capabilities, `panel.function.*` for its functions, `panel.decision.*` for its decisions), and some screens are
ofícios screens (the draft and sends panels). A template built on screen would show those words, or none. WB5 moves
them into the template, and WB6 lets the tenant override them.

**Objective.** A platform operator builds, simulates, publishes and installs a template for a new company without a
developer; the company's administrator sees what was installed and renames its words; the founder customer's
template, rebuilt in the editor, publishes the same definitions it has today.

- **WB0:** templates become data: versioned, platform-scoped, public or private to one tenant (about 1.5 weeks).
- **WB1:** the builder's API: drafts, the palette's catalog, validation on every change, layout apart (about 1 week).
- **WB2:** the canvas: drag, connect, configure, with the publication rules drawn on it (about 2.5 weeks).
- **WB3:** the rest of a template: object types, policies, plan, office and words, as forms (about 1.5 weeks).
- **WB4:** simulate, compare, publish and install (about 1.5 weeks).
- **WB5:** template words out of the UI catalog (about 1 week).
- **WB6:** tenant labels: "Nomes e rótulos" (about 1.5 weeks).

WB5 and WB6 do not depend on the canvas and can be done first, if tenant labels are wanted sooner (§3, Order).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| Templates | One folder per template on disk: `template.yaml`, `flows/*.yaml`, `office.yaml`, `vocabulary.yaml`, `samples/`. Registered in the `TEMPLATES` dict. A project records `template_key` and `template_version`. | `services/templates.py`, `templates/juridico_oficios/`, `models/workspace.py` (`Project`) |
| Installing | Creating a project from a template (`POST /api/v1/projects`, `settings_write`) publishes the template's flows into it. | `api/projects.py` |
| Publishing a flow | `POST /api/v1/projects/{id}/flows`, `tenant_admin_write`. Validator rules answer 422 with rule, node and reason. Versions are immutable; a run keeps its version. | `api/flows.py`, `flows/validator.py` |
| Simulation | A run with `simulation: true` uses recording connectors: nothing is called, timers are due at once, the effects list what it would have done. | `flows/effects.py` (`RecordingConnector`), `services/flow_runtime.py` |
| Flow view | Read-only React Flow (`@xyflow/react` 13.1.0) with a layered layout and the run's path highlighted. Graph from `GET /api/v1/flow-versions/{id}/graph`. | `panel/FlowPage.tsx`, `panel/flowLayout.ts` |
| Platform operators | A platform role apart from tenants: list and create tenants, change their status, grant operators, read platform events. Guards `platform_operator` and `operator_write`. A platform page in the frontend. | `api/platform.py`, `platform/PlatformPage.tsx` |
| Words of a template | `vocabulary.yaml`: terms with their article per locale, the term of each source, per node its term, `where` and phrase, per decision its phrase. Resolved when read, so a change applies to past events. | `templates/juridico_oficios/vocabulary.yaml`, `services/office_events.py` |
| Words in the UI catalog | 36 template-specific keys in `panel.*.json` (capabilities, functions, decisions), and ofícios wording in the draft, sends and deadlines screens. | `frontend/src/i18n/panel.pt-BR.json`, `panel.en-US.json` |
| Renaming by the tenant | Desks only: `PUT /api/v1/projects/{id}/desks/{key}`, stored in the project's settings under `desk_names`, over the template's titles. A settings panel. | `services/desks.py`, `admin/DesksPanel.tsx` |

So the pieces to run, validate, simulate and draw a flow exist. What is missing: templates as data a person can
edit, an editor, a path from a platform operator's work to a tenant's project, and a single place for every word a
tenant may change.

## 2. Principles

- **Who builds, who installs, who renames.** Platform operators build and publish templates, and install and upgrade
  them in a tenant's projects (D-WB1). The tenant administrator (and the gestor de configuração) see every
  installation and upgrade, rename words and set policy parameters. Nobody in a tenant edits structure.
- **An operator in a tenant writes structure, never reads work.** Installing and upgrading write the project, its
  flow versions and the template's defaults, in that tenant, under its row-level security, as the operator (never
  as a tenant member). They read no case, entry, task, document or message, and each one is recorded in the
  platform's events and in the tenant's own trail, where its administrators see it.
- **The server is the editor's judge.** Every change the canvas makes is validated by the same validator that
  refuses a publication; the canvas only draws its answer. There is no client-side rule that the server lacks, and
  no definition the canvas can save that the YAML loader would refuse.
- **One definition, two views.** The YAML is the definition; the canvas is a view of it. Both edit the same draft,
  and switching between them loses nothing but YAML comments (§4, D-WB4). Positions live in a separate layout: moving
  a node never changes the process (project document, §Editor).
- **The palette is the catalog.** Node types, capabilities, functions, subflows and object types shown in the
  palette come from the server's catalog for that template; a capability the platform does not register cannot be
  dragged. New capabilities still come from code review.
- **Published means immutable.** A template version, like a flow version, never changes. Projects pin the version
  they installed; upgrading publishes new flow versions in the project, and runs in progress finish on theirs (H14).
- **A tenant's words are data, shown as text.** A label is plain text, length-limited, never HTML, rendered escaped.
  A missing label falls back to the template's, then to the platform's.
- **Accessible editing.** Every canvas action has a keyboard path and a list view (as `FlowPage` has its timeline):
  adding a node, connecting an outcome, opening a node's form.
- **Still between views.** The editor's toolbar, the side panels and the selection stay in place when the operator
  switches canvas, YAML and list views; the previous drawing stays until the next one is ready.
- **Bright and plain.** The editor follows the product's light, colourful style and its SVG icons; node types are
  told apart by icon and shape as well as colour.

## 3. Phases

### WB0. Templates become data

1. **Tables** (migration). Platform-scoped, not tenant rows:
   - `templates`: `key`, `name`, `visibility` (`public` or `private`), `created_by`, `created_at`.
   - `template_versions`: `template_key`, `version`, `status` (`draft` or `published`), `bundle` (JSON: the parsed
     `template.yaml`, `ontology.yaml`, `policies.yaml`, `plan.yaml`, `office.yaml`, `vocabulary.yaml`, each flow
     definition, and the samples), `layout` (positions per flow, kept apart), `published_by`, `published_at`. A
     published version cannot be updated or deleted by the application role.
   - `templates.for_tenant_id`: the tenant a private template was built for, the only one it can be installed in.
   Row-level security: a tenant session reads only the versions installed in its own projects; only the platform
   operator role writes.
   Check: a tenant session cannot read another tenant's private template; an update of a published version is
   refused by the database.

2. **Disk is the seed.** `scripts/seed_templates.py` loads each folder of `templates/` as a published version if that
   version is not there yet. The founder customer's template stays in the repository as the reference and the test
   fixture. `services/templates.py` reads versions from the table, with the same functions (`template_settings`,
   `template_flows`, `template_office`), so callers do not change.
   Check: after seeding, the founder customer's project resolves the same settings, flows, office and vocabulary as
   before; the existing template tests pass unchanged.

3. **Bundle validation.** Publishing a version runs every check that today runs on files: each flow through the
   validator against the bundle's catalog, the vocabulary rule, the ontology loader (ON0), policies (ON4) and the plan
   (ON5). A version with any problem stays a draft.
   Check: a bundle whose vocabulary names a missing node is refused with rule `vocabulary`, as a project publication is
   today.

4. **Platform API** (`api/templates_admin.py`, guards `platform_operator` and `operator_write`, rate-limited, audited
   in `platform_events`): list templates and versions, create a template, start a draft from a version, publish a
   draft, set visibility and the tenant a private template is for. Paginated lists.
   Check: a tenant administrator gets 403 on every route; each write leaves a platform event with who and what.

### WB1. The builder's API

1. **Drafts with optimistic locking.** `GET/PUT /api/v1/platform/templates/{key}/drafts/{version}` reads and replaces
   one part of the draft (a flow, the office, the words, ...), with the draft's revision number in `If-Match`. A stale
   revision answers 409 with the current one, so two operators never overwrite each other silently.
   Check: two saves from the same base: the second gets 409.

2. **Validation on every change.** `POST .../drafts/{version}/validate` answers the publication problems of the whole
   draft (rule, node, reason), in under 300 ms for a flow of 60 nodes, so the canvas can call it after each edit.
   Check: the timing on the founder customer's two flows, measured in a unit test with a generous margin.

3. **The palette's catalog.** `GET .../drafts/{version}/catalog` returns, for the bundle: node types with their
   fields and outcomes; each capability with its inputs, outputs, `protected`, parameter (ON3) and its words; native
   functions; the published flows usable as subflows; the declared object types; the functions (roles) the flows
   use. Everything the inspector needs to build a form comes from here as JSON Schema.
   Check: the catalog lists `object.create` with an `object_type` parameter whose choices are the bundle's types.

4. **Layout apart.** `PUT .../drafts/{version}/layout/{flow}` stores positions only. Changing it never changes the
   draft's revision or its validation.
   Check: moving every node leaves the bundle's digest unchanged.

### WB2. The canvas

1. **The editor page** (`platform/builder/FlowEditor.tsx`), on React Flow, reached from the platform page: template,
   version, flow. Three views of the same draft, with the toolbar still between them: **canvas**, **list** (the nodes
   in order, each with its outcomes, for keyboard and screen reader users) and **YAML** (the definition as text,
   edited with syntax highlighting, validated on save).
   Check: an edit in one view shows in the others; switching views does not move the toolbar or the side panels.

2. **Palette and nodes.** One card per node type (`human.task`, `decision`, `wait.timer`, `connector.call`,
   `subflow`, `native.step`, `conclusion`), each with its SVG icon and shape. A `connector.call` is dragged from the
   capability it calls, grouped by system (Gmail, Drive, Sheets, Docs, the model, Andar 42), with its words.
   Check: dropping `mail.send_approved` creates a `connector.call` node with that capability and its three outcome
   handles.

3. **Typed outcome handles.** Each node shows one handle per way it leaves: a task's decisions, a decision's
   conditions and `otherwise`, a connector's `ok`, `unknown` and `denied`, a subflow's outcomes, `next`, and
   `on_limit` when `max_visits` is set. A connection is a route; a handle without a route is drawn open.
   Check: a `human.task` with decisions `approved` and `returned` shows two handles; connecting `returned` back to an
   earlier node draws the cycle and, until `max_visits` is set, the `loop_without_limit` mark.

4. **The inspector.** Selecting a node opens its form, generated from the catalog's JSON Schema with the library D-WB2
   chooses: role and decisions of a task, its `bind` and `separate_from`; capability inputs as references picked from
   the values set before this node on every path (the validator's own reach analysis, served by WB1); `due`,
   `duration` and `owner`; the node's desk and its words (`term`, `where`, `phrase` in each locale).
   Check: the reference picker for a node offers only values set on every path to it, with their types (ON2).

5. **Problems on the canvas.** After each edit, the draft is validated (WB1 step 2) and each problem is drawn on its
   node (icon, colour and text), with a list of all problems that selects the node when clicked. Publication is
   offered only when the list is empty.
   Check: deleting the approval task of a protected send marks the send with `effect_without_approval` and disables
   publication.

6. **Comfort.** Undo and redo for the session; automatic layout from the existing layered layout
   (`flowLayout.ts`), applied on request, never on its own; copy and paste of nodes within a flow; zoom to a problem.
   Check: undo after a delete restores the node, its routes and its position.

### WB3. The rest of a template, as forms

The graph is the flow; the rest of a template is better edited as forms and tables, on the same page's side tabs.

1. **Object types and links** (ON0): a table of types, each with its attributes (name, range, required), states and
   identifier; links with source, target and cardinality. The JSON Schema preview of each type is shown beside it.
2. **Policies and their parameters** (ON4): one card per policy, with its `on`, `when`, `requires` or `forbids`, built
   from closed choices, never free text.
3. **Plan** (ON5): triggers (on what, start which flow) and milestones.
4. **The office** (`office.yaml`): the desks on a grid, their titles, their agents (rules or model) and which nodes
   each holds, by dragging nodes from a list onto a desk. A node held by no desk is listed.
5. **Words** (`vocabulary.yaml`): every term, source, node phrase and decision phrase, per locale, with the missing
   ones listed first, and a sample sentence as each event would read it.
6. **Samples**: the synthetic inputs a simulation starts from (WB4).

Check: rebuilding the founder customer's template from an empty draft through these forms and the canvas produces a
bundle whose flows, office and words equal the seeded version (compared after parsing, not as text).

### WB4. Simulate, compare, publish, install

1. **Simulation in a sandbox.** A platform-owned **sandbox tenant**, never a customer's, holds a project per draft
   under test. `POST .../drafts/{version}/simulate` installs the draft there and starts a simulated run from a chosen
   sample. The operator decides its tasks in the sandbox; the canvas draws the run's path as `FlowPage` does.
   Check: a simulation calls no connector (the recording connector's effect rows are the record) and leaves nothing
   in any customer tenant.

2. **Compare versions.** A structural difference between two versions of a flow, drawn on the canvas: nodes added,
   removed or changed, routes changed, words changed. Also as a list.
   Check: the difference between the founder customer's version 1 and a copy with one route changed shows exactly
   that route.

3. **Publish.** Publishing freezes the draft as a version (WB0 step 3). The version's notes say what changed, written
   by the operator.

4. **Install and upgrade, by the operator** (D-WB1). From the platform page, on a tenant:
   `POST /api/v1/platform/tenants/{tenant_id}/projects` installs a published version as a new project, and
   `POST .../projects/{project_id}/upgrade` moves a project to a newer version (guard `operator_write`, rate-limited,
   CSRF-protected). The server opens a transaction bound to that tenant, writes the project, its flow versions and the
   template's defaults, and nothing else: no route of this API reads the tenant's work. A private template installs
   only in the tenant it was built for. Upgrading publishes the new flow versions into the project; runs in progress
   finish on theirs. A version whose changes need a connection or slot the project lacks is installed but **not
   active**, with the missing pieces listed for the operator and the tenant (rule `missing_connection`).
   Check: an operator installs in tenant A; a tenant B session sees nothing of it; an upgrade during a waiting run: the
   run ends on its version, a new run starts on the new one.

5. **Reversible.** An upgrade can be undone by the operator: the previous version's flows are published again as the
   project's newest versions, so new runs follow them and runs started in between finish on theirs. An installation
   with no run yet can be withdrawn (the project archived, never deleted).
   Check: upgrade then undo: a new run follows the previous version's path; the trail shows both steps.

6. **Visible to the tenant.** Each install, upgrade and undo is written in the platform's events and in the tenant's
   trail, with the operator as actor ("Equipe Andar 42 · nome"), the versions and the operator's notes. The tenant's
   administrators get a notice in the product, and the projects page shows each project's version and its history,
   read-only. Tenant administrators no longer create projects from templates nor publish flows
   (`POST /api/v1/projects` from a template and `POST /api/v1/projects/{id}/flows` move to the platform API); they
   keep carteiras, members, grants, words and policy parameters.
   Check: a tenant administrator sees the upgrade in the trail with the operator's name and notes; the retired tenant
   routes answer 403 to a tenant administrator.

### WB5. Template words out of the UI catalog

1. **One source for template words.** The 36 template-specific keys of `panel.*.json` move into the template's
   vocabulary: capability labels (`panel.capability.*`) become the capability's words in the catalog (platform
   defaults) with the template's override; functions (`panel.function.*`) and decisions (`panel.decision.*`) become
   `vocabulary.yaml` entries. The API returns resolved labels with the data (a task carries its function's and
   decisions' words), as events already do.
   Check: `panel.*.json` has no `capability`, `function` or `decision` key left; the founder customer's screens show
   the same words as before (snapshot of the task list, the queue and the case page).

2. **Screens by type, not by template.** The draft panel, the sends panel and the deadlines panel read their titles
   and field names from the object types and the vocabulary instead of fixed "Minuta", "Envio", "Prazo" strings
   where those are the template's nouns. Platform words that are not business nouns ("Salvar", "Histórico") stay in
   the catalog.
   Check: the platform-words test of the ontology roadmap (ON3 step 5) gets a frontend twin over `frontend/src`,
   with its own shrinking allowlist.

3. **Every surface reads the same resolver.** The panel, the office, events, reports and digests, and the MCP
   tools' answers take template words from one resolver (`services/labels.py`), so WB6's overrides reach all of them.
   Check: a test lists the surfaces that build sentences and fails when one reads `vocabulary.yaml` directly.

### WB6. Tenant labels: "Nomes e rótulos"

1. **What a tenant may rename**, per project: the template's **terms** (the business nouns, with the forms each
   needs: with its article, bare for places, plural where a screen lists them), **function** names, **desk** names
   (today's `desk_names`, folded in), **decision** labels, **state** and **milestone** labels, and the **project's
   display name**. Never keys, never structure, never platform words.
   Check: the label catalog for a project lists exactly those keys, each with the template's default and the forms it
   needs.

2. **Storage and API.** Overrides in the project's settings under `labels` (`{key: {locale: {form: text}}}`),
   `desk_names` migrated into it. `GET/PUT /api/v1/projects/{id}/labels`, guard `settings_write` (tenant
   administrators and the gestor de configuração), rate-limited, CSRF-protected, audited with old and new text.
   Validation: plain text, 1 to 60 characters, no control characters, the article form must start with an article
   of the locale. Rendered escaped everywhere.
   Check: a label with markup is stored as text and shown as text; a member without `settings_write` gets 403; the
   trail shows who changed "ofício" to "notificação".

3. **The resolver applies overrides** (WB5 step 3): tenant override, then template, then platform default, per
   locale; a locale without an override falls back to the template's word in that locale, never to another locale's
   override.
   Check: renaming "o ofício" to "a notificação" in pt-BR changes the events, the panel and the MCP answers in pt-BR,
   and nothing in en-US.

4. **The settings panel** (`admin/LabelsPanel.tsx`, beside the desks panel it replaces): grouped by kind, each with
   the template's word, the tenant's, a reset, and a live preview of two real sentences ("Ana aprovou a notificação",
   "Financeiro · 3 tarefas"). Saving applies at once to new reads; past events read with the new words, as they do
   today with the template's.
   Check: keyboard-only editing and reset work; the preview updates on typing without saving.

### Order

Two tracks:

- **Labels track: WB5 then WB6.** Independent of the ontology roadmap and of the canvas; it only needs the founder
  customer's template. It can start now if tenants should rename words before the builder exists. ON0's object types
  later add state and type labels to WB6's catalog.
- **Builder track: WB0, WB1, WB2, WB3, WB4.** WB0 can start now. WB1 step 3 (the catalog with parametrized
  capabilities and object types) needs the ontology roadmap's ON3; WB3's object types, policies and plan forms need
  ON0, ON4 and ON5. WB2 can be built against the founder customer's flows while ON3 is in progress.

The exit test of the builder track is WB3's check (the founder customer's template rebuilt on screen equals the seeded
one) plus the ontology roadmap's ON7 template, built in the editor instead of by hand.

## 4. Decisions

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-WB1 | Who puts a template in a tenant's project. | **Decided 2026-12-22: the platform operator** (the Andar 42 team) installs, upgrades and undoes, because the platform's customers are not technical. The operator acts as itself, not as a tenant member; writes only structure; is recorded in the platform's events and the tenant's trail; and every upgrade can be undone (WB4 steps 4 to 6). Tenant administrators no longer install or publish. | WB0, WB4 | Product |
| D-WB2 | The forms library of the inspector and the review forms. | [react-jsonschema-form](https://github.com/rjsf-team/react-jsonschema-form) · Apache 2.0, more widely used, with our own widgets for references and evidence. The project document left this open with [JSON Forms](https://github.com/eclipsesource/jsonforms) · MIT; decide in a one-day trial on the deadline review form, as it proposed. Shared with ON3 step 4. **Decided 2026-12-22: no library.** The forms are built from the palette's schemas, closed choices and reach (WB2 in Progress). | WB2 | Engineering |
| D-WB3 | Visibility of a template built for one company. | `private`, installable only in that tenant. Making it public is an explicit operator action, since it may describe the company's process. | WB0 | Product |
| D-WB4 | YAML comments after a canvas edit. | Lost: the canvas rewrites the YAML from the definition. Notes about a node go into a `note` field the definition keeps, shown on the canvas. | WB2 | Engineering |
| D-WB5 | Automatic layout library. | The existing layered layout (`flowLayout.ts`), improved as needed. [dagre](https://github.com/dagrejs/dagre) · MIT if crossings become a problem; elkjs is EPL-2.0 and heavier. | WB2 | Engineering |
| D-WB6 | Whether tenants may rename platform areas ("Painel", "Escritório"). | No: they are the product's names, shared by the documentation and support. Only the template's words and the project name. | WB6 | Product |
| D-WB7 | Templates edited by developers on disk after WB0. | Disk stays the source for the founder customer's reference template and the test fixtures; a disk change seeds a new version, never overwrites one. Templates built on screen live only in the database and are exported as a folder on request, for review and backup. | WB0 | Engineering |
| D-WB8 | Where the sandbox tenant lives. | In each environment's own database, flagged `sandbox`, excluded from billing, reports and the platform's tenant lists by default. | WB4 | Engineering |

## 5. Out of scope and risks

- **Out of scope.**
  - **Tenants editing flows.** Even a small change (a decision renamed into a new route) is structure: it goes to a
    platform operator. A tenant administrator's editor is a later question, after the operators' editor has been
    used on real templates.
  - **New capabilities from the screen.** A connector and its capabilities are code, reviewed for their touches,
    effects and lookups. The builder only uses what the catalog offers.
  - **Real-time co-editing.** Optimistic locking with 409 is enough for a small operator team.
  - **A marketplace of templates.** Visibility is public or private per tenant; no listing, pricing or rating.
- **Risks.**
  - **Two sources for one template.** A template on disk and its database copy could drift. D-WB7 makes the
    direction one-way (disk seeds, never overwrites), and a CI check compares the seeded version with the folder.
  - **The canvas hides a rule.** If the canvas ever allowed a save the validator refuses, operators would learn to
    distrust it. Every save goes through the server; the canvas has no rule of its own.
  - **Renamed words in tests and support.** A tenant's "notificação" must not confuse support reading a trail. The
    trail and the platform's views show the key and the template's word beside the tenant's label.
  - **Wrong article or gender.** pt-BR sentences need the article to agree ("a notificação", "o ofício"). The label
    form asks for the article form explicitly and the preview shows real sentences before saving.
  - **An operator's write in the wrong tenant.** The install and upgrade routes take the tenant from the path and
    bind the transaction to it; the operator picks it from the platform's tenant list and confirms its name before
    applying. Each write is undoable (WB4 step 5) and visible to the tenant (WB4 step 6).
  - **Sandbox leaking into a customer's data.** The sandbox tenant is a tenant like any other under row-level
    security; simulations run only with recording connectors, and its projects have no connection.

## Progress

All phases built on 2026-12-22. Each entry says what was built, where, and how it differs from the phase's text;
the test files named are the phase's check. Migrations: `a3c5e7f9b1d2` (templates as data) and `b4d6f8a0c2e3` (desk
names into labels). After them, `python scripts/seed_templates.py` publishes the repository's templates.

- **WB0.** Migration `a3c5e7f9b1d2`: `templates` and `template_versions` under forced row-level security (a platform
  operator's transaction writes; a tenant's reads only the versions its projects installed), a trigger that refuses
  the update or deletion of a published version, and `template_bundle(key, version)` for the runtime.
  `models/templates.py`, `services/template_store.py` (seed, check, writes), `api/templates_admin.py`,
  `scripts/seed_templates.py` (`--check`, `--record`) and `templates/digests.json`, which locks each published
  version's files. `services/templates.py` keeps its functions and reads the stored versions. Differences: the bundle
  holds each file's **text** (YAML), parsed when read, so a version is exactly the folder it came
  from; a version may also be a **snapshot** (a draft frozen at one revision, for the sandbox, WB4 step 1); anyone but
  a platform operator gets **404**, not 403, as on every console route; the check also covers the screen words of
  WB5 (`event_vocabulary.screen_word_problems`). Version 1 of both templates was re-recorded in `digests.json` once,
  for the words WB5 added, since that file had not left this change. Tests: `test_template_store.py`.
- **WB1.** `services/template_drafts.py` and `services/builder_catalog.py`, under the same router. Files are saved
  one at a time with the draft's revision in `If-Match` (409 `TEMPLATE_DRAFT_STALE` with the current revision), as
  YAML text or as content written back as YAML (D-WB4); the layout is saved apart and changes neither the revision
  nor the problems. Differences: the problems are a **GET** (`.../drafts/{version}/problems`, they change nothing),
  with each flow's reach (the values each node may read, with their types) for the reference picker; a save is never
  refused for breaking a publication rule, only for not being a flow, so a draft can be wrong while it is built.
  Tests: `test_template_drafts.py` (the 300 ms check on the founder customer's flows included).
- **WB2.** `frontend/src/platform/builder/`: `TemplateEditorPage.tsx` at `/platform/templates/{key}/{version}`
  (loaded on demand, since it brings React Flow), `FlowEditor.tsx` (canvas, list and YAML views of one definition, the
  toolbar outside them: undo, redo, copy, paste, automatic layout), `Palette.tsx` (a card per node type, with its SVG
  icon, and each capability grouped by its system with its words, dragged onto the canvas or clicked),
  `NodeInspector.tsx`, `YamlEditor.tsx` (the YAML view with its syntax coloured) and `flowModel.ts` (the edits as
  functions of the definition: exits, routes, `on_limit` when `max_visits` is set, add, duplicate, remove, rename with
  every reference retargeted). The inspector sets every field of each node type (with `bind`, `separate_from`,
  `approval`, the visit limit) and the node's desk and words, which it saves into `office.yaml` and `vocabulary.yaml`.
  Every change is saved through the server; its problems are drawn on their nodes and listed, and a problem in the
  list zooms to its node. Publication needs notes and no problem. Difference: D-WB2 was decided against a forms
  library: the inspector and the part forms are built from the palette, which serves each node type's JSON Schema, the
  closed choices of the declarations (`grammar`, read from their own loaders) and the reach, because nearly every
  field needed a widget of its own (a reference from the reach, a role from the flows, a desk in another file).
  Tests: `flowModel.test.ts`, `overlay.test.ts`, `YamlEditor.test.tsx`, `platform/builder/builder.test.tsx`.
- **WB3.** `platform/builder/parts/`: `PartEditor.tsx` shows each part as a form, with its YAML beside it, and lists the
  parts a draft does not have yet, to be written. `OntologyForm.tsx` (types with their attributes, states,
  transitions and the JSON Schema the palette serves for each; links), `PoliciesForm.tsx` (parameters; each policy
  from closed choices: what it guards, approvals or the decision it forbids, its condition), `PlanForm.tsx` (triggers,
  milestones, the one that closes a case), `OfficeForm.tsx` (the desks on their grid, steps dragged onto a desk or
  picked from its list, agents, stations), `WordsForm.tsx` (terms, the draft's noun, sources, each acting step's term,
  place and phrase, the decisions' phrases, types, functions, decisions and capabilities, the missing ones first and
  each phrase with the sentence it makes) and `SamplesForm.tsx` (`samples/objects.yaml`). A form saves the part's
  content whole; `template.yaml` and the intake samples stay YAML. The check of §WB3 is
  `test_template_drafts_founder_template_rebuilt_from_an_empty_draft_equals_its_seeded_version`: every part of the
  founder customer's template saved as content into a new template's empty draft gives no difference after parsing,
  and the draft is publishable. Tests: `parts/parts.test.tsx`, `test_template_drafts.py`.
- **WB4.** `services/sandbox.py` (the sandbox tenant of D-WB8, a snapshot per simulation, recording connectors only,
  the operator seated in every role), `services/template_diff.py` (flows, nodes, routes and words, after parsing),
  `services/installation.py` and `api/installations.py` (install, upgrade, undo, withdraw, each writing the project,
  its flow versions and its history, the tenant's trail marked `by: platform`, the platform's events and a message to
  each of the tenant's administrators). In the editor, a comparison (`overlay.ts`) marks the nodes added and changed
  and the routes sent elsewhere on the canvas and names the removed ones, and a simulation draws the path its run took
  and the task waiting a decision. On the console, `TemplatesCard.tsx` (templates, versions, open or start a draft, who
  may install) and `InstallationsCard.tsx` (a tenant's projects; install, upgrade, undo and withdraw, each confirmed by
  **typing the tenant's name**, which the server checks again as `tenant_name`). The tenant's projects page shows the
  version, the status, the missing connections and the history, read-only; tenant administrators no longer create
  projects from templates nor publish flows. Tests: `test_installation.py`, `builder.test.tsx`, `admin.test.tsx`.
- **WB5.** `services/labels.py` is the one resolver (`Words`: tenant override, then template, then platform
  default, per locale), read by events, the actor network, the case plan, object review and view, desks and the MCP
  tools; a test scans the backend and fails when another module reads the vocabulary. Both templates' vocabularies
  gained `functions`, `decisions` and `capabilities` (their words for platform capabilities); the platform's defaults
  for the 27 capabilities are generic. The screens named after a kernel type read its noun from the template
  (`kernel: {draft: <term>}`, checked by the vocabulary rule), so the draft panel, the case page's tab and the draft
  events say "Minuta" for the founder customer and "Rascunho" where a template names none. The frontend reads the words
  from `GET /api/v1/words` (`words/WordsContext.tsx`), and `platformWords.test.ts`, the frontend twin, has an empty
  allowlist. Differences: 44 keys left each panel catalog, not 36; the words come as **one bundle per tenant** (each
  project's functions, decisions, capabilities and nouns) instead of beside each task. Tests: `test_labels.py`,
  `test_template_store.py`, `platformWords.test.ts`, `words/words.test.ts`.
- **WB6.** `labels.catalog`, `labels.set_labels`, `GET/PUT /api/v1/projects/{id}/labels` (`settings_admin` to read,
  `settings_write` to change, audited as `project.labels_changed` with each old and new text) and
  `admin/LabelsPanel.tsx` ("Nomes e rótulos", grouped by kind, with the template's word, a reset and a live preview),
  which replaces the desk rename. Migration `b4d6f8a0c2e3` moves `desk_names` into `labels`. Differences: overrides
  are stored as `{key: {locale: text}}`, one text per key and locale, with no separate forms: a key whose template word
  starts with an article ("o ofício") must keep one ("a notificação"), else the refusal `article`; a desk's name is stored under
  `"*"`, for every locale, as it was; a refusal answers 400 with the key and the reason. Tests: `test_labels.py`,
  `test_settings_admin.py`, `admin.test.tsx`.

Checks run on 2026-12-22: the backend suite (940 passed), the frontend suite (250 passed) and `npx tsc -b`;
`alembic upgrade head` locally (head `b4d6f8a0c2e3`).

### Follow-up on 2026-12-23: the studio

Feedback after the first use: the canvas drew no node, the case plan's lists opened empty on a new template, and the
console page was one long column. What changed:

- **The canvas drew nothing.** With nodes it controls, React Flow keeps each node hidden until its measured size comes
  back through `onNodesChange`; the editor kept only positions. It now keeps the sizes too (`FlowEditor.tsx`).
- **The studio, after n8n's editor** (studied with Node-RED's and Activepieces' as references: full-height canvas,
  a searchable nodes panel, a "+" on each output and on each connection, a node details view with input, parameters
  and output). `TemplateEditorPage.tsx` is a full-height frame: a top bar (template, draft state, **Simular**,
  **Comparar versões**, notes, **Publicar**), the parts on the left, the canvas in the middle and a drawer on the right
  for the simulation or the comparison. `canvas.tsx` draws a node as a card with its type's icon and colour and its
  exits listed on its right side, each with its own handle and a "+" (`flowModel.insertAt`: the exit goes to the new
  step, which goes where the exit went); a connection shows, when pointed at or selected, a "+" and a bin. Draw.io's
  gestures: drag a connection's end to another step to reconnect it, drop a connection on the empty canvas to open
  the panel for that exit, Delete, Ctrl+Z/Y/C/V/D, Tab for the panel, Enter for the step, a snapping grid, a minimap,
  and **Organizar**. The flow reads left to right and opens on its first steps. `Palette.tsx` is the panel (search,
  steps with a line each, actions by system). `NodeDetails.tsx` opens a step in full: where it comes from and what it
  may read, the inspector's fields, where each exit goes (a choice per exit, so steps connect without drawing) and
  what the step gives the next ones. `flowModel.setStart` backs **Começar por aqui**.
- **Empty lists.** A new template no longer starts empty: `template_store.STARTER_PARTS` gives its first draft one
  type (`item`, `received` then `done`), an intake flow (`intake`, named by `intake_flow`), a plan that closes the case
  when the item is done, and their words, so every list of the forms and the canvas has something to offer and the
  draft is publishable. The first step put in a flow that starts at its end becomes its start, and a new wait gets the
  first role as its owner (the rule `wait_without_owner`). A draft made before this, or emptied, shows each empty
  choice disabled with what it lacks (`parts/fields.tsx`), and the case plan a note with **Declarar tipos**, **Criar um
  fluxo** and, when it has neither types nor flows, **Usar o ponto de partida**: the palette serves the starter parts
  (`starter`), and the page saves each one after the other, the draft's own sections kept beside the starter's, and
  names the starter flow as the intake when the settings name none.
- **The console in tabs**: Escritórios, Modelos, Instalações, Operadores and Trilha (`PlatformPage.tsx`), the open one
  kept in the address (`?tab=`), where the studio's back arrow returns.

Tests: `flowModel.test.ts` (insert on an exit, start, a wait's owner), `builder.test.tsx` (the "+" on an exit and the
panel's search, Delete and Ctrl+Z, the step's details connecting an exit, the case plan's note, the first step of a
starter flow), `platform.test.tsx` (tabs), `test_template_drafts.py` (a new template is publishable, with a type and a
flow to choose), `builder.test.tsx` (the starting point added from the plan). Checks run on 2026-12-23: the backend
suite (941 passed), the frontend suite (257 passed) and
`npx tsc -b`; the studio was driven in the running app (development sign-in, local database): a new template's plan
offers its type, states and flow, two steps added from the panel and an exit's "+" are saved as `task → timer → end`
with no problem; the user's own draft made before the starter ("teste") got the starting point from the plan's note
and its plan offers the type, its states and the flow; the founder customer's template, saved part by part into a test
template, draws its intake flow (40 steps, 92 connections) and a simulation of it marks its path and the task waiting
a decision on the canvas.

Found while writing the [workflow studio reference](../WORKFLOW_STUDIO_2026-12-23.md) on 2026-12-23, and fixed:

- **An exit cannot stay open.** A definition requires every exit but a decision's `otherwise` (a task's routes name
  exactly its decisions, a call's all three, `next` is required), so the server refused, as not a flow, the saves that
  left one open: a connection's bin, an exit set to "-" in the step's details, new decisions in the inspector, another
  flow chosen in a subflow, a wait given both a duration and a date. An exit taken away now goes back to the flow's end
  (`flowModel.setExit`), routes follow a task's decisions (`withDecisions`) and a subflow's outcomes (`callingFlow`),
  and setting a wait's duration or date clears the other. Tests: `flowModel.test.ts`, `builder.test.tsx`.
- **The starting point dropped sections.** For a part the draft already had, "Usar o ponto de partida" kept only the
  sections the starter also has (a vocabulary's `sources` was lost). It now keeps every section of the draft's part.
  The user's own draft was not affected: the starter was its first edit. Test: `builder.test.tsx`.

Found on 2026-12-23 by checking that the demonstration tenant's template (the founder customer's `oficios`) can be
rebuilt with the studio's own controls, and closed the same day. Its flow already could; three things could only be
typed as YAML:

- **The template's settings.** `template.yaml` had no form, and the server checked only its key, version and name,
  while the runtime reads its other sections directly: a template without `drafting` published and failed when a case
  reached the draft. Publication now checks each section's shape and that every action a flow uses finds the sections
  it reads (`services/template_sections.py`, rule `template`; the palette serves each capability's `settings`), and
  `SettingsForm` edits every section, naming the steps that read it. Tests: `test_template_store.py`,
  `test_template_drafts.py`, `parts.test.tsx`.
- **A flow's title and inputs.** No field set them, so a flow made with "Novo fluxo" could not take the entry. The
  canvas toolbar opens `FlowSettings`. Test: `FlowSettings.test.tsx`.
- **A step's place per system.** A `where` with one term per system (the founder's `extract`: the case folder in
  Drive, the office's model) was shown read-only in the words and hidden in the step's details. `fields.Where` edits
  it in both. Test: `parts.test.tsx`.
