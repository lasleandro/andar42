# Roadmap: The Office's Data Center and Kitchen, and Agents That Walk

**Date:** 2026-12-22
**Status:** Built on 2026-12-22, DC0 to DC4 (see Progress). Every decision in §4 taken by the product lead on 2026-12-22 (D-DC3
refined the same day: one rack per AI provider). Reviewed the same day once the Painel board and list roadmap and
the MCP work of the office manager reports roadmap (MR5) were finished: §1, DC0 step 2, DC1 step 3, D-DC5 and §6
adapted to what they built. Nothing blocks DC0.
**Related:** [office room roadmap](../ROADMAPS/ROADMAP_OFFICE_ROOM_2026-12-21.md) (OR0 to OR2, the room, its stations and the
person's walk), [office actor network roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md) (RA0,
the systems each capability touches; RA1, the Rede), [Painel board and list roadmap](../FINISHED_ROADMAPS/ROADMAP_PAINEL_BOARD_AND_LIST_2026-12-22.md)
(the Quadro, which took over the desks' counts), [office manager reports roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md)
(MR5, the AI clients and the office's MCP tools), [office encounters roadmap](../ROADMAPS/ROADMAP_OFFICE_ENCOUNTERS_2026-12-21.md)
(the walk that leads somewhere).
**Effort:** about 3 to 3.5 weeks for one frontend engineer, plus 2 to 3 days of backend. One read-only route, no
migration. Indicative.

## Summary

The room's top row is a hall of counters, one per step of the flow (Recepção, Cadastro, Arquivo, Controladoria,
Assistência, Secretaria), each with its task, late and stalled counts. Those counts are the Painel's, and the
Painel's Quadro shows them by stage. What the room does not show anywhere is the office's link to the outside
world: the Gmail mailbox, the Sheets workbook, Drive, the AI model, and the AI clients (Claude, ChatGPT and others)
that call the platform over MCP. Nothing in the room moves, either, apart from a folder flying between counters
and the person's own avatar.

**Objective.** The top row becomes two places:

- the **data center**, one server rack per external system of the project and per AI provider the office allows, each
  showing its connection's state;
- the **kitchen**, a table, a coffee machine and a TV with the day's numbers, where the person's avatar can walk.

The steps move to a **sign on each agent's desk**. The agents **walk**: to the next desk when a case is handed
over, and to the data center when they act on an external system, so the room shows the work as it happens.

**What this is not.** Not a decoration that moves at random. Every walk is a real event the reader may already see
in Eventos, drawn a few seconds after it happened. With nothing happening, nobody walks. Not a monitoring screen,
either: a rack's state is the one the Rede already shows, and the Saúde page stays the place to act on a failure.

This roadmap:

- **DC0:** the data center's read: the racks and the recent trips, one route, read-only (2 to 3 days of backend).
- **DC1:** the new top row: data center, kitchen, and the steps' signs on the agents' desks (about 1 week).
- **DC2:** robots that walk, and hand-offs carried from desk to desk (about 1 week).
- **DC3:** trips to the data center, and the AI clients' racks lighting up (4 to 5 days).
- **DC4:** the guides and the room's tests brought up to date (2 days).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| The room's layout | Pure geometry: a hall along the top with one counter per desk (`mats`), an aisle down the middle, a room per station on each side with a door onto the aisle, a garden around. `floors` and `blocks` say where feet may stand. | `frontend/src/avatars/roomLayout.ts` |
| The room's drawing | One canvas, redrawn each frame: the background drawn once, then counters, seats and the person's walker sorted front to back. A hand-off (a run whose desk changed between two readings) flies a folder from one counter to the next in 1.8 s (`drawFolder`). Seated agents bob; nothing else moves. Under reduced motion nothing is animated. | `frontend/src/avatars/PixelRoom.tsx`, `frontend/src/avatars/roomArt.ts` |
| The desks' plates | Over each counter, an HTML button with the desk's title, state icon, task, late and stalled counts; it glows when it receives a hand-off and opens `DeskPanel` (people, agent, stalled runs, tasks). The walker opens it too, standing at the counter. | `PixelRoom.tsx` (`room-plate`), `frontend/src/panel/OfficePage.tsx` |
| Agents | One per desk in the template, seated in a station's room (Triador, Cadastrador, Arquivista, Leitor, Redator, Mensageiro for ofícios). Drawn as a fixed 12 by 16 pixel robot, `rules`, `ai`, `off` or in trouble; no walking frames. Only the person's own avatar has an LPC walk sheet. | `templates/juridico_oficios/office.yaml`, `frontend/src/avatars/sprites.ts` (`drawRobot`) |
| The office's reading | `GET /api/v1/office/{id}`: desks, open items, stalled runs, read again every 15 s. Nothing about systems or connections. Since PU2 the Escritório's place views are the Sala (`/office`) and the Rede (`/office/network`); the Cartões look is gone, and below 768 px `/office` opens the Rede. Over both, the folding side column with "Hoje no escritório", whose three numbers are `DayNumbers`, the same component the Painel shows. | `backend/app/api/office.py`, `frontend/src/panel/OfficePage.tsx`, `frontend/src/panel/DayNumbers.tsx` |
| Systems an agent touches | The capability catalog says which systems each step works in (RA0): `andar42`, `gmail`, `drive`, `sheets`, `docs`, `model`. The Rede (`GET /api/v1/office/{id}/network`) returns the project's systems with their connection's state (`ok`, `missing`, `paused`, ...) and one touchpoint per desk, system and access. | `backend/app/flows/catalog.py`, `backend/app/services/actor_network.py` (`_system_states`, `_touchpoints`) |
| What agents did | Office events: an agent's step is an event with its desk (`actor_ref`), node, verb (`stored`, `sent`, `recorded`, ...) and outcome (`ok`, `unknown`, `denied`), under the reader's visibility. Eventos reads them every 30 s. The feed does not say which system a step touched. | `backend/app/models/events.py`, `backend/app/services/event_feed.py` |
| AI clients | One row per assistant (MR5): the platform's (Claude, ChatGPT), one client id each, and the hosts an office issues its own clients for (Gemini Enterprise), several client ids each (`assistant_clients`). The admin's screen (`GET /api/v1/ai-clients`, settings admins) adds the people connected; every member already reads the allowed assistants, without people, to connect their own (`GET /api/v1/oauth/chat-clients`, `ai_clients.chat_clients`), and none when the office's policy is `off`. The MCP tools are office-wide switches. Each MCP call is an audit event `mcp.tool_called` with its `client_id`, tenant-wide, not per project. | `backend/app/models/oauth.py`, `backend/app/mcp_adapter/pipeline.py`, `backend/app/api/oauth.py` |
| Tests | The room's geometry, and the office page's behaviour. | `frontend/src/avatars/roomLayout.test.ts`, `frontend/src/panel/office.test.tsx` |

## 2. Principles

- **Every movement is a real event.** A robot walks because its step ran, a rack blinks because a call reached it.
  No idle wandering, no walk invented to fill a quiet room. A quiet office is a still room, and that says something
  true too.
- **Shown late, never shown wrong.** The room learns of an event at its next reading (15 s), so a walk starts a few
  seconds after the step. That is fine. Drawing a walk for a step that failed as if it succeeded is not: a trip that
  ended in `unknown` or `denied` comes back with the trouble mark, as the robot's seat already shows it.
- **Only what the reader may see.** Trips come from the events under the reader's visibility, the same ones Eventos
  lists to them. A rack shows a state and a pulse, never an account, an address, a key, a message or a person.
- **Each office its own racks.** The racks are the project's systems and the tenant's allowed AI clients. Another
  tenant's connections never appear, and a system the project does not use gets no rack. A system added to the
  catalog later (Brainlaw, for one) gets its rack with no change to the room.
- **Nothing moves between views.** The new top row changes the room only. The Painel, the Rede, Eventos and the
  side column stay where they are, and the shared controls stay pixel-still when switching between Sala, Rede and Eventos.
- **The motion is optional.** Under reduced motion no one walks: hand-offs light the receiving sign, trips light the
  rack, as today's plates glow. The room is as useful still as moving.
- **Pure geometry, tested once.** Where racks, the kitchen and the signs stand, and the route from any seat to any
  desk or rack, are pure functions of `roomLayout.ts`, unit tested without a canvas.

## 3. Phases

### DC0. The data center's read

One read-only route under the office, with the same guard as the Rede (the reader must see the project):

`GET /api/v1/office/{project_id}/data-center?after={event_id}`

```json
{ "data": {
  "racks": [
    { "key": "gmail",  "kind": "system",    "state": "ok" },
    { "key": "model",  "kind": "system",    "state": "missing" },
    { "key": "claude", "kind": "ai_client", "label": "Claude", "state": "ok", "last_call_at": "2026-12-22T14:03:11Z" }
  ],
  "trips": [
    { "id": 812, "at": "2026-12-22T14:03:40Z", "desk": "secretaria", "system": "gmail", "outcome": "ok", "simulation": false }
  ],
  "cursor": 812
} }
```

1. **The racks of systems.** The systems the project's published flows touch (the union of the touchpoints' systems
   that RA0's catalog gives), without `andar42`, which is the platform itself, not the outside. Each with its
   connection's state, computed as the Rede computes it: `_system_states` and the touchpoint walk move out of
   `actor_network.py` into a small `services/data_center.py` that both use, so the Rede and the room never disagree.
   Check: a project that only reads Sheets gets one `sheets` rack; a paused Workspace connection makes every Workspace
   rack `paused`; no rack for `andar42`.
2. **The racks of AI clients.** One rack per provider the tenant allows (Claude, ChatGPT, Gemini Enterprise, ...),
   never per person or per connection: the same assistants `ai_clients.chat_clients` gives every member, none when
   the policy is `off`. A platform assistant is one key, and an office's own clients are grouped by their host
   (`assistant_clients`), so the several client ids of one provider make one rack. Each rack carries the time of the latest `mcp.tool_called` audit
   event of any of its client ids in the tenant. Never the person, the tool, the arguments or a count per person.
   The same for every project of the tenant, as the calls are not tied to a project.
   Check: two client ids of the same provider make one rack, with the later of their calls; with the policy `off`
   there is no AI rack; another tenant's client and its calls never appear; the response holds no user id or e-mail.
3. **The trips.** The agents' events (`actor_kind = 'agent'`) under the reader's visibility
   (`event_feed.visible_events`), newer than `after`, whose node runs a capability that touches a system other than
   `andar42`. One trip per event, on its first such system; `desk` is the event's `actor_ref`, `outcome` its outcome.
   At most 20, the newest. Without `after` (the first reading), no trips and the current cursor, so opening the room
   does not replay the past.
   Check: an event of a run the reader cannot see is not a trip; a `decided` event by a person is not a trip; a step
   that only writes to `andar42` is not a trip; the first reading returns `trips: []` and a cursor.
4. **Errors and limits.** The project's existing error codes for a project not found or not visible (as the Rede
   answers); `after` validated as a non-negative integer by the route's schema. Read-only: no audit event, no write.

