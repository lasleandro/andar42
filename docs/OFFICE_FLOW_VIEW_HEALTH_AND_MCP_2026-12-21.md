# The office, the flow view, project health and the AI assistant

Phase FC6 of the [founder-customer roadmap](ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md) adds four
things on top of the panel of FC4 and the answers of FC5:

- a **virtual office**, where the work of a project is seen as desks instead of a list;
- a **flow view**, where a run's path is drawn on the graph of its flow;
- a **health panel**, where an administrator sees what stops the work, why, and who acts, and can pause it;
- an **MCP server**, so the office's AI assistant can read a person's work with that person's access.

The first three read what already exists. Only the MCP server adds tables (OAuth), and it only reads too: nothing
the assistant does can decide, approve or send.

This document is for developers. The people who use these screens have the
[panel guide](PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md) and the
[administration guide](PLATFORM_GUIDE/ADMINISTRATION_GUIDE_PTBR_2026-12-21.md).

## One projection for the queue and the office

`backend/app/services/projection.py` is the one read model both screens use. An **item** is an open task the
person may decide (`flow_tasks.decidable_tasks`), with its case, its desk, its role, its due time and risk, and
whether it is an approval. A **stalled run** is a run that `failed` or is `suspended`, shown on the desk of the
last step it entered. Both lists are filtered by the person's grants before anything is counted.

`projection()` returns the items, the stalled runs and a `revision`: the digest of the items' ids, bound digests
and desks, and of the stalled runs. Two screens showing the same revision show the same work.

- `GET /api/v1/tasks/queue` is the panel's queue: a page of the items, with `revision`, `total` and `stalled`, and
  an optional `project_id`.
- `GET /api/v1/office` lists the projects the person may open; `GET /api/v1/office/{project_id}` is one project's
  office: each desk of its template with its state and counts, plus the items and stalled runs it counted.

Desks come from the template, not from the code: `templates/juridico_oficios/office.yaml` names six desks
(recepção, cadastro, arquivo, controladoria, assistência, secretaria), the columns of the grid, and which nodes of
the flow each desk holds. A desk's state is the most urgent of: `failure` (a stalled run), `awaiting_approval` (an
approval task), `awaiting_data` (any other task), `free`. A task on a node no desk names is counted as `unplaced`,
so the desks always add up to the queue.

