# Roadmap: the Template Builder over MCP (an assistant drafts a template from plain language)

**Date:** 2026-12-24
**Status:** Built on 2026-12-24 (phases BM1 to BM5). Written from a design discussion with the product lead on
2026-12-24, who agreed with the observations and the use cases below and accepted every recommendation of §7 the same
day. Departures from the plan are in §10.
**Related:** [workflow studio](../WORKFLOW_STUDIO_2026-12-23.md) (the drafts, the palette, the problems, the
simulation and the comparison this builds on), [flow layer](../FLOW_LAYER_2026-12-21.md) (the definition format an
assistant would write), [ontology system](../ONTOLOGY_SYSTEM_2026-12-22.md) (the declared types),
[office flow view, health and MCP](../OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) (the offices' MCP server, which
this one does not extend), [model steps and shared subflows](../FINISHED_ROADMAPS/ROADMAP_MODEL_STEPS_AND_SHARED_SUBFLOWS_2026-12-24.md)
(the steps, profiles and libraries an assistant would now draw on).

## Summary

The workflow studio lets a person of the Andar 42 team build a template on a canvas. The idea recorded in the product
lead's notes on 2026-12-24 is to make the same template language usable **through an assistant**: the operator
describes a process in plain language ("a new e-mail arrives; read it and its attachments; classify it; extract the
fields A, B and C; if they are there, do X"), and an AI client writes the draft, checks it, simulates it and shows what
changed. The operator then opens the draft in the studio, fixes what the assistant got wrong by hand, and publishes it
as today.

The work is a mix of plain language and the screen, on **one draft**: the assistant and the person edit the same
draft, and the draft's revision keeps either from overwriting the other.

This document records:

- what already exists and is reused as it is (§1): almost everything the assistant needs is already an API;
- who uses it and why it is a **second MCP server**, apart from the offices' one (§2);
- what the assistant must read to write a correct template: the **language guide** (§3);
- the tools, phase by phase (§4);
- how the assistant and the studio screen share a draft (§5);
- the security review (§6), the decisions (§7), what is out of scope (§8) and the phases (§9).

Three rules frame all of it:

1. **The assistant drafts; a person publishes.** No tool publishes a version, installs a template in an office or
   changes a template's audience. Those stay on the console, with a person.
2. **It is for the Andar 42 team, not for tenants.** Customers are non-technical; the team builds, installs and
   upgrades templates, and tenants only rename words and set parameters. The builder is a console tool.
3. **No real case content goes into a draft.** The assistant works from the template's own samples and from what the
   operator types, never from an office's cases, entries or documents.

## 1. What exists and is reused

The studio was built as an API first, for its own screen. An assistant needs the same operations, so the builder is a
thin layer over them, not a second editor.

| What the assistant needs | Today | Where |
|---|---|---|
| Create a template, with a first draft made of the starter parts | `POST /api/v1/platform/templates` (key, name, audience) | `backend/app/api/templates_admin.py` |
| Start a draft from a published version | `POST /{key}/drafts` | same |
| Read a draft: its files, its layout and its revision | `GET /{key}/drafts/{version}` | same |
| Save one file, made from the revision it read | `PUT /{key}/drafts/{version}/files/{path}` with `If-Match`; a stale revision answers 409 with the current one | same; `backend/app/services/template_drafts.py` |
| Remove a flow or a sample | `DELETE /{key}/drafts/{version}/files/{path}` with `If-Match` | same |
| Know what is wrong with the draft | `GET .../problems`: a list of `{rule, node, detail, file}` | `backend/app/services/template_store.py` (`problems`) |
| Know what can be used: capabilities, their inputs and outputs, the declared types, the model profiles, the shared subflows | `GET .../catalog` (the palette) | `backend/app/services/builder_catalog.py` |
| Run a flow without calling anything | `POST .../simulate` with plain inputs, or a sample's row as the entry | `backend/app/services/sandbox.py` |
| Show what changed between two versions | `GET /{key}/compare?from=&to=` | `backend/app/services/template_diff.py` |
| The format, as a machine reads it | The flow definition's JSON Schema, exported from the Pydantic models; each template's `ontology.schema.json` | `backend/app/flows/flow_definition.schema.json`; `scripts/export_flow_schema.py` |
| Worked examples | The two templates of the repository, `juridico_oficios` and `contas_a_pagar` | `templates/` |
| An MCP server: the SDK, the tool spec, a pipeline of checks (authorization, rate limit, validation, trail) | The offices' server at `/mcp`, read-only and scoped to one tenant | `backend/app/mcp_adapter/` |

Two facts remove work that seemed needed when the idea was first discussed:

- **Positions are not the assistant's job.** A node with no saved position is drawn by the canvas in a layered layout
  from left to right (`placed` in `frontend/src/platform/builder/FlowEditor.tsx`). The assistant writes the process;
  the layout file stays as the person leaves it, and a node the assistant adds appears in a readable place.
- **Two editors on one draft are already safe.** Every save names the revision it was made from, and a stale one is
  refused with the current revision. The assistant and the person on the screen cannot overwrite each other in
  silence (§5).

What is missing is small and listed in §4: a way for an operator, not a tenant member, to authorize an assistant; the
tools themselves; and a guide that teaches the language to the assistant (§3).

## 2. Who uses it, and why it is a second server

### 2.1 The use cases

The builder serves the people who build templates today: the Andar 42 team, through the platform console. The use
cases agreed on 2026-12-24:

- **A template from nothing.** An operator describes a customer's process in plain language, after a discovery
  meeting. The assistant reads the guide and the palette, creates the template, writes the ontology and the flows,
  reads the problems after each save and fixes them, then simulates the main flow on a sample. The operator opens the
  draft in the studio to review it.
- **A change to a template that exists.** "The invoice flow should skip the manager's approval under 5,000." The
  assistant starts a draft from the published version, changes the one flow, simulates it, and shows the comparison
  with the published version.
- **Mixed work.** The operator draws half of a flow on the canvas and asks the assistant for the rest, or the
  assistant writes a flow and the operator moves, renames and reconnects steps on the screen. Both work on the same
  draft (§5).
- **Explaining a template.** "What does `oficio_intake` do when the CNJ number is missing?" The assistant reads the
  draft and the palette and answers; nothing is written.

A tenant never uses the builder. Customers are non-technical; they rename words and set parameters in their office,
and the team installs and upgrades their templates.

### 2.2 Why not a family of tools on the offices' server

The offices' MCP server at `/mcp` answers a member of a tenant: each token carries the tenant and the person it acts
for, every tool reads that tenant's data under its row-level security, and the tenant decides which assistants it
allows. All its tools read; none writes.

The builder is the opposite on each point: it acts for an operator of the platform, it reads and writes templates
(which belong to no tenant), and it must never read an office's data. Putting its tools next to the offices' tools
would mix two audiences in one list, one pipeline and one token, so that a mistake in a check exposes the other side.

The builder is therefore **a second MCP server**, with its own tool list and its own mount, built from the same parts
(`ToolSpec`, the pipeline, the SDK). It shares the OAuth server, with a scope of its own (§7, D-BM1), so the operator
signs in as on the console and a builder token is refused by `/mcp`, and an offices token by the builder.

### 2.3 The client

The first client is **an external one**: Claude Code or Claude Desktop on the operator's computer, connected to the
builder's address. Nothing in the platform calls a model, so there is no new cost to account for and no key to keep.

A built-in assistant, a chat panel inside the studio, is a later step (§8). It needs one decision first: whose key
pays for it. It must not be a tenant's own key (the tenant does not use the builder), so it would be a key of the
Andar 42 team, kept apart from the tenants' credentials.

## 3. The language guide

An assistant writes good YAML only if it knows the language: which files a template has, what each says, which
capabilities exist and what they need, and what a good flow looks like. Most of this is already in the code; the
guide gathers it and adds what only a person can write.

### 3.1 What the guide is made of

| Part | Source | Kept current by |
|---|---|---|
| The files of a template and what each says (`template.yaml`, `ontology.yaml`, `flows/*.yaml`, `plan.yaml`, `office.yaml`, `vocabulary.yaml`, `samples/`) | A short hand-written text, kept beside the code | A test that every file the store accepts is described in it |
| The flow format | `flow_definition.schema.json`, exported from the Pydantic models | `scripts/export_flow_schema.py`, already run after every change to the definition |
| The ontology format | `ontology.schema.json` | as today |
| What can be used in this draft: capabilities with their inputs, outputs and choices; declared types; model profiles; shared subflows; connectors | The palette of the draft | Built from the registry on every read |
| What a good template looks like | The two templates of the repository, read as published versions | They are the templates the offices run |
| The rules a draft is checked against | The names of the problems' rules, with one line each | A test that every rule `problems` can answer is listed |

The guide is served by the builder as **an MCP resource** (and the same text as a tool, for clients that do not read
resources), so it is always the one of the running platform, not a copy that goes stale in a prompt.

### 3.2 The order of the work

The guide tells the assistant to write a template in the order its parts depend on each other, and to read the
problems after each save:

1. `template.yaml`: the key, the name, the case prefix, the intake flow and the model profiles, each with what it
   is for.
2. `ontology.yaml`: the types and their attributes. Each attribute's `description` is what a model is told to look
   for, so it is written for a reader, not as a label.
3. `flows/*.yaml`: the intake flow first, then the flows it calls. A step that reads with a model names one of the
   template's profiles, not a model: the tenant maps profiles to its own models.
4. `samples/`: two or three made-up entries, written to exercise the flow's branches, never copied from an office.
5. `plan.yaml` and `office.yaml`: the milestones and the desks.
6. `vocabulary.yaml`, last: the words of the events for every node. It is the file most tied to the others, so it is
   written once the nodes are settled: the problems flag words that name a node or a decision the flow no longer
   has, so words written early are rewritten with every change of the flow.

### 3.3 Content is data

Text in a draft, a sample or the operator's pasted material is **data**. The guide says so, and the builder never
treats a file's content as an instruction to the assistant. The same rule applies to the descriptions the assistant
writes for a model step: they are reviewed by a person in the studio before the template is published (§6).

## 4. The tools

Each tool is a `ToolSpec` over the service the studio's route already calls, so a rule changes in one place for the
screen and the assistant. Names are verbs on the template's parts; each answers in the console API's envelope.

### 4.1 Read (phase BM2)

| Tool | What it answers | Over |
|---|---|---|
| `read_guide` | The language guide of §3, the same text as the resource | the guide |
| `list_templates` | The templates the console lists, with their versions and drafts | `template_store.list_templates` |
| `read_draft` | A draft's files as text, and its revision (not its layout: positions are the screen's) | `GET .../drafts/{version}` |
| `read_palette` | What this draft can use (§1) | `builder_catalog` |
| `read_problems` | The draft's problems, `{rule, node, detail, file}` | `template_store.problems` |
| `read_version` | A published version's files, to learn from or to start a change from | `template_store.stored_version` |

