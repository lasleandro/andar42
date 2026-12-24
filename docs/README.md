# Andar 42 documentation

Andar 42 runs a team's work as a flow over the tools it already uses. The documents here explain what is being
built, in what order, and under which technical rules. Each one is dated in its file name.

## What the product is

Start with the [project document, version 2.0](Andar-42-Projeto-v2-0_2026-12-21.md) (in Portuguese). It describes
the domain (tenant, project, carteira, case, demand, run), the founder customer and its ofícios flow, the panel and
the virtual office, the flow machinery built on LangGraph, the Azure topology, Gemini with the customer's own key,
and the register of decisions, both made and open. Version 1.0 is kept beside it for the record.

## How it is being built

The [founder-customer roadmap](ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md) turns the project document
into phases, from project setup (FC0) to the staged activation at the law office (FC8). Each step ends with the check
that shows it is done. Its §4 is the plan for porting code from Kirya, and its §4.4 and §4.5 cover post-quantum
cryptography and the workers and timers that run on App Service.

The [office room roadmap](ROADMAPS/ROADMAP_OFFICE_ROOM_2026-12-21.md) takes the virtual office further, apart from
the pilot: a full-screen room that pans and zooms, stations by team where people and the platform's agents sit
alike, walking with the keyboard, and changing a person's function by moving them, with a confirmation and a trail
record. OR0 to OR4 are built; colleagues' presence in the room (OR5) waits on a privacy decision.

The [office events and assignment roadmap](FINISHED_ROADMAPS/ROADMAP_OFFICE_EVENTS_AND_ASSIGNMENT_2026-12-21.md) gives the
office a record of what happened, told in its own words to the people who do the work ("Ana Julia aprovou a
continuidade"), apart from the administrators' audit trail. It sets the contract every template follows: the platform
owns the verbs, the template brings its nouns. It also attaches every decision to a person: a task belongs to a
department and to a member, chosen by continuity with the case, taken from the queue, or set by a manager. It is
built: the office's third view, **Eventos**, and each case's history read the same events.

The [office actor network roadmap](FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md) turns the office's **Rede**
from boxes per desk into a network of actors: the people who decide, each with their pixel face, the agents who
execute, and the systems where each action happens ("Drive · pasta do caso"), with every line saying what was done,
how often and whether it failed. It adds one piece to the platform's contract: each capability declares the systems
it touches and whether it reads or writes, and the template names the place in its own words. It is built: clicking
an actor opens what they did in the period, and one case can be followed through the network, as on the case page.

The [access map roadmap](ROADMAPS/ROADMAP_ACCESS_MAP_2026-12-22.md) takes the same contract down to what an office's IT
asks before it grants the delegation: as which account Andar 42 acts in each system (Gmail as the mailbox, Drive and
the spreadsheets as the operator), which of the office's mailboxes, spreadsheets, folders and documents each agent
reads or writes, what can reach the model, and, case by case, every file, row and message actually touched. The
template declares the resources it needs, the platform closes how each system is reached, a ledger records each
touch, and the settings get a "Mapa de acessos" with an exportable access manifest. Proposed, not built.

The [ontology lego pieces roadmap](FINISHED_ROADMAPS/ROADMAP_ONTOLOGY_LEGO_PIECES_2026-12-22.md) is what lets a
second company's work run on Andar 42 without changing the platform. The platform keeps a closed set of kernel types
(entry, case, document, task, ...); a template declares its own business types in `ontology.yaml` (an ofício, an
invoice, a supplier), with typed links, states and attributes kept as revisions that say whether a value was declared,
proposed by the model or confirmed by a person, beside its evidence. Flows pass typed references (`ref<invoice>`),
one set of generic capabilities works on any declared type, a template's `policies.yaml` adds conditions that can only
narrow what roles allow (a second approval above an amount the office sets), and its `plan.yaml` starts further flows
on a case and names the milestones that close it. A case's trail exports as W3C PROV for auditors. It is built, and
proved by a second template, accounts payable, written with no platform change; its Progress section lists where the
build departs from the plan and the three gaps the proof found.

The [visual flow builder and tenant labels roadmap](FINISHED_ROADMAPS/ROADMAP_VISUAL_FLOW_BUILDER_AND_TENANT_LABELS_2026-12-22.md)
takes templates out of the developers' hands. Templates became versioned data on the platform (the repository's
folders are only their seed), and the Andar 42 team builds a new company's flows in a studio in the platform console
(a full-screen canvas after n8n's editor: a searchable panel of steps, a "+" on each exit and connection, each step
opened with what reaches it and where its exits go),
simulates them in a sandbox tenant, compares and publishes a version, and installs, upgrades or undoes it in the
company's tenant, confirming the tenant's name before each write: the customers are not technical, so installing is
a service, not their task. The template's words left the screens' catalog for one resolver, and an office's
administrators rename them in "Nomes e rótulos" (a term, a function, a desk, a decision), never the structure. Its
Progress section lists where the build departs from the plan, and the check that proves it: the founder customer's
template, rebuilt from an empty draft, equals its seeded version.

