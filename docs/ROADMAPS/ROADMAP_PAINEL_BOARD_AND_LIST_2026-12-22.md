# Roadmap: One Painel, as a Board and as a List

**Date:** 2026-12-22
**Status:** Proposed, nothing built. D-PU1 to D-PU3 decided by the product lead on 2026-12-22; the other defaults in
§4 still wait. PU0 starts once MR0's changes to the Painel's files are merged; PU3 needs MR0 steps 2 and 3, being
built now.
**Related:** [project document](../Andar-42-Projeto-v2-0_2026-12-21.md) (§Painel para organizar o dia, which asks for
"lista, quadro por etapa e histórico"), [office manager reports roadmap](ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md)
(MR0, the team's scope; MR2, the "Indicadores" view), [office room roadmap](ROADMAP_OFFICE_ROOM_2026-12-21.md) (OR0,
the narrow-screen fallback to the cards; OR4, the station cards),
[office flow view, health and MCP](../OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) (the Painel / Escritório switch).
**Effort:** 3 to 4 weeks for one frontend engineer. No backend change. Indicative.

## Summary

The person's open work is drawn twice. The **Painel** (`/panel`) is a table of tasks with quick filters, search and
saved views. The office's **Cartões** look (`/office`, look "cards") is the same tasks grouped by desk: a grid of
desk cards, each with its state, its counts and its next three tasks, beside a side column with the person's next
five. Both read the same projection (`services/projection.py`) and carry the same `revision`, by design. They are
reached through two switches, one inside the other: Painel / Escritório / Eventos in the header, and Sala / Cartões /
Rede inside the office.

**Objective.** One **Painel** with two layouts over the same items, filters and selected task:

- **Quadro**, a board by stage: one column per desk, in the flow's order, each headed by the desk's state, its agent
  and its counts, with the stalled runs as cards at the top of their column;
- **Lista**, the table the Painel has today.

The Cartões look goes away. The office keeps the two views that draw it as a place, **Sala** and **Rede**. One switch,
on one level, takes the person between all of them: Sala · Quadro · Lista · Rede · Eventos.

**Why a roadmap of its own.** The change cuts across the Painel, the office and the header's switch, and it builds
on MR0's team scope, which is being built now. Kept apart, it can start as soon as MR0's changes to the Painel are
merged, without reopening MR's phases.

**What this is not.** Not a Kanban where cards are dragged between columns: the flow moves a case from desk to desk,
after a decision, an approval and the separation of duties (§2). Not a new read model: the board and the list are two
drawings of the projection, and they never show different work.

This roadmap:

- **PU0:** the Painel's shell: one toolbar, one reading, the Lista inside it (about 1 week).
- **PU1:** the Quadro, the board by desk, with the task decided in the same side panel as the Lista (1 to 1.5 weeks).
- **PU2:** the switch on one level, the Cartões look removed, the narrow screens on the Lista, the guides updated
  (3 to 4 days).
