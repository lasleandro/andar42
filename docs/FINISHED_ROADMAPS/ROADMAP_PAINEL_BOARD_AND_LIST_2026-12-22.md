# Roadmap: One Painel, as a Board and as a List

**Date:** 2026-12-22
**Status:** Finished on 2026-12-22: PU0 to PU2 built (§7, with where the build departs from the plan). Every
decision in §4 (D-PU1 to D-PU11) taken by the product lead on 2026-12-22, D-PU2 revised twice the same day (two areas in the
top bar instead of one flat switch; then, after the build, the Escritório's views as tabs of their own, §7.2). Adapted on 2026-12-22 to what the office manager reports roadmap built: the
team's scope, the card for a task the manager cannot decide, and the "Indicadores" view were there, so the phase
planned for the scope (PU3) was folded into PU0 and PU1.
**Related:** [project document](../Andar-42-Projeto-v2-0_2026-12-21.md) (§Painel para organizar o dia, which asks for
"lista, quadro por etapa e histórico"), [office manager reports roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md)
(MR0, the team's scope; MR2, the "Indicadores" view; both built), [office room roadmap](../ROADMAPS/ROADMAP_OFFICE_ROOM_2026-12-21.md) (OR0,
the narrow-screen fallback to the cards; OR4, the station cards),
[office flow view, health and MCP](../OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) (the Painel / Escritório switch),
[access map roadmap](../ROADMAPS/ROADMAP_ACCESS_MAP_2026-12-22.md) (links into the Rede),
[team profile and navigation roadmap](../FINISHED_ROADMAPS/ROADMAP_TEAM_PROFILE_AND_NAV_2026-12-21.md) (TP0, which took
the Painel out of the top bar).
**Effort:** about 3 weeks for one frontend engineer. No backend change. Indicative.

## Summary

The person's open work is drawn twice. The **Painel** (`/panel`) is a table of tasks with quick filters, search and
saved views. The office's **Cartões** look (`/office`, look "cards") is the same tasks grouped by desk: a grid of
desk cards, each with its state, its counts and its next three tasks, beside a side column with the person's next
five. Both read the same projection (`services/projection.py`) and carry the same `revision`, by design. They are
reached through two switches, one inside the other: Painel / Escritório / Eventos / Indicadores in the header, and
Sala / Cartões / Rede inside the office.

**Objective.** One **Painel** with two layouts over the same items, filters and selected task:

- **Quadro**, a board by stage: one column per desk, in the flow's order, each headed by the desk's state, its agent
  and its counts, with the stalled runs as cards at the top of their column;
- **Lista**, the table the Painel has today.

The Cartões look goes away. The top bar gets two areas, each with its own views, and no view is in both:

- **Painel**, the work: Quadro · Lista · Indicadores;
- **Escritório**, the place: Sala · Rede · Eventos, the office's views that stay as they are.

The project and the scope are kept across both areas.

**Why a roadmap of its own.** The change cuts across the Painel, the office, the top bar and the header's switch. It builds on the
team's scope that MR0 added (a manager's "Toda a equipe"), which is what makes a manager's board show the whole
office, and it leaves MR's finished phases as they are.

**What this is not.** Not a Kanban where cards are dragged between columns: the flow moves a case from desk to desk,
after a decision, an approval and the separation of duties (§2). Not a new read model: the board and the list are two
drawings of the projection, and they never show different work.

This roadmap:

- **PU0:** the Painel's shell: one toolbar with the scope, one reading, the Lista inside it (about 1 week).
- **PU1:** the Quadro, the board by desk, under either scope, with the task in the same side panel as the Lista
  (1 to 1.5 weeks).
- **PU2:** Painel and Escritório as two areas of the top bar, the first view and scope, the Cartões look removed,
  the guides updated (4 to 5 days).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| The projection | One read model for the queue and the office: open tasks and stalled runs, with one `revision`. Both routes take `scope=mine\|office` (MR0): `mine`, the tasks the person may decide; `office`, every open task of the runs they see, for `MANAGERS` only (`work_scope` guard, `ACCESS_DENIED` otherwise). Each item says whether the reader may decide it (`decidable`) and who holds it (`assignee`). | `services/projection.py`, `api/guards.py` |
