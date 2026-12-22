# Roadmap: The Office Room, People and Agents Together

**Date:** 2026-12-21
**Status:** OR0 to OR4 built 2026-12-21, with the departures listed in "Progress" below; OR5 not planned. The
defaults in §4 were confirmed by the product lead on 2026-12-21.
**Related:** [founder-customer roadmap](ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md), FC6 step 1 (the virtual
office), FC6b steps 4, 7, 8 and 9 (the office's looks, the network, the pixel avatars, the roles page).
**Effort:** 5 to 7 weeks for one frontend engineer and part of a backend engineer, without OR5. Indicative.

## Summary

The office is the screen where the team sees its work as a place: desks, the people at them, the platform's agents,
and cases moving from desk to desk. Today it is a picture inside a page: a fixed canvas beside a side card, one seat
per desk, the agents drawn as small robots next to the people.

**Objective.** The office becomes a room the person moves through: it fills the screen, it pans and zooms, the
person walks in it with the keyboard, the team sits by team at shared stations, the agents sit at their own desks
exactly as people do, and the office's administrator changes a person's function by moving them to another station,
with a confirmation and a record in the trail.

**Why a roadmap of its own.** The founder-customer roadmap ends with FC7, the homologation and the pilot, and none of
this is needed for them. Kept apart, it neither delays FC7 nor blurs its exit. It builds on what FC6 and FC6b left,
and it can run beside FC7.

This roadmap:

- **OR0:** full-screen room with floating controls, pan and zoom (about 1 week).
- **OR1:** stations by team, with people and agents seated alike (about 2 weeks).
- **OR2:** the person's avatar walks with the keyboard, seen only by them (about 1 week).
- **OR3:** moving a person to another station changes their function, confirmed and recorded (1 to 2 weeks).
- **OR4:** the same room on the other looks and pages: cards, network, team dialog, roles page (about 1 week).
- **OR5:** presence, colleagues seen moving in the room (later, only if decided; 3 to 4 weeks).

## 1. Starting point

What FC6 and FC6b left, and what this roadmap changes:

| Piece | Today | Where |
| --- | --- | --- |
| The room | A canvas of fixed size inside the page, beside the "Hoje no escritório" card. Decorative: the desks' plates over it are buttons, so it works with a keyboard and a screen reader. Still with reduced motion. | `frontend/src/avatars/PixelRoom.tsx`, `panel/OfficePage.tsx` |
| Desks | The six steps of the flow (Recepção, Cadastro, Arquivo, Controladoria, Assistência, Secretaria), each holding flow nodes. One seat each. | `templates/juridico_oficios/office.yaml`, `services/desks.py` |
| People at desks | A person sits at every desk that has a task their grants can take, so the same person sits at several desks (controladoria takes tasks at four). | `services/team.py`, `GET /api/v1/office/{id}/team` |
| Agents | One per desk (`agent` in `office.yaml`): Triador, Cadastrador, Arquivista, Leitor (the only AI), Redator, Mensageiro. Drawn as a small robot beside the seat; grey when the desk's run is suspended. | `office.yaml`, `avatars/sprites.ts` |
| Characters | Seven choices per person, composed in the browser from LPC sheets. The sheets have walk frames in four facings, unused so far. | `avatars/sprites.ts`, `frontend/public/lpc` |
| Functions | An `operator` grant names a function (`function_key`) in a project or carteira. Giving and removing are two calls, each recorded. | `services/access_grants.py`, `api/members.py` |
| Other looks | Cards and network (desks as nodes), the "Equipe" dialog, the roles page. | `panel/NetworkView.tsx`, `avatars/TeamDialog.tsx`, `admin/RolesPanel.tsx` |

## 2. Principles

- **People and agents are treated alike.** Each agent has its own seat and desk at a station, the same size as a
  person's, with its name plate, its character, what it does and its state. Wherever the office lists who works in
  it (the room, the team dialog, the network, the roles page), agents are listed with people, not after them or apart.
  The only difference shown is the honest one: what an agent does is set by the flow, and an AI agent says so.
- **The canvas stays decoration.** Everything that can be done in the room can be done with the keyboard and is
  announced to a screen reader: the stations and seats are elements over the canvas, the walk has a keyboard
  equivalent that needs no walking, and a drag has a menu that does the same.
- **The room shows no more than the office view does today.** No case content, the same grants filtering
  (`visible_projects`), the same tenant.
- **A change of access goes through the access services.** Moving a person changes their grants through
  `access_grants.py`, with its refusals (no escalation, no change to one's own access), CSRF, the rate limit and the
  trail. The room only offers the gesture.
- **Reduced motion is respected everywhere:** no walking animation, no eased pan or zoom, no moving folder.

## 3. Phases

### OR0. The room fills the screen, pans and zooms

1. **Full screen.** On `/office` the room takes everything below the global header. The look switch (Sala,
   Cartões, Rede), "Equipe", the Painel/Escritório toggle and the project select float over its top edge; the
   "Hoje no escritório" card floats on the right and folds into a button. The page heading stays for screen readers
   and is shown as a small label over the room. Below 768 px the office opens on the cards look, as the room cannot
   be read at that width.
2. **Pan.** Dragging on the floor with the left button moves the view; the right button does the same, with the
   browser's menu suppressed only over the floor. Two-finger scroll on a trackpad pans. With the room focused, the
   arrow keys pan (until OR2, where they walk; then Shift with the arrows pans).
3. **Zoom.** Buttons (+, −, fit) in the floating controls, Ctrl with the wheel, and pinch. Steps of 1×, 2× and 3×
   so the pixel art stays sharp (`image-rendering: pixelated`), plus "fit", which shows the whole room. The view
   (position and zoom) is kept per person and project in the browser, as the chosen look is today.
4. **Larger rooms.** The room is drawn from a layout with its own size, not from the window, so a room larger than
   the screen is the normal case and OR1's stations have room.

Check: the room fills the area below the header at 1280 and 1920 px wide; dragging, the wheel and the keyboard pan
and zoom; every control is reachable with Tab and has a name; the room keeps its view after a reload; nothing moves
with reduced motion.

### OR1. Stations by team, people and agents seated alike

1. **Stations.** The room is laid out in stations, one per team, each a cluster of desks with one seat per member
   (people and agents). The template declares them in `office.yaml` under `stations`: a key, a title, the functions
   and access roles whose holders sit there, and the agents that sit there. For ofícios the starting proposal is
   Controladoria, Conflitos, Redação and Aprovação, with the agents seated by the team whose tasks follow their
   steps; the office reviews it (decision D-OR1). A station grows with its team; a person with two functions has a
   seat at both.
2. **The flow's steps stay on the floor.** The six desks of today become places on the room's floor (plates the
   cases pass over), not seats. A case moving from one step to the next still shows as a folder moving between
   them. The counts (open, late, stalled) stay on the step plates, as today.
3. **Agents at their own desks.** Each agent gets a full-size character seated at a desk of its station, the same
   size and frame as a person's, with its name, its kind (AI or automação) and its state: working (a run is at one
   of its steps), waiting, paused (its connection or project is paused) or with a problem (a run stopped at its
   step). The agent's robot sprites grow to the people's size, in the role colours already used.
4. **Seats are elements.** Each seat is a button over the canvas: Enter opens the person's or agent's card (who,
   which functions or steps, what is open at their station). The station's title is a heading. A screen reader
   hears "Controladoria: Ana Lima, Admin, Leitor (agente de IA)".
5. **Backend.** `GET /api/v1/office/{id}/team` answers by station, people and agents in one list per station, each
   with a `kind` (`person` or `agent`); the step plates keep their counts from the projection. Stations can be
   renamed like desks today (`desk_names` gains station titles).

Check: every function holder sits at their team's station and every agent at its own desk; a person with two
functions sits at both; the card of a person and of an agent show the same fields where they apply; the team dialog
and the room list the same people and agents; the keyboard reaches every seat.

### OR2. The person walks in the room

1. **The avatar.** The person's own character stands at their first seat. With the room focused, the arrow keys
   walk it one tile at a time, with the walk frames of the LPC sheets in the facing of the move; desks, walls and
   other seats block the way. Shift with the arrows pans (OR0).
2. **Arriving somewhere does something.** Next to a step plate, Enter opens that step's tasks (as clicking the plate
   does today). Next to a seat, Enter opens that person's or agent's card. Next to their own seat, Enter opens their
   queue in the panel.