A task a rule decides (roadmap MS4, a task's `automation`) is written already decided, with no person
(`flow_tasks.decided_by_rule`), so it never enters the queue nor a desk's counts; the office's events name the system
as who decided it. When the tenant sets the task back to "a person always checks", the next ones are items again.

`tests/test_projection.py` checks that the queue and the office carry the same revision and total (H15 on the
server), that a suspended run turns its desk to `failure` and changes the revision, and that a person with no
grant sees no office.

## The virtual office

The work is shown in the tabs of the top bar (`AreaNav.tsx`), as the
[Painel board and list roadmap](FINISHED_ROADMAPS/ROADMAP_PAINEL_BOARD_AND_LIST_2026-12-22.md) settled (D-PU2):

| Tab | Addresses | Page |
| --- | --- | --- |
| **Painel** | Quadro `/panel/board`, Lista `/panel/list`, Indicadores `/indicators`, behind a switch centred under each page's header (`ViewToggle.tsx`) | `PanelPage.tsx`, `indicators/IndicatorsPage.tsx` |
| **Escritório** | `/office`, the room; not offered below 768 px | `OfficePage.tsx` |
| **Rede** | `/office/network` | `OfficePage.tsx` |
| **Eventos** | `/events` | `EventsPage.tsx` |

Only the Painel has a switch, as its views draw the same work; each other tab is one page. The Painel tab opens the
view last used (`andar42.painel.view`) and is also current on a case page. A tab's click takes the address's
`?project=` along, and `?task=` between the Painel and the Escritório (H15); it reads them when clicked, since pages
change their address in place.

**The Painel.** `/panel` settles on a layout: below 768 px always the Lista; otherwise the one kept in
`andar42.painel.layout`, or by role on the first visit (the Quadro for managers, the Lista for everyone else).
Both layouts are one page fed by one reading (`usePainel.ts`): with a project chosen it reads
`GET /api/v1/office/{id}`, with "Todos os projetos" (Lista only) it follows the pages of `GET /api/v1/tasks/queue`
up to the server's cap of 500 items. Switching layouts does not read again; the quick filters and the search
(`workFilter.ts`, `WorkFilters.tsx`) and the day's numbers (`DayNumbers.tsx`) are shared above both.

- The **Quadro** (`Board.tsx`) draws one column per desk in the template's order, plus an "Sem mesa" column only
  when an item or a stalled run falls outside every desk, so the columns always add up to the queue. A column's
  head carries the desk's state, its agent and its counts; late tasks come first. Cards are `QueueItem.tsx`, the
  same card the Lista's side uses. There is no drag and drop: a task moves only when someone decides it.
- The **Lista** (`TaskList.tsx`) is the sortable table with saved views (`andar42.tasks.views`).
- Choosing a task opens `TaskReview` beside the work (an overlay below the 2xl breakpoint), or the assignment card
  when the person cannot decide it. The task and the project are kept in the address (`?project=`, `?task=`).
- Managers see "Toda a equipe" by default (`scope=office`, `ScopeSwitch.tsx`); the choice is kept per browser.

**The Escritório and the Rede.** `OfficePage.tsx` draws both: `/office` is the room, `/office/network` the Rede.
Below 768 px the Escritório tab is not offered and `/office` opens the Rede. A side column shows the day's numbers and the person's next five
tasks, as links that open the task on its desk.

- Choosing a desk lists its tasks and stalled runs; choosing a task opens the same `TaskReview` as the Painel. The
  desk, the task and the project are kept in the address (`?project=`, `?desk=`, `?task=`).
- The Escritório tab carries the selected task: from the Quadro or the Lista, the room opens on that task's desk
  with the task open; and back (H15, `office.test.tsx`).
- Both areas read the projection again every 15 seconds while the page is visible. When a run turns up on a
  different desk from the one it was last seen on, the plate that received it plays a short arrival animation and a
  polite live region says "Um caso passou de Recepção para Cadastro." With reduced motion the animation becomes a
  still outline.
- The pixel room (FC6b step 8, `src/avatars/PixelRoom.tsx`) is the Escritório's room. The canvas is decoration (`role="img"`
  with a summary); the plates over it are the desks' buttons, so tests and assistive technology see the desks. Who sits at a desk comes
  from `GET /api/v1/office/{id}/team` (`services/team.py`): a person whose grant on the project can take a task of
  one of the desk's nodes, the desk's specialist first. Each desk's agent (name, `ai` or `rules`, what it does) is in
  the template's `office.yaml`. Sprites are composed in the browser from seven stored choices
  (`services/avatars.py`, `src/avatars/sprites.ts`).
- The network is the Rede (FC6b step 7, `services/network.py`; redrawn as a network of actors by the
  [actor network roadmap](FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md)). A hand-off is two
  consecutive node activations of a run at nodes of different desks, so the network reads only what the runtime
  already stores. `GET /api/v1/office/{id}/network?days=1|7|30` counts them per pair of desks over the visible runs.
  A hand-off counts as a person's when a task was decided at the desk the run left, before it left; otherwise the
  desk's agent passed it on. The case page gets the same hand-offs in order (`handoffs` in `GET /api/v1/cases/{id}`).
  The same endpoint adds the actor network (`services/actor_network.py`): the people, agents, tasks and the systems
  each step touches, counted over the events the reader may see, for one case with `case_id`. It is drawn in plain HTML
  and SVG (`src/panel/ActorNetwork.tsx`, layout in `actorLayout.ts`), with its text equivalent below; the case page
  shows it following its case, above the hand-offs in order (`src/panel/NetworkView.tsx`).
- `contrast.test.ts` reads the palette from `index.css` and checks every text and state colour pair the office uses
  against WCAG 2.2 AA (4.5:1 for text, 3:1 for the state stripes and the focus ring). The free desk's mint stripe is
  decoration: its state is also written on the desk.

## The flow view

`/flow?run={id}` (`frontend/src/panel/FlowPage.tsx`) draws the published version a run follows, read-only, with
[React Flow](https://reactflow.dev) (`@xyflow/react` 13.1.0, MIT, pinned; `npm audit` found nothing). It is the
roadmap's choice; the library is loaded only when the page opens, so the rest of the app does not carry it.

- `GET /api/v1/flow-versions/{id}/graph` returns the version's nodes (key, type, title, and role, capability or
  outcome) and edges, each labelled with the decision, outcome or condition taken. The edges are the flow validator's
  own (`flows/validator.edges`), so the drawing and the publication rules cannot disagree. `GET /api/v1/runs/{id}`
  now also returns `flow_version_id`.
- The layout is computed in the browser (`flowLayout.ts`): each node in the column of its shortest distance from
  the start, unreachable nodes last. No layout library.
- The nodes the run entered and the edges between consecutive steps of its path are highlighted; the last step is
  ringed. Under the graph, the same path is an ordered list with the time of each step, for screen readers and for
  reading.