| The scope | "Minhas tarefas" / "Toda a equipe", offered to managers only (`manages`: `tenant_admin`, `project_admin`). One choice for the Painel and the office, kept in `andar42.work.scope`, so switching views keeps it; "Minhas tarefas" when none is kept. | `panel/ScopeSwitch.tsx` (`ScopeSwitch`, `useWorkScope`) |
| The Painel | A table (TanStack Table) of the person's tasks in every project: quick filters (Todas, Minhas, Do departamento, Atrasadas, Hoje, Aprovação), search, saved views kept in the browser, sorting; the scope choice beside the switch. The alerts above it. The chosen task opens beside the table: `TaskReview` to decide it, or, for a task the manager may not decide, `TaskAssignCard` (who holds it, when it is due, "Atribuir a"). Read again every 15 s. | `panel/PanelPage.tsx`, `panel/TaskList.tsx`, `panel/TaskAssignCard.tsx`, `GET /api/v1/tasks/queue` |
| The queue's paging | The Painel reads only the route's first page (50 items by default): with more open tasks, the table and its counts stop at 50 without saying so. Under "Toda a equipe" a manager reaches 50 sooner. | `services/panel.ts` (`getQueue`), `api/tasks.py` |
| The Cartões look | One card per desk (state edge and badge, open / late / stalled counts, the next three tasks), in the template's grid (`columns: 3`); below them a card per station with its people and agents; beside them "Hoje no escritório" (three counts, with a line saying whose they count) and "Minhas próximas" (five tasks the person decides, "ver tudo no Painel"). A desk opens `DeskPanel` (people, agent, stalled runs, all its tasks). One project at a time, under the same scope as the Painel. | `panel/OfficePage.tsx` (`DeskCard`, `StationCards`, `SideColumn`, `DeskPanel`), `GET /api/v1/office/{id}` |
| Desks | The template's desks in the flow's order (Recepção, Cadastro, Arquivo, Controladoria, Assistência, Secretaria for ofícios), each holding flow nodes and an agent. Items whose node no desk holds are counted as `unplaced` and drawn nowhere. | `templates/juridico_oficios/office.yaml`, `services/desks.py` |
| Desk state | `failure` (a stalled run), `awaiting_approval`, `awaiting_data`, `free`, with an edge colour, a badge and an icon each. | `panel/deskStates.ts` |
| The switches | In the header's slot, Painel / Escritório / Eventos / Indicadores (`ViewToggle`), carrying `?task=` and `?project=`; Indicadores (MR2, `/indicators`) is offered to every member: the team's numbers for managers, "Meus números" for the others. Inside the office, Sala / Cartões / Rede (`LookSwitch`), kept in `andar42.office.look`. The Escritório tab opens the view last used (`andar42.office.view`), but knows only `/office`, `/panel` and `/events`: on `/indicators` it is not marked current, nor remembered. Below 768 px the Sala is not offered and the office opens on Cartões (OR0). | `panel/ViewToggle.tsx`, `panel/OfficePage.tsx`, `AreaNav.tsx` |
| Links into the Painel | The room's own seat, "ver tudo no Painel" and the case page open `/panel` or `/panel?task={id}`; the assistant's answers (MR5) link to `/panel` and `/cases/{id}`. | `panel/OfficePage.tsx`, `avatars/SeatCard.tsx`, `panel/CasePage.tsx`, `mcp_adapter/tools/my_work.py` |
| Tests | The Painel's and the office's behaviour, the Cartões look included. | `panel/panel.test.tsx`, `panel/office.test.tsx` |

## 2. Principles

- **One reading, two drawings.** The Quadro and the Lista show the same items, under the same filters, scope and
  `revision`, from one reading of the projection. A task is never in one and missing from the other; a count on a
  column adds up with the Lista's total under the same filter.
- **The flow moves the cards.** A card changes column when its task is decided and the run reaches the next desk,
  never because someone moved it. The board has no drag and drop, so it cannot suggest that a step, an approval or the
  separation of duties can be skipped. Assigning stays the "Atribuir" menu of EV2, not a gesture on the board.
- **Nothing moves between views.** Within an area, the switch, the project, the scope and, in the Painel, the quick
  filters, the search and the counts sit in the same place and at the same size in every view; switching redraws the
  work below them, not the controls above (the product lead's rule for every view switch: shared controls stay still,
  nothing blinks). A view's own controls (the Indicadores' period and exports) come at the end of the row. The selected
  task and project are carried in the address, as `ViewToggle` does today.
- **Each view in one place.** A view belongs to one area of the top bar and appears in no other, so there is never a
  second way to the same place (the reason TP0 took the Painel out of the top bar).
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
   up to the projection's `MAX_ITEMS` (500), saying so when it stops there. Both read with the scope `useWorkScope`
   keeps. It reads again every 15 s while the page is visible, and reads the alerts as today.
   Check: with 60 open tasks the Lista shows 60 and says 60 (today it stops at 50), under either scope; the hook's two
   readings give the same items for a project under the same `revision`.