The [office encounters roadmap](ROADMAPS/ROADMAP_OFFICE_ENCOUNTERS_2026-12-21.md) makes walking in the room lead
somewhere: coming up to a colleague, person or agent, or clicking them, opens a small menu to walk on, leave a
message ("recado") that waits for them in Andar 42, or see what they are doing today. Clicking a room's name opens
that area's open work as a table. Messages are notes, not chat, and only their recipients read them; a chat unified
with the office's Google Chat, drawn by Andar 42 over the Chat API since Google Chat cannot be embedded, is kept as a
later phase (the menu already shows it, not yet offered). What a colleague is doing and an area's table read within
the same case visibility as the rest of the office, so they show nothing the reader could not already see. EN0 to EN3
are built.

The [team profile and navigation roadmap](FINISHED_ROADMAPS/ROADMAP_TEAM_PROFILE_AND_NAV_2026-12-21.md) separates the two kinds
of role, platform roles held by the person and office roles held through a membership, and lets operators manage
the platform role in the console. It adds each office's lists of professions and seniorities, and a profile for every
member and agent that only describes and never authorizes. It also makes the Painel a view of the office.

The [tenant selection screen roadmap](FINISHED_ROADMAPS/ROADMAP_TENANT_SELECTION_SCREEN_2026-12-23.md) builds on that split. A
page "Escritórios", shown after sign-in to anyone with several offices and to every operator, lists the offices the
person belongs to with their roles in each, which explains why the start page shows different cards from office to
office. For operators it also lists the other offices with the console's actions only, so being a platform operator
still opens no office's data. It is built.

The [platform home and tenant scope roadmap](FINISHED_ROADMAPS/ROADMAP_PLATFORM_HOME_AND_TENANT_SCOPE_2026-12-24.md)
then gives every page one scope. The platform's pages (the Escritórios page, now the operator's home with the tenant
list and a new office, and the console, left with what applies to every office) wear a header of their own, with
nothing of a tenant in it. Inside a tenant, the operator's card becomes "Plataforma neste escritório", what the
platform does in that office. It is built.