- Both endpoints answer the tenant admin only, as the run API did since FC3. The health panel links each stalled
  run and each unknown send to its flow view for them.

`tests/test_flow_view.py` runs a case to its end (a new matter blocked by conflict) and checks that every step of
the path is an edge of the graph and that each decision in the trail is the label of the edge the run took from
that task. `flow.test.tsx` checks the layout and that the page lists the path in the trail's order.

## Project health and pausing

`GET /api/v1/projects/{id}/health` (`services/health.py`) answers the tenant admin and the project's own
`project_admin`; anyone else gets 404. Each problem carries a `cause` (a code the screen translates) and `acts`, the
role that can resolve it:

| What | Shown | Causes | Who acts |
| --- | --- | --- | --- |
| Each connection | state, last check and last success, earliest expiry of its active channels, last notification, oldest pending notification | `connection_unchecked`, `connection_read_only`, `connection_failing`, `connection_paused`, `channel_expiring` (under 24 h), `notification_backlog` (pending over 15 min) | tenant admin |
| The tenant's model key | the default model's state, last error and success (the other registered models, used by the projects' model profiles, show their own state on the AI model tab) | `model_missing`, `model_unchecked`, `model_failing` | tenant admin |
| Runs stopped on a step | status, last worker error | `connection_unusable` (suspended), `run_failed` | tenant admin; project admin |
| Alerts not delivered | case code, channel, attempts | `alert_undelivered` | tenant admin |
| Actions of unknown outcome | run, step, capability | `effect_unknown` | the role of the run's open task (the reconciliation task of FC5), else the project admin |

Every model call is recorded in `model_calls` with its purpose, model, tokens and, for a flow step, the flow, node
and model profile that made it (roadmap MS5); the project's settings page sums them per step for the last 30 days.
The health answer reads none of it: a failing call already turns its model's state `failing`.

The `problems` count adds one per connection with causes, one for the model key, one per stopped run, alert and
action, and one when the project is paused. Nothing in the answer holds case content.

Pausing is reversible and recorded in the trail:

- `PUT /api/v1/connections/{id}/paused` pauses one connection (`connection.paused` / `connection.resumed`).
- `PUT /api/v1/projects/{id}/status` with `paused` or `active` pauses the whole project (`project.paused` /
  `project.resumed`).

A paused connection or project makes `connections.usable()` false, so a run that needs it is suspended at its next
step and resumes by itself once it is usable again; the intake worker skips it. Both answer with the health as it is
after the change.

`/project-health` (`HealthPage.tsx`) shows it, with the pause buttons, and is linked in the header for tenant and
project admins. `tests/test_health.py` injects one of each failure of FC4 and FC5 and checks its cause and who acts,
then pauses and resumes and checks `usable()` and the trail.

## The AI assistant through MCP

The office brings its own assistant (BYOA). It connects to `/mcp/` as an OAuth 2.1 public client and reads with the
access of the person who connected it, in the tenant they were signed in to.

**How it connects.** The assistant sends the person's browser to `/authorize` (PKCE S256). Andar 42 records a pending
request and sends the browser to the consent page `/oauth/consent`, where the signed-in person sees the assistant,
the office and what it may read, and allows or refuses. Allowing returns a single-use code (5 minutes) to the
assistant's registered address; the assistant trades it at `/token` for an access token (60 minutes) and a refresh
token (30 days). Refresh tokens rotate; presenting a rotated one again revokes the whole family.

**Who may connect.** Assistants are registered by the platform, on the console's Assistentes tab
(`/api/v1/platform/ai-clients`, roadmap CA) or by `scripts/register_ai_client.py`, both through
`services/platform_ai_clients.py`: exact return addresses, https or loopback only; there is no dynamic registration.
Each assistant holds the scopes the console gave it (`oauth_clients.scopes`): `andar42:read` offers it to the offices,
`andar42:build` lets it use the template builder; a new one holds none. `/authorize` refuses a scope the client does not
hold, and consent, exchange, refresh and every call check again, so taking a use away acts on the next call. Changing
an assistant's return addresses needs the name typed and a sign-in of the last five minutes (the session's
`auth_time`, 403 `RECENT_SIGN_IN_REQUIRED` otherwise), and every operator sees a notice of it for seven days. Each tenant
then lists the assistants it allows among those offered (`GET`/`PUT /api/v1/ai-clients`, the "Assistentes de IA"
tab). A client the tenant does not allow is refused at
consent (403 `AI_CLIENT_NOT_ALLOWED`). Withdrawing it revokes its tokens in the tenant, and every call checks again,
so the next call answers 401.