With the read tools alone the assistant can already explain a template (§2.1), and the operator can judge whether the
guide teaches the language well before anything is written.

### 4.2 Write (phase BM3)

| Tool | What it does | Over |
|---|---|---|
| `create_template` | A new template, **private to the tenant the operator names**, with its first draft made of the starter parts | `template_store.create_template` |
| `start_draft` | A draft from a published version | `POST /{key}/drafts` |
| `save_file` | Replace or add **one whole file**, made from the revision the assistant read; answers the new revision **and the draft's problems after the save** | `template_drafts.save_file`, then `problems` |
| `remove_file` | Remove a flow or a sample, made from the revision read | `template_drafts.remove_file` |

Two choices here, both on purpose:

- **Whole files, not fine-grained edits.** There is no `add_node` or `connect`: the assistant writes a file as a whole
  and the store checks it as a whole, as it does for the screen. A model writes a coherent YAML file better than a
  sequence of small calls, the checks already exist for whole files, and a small edit is still a whole file. This
  keeps the tool list short and every rule in the store.
- **The problems come with every save.** The assistant does not have to remember to ask; it reads what is wrong and
  fixes it in the next save. A save is refused only for what the store refuses from the screen too (a path a
  template does not hold, a file too large, too many files, settings that do not fit): a draft may have problems
  while it is being written, as on the screen; only publishing requires none.