Tests: `tests/test_office_data_center.py`, in-memory SQLite, one test per check above, the route's guard once.

### DC1. The new top row: data center, kitchen and the steps' signs

The hall's counters go. The row keeps its place at the top of the building, split by a wall where the aisle meets
it: the data center on one side, the kitchen on the other (D-DC4), each with a door onto the aisle.

1. **Geometry.** `roomLayout(steps, stations, racks)` returns, instead of `mats`: `dataCenter` and `kitchen` (their
   floors and doors), `racks` (one spot per rack key, in the reading's order, in rows along the back wall), the
   kitchen's furniture, and `signs` (one per desk, at its agent's seat). The row's width is the larger of what the
   racks need and what the stations need, as the hall's is today. Racks, table and counters are `blocks`; both
   rooms' floors are walkable.
   Check (`roomLayout.test.ts`): eight racks fit in a row and a ninth starts a second row; every rack and the
   kitchen table can be reached from the aisle; a sign stands at its agent's seat.
2. **The data center.** Racks drawn in the room's pixel art (dark cabinet, front grille, a column of lights), the
   lights the rack's state: green `ok`, amber `paused`, grey `missing`. Over each rack an HTML plate with its name
   and a `lucide` icon (Mail for Gmail, Sheet for Sheets, Folder for Drive, FileText for Docs, Brain for the model,
   Bot for an AI client), never a brand logo (D-DC10). The names reuse the Rede's labels (`networkWords.ts`). The
   plate's title says the state in words. A rack is not a button in this roadmap.
