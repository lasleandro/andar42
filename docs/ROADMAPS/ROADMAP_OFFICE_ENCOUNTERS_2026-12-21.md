# Roadmap: Encounters in the Office Room

**Date:** 2026-12-21
**Status:** EN0 to EN3 built on 2026-12-21, with the departures listed in [Progress](#progress); EN4 not planned. The
defaults in §4 were built as written and can still be revisited; D-EN6 was answered on 2026-12-22 by D-MR2 of the
[office manager reports roadmap](ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md).
**Related:** [office room roadmap](ROADMAP_OFFICE_ROOM_2026-12-21.md) (OR2, the walk; OR5, presence),
[office events and assignment roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_EVENTS_AND_ASSIGNMENT_2026-12-21.md) (EV2 assignment, EV3 the
events API, EV4 the Eventos view), [panel guide](../PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md).
**Effort:** 5 to 6 weeks for one frontend engineer and part of a backend engineer. Indicative.

## Summary

The person walks their character in the office room with the arrows or a game controller (OR2). Next to a seat,
Enter opens that colleague's card. Passing by a colleague does nothing; the room has no way to talk to someone or
to see what they are working on.

**Objective.** When the person's character comes up to a colleague, person or agent, a small action menu opens over
that colleague's seat with three choices:

- **Nada:** close the menu and keep walking.
- **Deixar recado:** write a short message that waits for the colleague in Andar 42. Left for an agent, it waits at
  the agent's desk for the people of its station.
- **Ver o que está fazendo:** the colleague's work right now and today: open tasks, and what they or the agent did,
  only on the cases the reader can already see.

The menu works the same with the keyboard, a game controller, the mouse and a screen reader: walking up to a
colleague or clicking them opens it.

The rooms themselves become readable too: clicking a room's name (Controladoria, Redação…) opens a popup with that
area's open work as a table.

**What this is not.** It is not chat, not calls and not presence: the colleague does not need to be online, does not
see the visitor walking, and nothing is live. A message is a note left on a desk, read when the colleague comes in.
Presence stays OR5, undecided. A real chat, unified with the office's Google Chat, is EN4: wanted, described here, not
planned yet.

This roadmap:

- **EN0:** the action menu on approaching or clicking a seat, for keyboard, controller, mouse and screen reader
  (about 1 week).
- **EN1:** messages ("recados"): leave one, read one, for people and for agents' desks (about 2 weeks).
- **EN2:** "Ver o que está fazendo": a colleague's work and today's events, on the built events feed (about 1 week).
- **EN3:** the area's table: clicking a room's name opens its open work in a popup (about 1 week).
- **EN4:** a chat panel in Andar 42 that reads and writes the office's Google Chat (later, when decided; 3 to 5
  weeks).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| The walk | The arrows or a game controller (left stick or d-pad; A does what Enter does) move the person's character one tile at a time. `nearby()` says which step counter or seat the character stands next to, and a polite live region announces it. Seen only by the person; nothing goes to the server. | `avatars/PixelRoom.tsx`, `avatars/gamepad.ts`, `avatars/roomLayout.ts` |
| Next to a seat | Enter opens the seat's card: who, which station, what an agent does, "Mover para…" for the office's administrator. Next to one's own seat, Enter opens one's queue. Clicking a seat opens the same card. | `avatars/SeatCard.tsx`, `panel/OfficePage.tsx` |
| Talking to a colleague | Nothing in the product. Out of scope of the office room roadmap ("chat or calls in the room"). | |
| Alerts | Deadlines reach a person by Google Chat card or e-mail, with no case content, acknowledged in Andar 42. The only thing today that is addressed to one person. | `models/alerts.py`, `services/alerts.py`, `api/alerts.py` |
| What someone did and is doing | Built by the events roadmap: a task has an assignee (EV2); `GET /api/v1/office/{id}/events` filters by `member` and `agent`, within `visible_cases` (EV3); the Eventos view draws its rows (EV4). The audit trail stays the administrators' evidence. | `services/assignment.py`, `services/event_feed.py`, `panel/EventFeed.tsx`, [EV roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_EVENTS_AND_ASSIGNMENT_2026-12-21.md) |
| A room's name | A label (`h3`) over each station's room, with its member count; not clickable. | `avatars/PixelRoom.tsx` |
| An area's work | The Painel's task table (`TaskList`, with the **Com quem** column) lists only the tasks the reader may decide (`decidable_tasks`), so it cannot show another area's work. The step counters show counts only. | `panel/TaskList.tsx`, `services/projection.py` |