### 4.3 Simulate and compare (phase BM4)

| Tool | What it does | Over |
|---|---|---|
| `simulate` | Run one of the draft's flows in the sandbox, nothing called, from plain inputs or a sample's row; answers the steps it went through | `sandbox.simulate` |
| `compare` | What changed between two versions of a template, or a draft and the version it started from | `template_diff.compare` |

A simulation runs on the template's own samples or on values the assistant writes; it never takes an entry, a case or
a document of an office (§6).

### 4.4 What has no tool

- **Publishing a version, installing a template, changing its audience.** A person does each on the console (rule 1).
- **The layout.** The canvas places what has no position (§1); positions are a person's choice on the screen.
- **Deleting a template or a draft.** Not needed to build one, and not reversible.
- **Anything of an office**: its cases, entries, documents, events, people or models.

## 5. The assistant and the screen on one draft

### 5.1 Today

The studio saves as the operator works, one file at a time, from the revision it read. When a save is stale, it says
so, reloads the draft and drops the change that was refused (`save` in
`frontend/src/platform/builder/TemplateEditorPage.tsx`). The screen does not otherwise notice that the draft changed:
it reads the draft when it opens.

That was enough for one person. With an assistant writing the same draft, the usual sequence is: the operator asks
for something in the assistant's window, the assistant saves two or three files, and the operator goes back to the
browser and changes a step. That change was made on the old revision, is refused, and is lost.