The [office manager reports roadmap](FINISHED_ROADMAPS/ROADMAP_OFFICE_MANAGER_REPORTS_2026-12-22.md) gives the person who
runs the office the numbers over a period that the live views do not: deadlines met, time to triage, where cases
wait, open load by age, rework, and each team member's work. Each indicator is defined once in a catalogue owned by
the platform, so it serves any template: a template only binds which of its deadline kinds have a met rate and which
two events bound a duration, as it brings its own words to the office's events. The same numbers reach the Painel's
"Indicadores" page, CSV and XLSX exports, an opt-in summary by e-mail, and manager tools in the MCP server built on
the rules of Kirya's karp tools (closed filters, bounded and paged answers, one audit row per call). Each tool there
is a plug-in, a module with its spec, input model and handler, run through one pipeline that checks access, limits,
validates, answers and records, so a new tool never touches the server and new indicators need no tool. Every
member, too, can sign in with their Andar 42 account inside Gemini Enterprise, Claude or ChatGPT on the web, over
the internet, to find a case,
read where it stands and see their queue, tasks and alerts, read-only and with only the case fields the template
allows. For that it copies Kirya's "bring your own AI" pieces: Claude and ChatGPT registered in advance, the
per-office confidential client that Gemini Enterprise's manual setup needs, the consent page that picks the office,
each person's connected assistants, the AI clients screen, and an MCP tools screen with one office-wide switch per
tool, since every assistant reads the same tools. It first closes a
gap: administrators without an operator grant do not yet see the team's tasks. Numbers stay within what the reader
can see and carry no case content. Per-person numbers, people and agents alike, are seen by the managers of the
person's projects and by the person themselves, count only work done in Andar 42, and never rank. Finished: its
Progress section records where the build departs from the plan, what was found on the way, the indicators that take
over 1 s on a year of data, and the checks with the real assistants that go to the pilot. Cost per case and the
signed exit export come later. How to use it: the [panel guide](PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md) (Indicadores, the assistant)
and the [administration guide](PLATFORM_GUIDE/ADMINISTRATION_GUIDE_PTBR_2026-12-21.md) (AI assistants, Gemini
Enterprise's setup).

The [Painel board and list roadmap](FINISHED_ROADMAPS/ROADMAP_PAINEL_BOARD_AND_LIST_2026-12-22.md) ended a duplication: the
Painel's table and the office's **Cartões** look drew the same work, from the same projection, behind two switches
nested one in the other. It made them one **Painel** with two layouts over one reading: **Quadro**, a board with a
column per desk in the flow's order, each headed by the desk's state, agent and counts, with stalled runs on top; and
**Lista**, the table as it was. The top bar now has five tabs: Início, the **Painel**, the work, with
its views (Quadro, Lista, Indicadores) behind one switch, then the **Escritório** (the room), the **Rede** and the
**Eventos**, each one page. Cards are never dragged: the
flow moves a case from desk to desk, and the board only shows where it is.
It builds on the team's scope of the manager reports roadmap (MR0), so a manager's board shows the whole office.
Built on 2026-12-22; its progress section says where the build departs from the plan, and the
[office flow view, health and MCP](OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) reference describes the tabs.

The [office data center and kitchen roadmap](FINISHED_ROADMAPS/ROADMAP_OFFICE_DATA_CENTER_AND_KITCHEN_2026-12-22.md) gave the
room's top row, whose step counters repeated the Painel's counts, to the office's link with the outside world. A
**data center** holds one rack per external system the project's flows touch (Gmail, Drive, Sheets, Docs, the AI
model) and per AI provider the office allows (Claude, ChatGPT, ...), each lit by its connection's state. A **kitchen** has a TV with the
day's numbers. The steps became signs on their agents' desks, and the agents **walk**: to the next desk on a
hand-off, and to a rack when a step acts on that system. Every walk is a real event the reader may already see in
Eventos, read by one read-only route under the office (`/api/v1/office/{id}/data-center`). Built. How to read it:
the [panel guide](PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md) (O escritório).

## How a flow runs

The [flow layer reference](FLOW_LAYER_2026-12-21.md) is for whoever writes a flow definition or changes the
machinery. It explains the definition format and the rules a definition must pass before it is published, how the
worker moves a run from task to timer to effect, why the product tables and not the LangGraph checkpoint are the truth,
how an effect waits for its approval and what happens when its outcome is unknown, and how versions and simulated runs
behave.

## What a template is made of

The [ontology system reference](ONTOLOGY_SYSTEM_2026-12-22.md) is for whoever writes a template for a new office or
changes the pieces templates are built from. It explains the split between the kernel types the platform keeps and
the business types a template declares (an ofício, an invoice, a supplier), how a declared type is written and
checked, how its objects keep every version of their values with the evidence behind each one, and the generic
capabilities that let one flow step serve every template. It then covers the policies that can only narrow what
roles allow, the case plans that start several flows on one case and close it at a milestone, the office's words, and
the provenance export for auditors. It walks through the accounts payable template, the proof that a second
company's work needs no platform change, and ends with the rule that keeps it so, who installs templates, a glossary
against Palantir Foundry, CMMN, Cedar and PROV, and what is not built yet.