3. **Seen only by the person.** The walk is local: nothing is sent to the server, colleagues do not see it (D-OR2).
   Where the person stands is kept in the browser with the view.
4. **A way that needs no walking.** Everything the walk opens is also a button (the plates, the seats), so walking
   is never the only way. With reduced motion the avatar moves without the walk animation.

Check: the arrows walk, blocked by furniture; Enter at a plate, a seat and one's own seat opens the right thing; no
request is made while walking; with the room not focused the arrows scroll the page as usual.

### OR3. Moving a person to another station changes their function

1. **The gesture.** The office's administrator drags a person from one station to another. Others see no drag
   handle. Every seat's card also has "Mover para…", a menu of stations, which does the same with the keyboard.
2. **The confirmation, inside the platform.** A dialog states the change in words before anything happens: "Ana
   Lima deixa a função Controladoria e passa para Redação, no projeto Ofícios." It lists what follows (the tasks of
   the old function stay with the team; the open tasks of the new one appear in her queue) and any warning: the
   separation of duties (whoever writes a draft cannot approve its send), the last holder of a function leaving it
   empty. A refusal from the access rules is shown, not hidden.
3. **One change in the backend.** A new endpoint replaces one grant by another in a single transaction, so a move is
   never half done (`PUT /api/v1/access-grants/{id}/function`, or a `move` in `access_grants.py` if the API stays as
   is). It applies the same refusals as giving a role, with CSRF, the rate limit and an idempotency key. The trail
   records `grant.function_changed` with who, whom, from which function to which, in which project and carteira, when
   and from where.