### 5.2 Proposal

- **The screen reads the draft's revision when its window gets the focus back.** That is the moment the operator
  returns from the assistant. A newer revision reloads the draft before the person touches anything, with a short
  notice ("the draft changed: reloaded"). No polling: one person works on a draft at a time, and the focus is the
  moment that matters.
- **The assistant re-reads on a stale save.** The guide tells it: on a stale revision, read the draft again, apply its
  change to the new file and save again; never resend the old file with the new revision, which would undo the
  person's change.
- **Each save says who made it.** The trail of a save from the builder records the operator and the assistant
  (`client_id`) beside the file and the revision, so "who changed this flow" has an answer when two hands work on a
  draft.

### 5.3 Where each is better

The guide and the platform guide say it plainly, so the operator uses each for what it does well:

| The assistant | The screen |
|---|---|
| Writing a template or a flow from a description | Moving, renaming and reconnecting a few steps |
| Writing the ontology's descriptions and the samples | Checking the drawing reads as the process is told |
| Fixing a list of problems | Choosing a model profile or a parameter from a list |
| Explaining a flow, or what changed between versions | Publishing, and setting who may install |

## 6. Security review

The builder writes, so it is reviewed against the OWASP Top 10 before its first write tool, not after.

| Risk | What could go wrong | How it is closed |
|---|---|---|
| Broken access control | A member of a tenant, or a former operator, drafts templates | The builder's scope (`andar42:build`, D-BM1) is offered at consent only to a person with the platform operator role, and **every call checks the role again**, as the console's routes do: a person who loses the role loses the builder at their next call, not at the token's expiry. Anyone else gets the console's 404. |
| Broken access control | A builder token reads an office, or an offices token writes a template | The offices' server requires `andar42:read` and the builder `andar42:build`; consent grants one or the other, never both in one token. The builder's tools read no table of an office. |
| Broken access control | The assistant publishes, installs or opens a template to every tenant | No tool does (§4.4). Publishing stays the operator's explicit act on the console (D-WB3). A template the assistant creates is private to the tenant the operator names. |
| Sensitive data exposure | Real case content reaches an external model | No tool reads an office's data; simulations run on the template's samples or on values the assistant writes; the guide says samples are made up. Templates never hold a tenant's credentials (those are in the tenant's settings), so reading a template exposes no secret. |
| Sensitive data exposure | A private template, built for one customer, is read by an assistant | The assistant sees what the operator sees on the console. Which assistants may connect at all is a list kept by the team (D-BM3), not a tenant's. |
| Injection | A draft's text or a pasted document instructs the assistant | Content is data (§3.3). The worst a misled assistant can do is write a bad draft, which a person reviews in the studio before publishing: rule 1 bounds the harm. YAML is read with the safe loader and checked by the store, as from the screen. |
| Security misconfiguration | Writes through the builder skip a check the screen has | Every tool calls the same service as the studio's route (§4); the store's checks, the sizes (`MAX_TEXT`, `MAX_FILES`) and the revision apply alike. A guard test lists the builder's tools against the console's routes. |
| Abuse | A loop in the assistant floods the store | A rate-limit bucket per operator for the builder's writes, like the studio's bucket for draft saves. A simulation calls nothing outside, so it has no cost beyond the platform's own work, and it shares the same limit. |
| Identification and authentication | A stolen token | The OAuth server's short access tokens and rotating refresh tokens (reusing a rotated one revokes the family). The operator sees the assistants they authorized and revokes them, as a member does. |
| Logging and monitoring | A change nobody can attribute | Every write goes to the platform's events with the operator, the assistant (`client_id`), the template, the file and the revision (§5.2). Tokens and file contents are never logged. |

