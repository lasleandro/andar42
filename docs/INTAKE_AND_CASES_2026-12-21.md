# Intake and cases

**Date:** 2026-12-21
**For:** developers and the implementation team who connect a project to the customer's Google Workspace, change
how entries arrive, or change how a case is opened.
**Code:** `backend/app/connectors/`, `backend/app/services/{connections,channels,pubsub_push,mailbox_sync,sheets,
cases,case_folders,linking,intake_actions,extraction,classification,panel}.py`, `backend/app/intake_worker.py`, `backend/app/api/{connections,
hooks,cases,tasks}.py`, `templates/juridico_oficios/`.

Intake is how work reaches a project: a message in a watched mailbox, or a row released in the intake spreadsheet.
Each becomes an **entry**, stored once. The project's template names the flow that starts for every new entry. For
the ofícios template that flow links the entry to a case, or checks a new case for conflict and opens it with a Drive
folder and a register row, or sets the entry aside. People see what is waiting for them in the panel.

The path from Google to an opened case:

1. **Connection.** A project has one Workspace connection: a service account with domain-wide delegation, an operator
   account that writes, and the mailboxes it may read. Its key is a tenant secret.
2. **Notification.** Gmail tells Pub/Sub, which pushes to `POST /api/v1/hooks/gmail`; Drive calls
   `POST /api/v1/hooks/drive` when a watched spreadsheet changes. A notification is only a hint, stored and answered
   at once.
3. **Read.** The intake worker reads what a notification points at, and also reads every mailbox and spreadsheet on a
   fixed interval, so a lost notification delays an entry but never loses it.
4. **Entry.** A message or a released row is stored as an entry, unique by its source key.
5. **Run.** The worker starts the template's intake flow for each new entry. The flow worker moves it on; the
   template's actions are connectors of the product catalog.
6. **Panel.** The tasks the run opens appear in the queue of the people whose grants cover them.

Nothing here knows about ofícios except the template folder. Every name an office uses (its spreadsheet columns, its
Drive folder, the prefix of its case codes) is installation data: a sheet binding, a project setting or the template.

## The connection

`POST /api/v1/projects/{id}/connections` (tenant administrators) creates the project's Workspace connection. Every
mailbox must be in the operator's domain. The service account key goes to the tenant's secret store; the database
keeps only its reference (`services/connections.py`).

A connection check (`POST /api/v1/connections/{id}/checks`, and the worker every `CONNECTION_CHECK_SECONDS`) asks
Google for a token per scope, without reading anything: the read scopes of each mailbox and of the operator, then the
write scopes. Its state follows:

| State | Meaning | Intake | Writes |
| --- | --- | --- | --- |
| `unchecked` | Never checked. | No | No |
| `ok` | Every scope granted. | Yes | Yes |
| `read_only` | The reads are granted, a write scope is not. | Yes | Runs that need it are suspended |
| `failing` | A read scope is refused. | No | Runs that need it are suspended |

When Google cannot be reached, a check changes nothing: the connection keeps its state.

A run whose next step needs a connection that is not usable (not `ok`, or paused) is **suspended**: it keeps its
place, uses no attempt and is tried again after `SUSPENDED_RETRY_SECONDS`. Only the flows that use that connection
stop; the platform's own actions (`andar42`) never suspend. A change of state is in the trail
(`connection.state_changed`).

The Google client (`connectors/google_client.py`) is ported from Kirya Core's Drive client with the write scopes and
retries added. `connectors/workspace.py` is the narrow interface the rest of the code uses: everything Andar 42 asks of
Gmail, Drive and Sheets. The tests replace it with an in-memory workspace (`tests/fake_workspace.py`).

## Notifications

Both hooks are public routes: Google calls them, not a person. Each is rate-limited per source address
(`HOOK_REQUESTS_PER_MINUTE`) and stores what it accepts without calling Google.

- **Gmail** (`/api/v1/hooks/gmail`). Pub/Sub signs each push with a Google OIDC token. `services/pubsub_push.py`
  checks its signature against Google's keys, the audience (`PUBSUB_PUSH_AUDIENCE`), and that it was issued to the
  push service account (`PUBSUB_PUSH_SERVICE_ACCOUNT`). The message names a mailbox; the channel is found by it.
- **Drive** (`/api/v1/hooks/drive`). Drive sends the channel id and the token the channel was opened with. Only a
  digest of the token is stored; the hook compares digests. The `sync` message Drive sends when a channel opens is
  answered and dropped.

What fails a check goes to quarantine with its reason (`bad_signature`, `malformed`, `unknown_channel`,
`bad_token`) and the source address, outside any tenant, and nothing reaches Google (H09). A bad signature or token
answers 403 and a malformed message 400. Anything else, an unknown channel included, is answered 204, so a sender
learns nothing about which mailboxes exist.