- **PU3:** the team's scope on both layouts, once MR0 has landed (3 to 4 days).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| The projection | One read model for the queue and the office: open tasks the person may decide, and stalled runs, with one `revision`. MR0 (being built) adds `scope=mine\|office` to both routes, `office` for `MANAGERS` only (`work_scope` guard), and a `decidable` flag on each item. | `services/projection.py`, `api/guards.py` |
| The Painel | A table (TanStack Table) of the person's tasks in every project: quick filters (Todas, Minhas, Do departamento, Atrasadas, Hoje, Aprovação), search, saved views kept in the browser, sorting. The alerts above it. The chosen task decided in `TaskReview` beside the table. Read again every 15 s. | `panel/PanelPage.tsx`, `panel/TaskList.tsx`, `GET /api/v1/tasks/queue` |
| The queue's paging | The Painel reads only the route's first page (50 items by default): with more open tasks, the table and its counts stop at 50 without saying so. | `services/panel.ts` (`getQueue`), `api/tasks.py` |
| The Cartões look | One card per desk (state edge and badge, open / late / stalled counts, the next three tasks), in the template's grid (`columns: 3`); below them a card per station with its people and agents; beside them "Hoje no escritório" (three counts) and "Minhas próximas" (five tasks, "ver tudo no Painel"). A desk opens `DeskPanel` (people, agent, stalled runs, all its tasks). One project at a time. | `panel/OfficePage.tsx` (`DeskCard`, `StationCards`, `SideColumn`, `DeskPanel`), `GET /api/v1/office/{id}` |
| Desks | The template's desks in the flow's order (Recepção, Cadastro, Arquivo, Controladoria, Assistência, Secretaria for ofícios), each holding flow nodes and an agent. Items whose node no desk holds are counted as `unplaced` and drawn nowhere. | `templates/juridico_oficios/office.yaml`, `services/desks.py` |
| Desk state | `failure` (a stalled run), `awaiting_approval`, `awaiting_data`, `free`, with an edge colour, a badge and an icon each. | `panel/deskStates.ts` |
| The switches | In the header's slot, Painel / Escritório / Eventos (`ViewToggle`), carrying `?task=` and `?project=`. Inside the office, Sala / Cartões / Rede (`LookSwitch`), kept in `andar42.office.look`. The Escritório tab opens the view last used (`andar42.office.view`). Below 768 px the Sala is not offered and the office opens on Cartões (OR0). | `panel/ViewToggle.tsx`, `panel/OfficePage.tsx`, `AreaNav.tsx` |
| Links into the Painel | The room's own seat, "ver tudo no Painel", the case page, and, with MR5, the assistant's answers open `/panel` or `/panel?task={id}`. | `panel/OfficePage.tsx`, `avatars/SeatCard.tsx`, `panel/CasePage.tsx` |
| Tests | The Painel's and the office's behaviour, the Cartões look included. | `panel/panel.test.tsx`, `panel/office.test.tsx` |

## 2. Principles

- **One reading, two drawings.** The Quadro and the Lista show the same items, under the same filters, scope and
  `revision`, from one reading of the projection. A task is never in one and missing from the other; a count on a
  column adds up with the Lista's total under the same filter.
- **The flow moves the cards.** A card changes column when its task is decided and the run reaches the next desk,
  never because someone moved it. The board has no drag and drop, so it cannot suggest that a step, an approval or the
  separation of duties can be skipped. Assigning stays the "Atribuir" menu of EV2, not a gesture on the board.