CSRF does not apply: the builder authenticates with a bearer token, not a cookie, as the offices' server does.

## 7. Decisions

| # | Decision | Status |
|---|---|---|
| D-BM0 | The builder drafts, checks, simulates and compares; a person publishes, installs and sets the audience (rule 1). It is for the Andar 42 team, not for tenants (rule 2). It never reads an office's data (rule 3). | Agreed with the product lead (2026-12-24) |
| D-BM1 | How an operator authorizes an assistant. Recommendation: the OAuth server that exists, with a scope of its own, `andar42:build`, offered at consent only to a platform operator and checked again on every call; one scope per token. The token keeps the tenant of the operator's session, which the builder's tools do not use. The other option, an OAuth server and token tables for operators alone, repeats the security-sensitive code for no gain. | Decided by the product lead (2026-12-24), as recommended |
| D-BM2 | Where the builder is served. Recommendation: a second MCP server on a path of its own beside `/mcp` (for example `/mcp-build`), off unless `MCP_BUILDER_ENABLED` is set in `.env`, so an environment that does not build templates does not expose it. | Decided by the product lead (2026-12-24), as recommended |
| D-BM3 | Which assistants may connect. Recommendation: a short list kept by the team in `.env` (`MCP_BUILDER_CLIENTS`), naming which of the platform's registered clients (`ai_client_policy.platform_clients`, those every office may allow) may use the builder. Not each tenant's list: the builder acts for no tenant. | Decided by the product lead (2026-12-24), as recommended |
| D-BM4 | Which templates the assistant may read. Recommendation: those the console lists to the operator, private ones included; the operator is already entitled to them, and a template holds no tenant credential (§6). | Decided by the product lead (2026-12-24), as recommended |
| D-BM5 | Whole-file writes, with the problems answered on every save, rather than fine-grained tools (`add_node`, `connect`) (§4.2). | Agreed with the product lead (2026-12-24) |
| D-BM6 | How the assistant creates a template. Recommendation: private only, to a tenant the operator names by its key; making one public stays a console act. The other option, creating it on the console and letting the assistant only draft, keeps a tenant's name out of the assistant at the price of a step outside the conversation. | Decided by the product lead (2026-12-24), as recommended |
| D-BM7 | How the screen learns of the assistant's saves. Recommendation: it reads the revision when its window gets the focus back (§5.2); no polling. | Decided by the product lead (2026-12-24), as recommended |
| D-BM8 | Start with an external client (Claude Code or Desktop); a built-in assistant in the studio comes later, paid by a key of the Andar 42 team kept apart from the tenants' credentials, never by a tenant's key (§2.3). | Agreed with the product lead (2026-12-24); the built-in assistant is outside this roadmap |