The channels themselves are kept by the intake worker (`services/channels.py`): a Gmail watch per mailbox when
`PUBSUB_TOPIC` is set, a Drive channel per intake spreadsheet when `HOOKS_BASE_URL` is set. A channel is renewed
`CHANNEL_RENEW_BEFORE_SECONDS` before it expires; a Drive channel is replaced by a new one and the old one stopped. A
channel is found across tenants only through two `SECURITY DEFINER` functions (`intake_find_channel`,
`intake_tenants`), the same narrow way the flow worker uses.

## Reading mailboxes and spreadsheets

The intake worker (`intake_worker.py`, a job of the worker process) goes over each tenant's unpaused connections. For
each one it checks the connection when due, keeps the channels, takes the pending notifications, reads what they name
and what is due, and starts the runs.

**Mailboxes** (`services/mailbox_sync.py`). Each mailbox has a cursor: the last Gmail history id stored. A sync reads
the history since the cursor; when Gmail no longer has that history, or there is no cursor yet, it lists the messages
of the last days instead (a full resync, which overlaps the previous one by a day). Every message is stored as an entry
keyed by mailbox and message id, with `ON CONFLICT DO NOTHING`, and the cursor moves only after the entries are
stored. A session advisory lock per cursor keeps two workers from reading one mailbox at once. Each mailbox is read
when notified and every `MAILBOX_SYNC_SECONDS` without a notification: a lost notification adds a delay, never a loss,
and a late one adds nothing (H08). Attachments are recorded as document references (name, type, size); their bytes
are read when a case is filed, or in memory by a step that reads the entry before its case (below), and never stored
by Andar 42.

**Spreadsheets** (`services/sheets.py`). A sheet binding maps a project's spreadsheet to field names: the tab, the key
column (the business id of a row), the columns of each field, and for an intake spreadsheet the release column and
value. Rows are matched by business id, never by row number, so a reordered sheet changes nothing. A released row
becomes one entry, once. A business id that appears twice is ambiguous and skipped.

The register spreadsheet is written the same way (`write_register`). Andar 42 remembers what it last wrote in each row,
and the outcome tells the flow what happened:

| Outcome | When | Flow |
| --- | --- | --- |
| `appended` | No row with the case code, and none written before. | ok |
| `unchanged` | The row already holds the values. | ok |
| `written` | The row still holds what Andar 42 last wrote; the new values replace it. | ok |
| `divergent` | A person edited or deleted the row after Andar 42 wrote it, or the code is ambiguous. | denied: a person reviews |

A divergent row is never overwritten.

## Reading an entry before its case

A flow may read an entry before deciding what to do with it (roadmap MS2, MS3), so a message can be routed by what it
says, not only by a reference in its subject. Two capabilities of the product catalog do it, both on a
`google_workspace` connection and the tenant's own model:

- **`entry.extract`** (`params: {type: ...}`) asks the model for the attributes of a declared type (an invoice's
  number, amount and due date) and gives each one found as an output of the flow, with `outcome` (`complete`,
  `incomplete`, `unreadable`, `unavailable`).
- **`entry.classify`** (`params: {classes: ...}`) puts the entry in one value of a choice list declared in
  `ontology.yaml` (an invoice to pay, anything else), and gives `class`, the `excerpt` it came from, and `outcome`
  (`classified`, `doubt`, `unreadable`, `unavailable`). A decision on `class` then routes the entry.

What they read (`entry_sources` in `services/extraction.py`): the message's text, and each attachment, downloaded from
the mailbox (or from Drive once filed), checked against its recorded sha256, and held in memory for the call only. A
value counts only when its excerpt is found in the original; a class outside the list, or an excerpt not found, is a
doubt, and the model's own confidence never counts as one. The extraction and its evidence rows belong to the entry
(`extractions.entry_id`), so a person reviewing it later sees where each value came from, and they are kept when the
entry is attached to a case.

As every step that calls the model, these use the model the project maps to the step's profile, or the tenant's
default model, and without a key they end `unavailable`: the flow then takes its manual path, as triage by a person.

## Opening a case

A case (`models/cases.py`) has a code unique in its project, `PREFIX-YEAR-NUMBER`, taken from a per-year counter with
one atomic update, so two runs never take the same code. It is **reserved** before anything is written outside, and
**opened** only after its folder and register row exist.

**Linking** (`services/linking.py`). The reference of an entry is its `reference` field, or for a message the first
match of the template's pattern (the CNJ process number) in its subject and text.

| Found | Link | The ofícios flow |
| --- | --- | --- |
| One case with the reference | `confirmed` | attaches the entry, files it, opens the case if reserved |
| More than one case with the reference | `doubtful` | triage |
| No reference match, but a party name already on a case | `doubtful` | triage: a name does not tell two people apart (H02) |
| Nothing | `new` | conflict check, then a new case |

