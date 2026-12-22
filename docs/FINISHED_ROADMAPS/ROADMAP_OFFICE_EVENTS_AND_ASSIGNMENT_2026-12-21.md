# Roadmap: Office Events and Task Assignment

**Date:** 2026-12-21
**Status:** Finished on 2026-12-21 (see [Progress](#progress)). Defaults in §4 discussed with the product lead on
2026-12-21: a dedicated events table, an event vocabulary (not a graph ontology), every decision attached to a person.
The other defaults were built as written and can still be revisited with the office.
**Related:** [founder-customer roadmap](../ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md) (FC2 trail, FC3 flow layer,
FC6 office), [office room roadmap](../ROADMAPS/ROADMAP_OFFICE_ROOM_2026-12-21.md) (stations, agents seated like people),
[flow layer reference](../FLOW_LAYER_2026-12-21.md), project document v2.0 §p27 (trail and the Kirya ontology).
**Effort:** 7 to 9 weeks for one backend and one frontend engineer, EV6 included. Indicative.

## Summary

The office shows the work as it is now: desks, queues, open tasks. It does not show what has happened. The only
record of what happened is the audit trail, which is evidence for compliance: it lists codes such as `task.decided`
and `entry.linked`, only the office's administrators read it, and it has no place for an agent as the one who acted.

**Objective.** A new **Eventos** view in the office tells the operation's story in the office's own words, for
everyone who works there and only about the cases they can see:

- "E-mail de xyz@email.com chegou"
- "O Triador não encontrou vínculo e encaminhou para Conflitos · Ana Julia"
- "Ana Julia aprovou a continuidade"
- "O Redator escreveu a minuta da petição"

Behind it is a **contract for operational events**. The platform owns a small closed set of verbs, objects and kinds
of actor, and each template adds its own nouns and decision phrases. A second business gets its feed from its flow
definition and its vocabulary, without new platform code.

**Every decision is attached to a person.** Today a task belongs to a function (a department, such as Conflitos)
and anyone holding it may decide. This roadmap adds the person: a task is assigned to a function *and* to a member.
The member is chosen by continuity with the case, taken from the queue, or set by a manager. Automatic distribution
follows in a later phase.

This roadmap:

- **EV0:** the event contract: vocabulary, table, the one writer (about 1 week).
- **EV1:** the writers: flow runtime, intake, alerts, with a coverage check against the audit trail (about 1.5 weeks).
- **EV2:** task assignment: department and person, continuity, take, reassign (about 2 weeks).
- **EV3:** the read API: sentences resolved at read time, filters, cursor, visibility (about 1 week).
- **EV4:** the Eventos view in the office (about 1.5 weeks).
- **EV5:** the case page's history reads the same events (about 0.5 week).
- **EV6:** automatic distribution of tasks among a department's members (about 1 week, after D-EV7).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| Audit trail | Append-only, one row per state change in the same transaction, closed `family.verb` vocabulary (about 50 actions), `case_id` and `cause` (`run:42`, `entry:7`). Read in Settings by the office's administrators, setup and work families apart. A row without a person reads as "system". | `models/platform.py` (`AuditEvent`), `services/audit.py`, `admin/TrailPanel.tsx` |
| Case history | The case page's "trail" tab lists the audit rows of the case, its entries and its runs, with the raw action code and the actor's e-mail. | `services/panel.py` (`_timeline`), `panel/CasePage.tsx` |
| Arrivals | An entry (a message, a released spreadsheet row) is stored and starts a run. No event says that it arrived. | `intake_worker.py`, `models/cases.py` (`Entry`) |
| Agents | One per desk in `office.yaml` (Triador, Cadastrador, Arquivista, Leitor, Redator, Mensageiro). Their work is the flow's `connector.call` nodes; the trail records it as the run's, with no actor. | `office.yaml`, `services/flow_runtime.py` |
| Tasks | `FlowTask.role` names a function; anyone whose grant covers the project and carteira may decide; `decided_by` records who did. No assignee. | `models/flows.py`, `services/flow_tasks.py` |
| Decision labels | Platform-wide (`panel.decision.cleared` = "Sem conflito"), the same for every template. | `i18n/panel.*.json` |
| Capabilities | Declare connection, inputs, outputs, `protected`, `reads`. Nothing says what a capability does in words. | `flows/catalog.py`, `flows/registry.py` |
| Office area | Two views, the room (`/office`) and the Painel (`/panel`); the header's Escritório tab opens the last one used. | `AreaNav.tsx`, `App.tsx` |
| Kirya | The ontology describes things (8 kinds, 5 verbs); the activity trail describes what happened, with sentences built at read time from an entity registry and a verb registry (`activity_narrative.py`). Project document §p27: business events stay local until Kirya's trail contract is extended. | `kirya_core/backend/app/services/` |

## 2. Principles

- **An event vocabulary, not a graph ontology.** What Andar 42 needs now is the record of what happened, not a graph
  of what exists. Andar 42 takes one idea from Kirya's ontology: a closed core that the platform owns, with
  extensions declared underneath and checked before anything is written. Publishing Andar 42's objects to Kirya's
  ontology (§p27) is a separate, later piece of work.
- **Verbs belong to the platform, words to the template.** The platform defines a small set of generic verbs
  (`received`, `routed`, `decided`, `stored`, `produced` and the rest). A verb says what kind of operation happened,
  not which tool did it, and every business uses the same set. Filters, metrics and a later export to Kirya read the
  verb. The template supplies the words: what is received ("ofício"), how a step reads ("arquivou o ofício na pasta
  do caso" for `stored`), and what a decision means ("aprovou a continuidade"). A template cannot add a verb. A new
  verb is a code-review decision, as a new audit family is today.
- **Two records, two purposes.** The audit trail stays the evidence for compliance: every state change, every
  family, administrators only. The events record the operation for the people doing the work, and they include what
  is not a person's state change, such as an arrival or an agent's verdict. Neither replaces the other. Where one
  change produces both, they are written in the same transaction.
- **Written in the same transaction, never updated.** An event commits or rolls back with the change it describes.
  The table is append-only, as the audit table is.
- **Sentences are built when read, never stored.** An event stores ids and keys. Names, terms and sentences are
  resolved at read time and in the reader's language (pt-BR, en-US). A renamed member does not rewrite history, a
  changed term applies to past events, and a removed member reads as "membro removido", not as a gap (Kirya trail
  rule 4.10).
- **References, not personal data.** An event never copies an e-mail address, a party's name or a document's
  content. It points to the entry, the case, the document, and the reader resolves them under their own access.
  Anonymizing or deleting the entry under LGPD therefore removes that data from every event that points to it.
- **Seen only where the case is seen.** A reader sees an event only if they may see its case (`visible_cases`), or,
  for an event before any case exists, its project under the rule of D-EV5. A hidden event is indistinguishable from
  a missing one.
- **Agents act under their own name; people decide.** An agent is the actor of what its desk did. A decision on a
  task is always a person's: the decision names the person, and the task names a person from the moment it is
  assigned. No person is invented for an automatic step.

## 3. Phases

### EV0. The event contract

1. **The core vocabulary** (`services/office_events.py`), closed, in code:

   | Part | Initial values | Notes |
   | --- | --- | --- |
   | Actor kind | `member`, `agent`, `external`, `system` | `member` carries the user id, `agent` the desk key, `external` points to what it came from (`entry:7`, whose sender is resolved at read time), `system` carries nothing. |
   | Verb | Arrival and routing: `received`, `proposed`, `routed`, `assigned`, `taken`, `reassigned`. People: `decided`, `updated`. The work item: `created`, `opened`, `linked`, `closed`, `reopened`, `cancelled`. The agents' work: `extracted`, `produced`, `validated`, `stored`, `recorded`. Outside: `requested`, `sent`, `confirmed`, `executed`, `scheduled`. Time and attention: `expired`, `escalated`. Runs: `paused`, `resumed`, `completed`, `failed`. | Generic: a verb names the kind of operation, never the tool. The set covers the ofícios flow plus what step 5's paper check needed. `closed`, `reopened`, `requested`, `executed` and `scheduled` are unused by ofícios today and are kept so the contract does not change at the second customer. A new verb is a code-review decision. |
   | Object type | `entry`, `case`, `task`, `document`, `message`, `deadline`, `alert`, `run` | What the event is about, with its id. |
   | Outcome | a decision key, or a call's result (`ok`, `unknown`, `denied`) | Its label comes from the template, falling back to the platform's. |

2. **The table** `office_events`, append-only, with a migration. Columns:
   - **Scope:** `tenant_id`, `project_id`, `carteira_id`, `case_id`, `entry_id`, `run_id`, `task_id`, `node`.
   - **Actor:** `actor_kind`, `actor_user_id`, `actor_ref`.
   - **What happened:** `verb`, `object_type`, `object_id`, `term_key`, `outcome`.
   - **Where it went:** `to_role` and `to_user_id`, for routing and assignment.
   - **Rest:** `details` (small, the audit trail's forbidden keys refused at any depth), `cause`, `audit_event_id` (the audit row of the same change, when there is one), `occurred_at`.

   Check constraints keep the vocabulary closed and the actor consistent (a `member` has a user id, an `agent` a
   desk key). Indexes:
   - `(tenant_id, project_id, occurred_at, id)` for the feed;
   - `(tenant_id, case_id, occurred_at)` for a case;
   - `(tenant_id, case_id, to_role)` for continuity (EV2).

   The desk is not stored: it is the node's desk in the template, resolved at read time, so renaming or regrouping
   desks applies to past events.
3. **The template's vocabulary** (`templates/<key>/vocabulary.yaml`, D-EV2), keyed by the flow's node names:
   - `terms`: the business nouns, in pt-BR and en-US (`minuta_peticao: {pt-BR: "minuta da petição", en-US: "petition draft"}`).
   - `nodes`: the term of what each node acts on, and optionally the phrase that shows its verb in the office's
     words (`file: {term: oficio, phrase: {pt-BR: "arquivou o ofício na pasta do caso"}}`). The event stores the
     generic verb; the phrase only changes how it reads. A node without a phrase reads with the platform's sentence
     for its verb (`panel.events.stored`: "guardou {term}").
   - `decisions`: the phrase of a task's decision (`conflict.cleared: {pt-BR: "aprovou a continuidade"}`). A missing
     phrase falls back to the platform's label (`panel.decision.cleared`).

   The flow definition does not change, so a wording change needs no new flow version. When a flow is published, the
   validator refuses a vocabulary that names a node the flow does not have, so the two cannot drift apart unnoticed.
4. **The one writer**, `record_office_event(db, *, ...)`. It adds the row to the caller's session, so the caller's
   commit writes it together with the change. It refuses, as a programming error (`OfficeEventConventionError`,
   never shown to a client):
   - an unknown verb, object type or actor kind;
   - an inconsistent actor;
   - a term the project's template does not declare;
   - a forbidden key in `details`.

   The forbidden keys are reused from `services/audit.py`.

5. **A check on paper against other businesses.** Before the vocabulary is frozen, map at least one workflow outside
   legal onto it, without adding a verb: accounts payable (an invoice arrives, is matched to an order, approved,
   paid in the ERP) or customer support (a ticket arrives, is answered, closed, reopened). Every step must be
   expressible as a generic verb, an object type and the template's words. A step that is not shows a verb missing
   from the core, decided in review. The mapping goes into an appendix of this roadmap.

**Done when:** unit tests show each refusal; an event and the change it records commit and roll back together;
the ofícios template's `vocabulary.yaml` passes the publish check, and a vocabulary that names a missing node fails it;
the paper mapping of step 5 is in the appendix and needed no verb outside the core.

### EV1. The writers

The flow runtime is the main writer. It is generic, so any flow of any template produces its events without code of
its own.

1. **Capabilities say what they do.** `Capability` (`flows/catalog.py`) gains `verb` and `object`, both required.
   The capability gives the generic verb; the ofícios template's `vocabulary.yaml` gives the phrase (EV0 step 3).
   The registered capabilities:

   | Capability | Verb | Object | Phrase in the ofícios template |
   | --- | --- | --- | --- |
   | `entry.propose_link` | `proposed` | `case` | procurou o caso do ofício |
   | `case.reserve` | `created` | `case` | reservou o código do caso |
   | `entry.attach` | `linked` | `entry` | vinculou o ofício ao caso |
   | `case.open` | `opened` | `case` | abriu o caso |
   | `entry.block` | `cancelled` | `entry` | bloqueou a entrada por conflito |
   | `entry.discard` | `cancelled` | `entry` | descartou a entrada |
   | `drive.file_case` | `stored` | `document` | arquivou o ofício na pasta do caso |
   | `sheet.register_case` | `recorded` | `case` | registrou o caso na planilha |
   | `case.extract` | `extracted` | `document` | leu o ofício |
   | `deadline.suggest` | `proposed` | `deadline` | sugeriu os prazos |
   | `deadline.activate` | `updated` | `deadline` | ativou os prazos |
   | `alert.urgent` | `escalated` | `alert` | marcou o caso como urgente |
   | `draft.prepare` | `created` | `document` | preparou a minuta |
   | `draft.write` | `produced` | `document` | escreveu a minuta da petição |
   | `draft.check` | `validated` | `document` | conferiu a minuta |
   | `mail.send_approved` | `sent` | `message` | enviou a resposta aprovada |
   | `mail.confirm_sent` | `confirmed` | `message` | confirmou o envio |
   | `mail.record_manual` | `recorded` | `message` | registrou o envio feito fora da plataforma |
   | `followup.create` | `created` | `case` | criou as providências de acompanhamento |

   A test fails when a registered capability declares no verb, so a new connector cannot skip the contract.
2. **Connector calls.** When a call settles (`FlowRuntime._finish`), the runtime writes one event in the same
   transaction:
   - the actor is the agent of the node's desk (from `office.yaml`);
   - the verb and object come from the capability;
   - the outcome is the call's result;
   - the term comes from the template's vocabulary.

   An `unknown` outcome is written as such ("O Mensageiro enviou a resposta · resultado incerto"). The person who
   reconciles it writes the next event.
3. **Tasks.**
   - **Opening:** `routed`, with `to_role` the task's function. The actor is the agent of the desk where the run was
     before (its previous node activation), or `system` at the start of a run. If EV2 assigns the task on opening,
     an `assigned` event follows.
   - **Decision:** `decided`, with the person as the actor, the decision as the outcome and the template's phrase.

   Decision nodes write nothing: their route is visible in the event that follows.
4. **Timers, runs and alerts.**
   - A wait that ends without an answer: `expired`.
   - A run suspended, resumed, finished or failed: `paused`, `resumed`, `completed`, `failed`, with the run as the
     object and, for `completed`, the run's outcome.
   - An alert raised or escalated: `escalated`, with the alert as the object.

   These are the points in `flow_worker.py` and `services/alerts.py` that already write audit rows; the event is
   written beside the audit row and points to it (`audit_event_id`).
5. **Arrivals.** When the intake stores an entry, it writes `received` in the same transaction. The actor is
   `external` pointing to the entry, the object is the entry, and the term is `email` or `sheet_row`, by the entry's
   source. The sender's address is not copied (§2, references).
6. **Coverage, so the two records do not drift.** A test reads every audit action of the work families (`flow`,
   `task`, `case`, `entry`, `deadline`, `alert`, `draft`) from the code. Each one must either write an event or be
   listed in `NOT_AN_OFFICE_EVENT` with its reason (for example `flow.published`: setup, not operation). The idea is
   Kirya's audit coverage matrix, reduced to one test.

**Done when:** a simulated run of the ofícios flow over a sample entry writes the expected sequence (received,
proposed, routed, decided, created, opened, stored, recorded, extracted, ..., completed) with the right actors, terms
and phrases; every capability in the registry declares a verb; the coverage test passes (`flow.run_finished` included)
and fails when a new work action is added without a decision.

### EV2. Task assignment: department and person

A task belongs to a department (its function, `FlowTask.role`, as today) and, from now on, to a person. The person
is chosen in this order:

| Order | Rule | When it applies | Reason recorded |
| --- | --- | --- | --- |
| 1 | **Continuity** | The case already exists and an eligible member of the same function decided or held a task of that case before: the most recent one is assigned. | `continuity` |
| 2 | **Distribution** | No continuity, and the function's policy distributes (EV6). | `distribution` |
| 3 | **Department queue** | Otherwise. The task waits in the department's queue with no one assigned, and an eligible member takes it. | `taken` |
| at any time | **Manager** | The office's administrator or the project's administrator assigns or reassigns (D-EV4). | `manager` |

1. **Columns** on `flow_tasks`, with a migration: `assignee_user_id`, `assigned_at`, `assigned_by` (NULL when a rule
   assigned), `assignment_reason`.
2. **Who is eligible**, in one function, `eligible_members(db, task)`. A member is eligible when:
   - their grant covers the run's project, the case's carteira and the task's function (the rule `still_holds`
     applies at decision time);
   - they did not decide a task of the same run named in the task's `separate_from` (the author of a draft is never
     assigned its approval).

   Every rule above picks only from this list.
3. **Continuity**, on opening, in the same transaction as the task. It reads `office_events` for the case
   (`decided` by a member, or `assigned` to one, with the same function) and takes the most recent member who is
   still eligible. An entry not yet linked to a case has no continuity.
4. **Taking and assigning**, `PUT /api/v1/tasks/{task_id}/assignee`, body `{"user_id": ...}`:
   - **Yourself, on an unassigned task:** any eligible member (`taken`).
   - **Someone else, or a task already assigned:** a manager only (`manager`). The new assignee must be eligible.

   It is a conditional update on the task as it was read, so of two people taking the same task one wins and the
   other gets `TASK_ALREADY_ASSIGNED`. CSRF and the write rate limit apply. It writes the audit row `task.assigned`
   and the event `assigned`, `taken` or `reassigned`. Error codes go in `error_codes.py`. The route goes in
   `ACCESS_ACTIONS` (`tasks.decide` for taking, a new `tasks.assign` for managers), and `test_role_catalog.py`
   checks it against the guard.
5. **Deciding** (D-EV3):
   - An assigned task is decided only by its assignee. Anyone else gets `TASK_ASSIGNED_TO_OTHER`.
   - An eligible member may decide an unassigned task. It is assigned to them in the same transaction (`taken`), so
     no decision is ever left without its person.
6. **When the assignee loses the function** (moved to another station by OR3, grant removed, membership
   suspended), their open tasks go back to the department's queue in the same transaction as the access change.
   Each task gets a `reassigned` event with the reason `access_changed`. Absence (vacation, sick leave) is a manager's
   reassignment for now.
7. **The queue and the office show the person.**
   - **The Painel's queue:** "Minhas", "Do departamento" (unassigned, with "Assumir") and, for managers, every task
     with its assignee and an "Atribuir" menu that lists the eligible members.
   - **The room's desk panel:** each task with its assignee's avatar.
   - **Tasks assigned to someone else:** visible, but without the decision buttons.
8. **Guides:** a section on taking and deciding tasks in the
   [panel guide](../PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md), and on assigning and reassigning in the
   [administration guide](../PLATFORM_GUIDE/ADMINISTRATION_GUIDE_PTBR_2026-12-21.md).

**Done when:** tests show:
- continuity picks the member who last acted on the case's function;
- `separate_from` keeps a draft's author off its approval;
- of two simultaneous takes, one wins;
- a member who is not the assignee cannot decide;
- deciding an unassigned task assigns it;
- moving a person to another station returns their tasks to the queue;
- a non-manager cannot assign someone else;
- isolation holds across two tenants and across two carteiras.

### EV3. The read API

1. **The route.** `GET /api/v1/office/{project_id}/events`, newest first, with the trail's paging:
   - `before`: the `next_cursor` of the previous page, an id;
   - `after`: an id, for "what is new since", used by EV4's refresh;
   - `limit`: at most 100.

   Filters: `case_id`, `desk`, `role` (department), `member`, `agent`, `verb`, `since` and `until`, plus `mine`
   (events where the reader is the actor or the assignee). `desk` becomes the desk's node list from the template, so
   the filter stays in SQL. Every filter is checked by a Pydantic model; an unknown verb, desk or agent is a 400 with
   the project's error code, not an empty page.
2. **Visibility** (D-EV5), from the session, never from the request:
   - **An event with a case:** visible when the case is (`visible_cases`).
   - **An event before any case** (an entry in triage): visible to the office's administrator and to members whose
     grant on the project has no carteira restriction.
   - **Once the entry is linked**, its earlier events show under the case to everyone who sees the case. The read
     goes through `entry_id`, so nothing is rewritten.

   Another tenant's project and an invisible project both get the same 404.
3. **Resolution** (`services/event_narrative.py`), batched per page and scoped to the tenant:
   - a member's current display name and avatar, or "membro removido";
   - an agent's name and kind (AI or rules) from the project's desks and agent profiles;
   - an external actor's sender, read from the entry under the reader's access;
   - the term and decision phrase in the reader's locale, from the template's vocabulary;
   - the case's code, as a link.

   The API returns these structured parts, not a sentence: the frontend writes the sentence from the message keys
   `panel.events.<verb>` with their parameters, as every other text of the product is written. The two locales are
   then checked by the translation check.
4. **Catalogue.** The route joins `office.view` in `ACCESS_ACTIONS` (every role that sees the office).

**Done when:** tests show:
- isolation across two tenants and across two carteiras;
- a triage event that only project-wide grants see, then visible to the case's readers once linked;
- a page that stays stable while events are being written;
- a renamed member shown with the new name on old events;
- a removed member shown as removed;
- the 100-row cap;
- the 400 on an unknown filter value.

### EV4. The Eventos view

1. **A third view of the office.** `/events` joins `/office` and `/panel` (`VIEWS` in `AreaNav.tsx`), so the
   Escritório tab opens it when it was the last one used. The toggle that switches between the room and the Painel
   gains Eventos. The project select is the same.
2. **The feed.** Events grouped by day ("Hoje", "Ontem", then the date). Each row has:
   - **the actor's face:** the member's avatar (`AvatarHead`), the agent's robot (`RobotFace`, AI or rules), a mail
     or spreadsheet icon for an external sender, a gear for the system (Lucide icons, no emojis);
   - **the sentence;**
   - **links:** the case's code opens the case;
   - **the desk:** as a coloured chip;
   - **the time:** relative ("há 5 min"), exact on hover and for screen readers.

   The look follows the office's bright style.
3. **Filters** above the feed: desk, department, person or agent, case (by code), period, and "Só os meus". The
   chosen filters are kept in the URL, so a filtered view can be shared within the office.
4. **New events.** The view asks for `after` every 30 seconds while the page is visible. New rows do not push the
   list while the person reads: a "3 novos eventos" button shows them, announced in a polite live region. With
   reduced motion, no animation.
5. **States.** Loading, empty ("Nada aconteceu neste período"), refused, failed, each with its message. Works with
   the keyboard and a screen reader (a list with headings per day).
6. **Guide.** An "Eventos" section in the [panel guide](../PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md): what
   appears, who sees what, and how it differs from the administrators' trail.

**Done when:** Vitest covers the feed's rows for each kind of actor, the filters in the URL, the "new events" button
and the empty and failed states; `npx tsc -b` and the translation check pass; the four example sentences of the
summary appear in a simulated run, in pt-BR and en-US.

### EV5. The case page reads the same events

1. The case page's history tab reads `GET /api/v1/cases/{case_id}/events`: the EV3 reader filtered to the case and
   its entries, with the same rows and sentences as the Eventos view.
2. `_timeline` in `services/panel.py` and the case body's `timeline` are removed once nothing reads them. The raw
   audit rows stay in Settings, for the office's administrators.

**Done when:** the case page shows sentences, not action codes; a case with entries received before it was opened
shows their arrival first; the panel tests pass without `timeline`.

### EV6. Automatic distribution (after D-EV7)

1. **Policy per function**, declared by the template in `office.yaml` per station
   (`assignment: continuity_then_queue` or `continuity_then_distribution`). The default is the queue.
2. **The rule.** When distribution applies, the task goes to the eligible member with the fewest open tasks assigned
   in the project. On a tie, it goes to the one whose last assignment is the oldest. The rule is deterministic, so
   it can be explained and tested.
3. **Explained.** The `assigned` event carries the reason `distribution` ("distribuído automaticamente"), and the
   manager can always reassign.

**Done when:** tests show the least-loaded choice, the tie rule, `separate_from` and carteira grants respected, and
continuity still taking precedence.

## 4. Decisions

D-EV1 and the principle of D-EV3 were decided with the product lead on 2026-12-21. The others are recommended
defaults, each confirmed or changed before the phase that needs it.

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-EV1 | Where events live. | **Decided:** a dedicated append-only table, `office_events`, beside the audit trail. Not built from the audit table at read time. | EV0 | Product (decided) |
| D-EV2 | Where a template's words live. | `vocabulary.yaml` beside the template's flows, keyed by node, checked when a flow is published. The alternative, an `event` block on each node of the flow definition, would tie a wording change to a new flow version. | EV0 | Engineering |
| D-EV3 | Who decides a task. | **Decided:** every decision is attached to a person. Default: an assigned task only by its assignee; an unassigned one by any eligible member, who is assigned in the same transaction. | EV2 | Product (principle decided) |
| D-EV4 | Who assigns and reassigns. | The office's administrator and the project's administrator. Unlike moving a person (D-OR5, administrator only), assigning gives no access: it chooses among people who already have it. | EV2 | Product |
| D-EV5 | Who sees an event before its case exists. | The office's administrator and members with a project-wide grant (no carteira restriction). The case's readers see it once the entry is linked. | EV3 | Product with the office |
| D-EV6 | What continuity covers. | The same case only. The same client or related cases would need the parties linked across cases, which is not built. | EV2 | Product with the office |
| D-EV7 | Whether and how tasks are distributed automatically. | Not on by default; per function in the template; fewest open tasks, oldest last assignment on a tie. | EV6 | Product with the office |
| D-EV8 | Whether past audit rows become events. | No backfill: the pilot has not started, and audit rows lack the actor and terms an event needs. Events start with the release. | EV1 | Engineering |
| D-EV9 | Kirya. | Local only. The contract (closed verbs, ids, no personal data) is shaped so that a later export needs only the extension of Kirya's trail contract noted in project document §p27. | — | Product |
| D-EV10 | Whether an automatic step needs a responsible person. | No. The agent is the actor; the person is attached at the human decisions around it. If the office wants a person accountable for each agent, it is a field of the agent's profile, not of every event. | EV1 | Product with the office |
| D-EV11 | How long events are kept. | As long as the audit trail (no purge yet); a retention rule for both comes with the LGPD retention policy. | — | Product, legal |

## 5. Out of scope and risks

- **Out of scope.**
  - A graph ontology, and publishing Andar 42's objects to Kirya's ontology (§p27).
  - Notifying the assignee by e-mail or chat. The queue and the existing alerts cover it for now.
  - An availability calendar (vacations, absences): a manager reassigns.
  - Events through MCP for the customer's assistant.
  - Push (SSE, WebSocket) instead of polling.
  - Events in the room (a desk's recent events).
  - Metrics built from events (time per department, rework): the table makes them possible later.
- **Two records drifting apart.** An audit action without its event, or the reverse. The EV1 coverage test makes
  each new work action a decision, and `audit_event_id` joins the two when they describe one change.
- **An assignee who does not act.** A task assigned to someone absent waits for them, where before anyone in the
  department could decide it. Mitigations:
  - the existing alerts still escalate late tasks;
  - managers see every task with its assignee and its age, and reassign;
  - an access change returns tasks to the queue automatically.
- **Continuity concentrating work.** The person who handled a case keeps receiving its tasks. That is usually what an
  office wants, but it can overload someone. The manager's view shows the load per person; EV6 balances only the
  tasks without continuity.
- **Agents' verdicts seen by everyone on the case.** "O Triador não encontrou vínculo" is now visible to the whole
  team on the case, not only to administrators. It contains no content of the document, but confirm with the office
  (D-EV5) before EV4 ships.
- **Wording.** A sentence built from parts can read badly in Portuguese. Review the ofícios sentences with the office
  on a simulated run before EV4 ships. Fix a bad sentence with the template's phrase for that node or decision, or
  with the platform's message key for the verb. Never add a verb to get better wording.
- **Volume.** About 15 to 25 events per ofício; at the pilot's volume this is small. The feed's index and the
  100-row cap keep the reads bounded; measure before a second office goes live.

## Progress

All of it built on 2026-12-21.

- **EV0.** `models/events.py` (`office_events`, append-only, with row-level security; migration `b3d5f7a9c1e2`), the
  closed verbs and object types, `services/office_events.py` (`record_office_event`, validation, `AUDIT_COVERAGE`),
  `services/event_vocabulary.py` and `templates/juridico_oficios/vocabulary.yaml`. Publishing a flow checks the
  vocabulary against it (rule `vocabulary`). Every catalogue capability declares its verb and object.
- **EV1.** Writers in the runtime (`_finish`, timers), the worker (paused, resumed, failed, completed), task opening
  (`routed`), decisions, mailbox and sheet intake (`received`) and alert escalation. A coverage test compares every
  work-family audit action with `AUDIT_COVERAGE`, both ways.
- **EV2.** Migration `c7e9a1b3d5f8` adds the task's assignee, `services/assignment.py` (continuity, queue,
  distribution, take, manager assignment, release on access change), `PUT /tasks/{id}/assignee` and
  `GET /tasks/{id}/eligible`, the `tasks.assign` action for `MANAGERS`, and the assignee in the queue, the task, the
  office and the case's next steps. Frontend: the **Com quem** column, the **Minhas** and **Do departamento** quick
  filters, **Assumir** and the read-only task in `TaskReview`, the assignee on the room's desk panel (`QueueItem`),
  **Atribuir a** on the case page (`AssignControl.tsx`).
- **EV3.** `GET /api/v1/office/{project_id}/events` (`EventsQuery`, `services/event_feed.py`).
- **EV4.** `/events` (`panel/EventsPage.tsx`, `panel/EventFeed.tsx`), the third option of the view switch, the
  `panel.events.*` messages in both languages.
- **EV5.** `GET /api/v1/cases/{case_id}/events`; the case page's history and recent activity read it. `_timeline` and
  the case body's `timeline` are gone.
- **EV6.** `assignment: continuity_then_distribution` on a station of `office.yaml`; the default stays the queue.

Departures from the text above:

- The reader is `services/event_feed.py`, not `event_narrative.py`.
- A filter value that breaks the pattern (not only an unknown one) is a 422 from the request model; an unknown verb,
  desk or agent is the 400 of the roadmap.
- The case's history has its own route (`/cases/{case_id}/events`) instead of the office route's `case_id` filter:
  the case page does not know its project's id, and visibility goes through `visible_cases`.
- The template drafts a reply, so the fourth example reads "escreveu a minuta da resposta", not "minuta da petição".
- Managers assign from the case page's next step. A manager's view of every task with an **Atribuir** menu in the
  Painel's queue is not built: the queue lists the tasks the reader can decide.
- The Eventos view has no case filter field: a case's events are its page's **Histórico** tab. The view keeps a
  `case` parameter in the address, and the API filters by it.

Tests: `tests/test_office_events.py`, `tests/test_office_events_writers.py` (catalogue, coverage, a simulated
journey), `tests/test_assignment.py`, `tests/test_event_feed.py` (words in both languages for a simulated run), the
updated `tests/test_panel.py`, `tests/test_tasks_api.py` and `tests/test_flows_api.py`; Vitest
`panel/events.test.tsx` (the four examples in pt-BR and en-US, every kind of actor, filters in the address, the new
events button, empty, failed and refused) and the assignment cases of `panel/panel.test.tsx`.