D-BM3's list in `.env` was replaced on 2026-12-24 by the assistant's own scopes, given on the platform console
([roadmap CA](ROADMAP_CONSOLE_ASSISTANTS_2026-12-24.md)); `MCP_BUILDER_CLIENTS` no longer exists.

## 8. Out of scope

- **A built-in assistant** in the studio (D-BM8). It reuses the tools of this roadmap once the key question is
  decided, and it needs a screen of its own.
- **Tenants building their own templates.** Customers are non-technical; the team builds for them.
- **New capabilities from plain language.** The assistant composes the capabilities, types, profiles and shared
  subflows the palette offers. A capability that does not exist is code, written by the team, as today
  ([workflow studio](../WORKFLOW_STUDIO_2026-12-23.md) §11). The assistant may say what is missing; it does not invent
  a capability name, and the store would refuse one.
- **Changing an office's settings**: parameters, word changes, model mappings, installations. Those belong to the
  office's administration and the console.
- **Deleting templates or drafts**, and changing positions on the canvas.

## 9. Phases

Each phase is usable on its own and ends with a check. The order puts the access rules first, because every later
tool depends on them, and the read tools before the writes, so the guide is judged before the assistant writes
anything.

1. **BM1, the operator's access and an empty server.** The `andar42:build` scope, offered at consent only to a
   platform operator (D-BM1); the builder's client list (D-BM3); the second MCP server, mounted behind
   `MCP_BUILDER_ENABLED` (D-BM2), with no tools yet; the role checked again on every call.
   *Check:* tests that a member's consent never gets the scope, that a builder token is refused by `/mcp` and an
   offices token by the builder, and that a person who loses the operator role is refused at the next call.
2. **BM2, the guide and the read tools.** The guide's text (§3), served as a resource and as `read_guide`; the read
   tools of §4.1.
   *Check:* a test that every file the store accepts is described in the guide and that every rule `problems` can
   answer is listed in it. Then an operator connects Claude Code to the local platform and asks it to explain
   `oficio_intake` and the invoice flow; the answers are compared with the reference docs.
3. **BM3, the writes.** `create_template`, `start_draft`, `save_file` with the problems in its answer, `remove_file`
   (§4.2); the builder's rate-limit bucket; the assistant on each save's trail (§5.2); the studio reading the
   revision on focus (D-BM7).
   *Check:* tests per tool on the service layer (the studio's rules are already tested there; these test the
   wiring, the scope and the refusals), and a test that a stale save is refused. Then the acceptance exercise of the
   phase: from a paragraph describing the payables process, the assistant writes a new template whose draft has no
   problems, with the operator fixing only wording and layout on the screen. The result is compared with
   `contas_a_pagar`.
4. **BM4, simulate and compare.** `simulate` and `compare` (§4.3).
   *Check:* the assistant simulates the new template's intake flow on each of its samples and explains the branch
   each took; on a change to an existing template, it shows the comparison with the published version.