## 2. Principles

- **People and agents alike** (as in OR). The menu opens for both, with the same three choices. Where they differ,
  the menu says so honestly: a message to an agent is read by people, and the agent's work is its runs.
- **Never the only way.** Everything the menu offers is also reachable without walking: from the seat's card and,
  for messages, from the header. The menu is a shortcut for the person who walks, not a gate.
- **Nothing new to see.** "Ver o que está fazendo" shows nothing the reader could not already see in the Painel or
  in EV4's Eventos view: the same `visible_cases`, the same tenant, the same carteiras. It is a filter, not a new
  permission.
- **A message is the person's words, not an instruction.** A message never reaches an AI model and never changes
  what an agent does. What an agent does changes only with a published flow version (D-OR4).
- **Messages are personal data.** They are stored in the tenant's database under row-level security, are not copied
  into the audit trail, alerts, Chat cards or logs, and are read only by their recipients (D-EN4).
- **Walking stays light.** Passing by a colleague must not cost more than one key press (D-EN1).

## 3. Phases

### EN0. The action menu on approaching or clicking a seat

1. **When it opens.** The menu opens when a step of the walk ends next to a colleague's seat, person or agent
   (`nearby()` returns a seat that is not one's own), and when the person clicks a colleague's seat or presses Enter
   on it with Tab, without walking (step 4). It does not open for one's own seat (Enter still opens the queue, a click
   one's own card) nor for a step counter (it still opens its tasks).
2. **How it looks.** A small speech-bubble menu over the colleague's seat, in the room's bright style: the
   colleague's name and face (avatar or robot, with "agente de IA" or "automação" for an agent), then the three
   choices with Lucide icons (`X`, `MessageSquarePlus`, `Activity`), no emojis. It follows the seat when the view
   pans or zooms, as the name tags do. With reduced motion it appears without the pop.
3. **How it is used.** The menu takes the arrows while open (D-EN1):
   - up and down, on the keys, the stick or the d-pad, move between the choices; "Nada" is chosen when it opens;
   - Enter or the controller's A button does the chosen thing;
   - Escape, the controller's B button (the right one) or "Nada" close it, and the walk goes on;
   - once closed, it does not open again for that seat until the character has left the seat's neighbourhood, so
     walking past a row of desks costs one press per colleague, not a trap per step.
4. **The mouse.** Clicking a colleague's seat opens the same menu over that seat, instead of the seat's card, so
   walking and clicking lead to the same place. The card is still one choice away ("Ver o que está fazendo" opens
   it), with "Mover para…" for the office's administrator. Dragging a person to another station (OR3) is unchanged:
   a press that becomes a drag opens no menu, as it opens no card today. A click elsewhere on the floor closes the
   menu.
5. **Screen readers.** The menu is the platform's menu component (`ui/dropdown-menu`, Radix) anchored at the seat:
   focus moves into it when it opens and back where it came from when it closes (the room after a walk, the seat's
   button after a click); it is announced as "Perto de Bia. Ações: Nada, Deixar recado, Ver o que está fazendo."
6. **Until EN1 and EN2.** The menu ships with "Nada" and "Ver o que está fazendo"; the latter opens the seat's card
   as Enter does today. "Deixar recado" appears with EN1. EN2 fills the card's activity section.
7. **Frontend only.** `readPad` (`avatars/gamepad.ts`) also reports the B button; `PixelRoom` holds the menu's state
   (open for which seat, opened by walking or by a click, closed for which seat until left). No request to the
   server.

**Done when:** Vitest shows the menu opening on arrival next to a person and next to an agent and not next to one's
own seat or a counter; up, down, Enter and Escape with the keys and with a stubbed controller; no reopening until the
character leaves; a click on a seat opening the menu over it, and a drag opening none; focus moving in and back to
the room or to the seat; `npx tsc -b` and
the translation check pass; the [panel guide](../PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md) explains the menu.

### EN1. Messages ("recados")

1. **The table.** `office_messages` (`models/messages.py`), one row per message:
   - `tenant_id`, `project_id`, `sender_user_id`, `created_at`;
   - the recipient, exactly one of `recipient_user_id` (a person) or `recipient_desk` (an agent's desk key in the
     project), held by a check constraint;
   - `body`, plain text, 1 to 1000 characters;
   - `read_at` for a person's message; `seen_at` and `seen_by_user_id` for a desk's message, which one person of
     the station marks as seen for all (D-EN2).

   Row-level security by tenant, as every tenant table. No case link and no attachment: a case code typed in the text
   stays text.
2. **The API.**
   - `POST /api/v1/office/{project_id}/messages`, body `{"to": {"user_id": 7} | {"desk": "triagem"}, "body": "…"}`.
     The sender must see the office (`office.view`); a person recipient must sit at one of the project's stations,
     a desk must have an agent in the project. `member_write` (CSRF and the members' rate limit) and an idempotency
     key, so a double press sends one message. 201.
   - `GET /api/v1/messages`: the reader's messages, newest first, cursor paging (`before`, `limit` up to 100),
     `unread` filter. A person reads those addressed to them and those left at the desks of the stations where they
     sit. Each row carries the sender's name and avatar, the project, the agent's name for a desk message.
   - `POST /api/v1/messages/{id}/read`: marks one as read (or seen, for a desk). 204. Another person's message is the
     same 404 as a missing one.

   Errors through `error_codes.py`; Pydantic models for every body.
3. **The trail.** A new audit family and resource type, `message` (a code review decision, per `services/audit.py`):
   `message.sent` and `message.read`, with the recipient (user id or desk) and the length. Never the body, in the
   trail or in any log.
4. **Leaving one in the room.** "Deixar recado" in the menu (EN0) and in the seat's card opens a dialog
   (`ui/PlatformDialog`): to whom, a text box with a counter, "Enviar". For an agent the dialog says who will read it:
   "O recado fica na mesa do Triador para as pessoas de Recepção." After sending, a toast confirms and the walk goes
   on.
5. **Reading them.** An envelope (`Mail`) in the global header with the unread count, refreshed every 15 seconds
   while the page is visible (the Painel's `REFRESH_MS`), announced politely when it grows. It opens "Recados": each
   with the sender's face, the time ("há 5 min", exact on hover), the project and the text, "Marcar como lido" and
   "Responder" (a message back to the sender, the same endpoint). In the room, the person's own seat and an agent's
   desk with unread messages show a small envelope over them, seen only by those who would read them.
6. **Text is text.** The body is shown as plain text (React escapes it): no Markdown, no links, no HTML.

**Done when:** pytest shows a message sent, listed, read, across two tenants (isolated), to a person outside the
project (refused), to a desk without an agent (refused), sent twice with one idempotency key (one row), with an
unread count right after a read; the trail holds `message.sent` and `message.read` without the body; Vitest covers the
dialog, the header's count, the "Recados" list and reply; the translation check passes; the panel guide gains a
"Recados" section.

### EN2. "Ver o que está fazendo"

1. **Where it shows.** A new "Atividade" section in the seat's card, which "Ver o que está fazendo" opens (EN0). The
   card keeps what it has (station, what an agent does, "Mover para…").
2. **For a person.**
   - **Agora:** the open tasks assigned to them (EV2), with the task type, the case's code and the age, only on the
     cases the reader can see. Tasks on cases the reader cannot see are not counted, so a count never reveals them.
   - **Hoje:** their events of today, newest first, at most 20, read from `GET /api/v1/office/{id}/events?member=…`
     (EV3) and drawn with EV4's rows ("Ana Julia aprovou a continuidade · PROC-0012 · há 10 min").
   - **"Ver tudo no Eventos"**, which opens `/events` with the member filter (EV4 keeps filters in the URL).
3. **For an agent.**
   - **Agora:** the runs at its steps, as the step counters already count them: working, waiting, stopped with a
     problem, with the case codes the reader can see.
   - **Hoje:** its events of today from the same route with `agent=…` ("O Triador não encontrou vínculo e encaminhou
     para Conflitos").
   - **"Ver tudo no Eventos"**, with the agent filter.
4. **No new rule.** The section reads the built events route (`services/event_feed.py`) and draws its rows with
   `panel/EventFeed.tsx`; visibility is EV3's (D-EV5). The only backend work is the count of a member's open assigned
   tasks on the cases the reader sees, if the stations route does not return it yet.
5. **States.** Loading, nothing today ("Nada hoje até agora"), refused, failed, each with its message.

**Done when:** Vitest covers the section for a person and for an agent, the empty and failed states and the link to
Eventos with its filter; a test at the API shows a reader with a carteira restriction seeing neither the events nor
the task count of a case outside their carteira; the panel guide's "Recados" and menu sections mention it.

### EN3. The area's table: clicking a room's name

1. **The name becomes a button.** The label over each station's room (Controladoria · 3) becomes a button, reachable
   with Tab, in the same pill as today, with a hover and focus ring. It stays a heading for screen readers (a button
   inside the `h3`).
2. **The popup.** A large dialog (`ui/PlatformDialog`) over the room, titled with the area's name, with the room
   still visible around it. On top, a strip with the area's counts: open, late, due today, without an assignee. Below,
   the area's open work as a table (D-EN7):
   - columns: case (code, as a link), task, **Com quem** (the assignee's face and name, or "Na fila"), deadline,
     age;
   - sorted by deadline, the late ones first and marked, as in the Painel;
   - sortable and searchable as the Painel's table: it reuses `panel/TaskList.tsx`'s columns and its TanStack table,
     not a second table component;
   - paged, at most 100 rows a page.
3. **What a row opens.** The case's code opens the case page. The task opens the task view: to decide, if the reader
   may decide it, otherwise read-only (as EV2 already shows a task the reader cannot decide).
4. **The backend.** `GET /api/v1/office/{project_id}/stations/{key}/tasks`: the open tasks whose function is one of
   the station's roles, newest deadline last, cursor paging. The Painel's queue cannot serve it, as it lists only the
   tasks the reader may decide. Visibility from the session, as the events feed's:
   - a task on a case: listed when the case is in `visible_cases`;
   - a task before any case (triage): listed for the office's administrator and members with a project-wide grant.

   An unknown station is a 404 with the project's error code, the same as another tenant's project. The route joins
   `office.view` in `ACCESS_ACTIONS`. A read: no trail event.
5. **Agents' work too.** Below the table, a short line per agent of the area: its runs working, waiting and stopped,
   linking to its seat's "Ver o que está fazendo" (EN2), so the area's table shows people and agents alike.
6. **States.** Loading, nothing open ("Nada em aberto em Controladoria"), refused, failed. Escape or the close
   button returns focus to the room's name.

**Done when:** pytest shows the route's rows across two tenants, two carteiras and a triage task (seen only with a
project-wide grant), the page cap, the 404 on an unknown station; Vitest covers the name as a button, the popup's
counts, the table's rows and sorting, a row opening the case and the task, the empty and failed states and focus
returning to the name; the panel guide explains the popup.

### EN4. A chat unified with Google Chat (later, when decided)

The office already talks in Google Chat. The product lead wants one chat, not a second one inside Andar 42 (option
chosen on 2026-12-21, not planned yet: D-EN9). Google Chat cannot be embedded: it answers with
`X-Frame-Options: SAMEORIGIN` (checked 2026-12-21), so a browser refuses to show it inside another site. Instead,
Andar 42 draws its own chat panel and reads and writes the person's Google Chat conversations through the Chat API,
acting as the person. A message lives in Google Chat; Andar 42 only shows it and sends it.

1. **A spike first (about 3 days).** Before any build, confirm with Google's documentation and a test Workspace:
   - the user-authorisation scopes to find or open a direct conversation with a colleague, list its messages and
     send one;
   - whether those scopes need Google's verification for an app used only inside the customer's domain, and whether
     the customer's Workspace administrator must allow them;
   - the Workspace Events API: a subscription to new messages in a conversation, delivered to Pub/Sub; its expiry,
     its renewal and its quotas;
   - whether the API gives each person's read state, for an unread count.

   Exit: a short written note with the answers and the estimate revised, and a test conversation read and written
   from a development machine. If a needed scope is out of reach, EN4 stops there and EN1 stays the messaging.
2. **Turned on per office.** The office's administrator turns the chat on in Settings, beside the other connectors;
   it is off by default. Only for offices on Google Workspace.
3. **The person's consent.** Chatting as the person needs their consent to the new scopes, asked the first time they
   open the chat (incremental authorisation), not at sign-in. The refresh token is kept as the connections' secrets
   are (`services/connector_secrets.py`), never in logs, and the person revokes it from their profile. Someone who
   declines keeps EN1's messages.
4. **The panel.** "Conversar" replaces "Deixar recado" in the menu (EN0) and the seat's card for a colleague who also
   uses the chat. It opens a side panel over the room: the conversation with that colleague, history paged from
   Google Chat, a box to send. The header's envelope lists the person's conversations, with unread counts if the spike
   finds the read state. Text is shown as plain text, as in EN1.
5. **New messages.** A subscription per open conversation delivers new messages to Pub/Sub; they reach Andar 42
   through the existing push endpoint and channel registry (`services/pubsub_push.py`, `services/channels.py`):
   registered, renewed before expiry, anything unknown quarantined. The open panel asks for news every few seconds
   while visible; push to the browser (WebSocket, server-sent events) stays OR5's question.
6. **Nothing kept in Andar 42.** No message text in the database, the trail or the logs: it is read from Google Chat
   when shown and held only in the browser's memory. Sending through Andar 42 is recorded in the trail as
   `message.sent_to_chat`, with the conversation's id and the recipient, never the text.
7. **Agents.** Agents have no Google Chat identity, so "Deixar recado" stays for them (EN1's note at the agent's
   desk).
8. **EN1 after EN4.** Messages between people move to the chat for those who use it; their unread messages stay
   readable until read (D-EN10).

**Done when:** pytest covers the consent and its revocation, a send recorded without its text, a push from an unknown
subscription quarantined, a subscription renewed before expiry and the office's switch off refusing every chat
route; Vitest covers the panel, the consent prompt, a declined consent falling back to messages, and the menu showing
"Conversar" or "Deixar recado"; the [crypto inventory](../CRYPTO_INVENTORY_2026-12-21.md) lists the new token; the
panel guide explains the chat and what Andar 42 keeps.

## Progress

Built on 2026-12-21, EN0 to EN3. Where the build departs from the text above, it says so.

- **EN0.** `avatars/EncounterMenu.tsx`, opened by `PixelRoom` on arrival next to a colleague, on Enter next to them
  and on a click on their seat; one's own seat still opens its card. D-EN1's default: the balloon holds the arrows,
  "Nada" is chosen, and it does not reopen for that seat until the walker leaves it. `readPad` reports the B button
  (`avatars/gamepad.ts`). At the product lead's request, the balloon also shows **Conversar no Google Chat** to people,
  disabled and marked "Em breve", as the place EN4 will fill; agents do not get it.
- **EN1.** `models/messages.py` (`office_messages`, row-level security; migration `d4f6a8c0e2b4`),
  `services/messages.py`, `api/messages.py`, the `message` audit family (`message.sent`, `message.read`, never the
  text). Departure: one `read_at` and `read_by_user_id` for both kinds of message instead of `seen_at` and
  `seen_by_user_id` for desks. `GET /api/v1/messages` answers the unread count with the page. Frontend: the inbox for
  the whole page (`inbox/InboxContext.tsx`, read every 15 seconds while visible), the header's envelope and the
  **Recados** list (`inbox/InboxButton.tsx`), one dialog to leave a message or reply (`inbox/MessageDialog.tsx`), and
  an envelope over one's own seat and over an agent's seat when unread messages wait there.
- **EN2.** `avatars/SeatActivity.tsx` at the end of the seat's card. Departure: a person's **Agora** is the station's
  open work (EN3's route) with that person, so no count of its own was added; an agent's is its step's counts from the
  office data. **Hoje** reads the events route with `member` or `agent` since midnight and draws EV4's rows.
- **EN3.** `GET /api/v1/office/{project_id}/stations/{key}/tasks` (`services/station_work.py`), in `office.view`.
  Departures: offset paging (`offset`, `next`), as the Painel's queue, instead of a cursor; visibility is the runs'
  (`visible_runs`), which gives D-EN8: a carteira grant sees its carteira's runs only, so triage only with a
  project-wide grant. The counts are open, late, due soon (the Painel's risk) and in the queue, not "due today". The
  popup (`panel/StationWorkDialog.tsx`) reuses the Painel's whole table (`TaskList`), quick filters included. A task
  chosen in it opens to decide when it is in the reader's queue, otherwise its case, otherwise its desk. The
  projection's row building is now `projection.task_items`, shared by the queue and the area's table.

Tests: `tests/test_messages.py`, `tests/test_station_work.py`; Vitest in `panel/office.test.tsx` (the balloon by walk,
click and controller; leaving, counting, reading and answering messages; what a person and an agent are doing; the
area's table) and `avatars/gamepad.test.ts`.

## 4. Decisions

The defaults below were recommended on 2026-12-21. Each is confirmed or changed before the phase that needs it.

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-EN1 | How the menu treats the walk. | It opens on arrival next to a colleague and holds the arrows until closed, with "Nada" chosen, so one press (Enter, A, Escape or B) walks on; it does not reopen for that seat until the character leaves. The alternative: a passive bubble ("Enter: ações") that takes no keys until Enter is pressed; lighter when passing by, one more press when stopping. | EN0 | Product |
| D-EN2 | Who reads a message left for an agent. | The people of the agent's station, and the office's administrator. One of them marks it as seen for all. The alternative, not offering messages to agents, breaks "people and agents alike". A message never reaches the agent itself (§2). | EN1 | Product with the office |
| D-EN3 | Whether a message also goes out by Google Chat or e-mail. | No: only in Andar 42, with the header's count. Alerts carry no case content by rule, and a message is free text that may name a case or a client. A later "você tem recados" notice without the text is possible. | EN1 | Product, legal |
| D-EN4 | Whether anyone but the recipients can read a message. | No one, the office's administrator included: the trail records that a message was sent, to whom and when, never what it said. A legal hold or an investigation is answered from the database by the platform team, recorded, at the office's written request. | EN1 | Product, legal |
| D-EN5 | How long messages are kept. | Until the LGPD retention policy sets a rule for messages, as D-EV11 does for events. Proposal for that policy: deleted 180 days after being read. | EN1 | Product, legal |
| D-EN6 | Whether a colleague's "Hoje" is visible to everyone who sees the office. | Yes, within EV3's visibility: it is the Eventos feed filtered by one person, which EV4 already allows. Because a per-person view reads as monitoring, confirm it with the office's partners together with D-EV5, before EN2 ships. **Answered 2026-12-22 by D-MR2** ([office manager reports roadmap](ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md)): the product lead put per-person views in scope, so the default stands. A colleague's "Hoje" shows their activity within EV3's visibility; D-MR2's rule that colleagues do not see each other's numbers concerns the indicators, not this view. | EN2 | Product lead |
| D-EN7 | What the area's popup shows (EN3). | The area's open work: its tasks with case, task, **Com quem**, deadline and age, plus a line per agent. The alternative is a table of the area's people and agents with their load (open, late, done today); it can be a second tab later if the office asks. | EN3 | Product |
| D-EN8 | Whether the area's table shows the tasks of cases the reader does not see. | No: the rows and the counts are both limited to `visible_cases`, so a carteira-restricted member sees fewer rows than the administrator. Showing only a count of the hidden ones would reveal that they exist. | EN3 | Product with the office |
| D-EN9 | Whether and when to build the unified chat (EN4). | Chosen as the direction on 2026-12-21, not planned. Plan it after EN1 has run in the pilot and the office's Workspace administrator agrees to the scopes; the spike (EN4 step 1) comes first. | EN4 | Product with the office |
| D-EN10 | What happens to messages between people once the chat is on. | They stop for people who use the chat ("Conversar" replaces "Deixar recado"); unread ones stay readable; notes at agents' desks go on. The alternative, keeping both, gives two places to look. | EN4 | Product |

## 5. Out of scope and risks

- **Out of scope.**
  - Chat inside EN0 to EN3: it is EN4, later. Calls, typing indicators, and presence (OR5).
  - Editing or deleting a sent message; attachments; a case link inside a message; messages to a whole station.
  - Messages that instruct an agent, and any AI reading of messages.
  - A "sent" box for the sender: the reply arrives in "Recados".
  - Blocking a sender. The office's administrator handles misuse.
  - Acting on the area's table (assigning, deciding in the popup): rows open the task and the case, where those
    actions already are.
- **A menu in the way.** A menu that opens at every desk makes the walk tiring. D-EN1's single press and the
  no-reopen rule are the mitigation; test it on the ofícios room with the product lead, walking the whole hall, before
  EN0 ships. If it still feels heavy, switch to the passive bubble.
- **Messages as a side channel for case content.** People will write case details in messages, out of the case's
  record and its access rules. The recipient is a colleague in the same project, which limits it, and the guide says
  that what belongs to a case is written in the case. The text never leaves Andar 42 (D-EN3).
- **A message read late.** Without Chat or e-mail, a message waits until the recipient opens Andar 42. Messages are
  not for anything urgent: the guide says so, and urgent work goes through tasks and alerts.
- **Activity as surveillance.** "Ver o que está fazendo" shows a person's day to colleagues. It shows nothing the
  Eventos view would not, but in one place, about one person. D-EN6 was answered by the product lead on 2026-12-22
  (D-MR2 of the office manager reports roadmap).
- **A count that leaks.** A colleague's task count must count only cases the reader sees (EN2 step 2); a test at the
  API holds it.
- **A menu instead of the card.** Clicking a seat used to open its card; now it opens the menu (EN0 step 4), one
  more click for the administrator who moves people. The guide says where "Mover para…" went; if it slows the
  administrator down, the menu gains "Mover para…" for them.
- **A large table in a popup.** An area with hundreds of open tasks is a page, not a popup. The popup pages at 100 and
  links to the Painel for everything the reader decides; if offices outgrow it, the area gets its own page.
- **The chat depends on Google.** EN4 relies on the Chat API, Workspace events and scopes that the customer's
  Workspace administrator controls; a change on Google's side can break the chat. The spike decides whether to go
  ahead, and EN1 remains as the fallback for everyone who has not connected the chat.
- **Case content in Google Chat.** With EN4, what people write lives in the office's Google Workspace, under its own
  retention and access policies, as their Chat conversations already do. Andar 42 stores none of it (EN4 step 6);
  the guide says so.