3. **The kitchen.** A table with chairs, a coffee machine, the water cooler (moved from the hall), and a TV on the
   back wall showing the day's three numbers, Abertas, Atrasadas, Paradas, counted as `DayNumbers` counts them for
   "Hoje no escritório", from the same reading and scope (D-DC9). The TV is an HTML overlay, `aria-hidden`, since the side column already says the same
   to a screen reader. The person's avatar can walk in and stand there; nothing happens there yet.
4. **The steps' signs.** Each desk's plate becomes a small sign on the front of its agent's desk: the step's title
   and its state icon, no counts (those are the Painel's). It keeps the plate's behaviour: a button that opens
   `DeskPanel`, marked when selected, glowing when it receives a hand-off. Standing at an agent's seat, the walker's
   encounter menu gains "Ver a etapa", which opens the same panel (D-DC11). A desk without an agent gets no sign
   (D-DC6).
   Check (`office.test.tsx`): clicking a sign opens its desk; the sign shows the state's label; no count is shown in
   the room.
5. **Hand-offs until DC2.** The folder flies from the sender's sign to the receiver's sign instead of between
   counters; nothing else changes.

The room reads the DC0 route once on opening and with each office reading (15 s), for the racks only. Trips are
ignored until DC3.

### DC2. Robots that walk, and hand-offs carried by hand

1. **Walking frames.** The robot gets four facings and a short walk cycle (four frames), drawn as pixel grids in
   `sprites.ts` alongside today's `ROBOT`, in the same `rules`, `ai`, `off` colours. Our own art, no new asset or
   licence (D-DC12).
2. **Routes.** A pure `route(layout, from, to)` in `roomLayout.ts`: from a seat's front, out of its room's door, along
   the aisle, in at the target's door, to the target's front, as a short list of points. No pathfinding library:
   the building is a corridor with rooms off it.
   Check (`roomLayout.test.ts`): every segment of the route between any two seats, and from any seat to any rack,
   lies on walkable floor; a route within one room does not leave it.
3. **The walk.** A trip is drawn as a robot moving along its route at a steady pace (about 64 px a second), pausing
   at the target for 0.6 s, and walking back; while it is away its chair is empty. The robot passes in front of and
   behind things like the person's avatar does (the front-to-back sort). Robots and the person's avatar do not block
   one another.
4. **Hand-offs.** A hand-off (as today: a run whose desk changed between two readings) becomes the sending desk's
   robot carrying a folder to the receiving desk's robot, leaving it there, and walking back. The receiving sign
   glows when the folder arrives.
5. **Limits.** At most four robots away at once (D-DC7); a hand-off over the limit only lights the receiving sign. A
   robot already away does not start a second trip until it is back. When the tab is hidden nothing is queued; on
   return, only the latest reading's hand-offs walk.
6. **Reduced motion.** No walking: the receiving sign glows, as the plates do today.

Check (`office.test.tsx`, with the clock faked): a hand-off between two readings starts one walk from the sender's
seat; a fifth simultaneous hand-off lights its sign without walking; under reduced motion no walk starts. The walk's
position over time is tested on the pure function that computes it, not on the canvas.

### DC3. Trips to the data center

1. **Reading the trips.** With each office reading the room asks the DC0 route for the trips after its cursor and
   keeps the new cursor. The first reading only sets the cursor. Trips older than 60 s when they arrive (a tab woken
   after a while) are not walked.
2. **The walk to a rack.** For each trip, the desk's robot walks to its system's rack, stands there while the rack's
   lights run (about 1 s), and walks back. With `ok` the lights run green; with `unknown` or `denied` they flash
   amber and the robot comes back with the trouble mark its seat already uses, until the next reading says otherwise.
   The same limits as DC2: four robots away, one trip per robot; the rest only light their rack.
3. **The model.** The Leitor's reading with the office's model is a trip to the model's rack, like any other.
4. **The AI clients.** Nobody in the office walks for them: the call comes from outside. When a provider's
   `last_call_at` changes between two readings, its rack's lights run once. A screen reader hears nothing; the
   Eventos view and the admin's AI clients screen are where calls are read.
5. **Simulations.** A trip of a simulated run is walked with a small "simulação" tag over the robot, as Eventos marks
   it (D-DC8).
6. **Reduced motion.** No walking: the rack's lights change once, without running.

Check (`office.test.tsx`, reads mocked, clock faked): a new trip starts one walk from the desk's seat to its rack; an
`unknown` trip ends with the trouble mark; the first reading walks nothing; a changed `last_call_at` runs the AI
client's rack without a robot.

### DC4. Guides, docs and the room's tests

1. **Platform guide.** The office section of `docs/PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md`: what the data
   center, its racks and their lights mean, that every walk is a real step seen a few seconds late, the signs on the
   agents' desks, and where the counts went (the Painel).
2. **Docs.** A paragraph on this roadmap in `docs/README.md`, in context with the office room and actor network
   roadmaps; the roadmap moved to `docs/FINISHED_ROADMAPS` when done.
3. **Translations.** Every new label (racks, states, kitchen TV, "Ver a etapa", "simulação") in
   `frontend/src/i18n/panel.pt-BR.json` and `panel.en-US.json`; the translation check passes.
4. **Tests.** The hall's counter tests removed with the counters; every check above in place.

## Progress

Built on 2026-12-22, DC0 to DC4. Where the build departs from the text above, it says so.

- **DC0.** `GET /api/v1/office/{project_id}/data-center` in `api/office.py`, behind the project's visibility (404
  otherwise, 422 for a negative `after`). `services/data_center.py` holds `published_definitions` and
  `system_states`, moved out of `actor_network.py`, which now imports them, so the Rede and the room share one
  computation. The assistants' racks come from `ai_clients.allowed_assistants`, which `chat_clients` now also uses:
  one row per provider with its client ids, none when the policy is `off`. Tests: `tests/test_office_data_center.py`
  (the ofício through the flow for the racks, the cursor and the trips; the assistants on the service, with a second
  office whose later call does not count).