4. **Carteiras.** A person whose grant is limited to a carteira keeps the carteira on the new function. Dropping on a
   station of another project is refused (a station belongs to one project).
5. **Agents are not moved this way** (D-OR4). An agent's place follows from the flow steps it runs; changing that
   is changing the flow, which only a new published version does. Its card says so and links to the flow page.

Check: a confirmed move changes the grant, the person's queue and their seat, and is in the trail with its details;
a cancelled move changes nothing; the gestor de configuração, a project administrator and an operator cannot move
anyone (no handle, and 403 on the endpoint); a move that gives one person both the drafting and the approval shows the warning (the flow still refuses, per
case, that the author approves their own draft);
the menu does the same as the drag.

### OR4. The same team everywhere

1. **Cards look.** One card per station, with its people and agents alike, and the step plates' counts as today.
2. **Network.** Stations as nodes, with people and agents; hand-offs between stations.
3. **Team dialog and roles page.** The "Equipe" dialog groups by station. The roles page lists, under "Quem tem", the
   agents that work with each function, marked as agents, beside the people.

Check: the room, the cards, the network and the team dialog show the same stations with the same members.

### OR5. Presence (later, only if decided)

Colleagues see each other's characters in the room, where they stand and whether they are online, as in Gather. It
needs a live channel to the server (WebSocket or server-sent events, through the Web App's limits on Azure), a
short-lived record of who is where, and decisions on privacy: whether a lawyer's presence and position are visible,
to whom, and whether a person can appear away. Not planned until those are decided (D-OR6).

## Progress

Built on 2026-12-21, OR0 to OR4. Where the build departs from the text above, it says so.

- **OR0.** `RoomViewport` shows the room at its own size through a pan and a zoom (1×, 2×, 3× and "fit"); the room
  fills the screen below the header, with the controls, the day's summary (it folds) and the open desk or seat
  floating over it. The view is kept per project once the person moves it; until then it fits the room. Below 768 px
  the office opens on the cards and does not offer the room.
- **The look (revised 2026-12-21, after the product lead's review).** The room is drawn like Gather: from above at
  three quarters, a building in a garden whose grass goes on as far as the person pans, a wooden hall where each step
  is a counter, an aisle down the middle and a walled, carpeted room per station with its door onto the aisle; desks
  show their top and front, things are drawn back to front so the walker passes behind a desk, and names float over
  the heads. The art is in `avatars/roomArt.ts`, the geometry in `avatars/roomLayout.ts`.
- **The wheel (changed 2026-12-21, at the product lead's request).** The mouse wheel zooms at the pointer, smoothly,
  as on a map; the buttons keep the 1×, 2× and 3× steps. Panning is the drag, the arrows, or Shift with the wheel, so
  D-OR3's two-finger scroll now zooms instead of panning.
- **OR1.** The template declares `stations` in `office.yaml`. Departure: the room reads them from a new
  `GET /api/v1/office/{id}/stations`; `/team` keeps its desk shape, which the desk panel and the network still use.
  Renaming stations (`desk_names`) is not built. An agent shows as ready, paused (a run suspended at its step) or with
  a problem (its step failed); "working" is not shown apart.
- **OR2.** As written. Clicking one's own seat opens its card, with a link to the queue; Enter next to it, while
  walking, opens the queue.
- **OR3.** `PUT /api/v1/access-grants/{id}/function`, body `{"to": <function or access role>}`, for the office's
  administrator only. It accepts only the roles of the project's stations, keeps the project and the carteira, and
  changes the grant itself, so the move is one row. The trail action is `access_grant.function_changed`, in the
  family of the other grant events, not `grant.function_changed`. The separation warning comes from the template:
  a station's `separate_from` (Redação and Aprovação for ofícios). Departure: the agent's card explains why it is
  not moved but has no link to "the flow page", as the flow page shows a run, not a project's flow.
- **OR4.** The team dialog and the roles page are by station, agents beside people; the cards look keeps the steps'
  cards and adds a card per station. Departure: the network is still drawn by step, not by station.

## 4. Decisions

The defaults below were recommended on 2026-12-21. Each is confirmed or changed before the phase that needs it.

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-OR1 | What a station is, and which stations the ofícios office has. | One per team (function or access role), people and agents together: Controladoria, Conflitos, Redação, Aprovação. A "lawyers" station would be a department grouping functions, a new concept, added only if the office asks. | OR1 | Product with the office |
| D-OR2 | Whether colleagues see each other walk. | No: the walk is seen only by the person (OR2). Presence is OR5. | OR2 | Product |
| D-OR3 | Which button pans. | Left drag on the floor, and right drag too; two-finger scroll; Shift with the arrows. | OR0 | Product |
| D-OR4 | Whether agents can be dragged like people. | No. They are seated, shown and listed like people, but their place follows from the flow steps they run, which only a published flow version changes. Their card says so. | OR3 | Product |
| D-OR5 | Who can move people. | The office's administrator, the only role that sees the office and gives roles. Not the gestor de configuração (does not see the office) nor a project administrator (does not give roles today). | OR3 | Product |
| D-OR6 | Presence: whether, for whom, with which privacy. | Not now. | OR5 | Product with the office's partners |

## 5. Out of scope and risks

- **Out of scope.** Editing the room's furniture, choosing seats by hand, agents moved by drag (D-OR4), chat or
  calls in the room, presence (OR5) until decided.
- **Canvas size and speed.** A larger room at 3× is a large canvas. Draw the static floor once to an offscreen
  canvas and redraw only what moves; measure on a modest laptop before OR2.
- **Access by gesture.** A drag is easy to make by mistake. The confirmation dialog, the menu alternative and the
  trail are what make it acceptable; the endpoint must stand on its own (tests at the API, not only in the room).
- **Agents that look like people.** Seating agents like people must not hide that they are agents: the kind (AI or
  automação) is always on the plate and in the card, as FC6b step 8 already requires.
