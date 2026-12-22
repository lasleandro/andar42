# Roadmap: The Visual Flow Builder for Platform Operators, and Tenant Labels

**Date:** 2026-12-22
**Status:** Proposed, nothing built. D-WB1 decided on 2026-12-22; the other defaults in §4 are recommendations waiting for the product lead.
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
| D-WB2 | The forms library of the inspector and the review forms. | [react-jsonschema-form](https://github.com/rjsf-team/react-jsonschema-form) · Apache 2.0, more widely used, with our own widgets for references and evidence. The project document left this open with [JSON Forms](https://github.com/eclipsesource/jsonforms) · MIT; decide in a one-day trial on the deadline review form, as it proposed. Shared with ON3 step 4. | WB2 | Engineering |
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

**Proposed on 2026-12-22.** Nothing built.