- **DC1.** `roomLayout(racks, stations)` returns the top row (`top`), the `landing` where the aisle meets the north
  wall, the `dataCenter` and the `kitchen` with their doors onto the landing, and the `racks`. With a single station
  the building widens past the aisle to hold the kitchen. Racks stand 58 px apart (not 48: the plates' names were cut),
  at most eight to a row and never closing the passage beside the row; `nearby` no longer knows counters. Departure:
  the signs are not part of the geometry but derived in `PixelRoom` from the seated agents (each agent knows its desk),
  which keeps `roomLayout` free of the office's desks. The TV's numbers come from `officeNumbers` in `DayNumbers.tsx`,
  shared with "Hoje no escritório".
- **DC2.** `drawWalkingRobot` in `sprites.ts` (four facings, four-frame step), `route` and `seatFront` in
  `roomLayout.ts`, and the pure `avatars/walks.ts` (`walkAt`, `walkDuration`, `startWalks`, `MAX_AWAY`). A walk's
  robot leaves its chair empty; the folder rides over its head on the way out. Departure: the receiving sign glows
  when the reading arrives, as the plates did, not when the folder arrives.
- **DC3.** `OfficePage` keeps the data center's cursor and passes each reading's trips to the room; a trip older than
  60 s is not walked. A rack's lights run while its robot stands there, or on their own (`rackRuns`) for a trip over
  the limit, an assistant's new call or under reduced motion. The room says which robots are away (`data-walking`)
  and which racks are busy (`data-busy`), which is what the page's tests read.
- **DC4.** The panel guide's office section, the docs index, translations (`panel.office.dataCenter.label`,
  `panel.office.encounter.desk`, `panel.office.room.simulation`; `panel.office.room.nearStep` removed with the
  counters), and the tests: `roomLayout.test.ts`, `walks.test.ts`, `office.test.tsx`.