## How a template is built

The [workflow studio reference](WORKFLOW_STUDIO_2026-12-23.md) is for whoever changes the studio where the Andar 42
team builds a company's template, or the drafts, simulations and publications behind it. It explains what a draft
holds (its files as YAML, a revision for optimistic locking, positions kept apart from the process, the starter parts
a new template begins with), the API and its guards, the palette served for each draft, and the canvas: what was
taken from n8n and draw.io, how a step's exits become handles, why every edit is a new definition the server checks
(and why a definition never leaves an exit open), adding and connecting steps, the keyboard, undo. It then covers a
step opened in full with what it may read, the part forms, the problems drawn on the canvas, the simulation in the
sandbox tenant, the comparison and the publication, and ends with the security measures, the tests and the limits.

The [model steps and shared subflows roadmap](FINISHED_ROADMAPS/ROADMAP_MODEL_STEPS_AND_SHARED_SUBFLOWS_2026-12-24.md),
built on 2026-12-24, extends what the studio's steps can say: classifying a message against a declared list, reading
it before a case exists, and deciding with `present`, `in`, `above`, `below` and `all`. It draws the line between a
step on the canvas and the work inside it (reading a message into memory stays in code), lets a review step aside
when the author or the tenant allows it, lets each model step name a model profile that each project maps to one of
the tenant's own models, and shares groups of steps across templates as libraries, copied in and frozen when a
template is published. Its §10 says where each piece lives and where the build departed from the plan.

The [MCP template builder roadmap](FINISHED_ROADMAPS/ROADMAP_MCP_TEMPLATE_BUILDER_2026-12-24.md), built on
2026-12-24, opens the same drafts to an assistant: an operator describes a process in plain language, and an AI client
(Claude Code or Desktop at first) writes the template, reads its problems after each save, simulates it and shows what
changed, while the operator fixes what it got wrong on the canvas. It explains why this is a second MCP server for the
Andar 42 team (`/mcp-build/`), apart from the offices' read-only one, why the assistant drafts but never publishes or
installs, and why it never reads an office's data. It also covers the language guide that teaches the template format
to the assistant, the whole-file writes, how the assistant and the screen share a draft through its revision, and the
security review; its §10 says where each piece lives. The workflow studio reference's §12 is the engineer's view of
the same server.

The [console assistants roadmap](FINISHED_ROADMAPS/ROADMAP_CONSOLE_ASSISTANTS_2026-12-24.md), built on 2026-12-24,
moves the registration of the platform's AI assistants from a script and an `.env` list to an **Assistentes** tab on
the platform console: registering an assistant, its uses (offered to the offices, usable in the template builder) kept
as the scopes it may hold, its reach counted without reading any office, and disabling it. Changing the return
addresses, the one change that could send every office's sign-ins elsewhere, is guarded: the name typed, a sign-in
through Google of the last five minutes, and a notice to every operator. It records which ideas come from Kirya Core's
platform screens and which do not (Kirya keeps this list in reviewed configuration), why the recent sign-in cannot ask
Google for the password again, and, in its §10, where each piece lives.

## How work arrives and a case opens

The [intake and cases reference](INTAKE_AND_CASES_2026-12-21.md) is for whoever connects a project to a customer's
Google Workspace or changes how a case is opened. It explains the Workspace connection and its states, how Gmail and
Drive notifications are checked or quarantined, why every mailbox and spreadsheet is also read on an interval, how an
entry is linked to a case or opens a new one without ever writing twice, the ofícios template with its labelled
samples, the panel's API, and what still waits for a test against the real Google.

The conflict task of that flow is decided today with nothing but the entry in front of the person. The
[SIGO conflict screening analysis](SIGO_CONFLICT_SCREENING_AS_A_NODE_2026-12-22.md) is a proposal, not yet built, for
whoever adds the search that should precede it: it reads the founder customer's current screening program (SIGO),
says which of its rules to keep and which defects to leave behind, and maps it onto one read-only capability run by
the Recepção desk's agent, with the client base as a sheet binding, an OCR step for scans, a parallel run against SIGO
and the decisions the office still has to take.

