# Roadmap: The Office's Actor Network

**Date:** 2026-12-22
**Status:** Proposed. The layout follows the mock agreed with the product lead on 2026-12-22 ("Rede de atores",
canvas `https://claude.ai/artifact/F8RaXSJTffBCitpSA8RAAY`, private to its owner until shared). People are shown
with their pixel face and their name below it. The other defaults in §4 are recommendations.
**Related:** [office events and assignment roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_EVENTS_AND_ASSIGNMENT_2026-12-21.md)
(the events this view counts), [office room roadmap](ROADMAP_OFFICE_ROOM_2026-12-21.md) (stations, agents seated like
people), [flow layer reference](../FLOW_LAYER_2026-12-21.md) (capabilities and the catalog).
**Effort:** 5 to 6 weeks for one backend and one frontend engineer, RA4 included. Indicative.

## Summary

The office's **Rede** view shows six boxes, one per desk, and arrows that count how many cases moved from one desk to
the next. It answers "where did the cases go" but not "who did what, and where". A person, an agent and the systems
they work in are all folded into the desk's box. Nothing shows which agent wrote in the case folder, which person
cleared a conflict, or that a step failed because Google refused it.

**Objective.** The Rede becomes a network of **actors**, in three columns:

- **Pessoas** decide. Each person appears once, with their pixel face and name, linked to every agent whose desk
  sends them tasks. The line is labelled with the task and what they decided ("Verificação de conflito · liberou 6 ·
  bloqueou 1").
- **Agentes** execute. One row per desk's agent, in the order of the work, with the cases passed from one desk to the
  next between them.
- **Sistemas** are where each action happens: a system and the thing touched in it ("Drive · pasta do caso", "Gmail ·
  envio da resposta"). The arrow says whether the agent wrote or read, how many times, and whether it failed.

Choosing an actor opens a side panel: what they did in the period, the systems they touch, who they work with, their
last failure, and a link to their events in **Eventos**.

Most of the data already exists: the events of the office (`office_events`) record every routing, decision and
agent step, and the node activations record the hand-offs. Two things are missing. A capability does not say which
system it touches: every Google capability declares the same connection kind, `google_workspace`. And a run's
failure event does not say at which step it stopped. RA0 adds both as part of the platform's contract, so a second
business's template gets the same view from its flow and its vocabulary.

This roadmap:

- **RA0:** the touchpoint contract: what a capability touches, the template's words for it, the step of a failure (about 1 week).
- **RA1:** the read model: actors, tasks, touchpoints and hand-offs of a period, counted under the reader's visibility (about 1 week).
- **RA2:** the view: three columns, faces, edges, legend, layers, the same network in words (about 1.5 weeks).
- **RA3:** the actor panel (about 1 week).
- **RA4:** follow one case through the network, on the office's Rede and on the case page (about 1 week).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| Rede view | One box per desk (its robot and up to three faces), arrows between desks counting hand-offs, dashed where a person's decision passed the case on; period of 1, 7 or 30 days; the same list in words below. Drawn with React Flow, boxes in a grid. | `panel/NetworkView.tsx` (`OfficeNetwork`), `panel/OfficePage.tsx` |
| Network data | `GET /api/v1/office/{project_id}/network?days=` returns the desks (`team.team`) and the hand-offs between them, from node activations, counting only the runs the reader may see. | `api/office.py`, `services/network.py` |
| A case's network | The case page draws its own hand-offs in order with who passed each on. | `NetworkView.tsx` (`CaseNetwork`), `network.case_handoffs` |
| Events | Every routing, assignment, decision and agent step is an event with the node, the actor (member, agent, external, system), a generic verb and an outcome. A run paused or failed is an event of the run, **without the node** where it stopped. | `services/office_events.py`, `flow_worker.py` (`_run_event`) |
| Capabilities | Declare `connection` (`google_workspace` or `andar42`), `reads`, `protected`, `verb`, `object`. Nothing names the system within a connection (Gmail, Drive, Sheets, Docs) or the model a step uses. | `flows/catalog.py`, `flows/registry.py` |
| Template words | `vocabulary.yaml` gives each node its term and phrase ("arquivou o ofício na pasta do caso"). Nothing names the place in a system ("a pasta do caso"). | `templates/juridico_oficios/vocabulary.yaml` |
| People and seats | A person sits at every desk where they hold the function of one of its tasks (`team.team`); the room seats people and agents by station (`office.yaml` `stations`). | `services/team.py`, `office.yaml` |
| Faces | `AvatarHead` draws the person's pixel face from their seven choices; `RobotFace` the desk's robot, green for rules and lavender for AI. | `avatars/AvatarHead.tsx` |
| Connection state | Each connection has a checked `state` and a `paused` flag, shown on the health page. | `services/health.py`, `models/intake.py` (`Connection`) |

## 2. Principles

- **Actors, actions, places.** The view answers three questions: who acted (a person or an agent), what they did (a
  generic verb, read in the template's words), and where it happened (a system and the thing touched in it). A desk
  is no longer a box of its own: it is the agent's row and the label under the agent's name.
- **The platform owns the systems, the template owns the words.** As with the event verbs, the set of systems is
  closed and belongs to the platform: each connector kind declares the systems it covers (`google_workspace` covers
  Gmail, Drive, Sheets and Docs), and the platform's own records are the system `andar42`. A capability says which
  of them it touches and whether it reads or writes. The template names the place in its own words ("a pasta do
  caso"). A template cannot add a system; a new connector adds its own, in code review.
- **Counted from what is already recorded.** Every number on the view comes from the office's events and the node
  activations. The view adds no table and writes nothing. A step the events do not record does not appear: the fix is
  an event, never a count made up in the view.
- **Seen only where the case is seen.** The counts are of the events the reader may see in **Eventos** (D-EV5 of the
  events roadmap). Two people may see different numbers on the same day; neither sees a hint of a case they cannot
  open.
- **A person appears once, with their face.** A person is one card, with the pixel face they chose and their name
  below it, linked to each agent whose desk sends them tasks. They are never folded into a desk or a count of
  people. When an office is too large for one card per person, the view groups a desk's people into one card with
  their faces (D-RA4), never into initials or a number alone.
- **Every line says what it means.** Each edge carries its action and its count in words, its style says its kind
  (a person's task and decision, a write, a read, a failure, a hand-off), and a legend explains the styles. Colour is
  never the only signal: kinds also differ by dash and direction.
- **The same network in words.** Below the drawing, the view lists every edge as a sentence, for screen readers and
  for anyone who prefers it, as the Rede does today.
- **Still between views.** The period toggle, the layer toggles and the view switcher (Sala, Cartões, Rede) stay in
  place, pixel for pixel, when the reader switches views. Nothing on the page blinks while the network loads: the
  previous drawing stays until the next one is ready.

## 3. Phases

### RA0. The touchpoint contract

1. **The systems, per connector** (`flows/catalog.py`), closed, in code. Each connection kind lists the systems it
   covers. Each system has a key, a label in pt-BR and en-US (in the frontend's catalogs) and an icon (Lucide):

   | Connection kind | Systems | Notes |
   | --- | --- | --- |
   | `andar42` (`INTERNAL`) | `andar42` | The platform's own records: entries, cases, deadlines, drafts, follow-ups. |
   | `google_workspace` | `gmail`, `drive`, `sheets`, `docs` | One connection, four systems. Google Chat is added when a capability writes to it. |
   | the office's model key (`services/model_calls.py`) | `model` | Not a connection row: the tenant's model key. A capability that calls the model touches `model` besides its connection's system. |

   A new connector declares its systems with its connection kind. A system is a code-review decision, like an event
   verb.

2. **What a capability touches.** `Capability` gains `touches: tuple[Touch, ...]`, where `Touch(system, access)` and
   `access` is `read` or `write`. When the registry is built, a check refuses a touch whose system is neither one of
   the capability's connection kind nor `model`. A test refuses a registered capability without touches, as
   `tests/test_office_events_writers.py` already refuses one without a verb. `reads=True` must agree: a capability
   that only reads has no `write` touch.

3. **The ofícios capabilities** (`flows/registry.py`), declared once:

   | Capability | Touches |
   | --- | --- |
   | `entry.propose_link` | `andar42` read |
   | `case.reserve`, `entry.attach`, `case.open`, `entry.block`, `entry.discard` | `andar42` write |
   | `drive.file_case` | `drive` write |
   | `sheet.register_case` | `sheets` write |
   | `case.extract` | `drive` read, `model` read |
   | `deadline.suggest`, `deadline.activate`, `alert.urgent` | `andar42` write |
   | `draft.prepare` | `andar42` write |
   | `draft.write` | `docs` write |
   | `draft.check` | `docs` read |
   | `mail.send_approved` | `gmail` write (protected: only after its approval) |
   | `mail.confirm_sent` | `gmail` read |
   | `mail.record_manual`, `followup.create` | `andar42` write |

4. **The template's word for the place** (`vocabulary.yaml`). A node may name `where`, a term of `terms`: the thing
   touched in the system, as the office says it.

   ```yaml
   terms:
     pasta_caso: {pt-BR: a pasta do caso, en-US: the case folder}
     planilha_casos: {pt-BR: a planilha de casos, en-US: the cases spreadsheet}
   flows:
     oficio_intake:
       nodes:
         file: {term: oficio, where: pasta_caso, phrase: {...}}
   ```

   A node with several touches names one `where` per system (`where: {drive: pasta_caso, model: modelo_escritorio}`).
   Without `where`, the place reads as the system alone ("Drive"). When a flow is published, the vocabulary check
   refuses a `where` that names an unknown term or a system the node's capability does not touch.

5. **A failure says where it stopped.** The events of a run `paused` and `failed` (`flow_worker._run_event`) carry
   the node of the run's last activation, so a failure counts against the agent and the system of that step. The
   outcome stays a closed code (the connection kind for a pause), never the error's text.

**Done when:** every registered capability declares its touches and the registry check refuses a wrong system; the
ofícios vocabulary names its places and passes the publish check, and one with an unknown `where` fails it; a run
that fails at "Ler o ofício" writes a `failed` event with node `extract`.

### RA1. The read model

1. **One response for the view.** `GET /api/v1/office/{project_id}/network?days=&locale=` keeps its path, its
   periods (1, 7, 30) and its hand-offs, and gains the actors. The response:

   | Key | What it holds | From |
   | --- | --- | --- |
   | `agents` | One per desk, in the layout's order: desk key and title, agent name, `kind` (`rules`, `ai`), what it does (`office.yaml` `does`), open tasks in its queue not yet assigned. | `desks.layout`, `flow_tasks` |
   | `people` | Everyone who holds a function on a desk, plus anyone who decided a task in the period: user id, name, avatar, the desks they sit at, open tasks assigned to them, decisions in the period. A removed member reads as "membro removido". | `team.team`, `office_events` |
   | `tasks` | One per person and desk with activity: the task titles of that desk's nodes, decisions counted by outcome (with the template's phrase), open tasks assigned to the person. | `office_events` (`decided`), `flow_tasks` |
   | `touchpoints` | One per desk, node and touch: system, access, the place's term, the step's phrase, how many completed, how many did not (outcome `unknown` or `denied`, or a `paused` or `failed` event at the node), and whether it is protected. | `office_events` (the capability's verb), the catalog's touches, `vocabulary.yaml` |
   | `arrivals` | Entries received in the period, by source, drawn as a read of the source's system (`gmail`, `sheets`) by the desk of the flow's start node. | `office_events` (`received`) |
   | `handoffs` | Today's edges between desks, unchanged. | node activations |
   | `systems` | Each system shown, with its connection's state: `ok`, `paused` or `invalid` (key refused or missing); `model` with whether the office has a model key. Never the key or the account. | `Connection`, `model_calls` |

   Sentences are not built on the server. Phrases and terms come resolved in the requested locale, as in the events
   feed, and the frontend composes the labels.

2. **Counted under the reader's visibility.** The counts come from the events the reader may see in Eventos: the
   same visibility filter as `event_feed`, not a second copy of it. Open tasks are those the reader's panel shows.
   An event before its case exists counts only for readers allowed to see it (D-EV5).

3. **Bounded reads.** One grouped query per kind (decisions, steps, arrivals, failures) over the period, on the
   existing `(tenant_id, project_id, occurred_at, id)` index. At most 30 days.

**Done when:** service tests show each count against a few events (a decision by outcome, a step completed and one
failed, an arrival, a hand-off), that an event of a case the reader cannot see changes no number, and that a removed
member still appears with their decisions; an HTTP test covers the period validation, the locale and the 404 of a
project the reader cannot open.

### RA2. The view

1. **The layout, a pure function** (`panel/actorLayout.ts`), unit tested apart from the drawing. From the RA1
   response it returns every card's position and every edge's ends:
   - **Agents**, one row each, in the layout's order. Between consecutive rows, the hand-off arrow and its count.
     A hand-off between desks that are not consecutive (a case sent back) is listed in words and in the panel, not
     drawn, so no arrow crosses a card.
   - **Systems**, right of their agent's row: up to two touchpoints per row, the most used first; the rest are listed
     in the actor panel ("+2 sistemas"). Arrivals are a touchpoint of the start desk's row.
   - **People**, left of the agents. A person is one card, as tall as the rows they link to. Their lines run
     straight to each linked agent, so a line may pass only through empty cells. People are packed into
     sub-columns: the person with the shortest span first, each in the sub-column nearest the agents where their
     span is free and their lines cross no card. In ofícios this puts Rafael beside the Cadastrador and Ana Lima,
     linked to the Triador, the Arquivista and the Leitor, one sub-column further out, as in the mock.
   - **Only active lines are drawn.** A person-to-agent line appears when the person decided a task of that desk in
     the period or holds one open now. A desk where a person sits but did nothing is listed in their panel. Ana's
     seat at the Secretaria (she may reconcile a send) therefore shows only when she did.
   - **When packing fails** (more than three sub-columns, or more than three people on one row), the desk's people
     are grouped into one card with their faces and the count, linked once to the agent (D-RA4).

2. **The drawing.** React Flow, as today, with fixed positions, no dragging and fit to view (D-RA3). Custom nodes:
   - **Person**: their pixel face (`AvatarHead`, 48 px) with their name below it and their function under the name.
   - **Agent**: its robot (`RobotFace`, green for rules, lavender for AI), its name, its desk and kind, and a
     "Fila · N" badge when its queue has unassigned tasks.
   - **Touchpoint**: the system's icon and label, and the place in the template's words ("Drive · pasta do caso").
     A system whose connection is paused or invalid shows it on the card.

   Custom edges, each with its label in words:
   - task and decision: dashed, both ends, the office's warning colour;
   - write: solid, towards the system, the accent green;
   - read: dotted, towards the agent, the secondary blue;
   - failed: dotted red, with the count of failures;
   - hand-off: solid grey, between agent rows;
   - a protected effect carries a lock beside its label.

3. **Controls.**
   - **Period** (Hoje, 7 dias, 30 dias), in the same place as today.
   - **Layers**: Pessoas and Sistemas can be hidden. The agents always show, since every line passes through them.
   - **Total**: the number of actions in the period, on the right.
   - The previous drawing stays until the next one is ready, so changing the period does not blink.

4. **The same network in words.** Below the drawing, one section per agent, in order:
   - its tasks, with who decided what;
   - its touchpoints, with counts and failures;
   - where it passed cases.

   On a narrow screen the drawing scrolls inside its box, and the words below stay complete.

5. **Text and catalogs.**
   - New keys `panel.network.*` in `panel.pt-BR.json` and `panel.en-US.json`, with their parameters in
     `messageParameters.ts`.
   - System labels `panel.network.system.<key>`.
   - The legend explains every style.

**Done when:**
- layout tests show the packing of the mock's team, a person whose lines would cross a card, the group card, and
  the limit of two touchpoints per row;
- render tests show each person's face with their name below, the labels of each kind of edge, the legend, the layer
  toggles, the words version, and the empty and failed states;
- the colours pass the existing contrast test;
- the period toggle and the view switcher do not move when switching between Sala, Cartões and Rede.

### RA3. The actor panel

1. **Choosing an actor.**
   - Every person, agent and system card is a button: by click, or by Tab and Enter.
   - The choice is kept in the URL (`?actor=agent:recepcao`, `member:3`, `system:drive`), as the Eventos filters are,
     so a link opens the same view.
   - Escape or a second click closes it.
   - The chosen actor's lines and neighbours stay; the rest fade without moving.
2. **What the panel shows**, from the RA1 response, with one extra read for the last failure:
   - **Agent:**
     - its robot, name, kind and what it does;
     - its actions in the period, by the template's phrase, with failures;
     - the systems it touches, with read or write;
     - the people who decide its tasks, by face and name;
     - the open tasks in its queue;
     - its last failure, as the Eventos sentence, with a link to the health page for the office's administrators;
     - "Ver os eventos" opens Eventos filtered on it.
   - **Person:**
     - their face, larger, with their name below and their functions;
     - the desks where they sit;
     - their decisions in the period, by phrase;
     - their open tasks, linked to the Painel;
     - their profile;
     - "Ver os eventos" on them.
   - **System:**
     - its connection's state;
     - the agents that touch it and how, with counts and failures;
     - for the office's administrators, a link to the connection's settings.
3. **The last failure** is read from the events feed (`GET /office/{id}/events?desk=…&verb=failed&limit=1`), under
   the reader's visibility, so a failure on a case they cannot see does not appear. The `desk` filter matches on the
   node, which a failure carries from RA0 step 5; the `agent` filter would miss it, since a failure's actor is the
   system.

**Done when:** render tests open the panel of each kind of actor by mouse and by keyboard, check the URL, the fading,
Escape, and the links to Eventos with the right filter; a reader without access to the failed case sees no failure in
the panel.

### RA4. Follow one case

1. **"Seguir um caso".** A case search (the Painel's `CaseSearch`) picks one case. The view then shows only what
   that case went through: its hand-offs, its tasks with who decided them, its touchpoints. The counts become that
   case's, and the rest is hidden. The response takes `case_id`, checked with `visible_cases`, and answers 404 when
   the reader cannot see the case. The choice is kept in the URL.
2. **The case page.** Its Rede tab draws the same actor network for its case, replacing `CaseNetwork`. Its list of
   hand-offs in time order stays as the words version.

**Done when:** tests show a followed case's path and counts, the 404 of a case the reader cannot see, and the case
page drawing its own network with its timeline below.

## 4. Decisions

The layout and the faces were agreed with the product lead on 2026-12-22, from the mock. The others are recommended
defaults, each confirmed or changed before the phase that needs it.

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-RA1 | The layout. | **Decided:** three columns (Pessoas, Agentes, Sistemas), one row per agent in the work's order, people with their pixel face and their name below it, as in the mock. | RA2 | Product (decided) |
| D-RA2 | Where systems and places are declared. | Systems closed per connector kind in the platform's catalog; each capability declares its touches; the template names the place in `vocabulary.yaml` (`where`). The alternative, systems in the template, would let two templates name one system differently. | RA0 | Engineering |
| D-RA3 | How it is drawn. | React Flow with fixed positions, as the Rede is drawn today (fit to view, labels on edges, no dragging). Plain SVG would save a dependency the product already has. | RA2 | Engineering |
| D-RA4 | Large offices. | One card per person while it fits: up to three people on a row and three sub-columns. Past that, the desk's people become one card with their faces and the count, linked once to the agent; the panel lists them. | RA2 | Product with the office |
| D-RA5 | Which person lines show. | Only those with a decision in the period or a task open now. A seat without activity is listed in the person's panel. | RA2 | Product |
| D-RA6 | Whose numbers. | The reader's: counted over the events and tasks they may see, as in Eventos. Office-wide numbers for administrators would need a second visibility rule. | RA1 | Product |
| D-RA7 | The old view. | Replaced. Its list of hand-offs in words is kept inside the new words version. | RA2 | Product |
| D-RA8 | Following a case. | Built in RA4, after the panel; the case page uses the same drawing. | RA4 | Product |

## 5. Out of scope and risks

- **Out of scope.**
  - A layout centred on people (one row per person). Kept as a variant to mock if the office asks for it.
  - Live updates while the view is open: it reads again when the period or the case changes, as today.
  - Alert deliveries (Google Chat, e-mail from the project mailbox) as touchpoints: they are sent by the alerts
    worker, not by a flow step. They can join when their events say which system delivered them.
  - Cost or volume of model calls on the model's card.
  - Editing anything from the view: assigning, moving a person or fixing a connection stays where it is today, linked
    from the panel.
- **Too many lines.** A template with many capabilities per desk would crowd its rows. The view draws at most two
  touchpoints per row and only active person lines (D-RA5); the panel and the words version hold the rest.
- **Packing that does not fit.** A person linked to desks far apart could need lines through other people's cards.
  The packing tries the next sub-column, then groups the desk's people (D-RA4), so no line crosses a card. The layout
  tests cover the ofícios team and these fallbacks.
- **Numbers that differ by reader.** Two colleagues may see different counts for the same agent. The period's total
  says it counts "what you can see", and the words version uses the same numbers.
- **A failure blamed on the wrong place.** Until RA0 step 5, a failed run carries no node, so its failure would
  attach to nothing. Failures recorded before RA0 ships are not backfilled: they count in the agent's panel as
  failures of the run, without a system.
- **Touches drifting from the code.** A capability that starts writing to a new system without declaring it would
  draw a wrong network. The touch is declared beside the capability's verb, and code review of a capability covers
  both. A test refuses a capability without touches; it cannot prove the touches are complete.

## Progress

**Finished on 2026-12-22.** RA0 to RA4 are built and tested.

- **RA0.** `flows/catalog.py` closes the systems per connector kind (`andar42`; `gmail`, `drive`, `sheets`, `docs`; and
  `model`, beside either). Each capability declares its `touches` (`Touch(system, access)`), and the catalog refuses a
  system outside its connection, an unknown access, and a write from a read-only capability. All 19 capabilities of
  the registry declare theirs. The ofícios `vocabulary.yaml` names a `where` per connector node, by system where a
  node touches two (`extract`: the case folder and the office's model). Publishing checks that each place belongs to a
  system the node's capability touches. Pause and failure events now carry the node.
- **RA1.** `services/actor_network.py` adds agents, people, tasks, touchpoints, arrivals and systems to
  `GET /office/{project}/network`, which takes `locale` and `case_id`. Counts come from the events the reader may see
  (`event_feed.visible_events`). A case out of sight answers 404.
- **RA2.** `panel/ActorNetwork.tsx`, with the layout computed in `panel/actorLayout.ts`, replaces the old Rede. It
  shows faces with names below, the words on each line, a legend, Pessoas and Sistemas toggles, and the words
  version.
- **RA3.** `panel/ActorPanel.tsx`: the chosen agent, person or system, kept in the address (`actor=`) and closed with
  Escape. It shows the actions of the period, the systems, who decides, the queue, the last failure, and links to
  Eventos (`who=`) and, for those who see it, to the project's health.
- **RA4.** `panel/FollowCase.tsx` follows one case on the office's page (`follow=`). The case page's Rede tab shows
  the same drawing fixed on its case, above the list of hand-offs, which is kept.

Departures from the plan:

- **D-RA3: plain HTML and SVG, not React Flow.** Cards are absolutely positioned buttons over one SVG of lines, and
  the whole drawing is scaled to fit down to 60%, then scrolls. React Flow would not give each line its own attachment
  point on a tall card, nor accessible buttons, and its drawing cannot be tested in jsdom. The Rede no longer uses
  React Flow; the flow and role diagrams still do.
- **Failures and pauses on lines.** A failed or unknown step counts against the first system its capability touches;
  a pause counts against the system of the connection that paused. Failures recorded before RA0 have no node, so
  they appear in Eventos but on no line.
- **The toggles** are Pessoas and Sistemas. Agents are always shown, since every line attaches to one.
- **Large offices (D-RA4)** go as planned, plus one case: a person at several desks becomes one tall card in a column
  further out, so no line crosses a card. When such cards cannot be packed, that person takes a seat at each desk.

Tests: `tests/test_actor_network.py`, plus new cases in `test_office_events.py`, `test_office_events_writers.py` and
`test_flow_worker.py`; `frontend/src/panel/actorLayout.test.ts` and `actorNetwork.test.tsx`; and the updated network
tests in `office.test.tsx` and `panel.test.tsx`.