## 4. Decisions

D-DC1 to D-DC3 were decided by the product lead on 2026-12-22, and the other defaults, recommended the same day,
were accepted as written. D-DC3 was refined the same day: the AI clients get one rack per provider.

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-DC1 | What becomes of the steps' counters in the hall. | Decided: they leave the room's top row; each step gets a sign on its agent's desk. The counts are the Painel's. | DC1 | Product (decided) |
| D-DC2 | Whether the backend may change. | Decided: yes, one read-only route (DC0), no migration. Without it the room cannot know which system a step touched, and its walks would be invented. | DC0 | Product (decided) |
| D-DC3 | Where the AI clients go. | Decided: in the data center, beside the systems, one rack per provider (Claude, ChatGPT, ...), never per person or connection. | DC1 | Product (decided) |
| D-DC4 | Which side of the aisle holds the data center. | The left, the side the eye reads first; the kitchen on the right. | DC1 | Product (decided) |
| D-DC5 | Who sees the AI clients' racks. | Every member who can open the office: the provider's name and when it was last used, nothing about who used it. Every member already reads the allowed assistants through `chat-clients` (MR5), so the racks widen nothing; who uses them stays in the admin's screen. | DC0 | Product (decided) |
| D-DC6 | Where a desk without an agent gets its sign. | Nowhere in the room; the Painel's Quadro shows it. No ofícios desk is without an agent; revisit with the next template. | DC1 | Product (decided) |
| D-DC7 | How many robots may be away at once. | Four; past that, only the sign or the rack lights up. Measured again with a busy office. | DC2 | Product (decided) |
| D-DC8 | Whether simulated runs walk. | Yes, with a "simulação" tag over the robot, as Eventos marks them. | DC3 | Product (decided) |
| D-DC9 | What the kitchen's TV shows. | The three numbers of "Hoje no escritório", same reading and scope. The side column stays as it is. | DC1 | Product (decided) |
| D-DC10 | How a rack says which system it is. | A plate with the name and a `lucide` icon; no third-party logos (trademarks, and the project's icon rule). | DC1 | Product (decided) |
| D-DC11 | How the walker opens a step, now that counters are gone. | "Ver a etapa" in the encounter menu of an agent's seat. | DC1 | Product (decided) |
| D-DC12 | The robots' walking art. | Our own pixel grids, like today's robot; no new asset to credit. | DC2 | Engineering (decided) |

## 5. Tests

- **Where.** The route's in `tests/test_office_data_center.py`; the geometry and routes in
  `frontend/src/avatars/roomLayout.test.ts`; the signs, racks, TV and walks in `frontend/src/panel/office.test.tsx`.
- **What.** One test per "Check" above, at the lowest layer that shows it: placement, routes and a walk's position
  over time as pure functions; the page's behaviour with the reads mocked; tenant isolation, visibility and the
  absence of people in the AI clients' racks on the service, the route's guard once over HTTP.
- **How fast.** Under 100 ms a test: in-memory SQLite, the reads mocked, the clock faked (no waiting for a 15 s
  reading or a walk to end), no canvas pixels compared.
- **While building.** `conda run -n andar42 python -m pytest tests/test_office*.py -q`;
  `npx vitest run src/avatars src/panel` and `npx tsc -b` in `frontend/`. The full suite runs on the pull request.

## 6. Out of scope and risks

- **Out of scope.** Clicking a rack to open the Rede or the connection's settings; walks for people's decisions (a
  person's character stays at their seat); presence of other people in the kitchen (OR5); sound; a Brainlaw rack
  before its connector exists in the catalog (it then appears by itself).
- **Narrow screens.** Below 768 px the Sala is not offered and `/office` opens the Rede (PU2), so the data center and
  the walks are a wide-screen view. The Rede keeps showing the same systems and states.
- **A busy office looks frantic.** A run that does five steps in a second sends five trips in one reading. One trip
  per robot and four robots away keep it readable; if it still looks frantic, group a reading's trips per robot into
  one walk.
- **Late by up to 15 s.** Someone watching Eventos and the room side by side will see the walk after the line. That
  is the price of no new channel (no websocket); the guide says so.
- **The hall's job of showing the flow's order.** The counters read left to right in the flow's order; the signs
  follow the stations, not the order. The flow's order stays visible in the Painel's Quadro and the Rede.
- **Many systems.** Ofícios uses about five systems and a tenant may allow a few AI providers. The racks wrap to a second
  row; beyond about sixteen, the data center needs a different drawing. Measure before designing for it.
- **Canvas cost.** Walking robots keep the animation loop busy, as the bobbing already does. The loop already stops
  under reduced motion; it stays one canvas, with no per-robot canvas.