2. **One toolbar.** One row for the project (with "Todos os projetos" in the Lista), the scope (`ScopeSwitch`, for
   managers), the quick filters, the search and the saved views; under it the day in numbers (Abertas, Atrasadas,
   Paradas, the counts "Hoje no escritório" shows today, with its line saying whose they count) and the alerts. The
   quick filter and the search move from `TaskList` up to the page, so the Quadro can share them; the sorting and the
   saved views stay the Lista's.
   Check: the counts equal those of the office's side column for the same project and scope; an operator is not
   offered the scope, and a hand-written `scope=office` is still refused by the server.
3. **The Lista.** `TaskList` draws the filtered items it is given, as today, and the chosen task opens in the side
   panel, as today: `TaskReview`, or `TaskAssignCard` for a task the manager may not decide. `/panel/list` serves it;
   `/panel` keeps serving it until PU2, and keeps `?task=` and `?project=`, so every link that opens the Painel today
   still opens it.
   Check: `panel.test.tsx` passes with only its imports and the toolbar's queries changed; `/panel?task=12` opens task
   12 beside the Lista.
4. **One page, two layouts.** The Lista and the Quadro (PU1) are one page component that reads its layout from the
   path, so switching between them keeps the reading, the filters and the selected task without reading again.
   Check: a filter set in the Lista is still set after switching to the Quadro and back, and no second request is
   made.

### PU1. The Quadro

1. **A column per desk.** `panel/Board.tsx` draws one column per desk of `office.desks`, in its order. The column's
   head is the top half of today's desk card: the desk's name, its state (badge, icon and edge from `deskStates.ts`),
   its agent's face and name (`RobotFace`), and its counts (abertas, atrasadas, paradas), which follow the scope as
   the office's counts do. A last column, "Sem mesa",
   appears only when items fall outside every desk (`unplaced` > 0), so no task is lost from the board. Columns have
   one width (about 18 rem); the board scrolls sideways and each column scrolls on its own, its head kept in view. A
   column with no card says "Livre" (D-PU8).
   Check: the ofícios project shows six columns in `office.yaml`'s order; an item whose node no desk holds shows
   under "Sem mesa".
2. **The cards.** Each card is `QueueItem` (risk, simulation, title, the entry's subject and source, the due date, the
   person or "Na fila"), with the case's code and the "Aprovação" badge the Lista shows. In a column, the late first,
   then by due date. The toolbar's quick filter and search apply; a column whose cards are filtered says how many it
   shows of how many ("3 de 7").
   Under "Toda a equipe" a card the manager may not decide shows who holds it, as the Lista's row does.
   Check: with "Atrasadas" only late cards remain, and each column's "x de y" adds up to the Lista's count under the
   same filter and scope.