Some clients also want their cases kept up to date in their own legal system. The
[Google Submissions analysis](GOOGLE_SUBMISSIONS_AS_A_FLOW_2026-12-22.md) is a proposal, not yet built, for whoever
connects a carteira of the ofícios project to such a system. It reads the program that today sends the founder
customer's portfolio, row by row, from a spreadsheet to the client's system (Brainlaw), and explains why resending
everything and letting people mark insert or update led to its December 2026 incident. It then makes delivery the last
step of a case's life: the case carries the client's key for it (the office's `Pasta`), the existing portfolio is
imported as cases first so ofícios on known processes are linked, not reopened, the Leitor proposes the client's
fields from the ofício, and a rule-based agent at a new desk delivers only what changed, in a lote a person approves,
in its own flow so that the client's system never holds up an ofício's deadline. It ends with a parallel run against
the program and the decisions left to the office.

## How a case is dated, answered and sent

The [deadlines, answers and alerts reference](DEADLINES_ANSWERS_AND_ALERTS_2026-12-21.md) covers what happens after
a case opens. It is for whoever changes how a document is read, dated, answered or sent, or sets up the tenant's model
and the office's Docs template. It explains:

- how Gemini is called with the tenant's own key, and how its failures are told apart;
- why a field counts only when its excerpt is found in the original;
- how the three deadlines are computed and confirmed, and revised without losing a value;
- how alerts reach people and escalate once;
- how a draft is written from the office's template;
- why an approval binds one exact version, and why the approver's access is checked again at send time;
- how a send without an answer is found instead of repeated;
- how a send is reconstructed for an audit.

## How the work is seen, checked and read by an assistant

The [office, flow view, health and MCP reference](OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) covers the screens
that read the work rather than change it, and the one door for software outside the browser. It is for whoever
changes the office's layout, adds a health check, or connects the customer's AI assistant. It explains why the
panel's queue and the virtual office are counts over one projection with one revision, how the desks come from the
template, how a run's path is drawn on its flow, what the health panel reports and how pausing stops a project, and
how the AI assistant connects through OAuth and reads with the person's own access, with what was ported from Kirya
and what was cut.

## Rules the code follows

- **Cryptography.** The [cryptographic inventory](CRYPTO_INVENTORY_2026-12-21.md) lists every use of cryptography
  and every network link, with what each link was measured to negotiate and when. Any change that touches
  cryptography updates it in the same commit.
- **Code from Kirya.** Andar 42 copies code from Kirya instead of depending on it. The
  [inventory of copies](COPIED_FROM_KIRYA_2026-12-21.md) records the source revision of each file, what was cut and
  which tests came with it, so a later fix in Kirya can be found and carried over.

## For the people who use it

`PLATFORM_GUIDE/` is written for the office's team, in Portuguese. It starts with
[how to sign in](PLATFORM_GUIDE/SIGN_IN_GUIDE_PTBR_2026-12-21.md): Google accounts of the office's Workspace,
invitations, what each refusal notice means, and what signing out ends. The
[administration guide](PLATFORM_GUIDE/ADMINISTRATION_GUIDE_PTBR_2026-12-21.md) is for the office's administrators: the
roles and their scopes, inviting people, changing roles, carteiras, the projects the Andar 42 team installed (version
and history), and renaming the office's words in "Nomes e rótulos". The
[panel guide](PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md) is for the people who do the work: how entries arrive,
what the queue's marks mean, deciding a triage or a conflict, and the case page with its history. The
[platform console guide](PLATFORM_GUIDE/PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md) is for Kognita's platform operators,
not the offices: who holds the role, creating an office, suspending one, the templates, installing a template in an
office, and the console's own trail. The [workflow studio guide](PLATFORM_GUIDE/WORKFLOW_STUDIO_GUIDE_PTBR_2026-12-23.md)
is for the same team, when it builds a template: the screen, the kinds of step, adding and connecting steps, opening a
step, the keyboard, what each problem asks for, the other parts of a template, simulating, comparing and publishing,
with a short flow built from start to end.