- **Nothing moves between views.** The switch, the project, the scope, the quick filters, the search and the counts sit
  in the same place and at the same size in every view; switching redraws the work below them, not the controls above
  (the product lead's rule for every view switch: shared controls stay still, nothing blinks). The selected task and project
  are carried in the address, as `ViewToggle` does today.
- **People and agents together.** Each column names the desk's agent beside its counts, as the office does; a card
  shows the person who holds the task, or "Na fila" while the department's queue holds it.
- **The board shows no more than the projection.** No new route, no new field: what a person sees on the board is what
  `GET /api/v1/office/{id}` gives them, filtered by their grants and, for the team's scope, checked by `work_scope` on
  the server. A board drawn in the browser is never the place where access is decided.
- **Usable without a mouse or sight.** Each column is a list headed by its desk; the cards are buttons; the order of
  reading is the flow's order, then the due date. Colours come from `deskStates.ts` and the `@theme` tokens, checked
  by `contrast.test.ts`; no motion with reduced motion.

## 3. Phases

### PU0. The Painel's shell, with the Lista inside it

1. **One reading for both layouts.** A hook, `panel/usePainel.ts`, reads the work once for the page. With a project
   chosen it reads `GET /api/v1/office/{id}` (desks, items, stalled runs, `revision`), which both layouts need. With
   "Todos os projetos", offered by the Lista only, it reads `GET /api/v1/tasks/queue` and follows `next` to the end,
   up to the projection's `MAX_ITEMS` (500), saying so when it stops there. It reads again every 15 s while the page
   is visible, and reads the alerts as today.
   Check: with 60 open tasks the Lista shows 60 and says 60 (today it stops at 50); the hook's two readings give the
   same items for a project under the same `revision`.
2. **One toolbar.** One row for the project (with "Todos os projetos" in the Lista), the quick filters, the search and
   the saved views; under it the day in numbers (Abertas, Atrasadas, Paradas, the counts "Hoje no escritório" shows
   today) and the alerts. The quick filter and the search move from `TaskList` up to the page, so the Quadro can share
   them; the sorting and the saved views stay the Lista's.
   Check: the counts equal those of the office's side column for the same project.
3. **The Lista.** `TaskList` draws the filtered items it is given, as today, and the chosen task opens in `TaskReview`
   in the side panel, as today. `/panel/list` serves it; `/panel` keeps serving it until PU2, and keeps `?task=` and
   `?project=`, so every link that opens the Painel today still opens it.
   Check: `panel.test.tsx` passes with only its imports and the toolbar's queries changed; `/panel?task=12` opens task
   12 beside the Lista.
4. **One page, two layouts.** The Lista and the Quadro (PU1) are one page component that reads its layout from the
   path, so switching between them keeps the reading, the filters and the selected task without reading again.
   Check: a filter set in the Lista is still set after switching to the Quadro and back, and no second request is
   made.

### PU1. The Quadro

1. **A column per desk.** `panel/Board.tsx` draws one column per desk of `office.desks`, in its order. The column's
   head is the top half of today's desk card: the desk's name, its state (badge, icon and edge from `deskStates.ts`),
   its agent's face and name (`RobotFace`), and its counts (abertas, atrasadas, paradas). A last column, "Sem mesa",
   appears only when items fall outside every desk (`unplaced` > 0), so no task is lost from the board. Columns have
   one width (about 18 rem); the board scrolls sideways and each column scrolls on its own, its head kept in view. A
   column with no card says "Livre" (D-PU8).
   Check: the ofícios project shows six columns in `office.yaml`'s order; an item whose node no desk holds shows
   under "Sem mesa".
2. **The cards.** Each card is `QueueItem` (risk, simulation, title, the entry's subject and source, the due date, the
   person or "Na fila"), with the case's code and the "Aprovação" badge the Lista shows. In a column, the late first,
   then by due date. The toolbar's quick filter and search apply; a column whose cards are filtered says how many it
   shows of how many ("3 de 7").
   Check: with "Atrasadas" only late cards remain, and each column's "x de y" adds up to the Lista's count under the
   same filter.
3. **Stalled runs.** A run stopped on a desk's node (`office.stalled`) is a card at the top of that column, red, with
   its number and why ("falhou" or "suspensa", the office's `panel.office.run.*` texts). For those who see the
   project's health (`seesHealth`), it links to the run's flow (`/flow?run={id}`) and to the health page.
   Check: a failed run shows on its desk's column with the desk in `failure`; a member without health access sees the
   card without the links.
4. **The task decided beside the board.** A card opens `TaskReview` in the same side panel as the Lista (D-PU6): on a
   wide screen the board narrows and keeps scrolling; on a narrower one the panel covers its right side. The task is
   kept in the address (`/panel/board?task={id}`); deciding closes the panel and reads again.
   Check: deciding a Controladoria task moves the case's next task to Assistência at the next reading, with no reload.
5. **Keyboard and screen reader.** Each column is a `section` named by its head, holding a list of card buttons; Tab
   goes through the columns in the flow's order and the cards in each column's order; the board scrolls to the focused
   card (no smooth scrolling with reduced motion).
   Check: a test reaches each column by its name and each card by its role, in that order.
6. **One project.** The board needs the project's desks, so it does not offer "Todos os projetos". Coming from the Lista
   on all projects, it opens on the last project chosen, or the first.
   Check: switching from the Lista on all projects to the Quadro shows a project's columns and the project select
   names it.

### PU2. One switch, and the Cartões look removed

The switch and the removal go together, after the Quadro exists, so the desks are never left without a board.

1. **The switch on one level.** `ViewToggle` offers Sala (`/office`), Quadro (`/panel/board`), Lista (`/panel/list`),
   Rede (`/office/network`) and Eventos (`/events`), in the header's slot as today, carrying `?project=` and `?task=`.
   The office's inner `LookSwitch` goes away and `andar42.office.look` is no longer read; the Rede gets its own path.
   The Escritório tab (`AreaNav.tsx`) remembers the last of the five paths, as it remembers three today, and is marked
   current on all of them and on a case. "Indicadores" joins as a sixth entry when MR2 builds it, for members with
   `reports.view` only (D-PU7).
   Check: each of the five opens from the switch with the project kept; the switch and the project select sit in the
   same place in all five.
2. **The default layout (D-PU4).** `/panel` with no layout remembered opens the Quadro for `MANAGERS` and the Lista
   for everyone else; then the layout last used, kept in `andar42.painel.layout`. Below 768 px it is always the Lista.
   Check: a project administrator's first `/panel` is the Quadro, an operator's the Lista, a phone's the Lista; after
   choosing the Lista, a manager's next `/panel` is the Lista.
3. **The Cartões look removed.** `DeskCard`, `StationCards`, the cards branch of `OfficePage` and their texts in
   `panel.pt-BR.json` and `panel.en-US.json` go. Below 768 px, where the Sala is not offered (OR0), the switch hides
   the Sala and `/office` opens the Lista instead of the cards. The stations stay in the two other places OR4 put them:
   the Sala and the "Equipe" dialog. `SideColumn` stays over the Sala and the Rede, folded as today: it is how those
   two views reach the day's numbers and the person's next tasks, and its "ver tudo no Painel" opens `/panel`.
   Check: no test or text refers to the cards look; a narrow screen's `/office` lands on the Lista; the room's own seat
   and the case page still open the Painel.
4. **The guides.** The platform guide's Painel page (`PANEL_GUIDE_PTBR_2026-12-21.md`) describes the Quadro, the Lista
   and the switch; the reference doc on the office's views (`OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md`) replaces
   the Painel / Escritório switch and the cards look with the five views; `docs/README.md` gains this roadmap in its
   context.
   Check: the translation check passes for both locales.

### PU3. The team's scope on both layouts

Starts when MR0 steps 2 and 3 have landed (`scope=office`, the `decidable` flag, the counts by scope). If MR0 lands
before PU1, this phase can run right after PU0.

1. **"Toda a equipe" in the toolbar.** For `MANAGERS`, the scope choice (Minhas tarefas / Toda a equipe) sits in the
   shared toolbar, in the same place in the Quadro and the Lista, and the hook reads with `scope=office`. MR0 step 2
   builds this choice in the Lista; whichever lands second puts it in the shared toolbar.
   Check: an operator is not offered the choice, and a hand-written `scope=office` is refused by the server
   (`ACCESS_DENIED`), not hidden by the page.
2. **Cards the manager cannot decide.** A card with `decidable: false` shows who holds the task (Com quem) and opens in
   the side panel with what MR0 gives a row the manager cannot decide: "Atribuir" (`AssignControl`), no decision
   buttons. The board adds nothing of its own here.
   Check: a project administrator with no operator grant sees the six columns filled, assigns a card, and is not
   offered a decision.
3. **The counts say whose they are.** The columns' heads and the day's numbers read the same scope as the cards
   (MR0 step 3) and are labelled by it ("da equipe" or "suas").
   Check: under "Toda a equipe" the columns' counts add up to the Lista's total under the same `revision`.
4. **The manager's first scope on the board (D-PU5).** A manager's first Quadro opens on "Toda a equipe", then the
   scope last used. The Lista keeps MR0's default (Minhas tarefas).
   Check: a project administrator's first Quadro shows the team's work; an operator's Quadro shows their own.

## 4. Decisions

D-PU1 to D-PU3 were decided by the product lead on 2026-12-22. The other defaults were recommended the same day; each
is confirmed or changed before the phase that needs it.

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-PU1 | Whether the Painel and the Cartões look become one screen. | Decided: one Painel with two layouts, Quadro and Lista; the Cartões look goes. | PU0 | Product (decided) |
| D-PU2 | How the views are switched. | Decided: one switch on one level, Sala · Quadro · Lista · Rede · Eventos. | PU2 | Product (decided) |
| D-PU3 | The screen's name. | Decided: "Painel", the name of the project document and the commercial proposal; Quadro and Lista are its layouts. | PU0 | Product (decided) |
| D-PU4 | Which layout opens first. | By role on the first visit (`MANAGERS` the Quadro, everyone else the Lista), then the layout last used; the Lista below 768 px. A layout chosen from the data (for example the board when the tasks span two desks) was set aside: the screen would change shape from day to day. | PU2 | Product |
| D-PU5 | A manager's first scope on the Quadro. | "Toda a equipe", then the scope last used. A departure from MR0, where "Minhas tarefas" is everyone's default: on the board a manager's own scope is usually empty. The Lista keeps MR0's default. | PU3 | Product, with MR's owner |
| D-PU6 | Where the chosen task is decided. | The same side panel in both layouts, as the Lista has it today: beside the work on a wide screen, over its right side on a narrower one. | PU1 | Product |
| D-PU7 | Where "Indicadores" (MR2) goes. | A sixth entry of the switch, shown only with `reports.view`; MR2 step 1 already asks that the header not move between the Painel's views. | PU2, MR2 | Product, with MR's owner |
| D-PU8 | Whether a desk with no card keeps its column. | Yes, at the same width and marked "Livre": the board keeps the flow's shape, the same in the Sala and the Rede. Hiding empty columns can come later if operators ask. | PU1 | Product |
| D-PU9 | The paths. | `/panel/board` and `/panel/list` for the layouts, `/panel` for the one remembered; `/office` for the Sala and `/office/network` for the Rede. Every link to `/panel` and `/panel?task=` keeps working. | PU0, PU2 | Engineering |

## 5. Tests

Every phase is frontend only: no route, field or migration is added, and the server's tests are MR0's.

- **Where.** The Painel's tests stay in `panel/panel.test.tsx`; the board's go in `panel/board.test.tsx`; the office's
  tests lose the cards look (PU2) and keep the Sala and the Rede.
- **What.** One test per behaviour named in a "Check" above, at the lowest layer that shows it: the column order, the
  "Sem mesa" column and the "x de y" counts against `Board` with a fixed office; the shared filters, the single reading
  and the default layout against the page with the reads mocked; the switch's five entries once.
- **How fast.** Under 100 ms a test, the reads mocked, no timers waited on (the 15 s refresh is faked), each test
  waiting for what the person would see (a column's name, a card's role) before acting.
- **While building.** `npx vitest run src/panel` and `npx tsc -b` in `frontend/`; the whole Vitest suite and the
  translation check run on the pull request.

## 6. Out of scope and risks

- **Out of scope.** Dragging cards between columns (§2); dragging a card onto a person to assign it; swimlanes by
  person or by carteira; limits on a column's work in progress; a board over several projects at once; the board on a
  phone. Each can be asked for later; none is needed to replace the cards.
- **Working beside MR.** MR0 is changing `projection.py`, `PanelPage.tsx` and `TaskList.tsx` now. PU0 moves the
  filters out of `TaskList` and wraps `PanelPage`, so it starts once MR0's frontend step has been merged, not beside
  it in the same files. The scope choice (PU3 step 1) and "Indicadores" (D-PU7) are the two places where the roadmaps
  meet; each is built once, by whichever lands first.
- **Templates with many desks.** Ofícios has six desks; another template may have ten. The board scrolls sideways
  and the heads stay in view, but a template with many desks may want the columns grouped by station. Measure with
  the next template before designing for it.
- **Long columns under the team's scope.** "Toda a equipe" can put a few hundred cards in one column. Each column
  scrolls on its own and the projection stops at 500 items; if that is not enough, the answer is a narrower filter,
  not a faster board.
- **The habit of a Kanban.** People used to Trello will try to drag a card. The card's cursor stays a pointer, the
  board says in its help that the flow moves the cards, and the platform guide explains why.