3. **Stalled runs.** A run stopped on a desk's node (`office.stalled`) is a card at the top of that column, red, with
   its number and why ("falhou" or "suspensa", the office's `panel.office.run.*` texts). For those who see the
   project's health (`seesHealth`), it links to the run's flow (`/flow?run={id}`) and to the health page.
   Check: a failed run shows on its desk's column with the desk in `failure`; a member without health access sees the
   card without the links.
4. **The task beside the board.** A card opens the same side panel as the Lista (D-PU6), with the same content:
   `TaskReview` to decide it, `TaskAssignCard` when the manager may only assign it. On a wide screen the board narrows
   and keeps scrolling; on a narrower one the panel covers its right side. The task is kept in the address
   (`/panel/board?task={id}`); deciding or assigning closes the panel and reads again.
   Check: deciding a Controladoria task moves the case's next task to Assistência at the next reading, with no reload;
   a project administrator with no operator grant sees the six columns filled under "Toda a equipe", assigns a card,
   and is not offered a decision.
5. **Keyboard and screen reader.** Each column is a `section` named by its head, holding a list of card buttons; Tab
   goes through the columns in the flow's order and the cards in each column's order; the board scrolls to the focused
   card (no smooth scrolling with reduced motion).
   Check: a test reaches each column by its name and each card by its role, in that order.
6. **One project.** The board needs the project's desks, so it does not offer "Todos os projetos". Coming from the Lista
   on all projects, it opens on the last project chosen, or the first.
   Check: switching from the Lista on all projects to the Quadro shows a project's columns and the project select
   names it.

### PU2. Painel and Escritório in the top bar, and the Cartões look removed

The areas and the removal go together, after the Quadro exists, so the desks are never left without a board.

1. **Two areas in the top bar.** `AreaNav` lists **Início · Painel · Escritório**. Each area's views are in the
   header's slot (`ViewToggle`), carrying `?project=` and `?task=`:
   - Painel: Quadro (`/panel/board`), Lista (`/panel/list`), Indicadores (`/indicators`, to every member, as MR2 built
     it). The Painel tab is current on these paths, on `/panel` and on a case (D-PU11), and opens the last of its
     views, kept in `andar42.painel.view`.
   - Escritório: Sala (`/office`), Rede (`/office/network`), Eventos (`/events`, as it is today, D-PU10). The
     Escritório tab is current on these paths and opens the last of its views, kept in `andar42.office.view` as today.

   The office's inner `LookSwitch` goes away and `andar42.office.look` is no longer read; the Rede gets its own path.
   The Escritório tab no longer forgets `/indicators`: that view now has its own area.
   Check: each of the six views opens from its area's switch with the project and the scope kept; switching between
   the views of one area leaves the switch, the project select and the scope where they were; each view is offered
   in one area only.
2. **The first view and scope (D-PU4, D-PU5).** The first time, `/panel` and the Painel tab open the Quadro for
   managers (`manages`) and the Lista for everyone else; then the layout last used, kept in `andar42.painel.layout`
   (and the tab, its last view, Indicadores included). Below
   768 px it is always the Lista. A manager with no scope kept yet starts on "Toda a equipe"; the scope stays one
   choice for every view, as `useWorkScope` keeps it.
   Check: a project administrator's first `/panel` is the Quadro with the team's work, an operator's the Lista with
   their own, a phone's the Lista; after choosing the Lista and "Minhas tarefas", a manager's next `/panel` is the
   Lista with their own tasks.
3. **The Cartões look removed.** `DeskCard`, `StationCards`, the cards branch of `OfficePage` and their texts in
   `panel.pt-BR.json` and `panel.en-US.json` go. Below 768 px, where the Sala is not offered (OR0), the Escritório's
   switch hides the Sala and `/office` opens the Rede instead of the cards, staying in its area. The stations stay in
   the two other places OR4 put them: the Sala and the "Equipe" dialog. `SideColumn` stays over the Sala and the Rede, folded as today: it is how those
   two views reach the day's numbers and the person's next tasks, and its "ver tudo no Painel" opens `/panel`.
   Check: no test or text refers to the cards look; a narrow screen's `/office` lands on the Rede; the room's own seat
   and the case page still open the Painel.
4. **The guides.** The platform guide's Painel page (`PANEL_GUIDE_PTBR_2026-12-21.md`) describes the Painel tab and
   its Quadro, Lista and Indicadores; the reference doc on the office's views
   (`OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md`) replaces the Painel / Escritório switch and the cards look with
   the two areas and their views; `docs/README.md`'s paragraph on this roadmap
   says it is built.
   Check: the translation check passes for both locales.

## 4. Decisions

All were decided by the product lead on 2026-12-22, D-PU2 revised the same day; D-PU4, D-PU6, D-PU8, D-PU9 and
D-PU11 by confirming the defaults recommended that day.

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-PU1 | Whether the Painel and the Cartões look become one screen. | Decided: one Painel with two layouts, Quadro and Lista; the Cartões look goes. | PU0 | Product (decided) |
| D-PU2 | How the views are switched. | Decided, then revised twice on 2026-12-22. **As built:** the top bar has five tabs, Início · Painel · Escritório · Rede · Eventos; only the Painel keeps a switch (Quadro · Lista · Indicadores), as its views draw the same work. The Escritório opens the room, so "Sala" is no longer a word of the interface (the tab, the Sala button and the "Ofícios · Escritório" label said "office" three times). Before that: two areas in the top bar, Painel (Quadro · Lista · Indicadores) and Escritório (Sala · Rede · Eventos), each with its views in the header's switch. First decided as one flat switch of six views; grouped instead by what each area is about, the work or the place, with no view in both, the nesting that confused before (the same tasks under Painel and under Escritório › Cartões) does not come back. | PU2 | Product (decided) |
| D-PU3 | The screen's name. | Decided: "Painel", the name of the project document and the commercial proposal; Quadro and Lista are its layouts. | PU0 | Product (decided) |
| D-PU4 | Which layout opens first. | Decided: By role on the first visit (managers, `manages`, the Quadro; everyone else the Lista), then the layout last used; the Lista below 768 px. A layout chosen from the data (for example the board when the tasks span two desks) was set aside: the screen would change shape from day to day. | PU2 | Product (decided) |
| D-PU5 | A manager's scope when none is kept yet. | Decided: "Toda a equipe" in every view, then the scope last used. MR0 built "Minhas tarefas" as everyone's first scope; on the board, a manager's first layout, their own scope is usually empty. The scope stays one choice for every view, as MR0 built it: a scope per layout would make the choice change under the person when they switch. | PU2 | Product (decided) |
| D-PU6 | Where the chosen task is decided. | Decided: The same side panel in both layouts, as the Lista has it today: beside the work on a wide screen, over its right side on a narrower one. | PU1 | Product (decided) |
| D-PU7 | Where "Indicadores" (MR2) goes. | Decided: a view of the Painel, beside the Quadro and the Lista, offered to every member as MR2 built it (the team's numbers for managers, "Meus números" for the others), at `/indicators`. It keeps its own period filter and exports. | PU2 | Product (decided) |
| D-PU8 | Whether a desk with no card keeps its column. | Decided: Yes, at the same width and marked "Livre": the board keeps the flow's shape, the same in the Sala and the Rede. Hiding empty columns can come later if operators ask. | PU1 | Product (decided) |
| D-PU9 | The paths. | Decided: `/panel/board` and `/panel/list` for the layouts, `/panel` for the one remembered; `/indicators` as MR2 built it (the e-mail summary links to it); `/office` for the Sala, `/office/network` for the Rede, `/events` as today. Every link to `/panel` and `/panel?task=` keeps working, the assistant's included; a link into the Rede (the access map's, for one) uses `/office/network`. | PU0, PU2 | Engineering (decided) |
| D-PU10 | Where "Eventos" goes. | Decided: it stays as it is, out of the Painel; since the second revision of D-PU2, a tab of its own beside the Escritório and the Rede. | PU2 | Product (decided) |
| D-PU11 | Which area a case page belongs to. | Decided: The Painel: a case is opened from a task, and its "back" already leads to `/panel`. | PU2 | Product (decided) |

## 5. Tests

Every phase is frontend only: no route, field or migration is added. The scope's server checks are MR0's tests and stay as they are.

- **Where.** The Painel's tests stay in `panel/panel.test.tsx`; the board's go in `panel/board.test.tsx`; the office's
  tests lose the cards look (PU2) and keep the Sala and the Rede.
- **What.** One test per behaviour named in a "Check" above, at the lowest layer that shows it: the column order, the
  "Sem mesa" column and the "x de y" counts against `Board` with a fixed office; the shared filters, the single reading
  and the default layout against the page with the reads mocked; the top bar's two areas and each area's views once.
- **How fast.** Under 100 ms a test, the reads mocked, no timers waited on (the 15 s refresh is faked), each test
  waiting for what the person would see (a column's name, a card's role) before acting.
- **While building.** `npx vitest run src/panel` and `npx tsc -b` in `frontend/`; the whole Vitest suite and the
  translation check run on the pull request.

## 6. Out of scope and risks

- **Out of scope.** Dragging cards between columns (§2); dragging a card onto a person to assign it; swimlanes by
  person or by carteira; limits on a column's work in progress; a board over several projects at once; the board on a
  phone. Each can be asked for later; none is needed to replace the cards.
- **Indicadores in the same header.** The Indicadores page has its own header (period, project with "Todos os
  projetos", exports). PU2 puts its switch, project select and scope where the Painel's are; its period and exports
  stay its own, at the end of the row, so switching to it adds controls without moving the shared ones.
- **Templates with many desks.** Ofícios has six desks; another template may have ten. The board scrolls sideways
  and the heads stay in view, but a template with many desks may want the columns grouped by station. Measure with
  the next template before designing for it.
- **Long columns under the team's scope.** "Toda a equipe" can put a few hundred cards in one column. Each column
  scrolls on its own and the projection stops at 500 items; if that is not enough, the answer is a narrower filter,
  not a faster board.
- **The habit of a Kanban.** People used to Trello will try to drag a card. The card's cursor stays a pointer, the
  board says in its help that the flow moves the cards, and the platform guide explains why.

## 7. Progress

**2026-12-22: PU0 to PU2 built**, frontend only, as planned: no route, field or migration was added. New files:
`usePainel.ts` (the one reading), `workFilter.ts` and `WorkFilters.tsx` (the shared quick filters and search),
`DayNumbers.tsx` (the three numbers, shared with the office's side column), `QueueItem.tsx` (the card, out of
`PanelPage.tsx`), `useWide.ts` (out of `OfficePage.tsx`) and `Board.tsx`. `getQueue` now follows the queue's pages.
The Cartões look, its texts and its arrival animation are gone; `andar42.office.look` is no longer read.

Tests: `panel/board.test.tsx` is new (10 tests, each under 0.25 s: the column order and "Sem mesa", the column's
head and order, the filter's "x de y" and the health link, the defaults by role and the remembered layout, the narrow
screen, one reading across a layout switch, the queue's paging, "Todos os projetos" in the Lista only, the task
beside the board). `panel.test.tsx`, `office.test.tsx` and `shell.test.tsx` were adapted (the manager's first scope,
the Painel tab on a case, the Rede at its own address, the area tabs and their remembered views). Checks run:
`npx tsc -b`, the whole Vitest suite (206 tests passing), and a production build.

### 7.1 Where the build departs from the plan

| Phase | Plan | Built | Why |
| --- | --- | --- | --- |
| PU0 | The alerts under the toolbar's row and the day's numbers. | Above the work's card, under the header, where the Painel had them. | The card holds the numbers, the filters and the work together; the alerts are about the person, not the work drawn. |
| PU0 | The saved views in the toolbar's row. | In the Lista's own row, with its sorting. | The plan already kept them the Lista's; the Quadro has no use for them. |
| PU1 | The side panel beside the board on a wide screen. | Beside the work from the 2xl breakpoint; below it, an overlay over the right side with "Fechar", in both layouts. | One behaviour for the Quadro and the Lista; the board needs its width more than the Lista does. |
| PU1 | `QueueItem` as it was. | It takes an `OfficeItem` and also shows the case's code, and "Aprovação" in place of the risk when the task is an approval. | The plan asked for the case's code and the badge on the board's cards; the Lista's side gets them too. |
| PU2 | The Indicadores' project select and scope where the Painel's are; its period and exports at the end of the row. | The project select moved into the header, beside the switch, in the Painel's style; the scope switch moved to the start of the Painel's group, so the project and the switch stay still across Quadro, Lista and Indicadores. The Indicadores page shows no scope switch, and its period and exports keep their own row under the header. | Its numbers are scoped by its own tabs (Visão geral, Equipe, Meus números), as MR2 built them; a scope switch there would change nothing. A second row adds controls without moving the shared ones. |
| PU2 | The area dialog of a station. | It keeps its own quick filters and search, apart from the Painel's. | It is a dialog over the Sala, not a view of the Painel. |

### 7.2 After the build: the Escritório's views as tabs

On 2026-12-22, looking at the built Rede, the product lead found "Escritório" and "Sala" redundant and moved the
Rede and the Eventos to the top bar (D-PU2, second revision):

- `AreaNav.tsx` lists Início · Painel · Escritório · Rede · Eventos. A tab's click takes the address's `?project=`
  along, and `?task=` between the Painel and the Escritório, so the task carried by the old switch (H15) still is.
  The Escritório tab is not offered below 768 px, where the room cannot be read; the Rede is the way in there.
  `andar42.office.view` is no longer read: each of those tabs is one page.
- `ViewToggle.tsx` keeps only the Painel's three views; the room's toolbar and the Eventos' header lose the switch.
  Then, at the product lead's request, the switch left the header's tab row (its slot in `AppHeader.tsx` is gone):
  each of the three pages draws it centred right under its title block, in the same place.
- The project's label over the room says only the project's name ("Ofícios", not "Ofícios · Escritório").
- The Rede had the room's line ("Cada mesa é uma etapa do trabalho...") under its toolbar; it has its own now
  (`panel.network.lead`). `panel.view.room` and `panel.office.lead` are gone.
- Tests: `shell.test.tsx` (the five tabs and which is current) and `office.test.tsx` (the Rede from its tab with the
  project kept, the task taken to the Escritório's tab, the narrow screen without the Escritório tab, no switch over
  the room).

### 7.3 Not checked

- **Nothing was looked at in a browser.** The checks are the tests and the type check; no screenshot was taken of the
  Quadro, of the switch between the Lista and the Quadro, or of the narrow screens. The product lead's rule that
  shared controls stay still across views needs that look before the pilot.
- **Templates with many desks** (§6) were not tried: only ofícios has an `office.yaml`.
