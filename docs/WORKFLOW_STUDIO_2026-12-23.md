# The workflow studio

**Date:** 2026-12-23
**For:** engineers who change the studio, the template drafts behind it, or the way a template reaches a tenant.
**Related:** [visual flow builder roadmap](FINISHED_ROADMAPS/ROADMAP_VISUAL_FLOW_BUILDER_AND_TENANT_LABELS_2026-12-22.md)
(why it was built, phase by phase, and where the build departs from the plan), [flow layer](FLOW_LAYER_2026-12-21.md)
(the definition format, the publication rules, how a run moves), [ontology system](ONTOLOGY_SYSTEM_2026-12-22.md) (the
types, policies and plans the studio's forms edit), [studio guide](PLATFORM_GUIDE/WORKFLOW_STUDIO_GUIDE_PTBR_2026-12-23.md)
(the same studio for the people who use it, in Portuguese).

The studio is the screen where the Andar 42 team builds a company's work as a template: its flows on a canvas, its
types, policies, case plan, office and words as forms. A draft is then simulated in a sandbox tenant, compared with a
published version, published, and installed in the customer's tenant from the console. Customers never open the
studio: they are not technical, and installing is a service of the Andar 42 team (decision D-WB1).

This document explains how the studio is built: the data it edits, the API it talks to, the frontend modules and the
canvas's interaction model, the rules it keeps (and the ones it leaves to the server), and its tests.

## 1. Overview

```
 Platform console (/platform?tab=templates)
        │  open a draft
        ▼
 Studio  /platform/templates/{key}/{version}        TemplateEditorPage.tsx
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ top bar: template, draft state, Simular, Comparar versões, notes, Publicar    │
 ├───────────┬───────────────────────────────────────────────┬──────────────────┤
 │ rail      │ flow: FlowEditor.tsx (canvas | list | YAML)   │ drawer:          │
 │ flows     │   or a part: PartEditor.tsx (form + YAML)      │ simulation or    │
 │ new flow  │                                               │ comparison       │
 │ parts     │                                               │                  │
 └───────────┴───────────────────────────────────────────────┴──────────────────┘
        │ every change: PUT one file with If-Match: <revision>
        ▼
 /api/v1/platform/templates/...                       api/templates_admin.py
   drafts, files, layout, problems, catalog, compare, simulate, publish
        │
        ▼
 template_versions (platform-scoped, forced RLS)       services/template_drafts.py
   bundle.files = { path: YAML text }, revision, layout services/template_store.py
                                                       services/builder_catalog.py
        │ publish            │ simulate                       services/sandbox.py
        ▼                    ▼
 published version     sandbox tenant (andar42-sandbox), recording connectors
        │ install / upgrade / undo (console, Instalações)  services/installation.py
        ▼
 customer tenant's project and its flow versions
```

Three ideas shape everything below:

- **The server is the judge.** The canvas holds no publication rule. Every change is saved through the server, which
  answers with the draft's problems; the canvas only draws them. A draft may be wrong while it is built: a save is
  refused only when a file is not what it claims to be (a flow that does not parse as a flow, a path a template
  cannot hold, a stale revision).
- **The definition is the YAML.** The canvas, the list, the step's details and the YAML view are views of one flow
  definition. Positions are kept apart, in the version's `layout`: moving a step never changes the process, the
  draft's revision or its problems.
- **The palette is the catalog.** Step types, capabilities, functions, subflows, object types, roles and desks come
  from the server, computed for that draft. A capability the platform does not register cannot be dragged; new
  capabilities still come through code review.

## 2. What the studio edits

### Templates and versions

A template is platform data, not tenant data (`models/templates.py`, migration `a3c5e7f9b1d2`):

| Table | Columns that matter here |
| --- | --- |
| `templates` | `key`, `name`, `visibility` (`public` or `private`), `for_tenant_id` (the only tenant a private template installs in, D-WB3). |
| `template_versions` | `template_key`, `version` (`"1"`, `"2"`, ...), `status` (`draft`, `published` or `snapshot`), `bundle`, `layout`, `revision`, `digest`, `based_on`, `notes`. |

Both tables are under forced row-level security. A platform operator's transaction (`set_platform_context`) writes
them; a tenant's session reads only the versions its own projects installed. A database trigger refuses the update or
deletion of a published version, so "published means immutable" does not depend on the application.

A template has **one draft at a time** (`template_store.start_draft` refuses a second with `conflict`). A draft is
started from a published version (`based_on`), copying its files and layout and rewriting the `version:` line of
`template.yaml`. A **snapshot** is a draft frozen at one revision for a simulation (`<version>.r<revision>`, see §8).

### The bundle

`bundle` is `{"files": {path: text}}`: each file is kept as its **YAML text**, parsed when read, so a version is
exactly the folder it would be on disk. The paths a draft may hold are fixed (`template_drafts.PATH`):

| Path | What it is | Edited in the studio as |
| --- | --- | --- |
| `template.yaml` | Key, version and name; `kind` (`project`, or `library`: flows other templates copy, never installed); the general settings (case prefix, `intake_flow`, fields); the `model_profiles` a model step may name; and the sections the steps read when they run: linking, folders, extraction, deadlines, alerts, drafting, follow-ups, indicators (§8). | Form (`SettingsForm.tsx`) |
| `flows/<id>.yaml` | One flow definition each ([flow layer](FLOW_LAYER_2026-12-21.md#writing-a-definition)). | Canvas, list or YAML |
| `ontology.yaml` | The template's object types, their attributes, states, transitions and links. | Form (`OntologyForm.tsx`) |
| `policies.yaml` | Parameters and policies that narrow what roles allow. | Form (`PoliciesForm.tsx`) |
| `plan.yaml` | Triggers that start flows on a case, milestones, the one that closes it. | Form (`PlanForm.tsx`) |
| `office.yaml` | Desks on a grid, the steps each holds, agents, stations. | Form (`OfficeForm.tsx`) |
| `vocabulary.yaml` | Every word: terms, sources, each step's term, place and phrase, decisions, types, functions, capabilities. | Form (`WordsForm.tsx`) |
| `samples/<name>.yaml` | Synthetic inputs for simulations and tests (`samples/objects.yaml` as a form). | Form or YAML |
| `libraries/<library>/<version>/<flow>.yaml` | A copy of a library's published flow that a subflow calls: added when a flow that calls it is saved, dropped when none does, copied again at publication, and frozen with the version. | Not edited: the draft API refuses a write to it |

Limits, enforced by the server: 60 files, 200,000 characters per file, 500 nodes per flow layout, coordinates within
±1,000,000. Only `flows/` and `samples/` files can be removed; the others always exist, possibly empty.

### Revision and layout

`revision` goes up by one on every saved or removed file. Every write names the revision it was made from in
`If-Match`; an older one is refused with 409 `TEMPLATE_DRAFT_STALE` and the current revision, so two operators never
overwrite each other silently (the studio then warns and reloads).

`layout` is `{flow: {node: {x, y}}}`. It is saved by its own route, changes neither the revision nor the problems,
and is not recorded in the platform's events: it changes no process. A node without a saved position is placed by
the automatic layout (§5).

### The starter parts

A new template does not start empty. `template_store.create_template` writes its first draft from
`_starter_files`: settings naming `intake` as the intake flow, an office without desks, and `STARTER_PARTS`:

- `ontology.yaml`: one type `item` (container `case`, attribute `title`, states `received` then `done`);
- `plan.yaml`: the milestone `done` (an item in state `done`) closes the case;
- `vocabulary.yaml`: the words of the above in pt-BR and en-US;
- `flows/intake.yaml`: input `entry: ref<entry>`, starting at a conclusion `end` (outcome `done`).

So a brand-new draft is publishable, and every list of the forms and of the step inspector has something to offer
from the first screen. The palette also serves `STARTER_PARTS` as `starter`, for drafts made before this existed
(§7).

## 3. The API

All routes live in `api/templates_admin.py` (two routers) and answer only platform operators. Anyone else gets **404**,
not 403, as on every console route, so the console's existence is not disclosed. Reads use the guard
`platform_operator`; writes use `operator_write` (CSRF header, the console's write rate limit) or, for the draft's
own saves, `draft_write` (CSRF header and a bucket of its own, 120 saves a minute per operator, because the studio
saves as the operator works). Answers use the project's envelope (`{"data": ...}`) and errors come from
`error_codes.py`.

| Route | Guard | What it does |
| --- | --- | --- |
| `GET /api/v1/platform/templates` | read | Templates with their versions, paged (`after`, `limit`). |
| `POST /api/v1/platform/templates` | write | Creates a template and its first draft from the starter parts. |
| `GET /api/v1/platform/templates/{key}` | read | One template and its versions. |
| `POST .../{key}/drafts` | write | Starts the next version's draft from `from_version`. |
| `PUT .../{key}/audience` | write | Public, or private to one tenant. |
| `POST .../{key}/versions/{version}/publish` | write | Checks the whole draft; 422 `TEMPLATE_INVALID` with every problem, else freezes it with `notes` and its digest. |
| `GET .../{key}/drafts/{version}` | read | The draft: each file as `text` and parsed `content`, `layout`, `revision`, `based_on`. |
| `PUT .../{key}/drafts/{version}/files/{path}` | draft write | Saves one file, as `{"text"}` (YAML) or `{"content"}` (written back as YAML). Needs `If-Match`. |
| `DELETE .../{key}/drafts/{version}/files/{path}` | draft write | Removes a flow (with its layout) or a sample. Needs `If-Match`. |
| `PUT .../{key}/drafts/{version}/layout/{flow}` | draft write | Saves positions only. |
| `GET .../{key}/drafts/{version}/problems` | read | Every publication problem (`rule`, `node`, `detail`, `file`) and, per flow and node, the values the node may read (`reach`). |
| `GET .../{key}/drafts/{version}/catalog` | read | The palette (§4). 422 when the draft's types or policies do not parse. |
| `GET .../{key}/compare?from=&to=` | read | Structural difference between two versions (or a version and the draft). |
| `POST .../{key}/drafts/{version}/simulate` | write | Freezes a snapshot and starts a simulated run of one flow in the sandbox. |
| `GET /api/v1/platform/sandbox/runs/{id}` | read | A sandbox run's path, tasks (with their decisions and digest) and intended effects. |
| `POST /api/v1/platform/sandbox/tasks/{id}/decision` | write | Decides a sandbox task, with the digest the operator saw. |

Refusals map to fixed answers (`templates_admin._REFUSALS`): `invalid` 400 `VALIDATION_FAILED`, `conflict` 409
`CONFLICT`, `not_found` 404, `problems` 422 `TEMPLATE_INVALID` (with the problems), `stale` 409
`TEMPLATE_DRAFT_STALE` (with the current `revision`). A save is refused only for what makes the file not a file of
that kind: a path a template cannot hold, a file too large, a flow that does not parse as a definition or is not
in `flows/<its id>.yaml` (422 with rule `schema`), a file that is not a mapping, a `template.yaml` that changes the
template's key or version or drops its name (rule `template`). Breaking a publication rule is never a reason
to refuse a save.

Every save, removal, creation, draft start, simulation and publication is written to the platform's events
(`platform_console.record`: `template.draft_saved`, `template.created`, `template.draft_started`,
`template.simulated`, `template.published`), with the operator, the template, the version and the revision.

Installing, upgrading, undoing and withdrawing a published version in a tenant are the console's, not the studio's
(`api/installations.py`, `/api/v1/platform/tenants/{id}/projects`). They are described in the
[roadmap's WB4](FINISHED_ROADMAPS/ROADMAP_VISUAL_FLOW_BUILDER_AND_TENANT_LABELS_2026-12-22.md#wb4-simulate-compare-publish-install)
and in the [console guide](PLATFORM_GUIDE/PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md).

## 4. The palette

`GET .../drafts/{version}/catalog` (`services/builder_catalog.palette`) is computed from the same catalog the draft's
flows are validated against (`template_store.version_catalog`): the platform's registered capabilities and functions,
widened by the draft's own declarations. It is everything the studio offers, and the studio offers nothing else.

| Key | Content | Used by |
| --- | --- | --- |
| `node_types` | Each step type with `leaves_by` (how it exits) and its JSON Schema from the definition model. | The panel, the inspector |
| `definitions` | The other JSON Schema definitions the node schemas refer to. | The inspector |
| `capabilities` | Each capability: `key`, `system` (the first system it writes, else reads), `touches` (every system it reads or writes), `protected`, `inputs`, `outputs`, `optional`, `settings` (the sections of `template.yaml` it reads, §8), and for a parametrized one its `parameters` (with choices, e.g. the draft's types) and `variants` (the signature per choice). | The panel's actions, the inspector, the details window's outputs, a step's place per system, the settings form |
| `functions` | Native functions with typed inputs and outputs. | `native.step` |
| `flows` | The draft's flows usable as subflows, with inputs and outcomes. | `subflow` |
| `libraries` | The flows of every published library version, by library, version and id, with inputs and outcomes. | `subflow` |
| `model_profiles` | The model profiles `template.yaml` declares, each with what it is for. | A model step's profile |
| `types`, `links` | The declared object types (states, identifier, attributes, JSON Schema) and links. | The types and plan forms, parametrized capabilities |
| `roles` | The functions (roles) the flows use. | A task's role, a wait's owner |
| `desks` | The office's desks. | The step's desk |
| `grammar` | The closed choices of the part forms (kernel types, scalar ranges, containers, cardinalities, parameter ranges, principals, the value types of a flow's input, the platform's verbs), read from the declarations' own loaders. | The part forms, the flow's inputs |
| `starter` | `STARTER_PARTS`. | "Usar o ponto de partida" (§7) |

Capability words (their label in the panel) are not in the palette: the frontend reads them from the words bundle
(`words/WordsContext.tsx`, `findWord(words, 'capabilities', key)`), the same resolver every other screen uses.

## 5. The frontend

### Modules

Everything lives in `frontend/src/platform/builder/`, loaded on demand (it brings React Flow) from the route
`/platform/templates/{key}/{version}`:

| File | Role |
| --- | --- |
| `TemplateEditorPage.tsx` | The studio's frame: top bar, rail, main area, right drawer. Loads the draft, its problems and its palette; owns `save()`; hosts `Simulation` and `Compare`; adds the starter parts. |
| `FlowEditor.tsx` | One flow: the canvas, list and YAML views, floating controls, the node panel drawer, keyboard, undo and redo, placement of new steps. |
| `canvas.tsx` | The React Flow pieces: `StepNode` (the card) and `ExitEdge` (the connection with its tools). |
| `Palette.tsx` | The node panel: search, step types with a hint each, actions grouped by system. Exports `TYPE_ICON`, `PIECE_TYPE`, `Piece`. |
| `NodeDetails.tsx` | A step opened in full: Entrada, the inspector, Saídas. |
| `NodeInspector.tsx` | The fields of each step type, built from the palette and the reach. |
| `FlowSettings.tsx` | The flow's title and inputs, in a dialog opened from the canvas toolbar. |
| `flowModel.ts` | The edits, as pure functions from a definition to a definition. |
| `overlay.ts` | The marks a comparison or a simulated run draws over a flow. |
| `YamlEditor.tsx` | The YAML view, with its syntax coloured. |
| `parts/*.tsx` | `PartEditor` and the forms of the other parts; `fields.tsx` holds the shared controls (`Choice`, `Where`, ...). |
| `services/builder.ts` | The API client and its types (`Draft`, `Palette`, `Problem`, `FlowContent`, ...). |

The studio's CSS is in `frontend/src/App.css` under the `.studio*` classes (frame, rail, stage, floating controls,
drawer, node card, exits, handles, edge tools, minimap) and the `.tone-*` variables, one colour per step type.

### The frame

`.studio` takes the whole height under the app's header (`.app-shell:has(.studio)`). `TemplateEditorPage` lays out:

- **`.studio-bar`**: back arrow to `/platform?tab=templates`, the template's name, the draft's version, revision and
  state ("Pronto para publicar" or "N problema(s)"), the **Simular** and **Comparar versões** toggles, the notes field
  and **Publicar** (enabled with notes and no problem).
- **`nav.studio-rail`**: the flows, a field to create a flow (a key; it starts as one conclusion), and the parts
  (`PARTS`, listed even when the draft lacks them), each with its problem count.
- **`main.studio-main`**: `FlowEditor` for a flow (keyed by path, so switching flows starts fresh), or `PartEditor`.
- **`aside.studio-side`**: the simulation or the comparison, when toggled.

### Loading and saving

`load()` reads the draft, the template and then `reread()`: the problems and the palette. `save(path, file)` sends
one file with the draft's current revision. On success it replaces that file and the revision in local state and
calls `reread()`, so the problems and the palette (which depend on the draft's declarations) follow every change. On
`TEMPLATE_DRAFT_STALE` it warns and reloads; on any other refusal it shows the server's details and keeps the screen
as it was. `FlowEditor` receives `onSave` and treats a `false` answer as "nothing happened": its undo stack moves
only after a successful save.

The canvas sends a flow as `{"content"}`; the server writes it back as YAML in the definition model's order without
defaults (`template_drafts.flow_text`). YAML comments survive only edits made in the YAML view (D-WB4).

## 6. The canvas

### What was taken from n8n, and from draw.io

Before the studio was redrawn, n8n's editor was studied, with Node-RED's and Activepieces' as references. What
Andar 42 took from them:

| From | Idea | In the studio |
| --- | --- | --- |
| n8n | A full-height canvas, the controls floating over it, no page around it. | `.studio-stage` with `.studio-float` controls |
| n8n | A searchable nodes panel, opened from a "+" (or Tab), that puts the chosen node where it was opened from. | `Palette.tsx` in `.studio-drawer` |
| n8n | A "+" on every output and on every connection. | `studio-plus` on each exit, `+` in `ExitEdge`'s tools |
| n8n | Outputs named on the node, one handle each (n8n's IF has *true* and *false*). | `ul.studio-exits`, one handle per exit |
| n8n | A node details view: input on the left, parameters in the middle, output on the right. | `NodeDetails.tsx` |
| n8n | "Test workflow" at the bottom of the canvas; the run's path drawn on the nodes. | "Simular este fluxo", the run overlay |
| draw.io | Drag a connection's end to another shape to reconnect it; drop it on empty space to create a shape there. | `onReconnect`, `onConnectEnd` |
| draw.io | Snapping grid, minimap, Delete, Ctrl+Z/Y/C/V/D, "arrange". | `snapToGrid [20, 20]`, `MiniMap`, keys, "Organizar" |

What was **not** taken: n8n's item-by-item data preview (a step's input and output here are typed references, not
sample data: the details window shows the types the validator computes), n8n's credentials on the node (connections
belong to the tenant and are made by its administrators, never in a template), and free-form shapes or text
(draw.io): every shape on the canvas is a step of the definition.

### Steps and exits

React Flow (`@xyflow/react` 13.1.0) draws the flow with one node kind, `step` (`StepNode`), and one edge kind,
`exit` (`ExitEdge`). The flow reads **left to right**: a step has one target handle on its left and one source handle
per exit on its right.

A step's exits come from `flowModel.exitsOf`, which is the canvas's version of the validator's `edges()`:

| Step type | Exits (handle id) |
| --- | --- |
| `human.task` | One per decision (`route:<decision>`) |
| `connector.call` | `route:ok`, `route:unknown`, `route:denied` |
| `decision` | One per condition (`when:<index>`, labelled `ref = value`), and `otherwise` |
| `wait.timer`, `native.step` | `next` |
| `subflow` | One per outcome of the called flow, from the palette (`route:<outcome>`) |
| `conclusion` | None |
| any with `max_visits` | also `on_limit` |

A definition cannot leave an exit without a target, except a decision's `otherwise` (`flows/definition.py`: a
task's `routes` name exactly its decisions, a call's routes are all three, `next` is required, `max_visits` and
`on_limit` go together), and a save that breaks that shape is refused. So the model never leaves one open: a new
step's exits go to the flow's first conclusion, an exit taken away (a connection's bin, Delete on a connection, a
reconnect that moves it to another exit) goes back there (`setExit(..., null)`), new decisions get routes to it
(`withDecisions`), and a subflow's routes follow the outcomes of the flow it calls (`callingFlow`). An exit whose
target is not a step (after a hand edit in YAML) is drawn without a connection, and the server reports it.
`flowModel.edgesOf` turns targeted exits into edges with ids `<source>:<handle>`, the ids the overlay marks use.

The card (`.studio-node.tone-<type>`, a pill for a conclusion) shows the type's icon tile and colour (`TYPE_ICON`, the
`--tone` variable of each `.tone-*` class), the title (or
the key, or a conclusion's outcome), the type's name, a note when the step has one, the "Início" badge on the start
step, a problem icon and a dashed red outline (`.has-problem`) when the server reports a problem on it, and a comparison or
simulation mark (`.mark-added`, `.mark-changed`, `.mark-visited`, `.mark-waiting`). Selected, it shows a
`NodeToolbar` above it: open, duplicate, start here, remove. Colour is never the only signal: each type also has its
icon and name, and each mark its text.

### Positions and the measured-size trap

`FlowEditor` keeps two maps: `where` (each node's position) and `sizes` (each node's measured width and height).
The canvas is **controlled**: nodes are rebuilt from the definition on every render. React Flow 13 keeps a controlled
node hidden until its measured size is passed back in `node.measured`; without `sizes` the canvas draws nothing (this
was the "canvas is empty" bug of 2026-12-23). `onNodesChange` receives a `NodeChangeset`, read with
`changes.getByType('position')` and `changes.getByType('dimensions')`.

A node's position is the saved one, else the automatic layout: `placed()` runs the panel's layered layout
(`panel/flowLayout.ts`, top to bottom) and transposes it to left to right (`x * 1.5`, `y * 1.9`). "Organizar"
recomputes every position, saves them and fits the view. Dragging a step saves the layout on drop
(`onNodeDragStop`), through `onLayout`, which never touches the draft's revision.

The canvas opens on the start step and the steps up to four connections away (`opening()`), at most at zoom 1.1, so a
40-step flow opens readable at its beginning; "Ver o fluxo inteiro" fits it all.

### Adding a step

The node panel opens from the floating "+" (top right), from Tab, from an exit's "+", from a connection's "+", or by
dropping a connection on empty canvas. It remembers where it was opened from as a `Target`: an exit
(`source` and `handle`), a point (`at`), or nothing. `add(piece, target)` then:

1. On an exit, calls `flowModel.insertAt`: the exit goes to the new step, and the new step's first exit goes where the
   exit went, so nothing is cut. Otherwise `addNode`, whose exits end at the flow's first conclusion (one is added if
   there is none).
2. If the flow starts at a conclusion (a new flow, or the starter's `intake`) and the piece is not one, the new step
   becomes the start and goes where the end was drawn; the end moves 340 units right. Otherwise the step goes at the
   drop point, between the exit's step and its old target, right of the exit's step, or the middle of the view, moved
   down by `free()` until it covers no other step.
3. Saves the definition, then selects the new step.

New steps get working defaults from the palette (`flowModel.blank`): a task gets the first role, the decision `done`
and a due of one day; a wait gets one day and the first role as owner (so it never breaks `wait_without_owner`); an
action dragged from the panel calls that capability, else the first one without parameters.

### Connecting

- Dragging from an exit's handle to a step sets that exit (`setExit`).
- Dragging a connection's end to another step moves it (`reconnect`); to another exit, that exit takes it and the old
  one goes back to the flow's end.
- Dropping a connection on the empty canvas opens the panel for that exit, at that point (`onConnectEnd`, when
  `state.isValid` is false).
- A connection's bin sends the exit back to the flow's end (`otherwise` alone is left out); its "+" opens the panel
  on that exit.
- In the details window, each exit is a select of every step: connecting without drawing, for the keyboard and for
  long flows. Only `otherwise` offers an empty choice.

### Keyboard

The stage (`.studio-stage`, focusable) handles keys unless the focus is in a field or the details window is open:
Tab opens the panel (on the selected step's first exit), Enter opens the selected step, Delete or Backspace removes
the selected step or connection, Escape closes the panel and clears the selection, Ctrl (or Cmd) with Z undoes, with
Y or Shift+Z redoes, with C copies the selected step, with V pastes it (a duplicate), with D duplicates it. React
Flow's own delete key is turned off (`deleteKeyCode={null}`) so that every removal goes through `flowModel`.

The list view is the canvas's accessible twin: every step in order, with its type, its exits and targets, its mark
and its problem, each opening the details window.

### Undo and redo

Undo and redo are per session and per flow: `past` and `future` stacks of whole definitions. Each entry is a
definition the server accepted; undoing **saves** the previous definition (it is a new revision, not a rollback of
the revision number). Positions are not part of the stacks.

## 7. Steps in full, and the other parts

### The details window

Double-click, Enter, the toolbar's "Abrir o passo" or a list row opens `NodeDetails`, a dialog in three columns:

- **Entrada**: the steps that lead here (`edgesOf` reversed, each opening that step), or "this is the start" /
  "nothing leads here yet"; and **Pode ler**, the values this step may read with their types. That list is the
  server's `reach` for the node (`flows/validator.reach`): the values set on **every** path from the start to it. The
  studio computes no reach of its own.
- **The inspector** (`NodeInspector`): key, title, the type's fields, visit limit, note, and "No escritório e nos
  eventos".
- **Saídas**: one select per exit ("{exit} vai para"), listing every step; and **Entrega aos próximos passos**, the
  outputs the step sets (`<key>.<output>` with its type): the capability's (or the chosen variant's), the function's,
  a task's `decision`.

### The inspector's fields

| Type | Fields |
| --- | --- |
| `human.task` | Role (from `palette.roles`), decisions (comma-separated; the routes follow, `withDecisions`), due (ISO 8601), `bind` (references, from the reach), `separate_from` (task keys); "Automação" (`AutomationFields.tsx`): whether a rule may decide it, the decision it takes, the model step it follows (`after`), its comparisons (an operand may be `param.<name>`), the level the template ships with, the levels the tenant may choose, and the decision on doubt for the level `never` |
| `connector.call` | Capability; its parameters (closed choices, a `state` depending on the chosen type); its inputs (each a reference from the reach); the model profile (from `palette.model_profiles`, or the office's default) when the capability works with the model; `approval` (a task key) when the capability is protected |
| `decision` | Conditions (`DecisionFields.tsx`), added or removed: each is one or more comparisons that must all hold, a `ref` from the reach with an operator that fits its type (`equals`, `in`, `above`, `below`, `present`); `otherwise` is an exit |
| `wait.timer` | Duration, or until a date reference with an optional `before` (setting one clears the other, as the definition takes exactly one); owner (a role) |
| `subflow` | Flow (from `palette.flows`, or a library's flow from `palette.libraries`, which sets `library`; its version, inputs and routes follow, `callingFlow`); its inputs |
| `native.step` | Function; its inputs |
| `conclusion` | Outcome |
| all but `conclusion` | Visit limit (`max_visits`; setting it adds `on_limit` to the flow's end, clearing it removes both), note |

Text fields commit on Enter or blur (`CommitInput`), so a field makes one save per edit, not one per key. Changing a
capability, function or subflow clears the inputs that belonged to the old one.

**Renaming a step** (its key) goes through `flowModel.renameNode`, which retargets every exit, `approval`,
`separate_from` and reference (`old.output` becomes `new.output`). `removeNode` sends the exits that went to the
removed step to the flow's end and drops the mentions of it; the problems then say what to redraw.

**"No escritório e nos eventos"** edits two other files from the step: the desk that holds it (`office.yaml`, one desk
per step) and its words (`vocabulary.yaml`: term, place, phrase per locale). `TemplateEditorPage.placeOf` builds
these and saves those files, not the flow.

**A place per system.** A step's place (`where`) is one term, or one term per system for an action that touches
several (the founder's `extract` reads the case folder in Drive and the office's model). `fields.Where`, used by the
details window and the words form alike, shows one choice; "Um lugar em cada sistema" (offered when the action touches
more than one system, from the palette's `touches`) turns it into one choice per system, each starting from the single
term, and turning it off keeps the first. A system the value names that the action no longer touches stays shown, so
nothing is lost; the server refuses it on publication (rule `vocabulary`).

### The flow's title and inputs

The canvas toolbar's last button, "Título e entradas do fluxo", opens `FlowSettings`: the flow's title and the inputs
a run starts with, each a name and a value type. The types are the scalars (`palette.grammar.value_types`) and a
reference to each kernel and declared type (`ref<entry>`, `ref<oficio>`). The intake flow takes the entry
(`entry: ref<entry>`), which is what its first step reads; a flow called from another takes what the calling step
gives it. The dialog saves the title and the inputs together, as one change of the flow (so Ctrl+Z undoes it).

### The other parts

`PartEditor` shows each non-flow file as a form with its YAML beside it, and lists parts the draft does not have yet
so they can be written. Each form saves the whole part as content, with **Salvar**. The forms take every choice from
the palette (`types`, `links`, `roles`, `desks`, `grammar`, `flows`, `capabilities`): `OntologyForm` (types,
attributes, states, transitions, the JSON Schema of each, links), `PoliciesForm` (parameters, and policies built only
from closed choices), `PlanForm` (triggers, milestones, the closing one), `OfficeForm` (desks on their grid, steps
dragged onto a desk, agents, stations), `WordsForm` (every word, missing ones first, each phrase with the sentence it
makes), `SamplesForm` and `SettingsForm`.

`SettingsForm` edits `template.yaml`: a **Geral** group (name, case prefix, intake flow, the intake, register and
assistant fields; the key and the version are shown, not edited, as the server keeps them) and one group per section
the runtime reads. Each section is drawn from a list of its fields (`SECTIONS`: text, number, comma list, choice,
records of names to values, rows), so the form holds no rule of its own. A group says which steps read its section
(from the palette's `capabilities[].settings`), in red when the section is missing; a missing section has an
**Incluir** button that adds it with a starting content (the founder's defaults where a template has nothing better,
such as the alert texts). `link` cannot be removed. Role fields suggest the draft's roles and also take a platform
role typed by hand (`project_admin`). The founder customer's `template.yaml` goes through the form unchanged.

A choice with nothing to offer is never a silently empty select: `parts/fields.tsx`'s `Choice` is disabled and says
why ("Sem tipos ainda", "Escolha o tipo", "Sem fluxos ainda", else "Nada para escolher ainda"). The case plan, which
depends on both types and flows, also shows a note (`role="note"`) with **Declarar tipos** (opens `ontology.yaml`) and
**Criar um fluxo** (focuses the new-flow field).

### Adding the starter to an old draft

A draft made before the starter parts existed (or emptied by hand) can take them from the plan's note: **Usar o ponto
de partida**, shown when the draft has neither types nor flows and the palette serves `starter`.
`TemplateEditorPage.addStarter` saves each starter part one after the other, each from the revision the previous save
returned: for a part the draft already has, the draft's own sections are kept and the starter's sections are added
beside them (a section both have is merged, the draft's keys winning). When `template.yaml` names no `intake_flow`, it
is set to `intake`. Then the page reloads.

## 8. Problems, simulation, comparison, publication

### Problems

After every save the page reads `GET .../problems`: `template_store.problems` over the whole draft, the same function
publication runs. It checks, in order, `template.yaml`'s key, version and name (rule `template`), the declarations
(`ontology`, `policies`, `plan`), each flow through the validator against the draft's catalog (the rules of the
[flow layer](FLOW_LAYER_2026-12-21.md#publication-rules): `missing_reference`, `incompatible_types`,
`unreachable_node`, `condition_without_alternative`, `loop_without_limit`, `wait_without_owner`,
`effect_without_approval`, `missing_connection`, plus `policy_unmet` from the policies), the words (`vocabulary`), the
settings the steps read (`template`, below) and the office. A failure early in that order stops the checks that depend
on it (flows are not checked against types that do not parse).

**The settings the steps read** (`services/template_sections.py`, rule `template`). The runtime reads
`template.yaml`'s sections directly (`settings["drafting"]["subject"]`), so a section missing or misshapen would fail
only when a case reached the step. The check refuses it before: each section has a Pydantic shape that refuses an
unknown key (a misspelt one shows), and checks what can be checked without running (a reference pattern that
compiles, a known time zone, a cutoff as `HH:MM`, one deadline kind counted from the term, the originals among the
subfolders, a placeholder's source as `case.<field>`, `field.<name>` or `deadline.<kind>` with a declared kind, the
indicators read by the indicators' own parser). Then each action a flow uses must find what it reads (`NEEDS`):

| Action | Reads |
| --- | --- |
| every template (the panel reads it for every entry) | `link` |
| `case.reserve` | `case_prefix` |
| `drive.file_case` | `folders` |
| `case.extract` | `extraction.instructions`, `extraction.fields` (`object.extract` reads the instructions when given, the fields from its type) |
| `deadline.suggest` | `deadlines` |
| `deadline.activate`, `alert.urgent` | `deadlines`, `alerts` |
| `draft.prepare` | `drafting`, `deadlines` |
| `draft.write`, `draft.check`, `mail.send_approved`, `mail.confirm_sent` | `drafting` |

A missing one names the step: "the step oficio_intake.prepare_draft (draft.prepare) reads drafting, which is
missing". A new capability that reads a section adds its line to `NEEDS`; the palette serves it, and the settings
form shows it, with no change to the frontend.

Each problem carries `rule`, `node`, `detail` and `file`. The studio draws them in four places: the badge in the top
bar, the count beside each file in the rail, the problems pill over the canvas (its list focuses and zooms to the
node when clicked), and the step itself (dashed outline, icon, and the details in its inspector). **Publicar** is
disabled while any problem remains; the server checks again on publish.

The roadmap's budget is under 300 ms for this check on a 60-step flow, kept by
`test_template_drafts.py` on the founder customer's flows.

### Simulation

**Simular** (top bar) or **Simular este fluxo** (bottom of the canvas) opens the drawer with `Simulation`: a flow,
the entry's fields (`field: value` per line), and **Simular agora**. `sandbox.simulate`:

1. refuses a draft with problems (422);
2. freezes the draft's files at their revision as a **snapshot** version (`<version>.r<revision>`, once per
   revision);
3. installs the snapshot in the **sandbox tenant** (`andar42-sandbox`, `tenants.sandbox = true`, created on first use,
   no connection, left out of the console's lists), in a project per draft;
4. seats the operator in that tenant in every role the draft's flows give tasks to;
5. opens a run with `simulation=True`: recording connectors only, so nothing is called and the effects list what
   would have been done; timers are due at once.

The run is moved by the flow worker like any other (`worker_app`), which looks for work every
`FLOW_WORKER_POLL_SECONDS` (30 s locally): a run may stay `running` with an empty path until the worker picks it up.
The drawer polls `GET /api/v1/platform/sandbox/runs/{id}` every 1.5 s while the run is running and no task is open.
An open task shows its decisions as buttons; deciding sends the digest the operator saw, as any task decision does.

Each answer is drawn on the canvas as an **overlay** (`overlay.runOverlay`): the steps the run passed (`passou
aqui`), the task waiting a decision (`esperando decisão`), and the connections between consecutive steps of the path,
animated. The overlay is read-only and is cleared with "Limpar o desenho".

### Comparison

**Comparar versões** opens `Compare`: a published version (the draft's `based_on` by default) against the draft.
`template_diff.compare` parses both versions' files and reports, per flow, whether it was added, removed or changed,
and for a changed flow the steps added, removed and changed (a step is compared without its routes), the routes whose
target changed (`node`, `label`, `from`, `to`), and the changed words; plus the other files that changed. "Ver no
desenho" draws it with `overlay.comparisonOverlay`: steps `novo` and `mudou`, changed routes animated, removed steps
named in the overlay bar.

### Publication

**Publicar** needs notes ("O que muda nesta versão") and no problem. `template_store.publish` checks the whole draft
again, sets `status = published`, the SHA-256 `digest` of the files, the notes, who and when, registers the version
for the runtime, and records `template.published`. The page then returns to the console's templates tab. From there
the version is installed or upgraded in a tenant (§3).

## 9. Security and tenant isolation

| Risk (OWASP) | How it is closed |
| --- | --- |
| Broken access control | Every route needs the platform operator role; anyone else gets 404. The frontend hides the studio too, but the server is the check. Templates and versions are platform rows under forced RLS: only an operator's transaction writes them. |
| A customer's data reached from the studio | The studio reads no tenant's work. Simulations run only in the sandbox tenant, with recording connectors and no connection; installing in a customer's tenant is a separate console action, bound to that tenant, confirmed by typing its name. |
| Lost or overwritten work | Optimistic locking on `revision` (`If-Match`, 409 `TEMPLATE_DRAFT_STALE`); published versions are immutable by a database trigger. |
| Injection and malformed input | Paths match `template_drafts.PATH`; keys and versions are constrained in the route; YAML is read with `safe_load`; flows must parse as `FlowDefinition`; sizes, file counts, node counts and coordinates are bounded; Pydantic bodies forbid extra fields. |
| XSS | Every word and title is rendered as text by React; nothing in a draft is rendered as HTML. |
| CSRF | Every write needs the CSRF header (`operator_write`, `draft_write`). |
| Abuse | The console's write rate limit, and a separate bucket of 120 draft saves a minute per operator. |
| Accountability | Every save, removal, creation, draft start, simulation and publication is a platform event with the operator, the template, the version and the revision. Installations also reach the tenant's own trail. |
| A rule the canvas skips | The canvas has none: every rule is the server's, and publication checks the whole draft again. |

## 10. Tests

| File | What it shows |
| --- | --- |
| `frontend/src/platform/builder/flowModel.test.ts` | Exits per type, the visit limit's exit, setting an exit and taking one away (back to the end), routes following a task's decisions and a subflow's outcomes, adding, inserting on an exit, removing, renaming with every reference retargeted, duplicating, setting the start, a new wait's owner. |
| `frontend/src/platform/builder/builder.test.tsx` | The console's templates and installations, and the studio against a stubbed API: a step edited from the list and saved from the draft's revision, a part saved as text with publication closed while problems remain, an action added from the panel and its search, the "+" on an exit, a comparison drawn on the flow, a step moved to another desk, Delete then Ctrl+Z, the details window connecting an exit, a task's decisions edited with its routes following, the case plan's note, the starter added one save after the other (keeping the draft's own sections), the first step of a starter flow becoming its start. |
| `frontend/src/platform/builder/overlay.test.ts` | The comparison and simulated-run overlays. |
| `frontend/src/platform/builder/YamlEditor.test.tsx` | The YAML view. |
| `frontend/src/platform/builder/parts/parts.test.tsx` | The part forms, among them a settings section a step reads marked missing and then added, and a step's place set once or per system. |
| `frontend/src/platform/builder/FlowSettings.test.tsx` | A flow's title and inputs saved together, the input types offered. |
| `frontend/src/platform/platform.test.tsx` | The console's tabs. |
| `tests/test_template_store.py` | Seeding, immutability, the whole-version check, the settings a step cannot read (a section missing, misshapen or misspelt) and a new template's starter files passing. |
| `tests/test_template_drafts.py` | Saves and stale revisions, layout apart, problems and reach (with the 300 ms budget), the palette, a new template publishable from its starter, and the founder customer's template rebuilt from an empty draft equal to its seeded version. |
| `tests/test_installation.py` | Install, upgrade, undo and withdraw, and tenant isolation. |

React Flow does not lay out nodes in jsdom, so canvas tests reach steps through their accessible names (the exits'
"+" buttons, the list view, the details window) rather than by position. What jsdom cannot show (that the canvas
draws, that a long flow opens readable, that a simulation's path appears) was checked in the running app on
2026-12-23 (see the roadmap's follow-up).

## 11. Limits and what is not built

- **No co-editing.** Two operators on one draft, or an operator and an assistant through the builder (§12), get a
  409 and a reload, not a merge (enough for a small team); the studio also reads the draft again when its window gets
  the focus back.
- **Undo is per session and per flow.** Reloading the page clears it; the draft's revision history is not
  browsable.
- **No sample data on steps.** The details window shows the types a step reads and gives, not example values; a
  simulation is the way to see values move.
- **The entry of a simulation is typed by hand** (`field: value` lines); picking one of the draft's samples is not
  offered yet.
- **New capabilities come from code.** The studio only uses what the platform registers (§4). Classifying a
  message, decisions beyond `equals`, automation levels, a model profile per step and library flows came with the
  [model steps and shared subflows roadmap](FINISHED_ROADMAPS/ROADMAP_MODEL_STEPS_AND_SHARED_SUBFLOWS_2026-12-24.md);
  a library's flow is drawn as one step and is not opened read-only in the studio.
- **Comments in YAML** survive only edits made in the YAML view (D-WB4).
- **Simulations wait for the worker's poll** (30 s locally); the drawer does not say so beyond the run's status.
- **Tenants never edit structure.** They rename words in "Nomes e rótulos"; any change to a flow goes through the
  Andar 42 team and a new version.

## 12. The template builder over MCP

Built on 2026-12-24 from the [MCP template builder roadmap](FINISHED_ROADMAPS/ROADMAP_MCP_TEMPLATE_BUILDER_2026-12-24.md).
An operator describes a process in plain language to an assistant of their own (Claude Code or Claude Desktop at
first), and the assistant writes the draft, reads its problems after each save, simulates it and compares it with the
published version. The operator then opens the same draft in the studio, fixes what the assistant got wrong, and
publishes it. The assistant never publishes, installs, deletes, sets the audience or moves steps on the canvas.

### A second MCP server

| | The offices' server | The template builder |
| --- | --- | --- |
| Address | `/mcp/` | `/mcp-build/` (`BUILDER_PATH`), mounted only when `MCP_BUILDER_ENABLED` and `MCP_ENABLED` are set |
| Acts for | A member of a tenant, with their roles | A platform operator, checked again on every call |
| Scope | `andar42:read` | `andar42:build` |
| Assistants | Those holding `andar42:read` that the tenant allows (`ai_client_policy`) | Those holding `andar42:build`, given on the platform console (roadmap CA) |
| Tools | Read the office's work | Read templates, write drafts, simulate and compare (§12, tools) |
| Pipeline | `mcp_adapter/pipeline.py` | `mcp_adapter/builder_pipeline.py` |
| Trail | `mcp.tool_called` in the tenant's audit trail | `builder.tool_called` in the platform's events |

Both servers share the OAuth server (`services/oauth_server.py`) and its tables. A request names one scope, which
its resource decides (`_requested_scope`); a request for both, or for a scope its resource does not serve, is refused.
The consent page (`auth/ConsentPage.tsx`) shows a builder request apart ("escrever rascunhos de templates") and only a
platform operator can approve it, for an assistant on the team's list (`may_approve`). The code, the refresh and every
token check (`client_permitted`) test the same list. Each server requires its own scope, so a token opens one server
only; the offices' verifier is built without the team's list, so a builder token is not even live there.

The token is issued in the tenant of the operator's session, as every token is; the builder's tools read no table of
that tenant. `builder_pipeline.operator_of` loads the person through their membership, then requires
`users.platform_operator`: a person who loses the role gets "unknown tool" at their next call and an empty tool list.

### The tools

`mcp_adapter/builder_tools.py` holds fifteen tools, each over the service the studio's route already calls, so a rule
changes in one place:

- **Read:** `read_guide`, `list_templates`, `read_template`, `read_draft` (files as text and the revision, not the
  layout), `read_version`, `read_palette`, `read_problems` (problems and reach).
- **Write:** `create_template` (always private to the office the operator names, by its key), `start_draft`,
  `save_file` (one whole file from the revision read; answers the new revision and the draft's problems after the
  save), `remove_file`.
- **Simulate and compare:** `simulate`, `read_simulation`, `decide_simulated_task` (the sandbox's tasks, to follow a
  branch), `compare`.

A template refusal reaches the assistant as an envelope with a next step and, for a refused file, its problems; a
stale revision tells it to read the draft again and apply its change to the current file. The tools are marked
read-only or not, and `save_file` and `remove_file` destructive, so a client can ask the person before them.

### The language guide

`mcp_adapter/builder_guide.md` is the hand-written overview: the files of a template, the order to write them in
(settings, ontology, flows, samples, plan and office, then `vocabulary.yaml` last), how a flow is written from the
palette, the revision, every rule a problem can name, simulating, and what the person does better on the screen. It is
served as the resource `andar42://builder/guide` and as `read_guide`, whose other parts are the JSON Schemas of a flow,
of `ontology.yaml` and of `template.yaml`, built from the models on each call. Two tests keep the overview honest: it
describes every file `template_drafts.PATH` accepts, and lists every rule the validator and the store can answer.

### The studio and the assistant on one draft

Both save with the revision they read. The studio reads the draft again when its window gets the focus back
(`TemplateEditorPage`), so the assistant's saves appear before the person edits anything, with a notice; a stale save
from the screen still reloads as before. Every builder call is a platform event naming the operator, the assistant's
`client_id`, the tool, the template, version and file, and the revision a save produced.

### Connecting an assistant

1. Set `MCP_ENABLED` and `MCP_BUILDER_ENABLED`.
2. Register the assistant once on the platform console's Assistentes tab (or with `scripts/register_ai_client.py
   --scope andar42:build`), with its return address, and give it the use "Construtor de templates" (`andar42:build`).
   The tab's setup shows the values to paste. Taking the use away refuses the assistant at its next call.
3. The operator adds `https://<api>/mcp-build/` as an MCP server in Claude Code or Claude Desktop, signs in when the
   browser opens, and approves on the consent page.

### Tests

`tests/test_mcp_builder.py`: the scope rules and the guide without a database; then, through the HTTP stack, an
operator connecting and reading the guide, an offices token refused by the builder and the builder's token refused by
`/mcp/`, a member who cannot approve, an assistant whose builder use was taken away (refused at its next call and at
`/authorize`), and a person who lost the role; then, through the
pipeline, a template drafted with its problems after each save, a stale save and the trail, the refusals, a draft
simulated and compared with its published version, and the payables template written file by file in the guide's
order until it has no problems. `auth/consent.test.tsx` and `platform/builder/builder.test.tsx` cover the consent
page's builder request and the reload on focus.