**What it can do.** Four tools, all read-only (`services/assistant.py`), answered with the web's access rules:

| Tool | Answers |
| --- | --- |
| `list_workflows` | the latest version of each flow in the projects the person may open |
| `list_my_tasks` | the person's open tasks, the riskiest first: the panel's queue, without entry text |
| `get_run_status` | a run's state, current step and the tasks it waits for |
| `explain_execution` | each step a run went through, with the decision at each task and the outcome of each action |

The person and the tenant come from the token, never from the arguments. A run the person may not see answers as if
it did not exist (H12 through the assistant). Every call is in the trail as `mcp.tool_called`, with the client's id in
`audit_events.client_id`. There is no tool that writes: a call to any other name, such as an attempt to approve, is
refused like an unknown tool and recorded as `mcp.tool_refused`.

**How it is built.** The pinned `mcp` SDK owns the protocol: the OAuth endpoints and metadata
(`/.well-known/oauth-authorization-server`, `/.well-known/oauth-protected-resource/mcp/`), PKCE and redirect checks,
bearer authentication and the streamable HTTP transport (stateless, JSON answers, DNS-rebinding protection for the
public host). Andar 42 supplies `mcp_adapter/oauth_provider.py` (the SDK's provider and token verifier),
`mcp_adapter/oauth_routes.py` (the routes at the root, 60 requests per minute per address),
`mcp_adapter/server.py` (the tools, the trail, the refusal) and `services/oauth_server.py` (the rules). Every code
and token is stored as the SHA-256 digest of a random value. Tokens and approved requests are under row-level
security; a token is found before its tenant is known through the SECURITY DEFINER functions `oauth_token_tenant`
and `oauth_code_tenant`, as the hooks find a channel's tenant (migration `ab8932c0299d`).

**A reduced port.** Kirya Core's MCP stack is about 7,000 lines. Ported, reduced: the provider, the routes, the
rules and the models. Cut: Kirya's tools and ontology links, dynamic and metadata-document (CIMD) clients,
confidential per-tenant clients, MFA policy, external applications and delegated credentials, per-host redirect
exceptions for hosted chat clients, and the revocation endpoint (the SDK's needs a client secret; the tenant admin
revokes instead). Any of these can come back when a customer's assistant needs it; `docs/COPIED_FROM_KIRYA` lists
what came from where.

`tests/test_mcp.py` goes the whole way a real client does (authorize, consent, token, `/mcp/`) and checks H13, H12
through the assistant, the refused approval, the client refused at consent and the 401 after it is withdrawn.

**A second server for the Andar 42 team.** The OAuth server also serves the template builder at `/mcp-build/`
(2026-12-24): a platform operator's assistant drafts templates there, under its own scope, `andar42:build`, and the
team's own list of assistants. A token names one scope, so an offices token does not open the builder and a builder
token does not open `/mcp/`. The builder is described in the [workflow studio reference](WORKFLOW_STUDIO_2026-12-23.md)
§12.

## Settings

| Setting | Default | Meaning |
| --- | --- | --- |
| `MCP_ENABLED` | `false` | Mounts `/mcp/` and the OAuth routes. Off unless enabled. |
| `PUBLIC_BASE_URL` | `http://localhost:8042` | The API's public address: the OAuth issuer, the base of `/mcp/`, and the only host `/mcp/` accepts. https outside development (the SDK refuses an http issuer other than localhost). |
| `OAUTH_ACCESS_TOKEN_MINUTES` | `60` | Lifetime of an access token. |
| `OAUTH_REFRESH_TOKEN_DAYS` | `30` | Lifetime of a refresh token. |
| `FRONTEND_URL` | (existing) | Where `/authorize` sends the browser for consent (`/oauth/consent`). |
| `MCP_BUILDER_ENABLED` | `false` | Mounts the template builder at `/mcp-build/` (needs `MCP_ENABLED`). |

The office layout is in the template (`office.yaml`); the health thresholds (24 hours for a channel, 15 minutes for a
backlog) are constants in `services/health.py`.

## Not yet verified

- No real AI assistant has connected yet. The OAuth exchange and the tools are tested with the SDK's own server and
  a scripted client; which assistant the office uses (Gemini CLI, Gemini Enterprise or another), and its return
  address, are to be settled at installation (FC7), then registered with the script.
- The consent page does not bring the person back after signing in: someone signed out signs in and asks the
  assistant to connect again.
- The flow view and the health panel's links to it answer the tenant admin only; a project admin sees the health
  but not the flow.
- Providências (FC5) are still shown on the case page only, not as desk items.