A new case is reserved under a transaction lock on its reference. A message and a spreadsheet row about one process,
cleared at the same moment, open one case: the second run finds the case the first reserved (H01).

**Filing** (`services/case_folders.py`). The case folder, its subfolders and each original are found by an app
property before they are created (`andar42_case`, `andar42_slot`, `andar42_document`). A filing that stopped half way
is completed by the next attempt, never duplicated. The sha256 of each original filed is recorded. A session lock per
case keeps two runs from filing one case at once, and one per register spreadsheet keeps two from writing it at once.

**Simulation.** A project's `settings.mode` is `simulation` until it is set to `live`. A simulated run performs the
platform's own actions (the case is reserved and opened, marked `simulated`) and only records the Drive and Sheets
writes it would make (milestone A).

## The ofícios template

`templates/juridico_oficios/` holds everything particular to the founder customer's first flow, in words a law office
would recognise but with no office's data:

- `template.yaml`: the case code prefix (`OF`), the intake flow, the case folder's subfolders and where originals go,
  the reference pattern, and the field names an intake row and a register row may carry.
- `flows/oficio_intake.yaml`: the intake flow. Propose a link; a confirmed one attaches the entry, a new one goes to
  the conflict check (`conflitos`), anything else to triage (`controladoria`). A cleared conflict reserves the case;
  then file, register, open. A blocked conflict blocks the entry and writes nothing outside (H03). A filing or
  register refusal goes to review.
- `samples/intake_samples.yaml`: the labelled synthetic samples, with the expected result of each scenario written
  before it runs. `tests/test_intake_scenarios.py` runs H01, H02, H03 and milestone A on them.

The template's flow is published like any other (`POST /api/v1/projects/{id}/flows`), once the project's connection
exists: publication checks that the project has the connection each step needs (H17). Until a version is published,
new entries wait.

## The panel

The panel (`/panel` in the web app) is where people do the tasks of the runs. Its API is `services/panel.py`:

- `GET /api/v1/tasks/queue`: the open tasks the person may decide, ordered by due time, so a late task comes first.
  Each carries its risk (`late`, `soon` within four hours, `on_time`) and a summary of its entry.
- `GET /api/v1/tasks/{id}`: one task with its entry (sender, subject, text, spreadsheet fields, documents with their
  Drive links), the link proposed and the cases it may be about.
- `POST /api/v1/tasks/{id}/case`: in triage, links the task's entry to a case the person chose, before they decide
  that the entry is about an existing case. In the trail as `entry.case_chosen`.
- `POST /api/v1/tasks/{id}/decisions`: the decision (FC3).
- `GET /api/v1/cases` and `GET /api/v1/cases/{id}`: the cases the person may see, and a case page with its parties,
  entries, documents and history. The history is the trail: events about the case, its entries and their runs.

A person sees a task when they may decide it, and a case when they administer the tenant or a grant of theirs covers
its project and carteira. Anything else answers 404. The web app reads the queue again every 15 seconds while the
page is visible.

## Settings

| Setting | Default | Use |
| --- | --- | --- |
| `PUBSUB_TOPIC` | empty | The Pub/Sub topic Gmail publishes to. Empty: no Gmail watch; mailboxes are read on the interval only. |
| `PUBSUB_PUSH_AUDIENCE` | empty | The audience of the push subscription's OIDC token. |
| `PUBSUB_PUSH_SERVICE_ACCOUNT` | empty | The service account the push subscription signs as. |
| `HOOKS_BASE_URL` | empty | The public address Drive calls. Empty: no Drive channel; spreadsheets are read on the interval only. |
| `HOOK_REQUESTS_PER_MINUTE` | 600 | Requests a source address may send to the hooks per minute. |
| `CHANNEL_RENEW_BEFORE_SECONDS` | 21600 | How long before its expiry a channel is renewed. |
| `DRIVE_CHANNEL_TTL_SECONDS` | 86400 | How long a Drive channel is opened for. |
| `MAILBOX_SYNC_SECONDS` | 900 | How often a mailbox and a spreadsheet are read without a notification. |
| `CONNECTION_CHECK_SECONDS` | 900 | How often the worker checks a connection's scopes. |

## Not yet verified against Google

Every Google call is written against the documented APIs and tested against the in-memory workspace only. The
founder customer's Workspace and the technical proofs (PR2 to PR6 of the roadmap) are needed to run them for real:
delegation and scopes, Gmail `watch` and `history`, the Pub/Sub push token, Drive `files.watch`, the Sheets reads and
writes, and folder creation and upload. Two known limits wait for that test:

- Between locating a register row and writing it, a person may edit the sheet. The lock covers Andar 42's own writers,
  not people; the next write finds the row divergent.
- When a message and a spreadsheet row about one new process arrive together, each opens its own conflict task. They
  open one case, but someone decides the conflict twice.