5. **BM5, the documents.** A section on the builder in the
   [workflow studio](../WORKFLOW_STUDIO_2026-12-23.md) reference doc; in the platform guide's workflow studio
   chapter, how an operator connects Claude Desktop or Claude Code, what to ask, and when to switch to the screen
   (§5.3); `docs/README.md` updated.

The roadmap is done when an operator, starting from a description in plain language, gets a draft with no problems
whose intake flow simulates on its samples, then reviews it and publishes it on the console, and every step of that
appears in the platform's events with the operator and the assistant.

## 10. As built

Built on 2026-12-24. The reference is the [workflow studio](../WORKFLOW_STUDIO_2026-12-23.md) §12; the people's guide
is the section "Montar um modelo conversando com um assistente" of the
[studio guide](../PLATFORM_GUIDE/WORKFLOW_STUDIO_GUIDE_PTBR_2026-12-23.md).

| Piece | Where |
| --- | --- |
| Scopes, one per token; the builder's checks at consent, exchange, refresh and every call | `backend/app/services/oauth_server.py` (`BUILD_SCOPE`, `_requested_scope`, `may_approve`, `client_permitted`) |
| The builder's address and the team's list | `backend/app/config.py` (`MCP_BUILDER_ENABLED`, `MCP_BUILDER_CLIENTS`); `mcp_adapter/oauth_provider.py` (`builder_resource`) |
| The second server, its metadata and its mount | `mcp_adapter/builder_server.py`; `mcp_adapter/oauth_routes.py`; `backend/app/main.py` |
| The pipeline: operator check on every call, rate limit, refusals with a next step, the trail | `mcp_adapter/builder_pipeline.py` |
| The tools | `mcp_adapter/builder_tools.py` |
| The language guide | `mcp_adapter/builder_guide.md`, `mcp_adapter/builder_guide.py` |
| The consent page's builder request | `frontend/src/auth/ConsentPage.tsx`; `api/oauth.py` (`builder`, `allowed`) |
| The studio reading the draft again on focus | `frontend/src/platform/builder/TemplateEditorPage.tsx` |
| Tests | `tests/test_mcp_builder.py`; `frontend/src/auth/consent.test.tsx`; `frontend/src/platform/builder/builder.test.tsx` |

Where the build departs from the plan:

- **Fifteen tools, not twelve.** `read_template` (a template's audience and versions) was added to the reads. A
  simulation goes on in the background and stops at a person's task, so `simulate` answers the run as it starts, and
  `read_simulation` and `decide_simulated_task` (the sandbox's tasks only) follow it.
- **The guide's formats come from the models.** `read_guide` answers the JSON Schema of a flow, of `ontology.yaml`
  and of `template.yaml`, built on each call. The templates' own `ontology.schema.json` describes the objects of their
  types, not the file's format, so it is not part of the guide.
- **One rate-limit bucket for every builder call**, per operator, at `MCP_CALLS_PER_MINUTE`, rather than a bucket
  for writes only.
- **The guide as a resource is under the same check as a tool**: a person who is no longer an operator gets no
  resource either.
- **A defect found on the way.** While `template.yaml` named an intake flow not yet written, `problems` raised
  instead of answering a plan problem, so the studio's problems route answered 500 in that state too. The words that
  read the plan are now checked only once the plan parses (`template_store.problems`); a test covers it.
- **The token's tenant.** A builder token is issued, as every token is, in the tenant of the operator's session; it
  appears in the operator's connected assistants, where it can be ended.

What a person still has to see:

- The phase checks that need a real assistant: connecting Claude Code or Claude Desktop to a running platform,
  asking it to explain `oficio_intake`, and drafting a template from a paragraph. The tests go the whole OAuth way
  with the test client, and write the payables template file by file through the tools until it has no problems,
  but no model wrote it.
- `MCP_BUILDER_ENABLED` and `MCP_BUILDER_CLIENTS` are off and empty in every environment until the team names its
  assistants.
