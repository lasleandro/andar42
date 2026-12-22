# Google Submissions in the ofícios workflow

**Date:** 2026-12-22 (rewritten the same day: the submission is part of the ofícios project, not a project of its
own)
**For:** the Andar 42 team deciding how the office's current submission of its client's cases to the client's legal
system (the project `googlesubmissions`, which sends rows to Brainlaw's `ProcessoGoogle` API) becomes part of the
ofícios workflow, run by an agent.
**Status:** analysis and proposal. Nothing is built; the `googlesubmissions` repository was read, not changed by this
analysis (its separate credential cleanup of 2026-12-22 is noted under [What goes wrong today](#what-goes-wrong-today)).
**Sources:** `googlesubmissions` at `origin/master` (2026-12-18), including its incident and feature roadmaps
(`docs/INCIDENTE_404_2026-12-18/`, `docs/DELETE_FEATURE_2026-11-26/`, `docs/UPDATE_API_2026-10-02/`); Andar 42 at
`main` cce8658 plus the working tree of 2026-12-22. Companion analysis:
[SIGO's conflict screening as an Andar 42 node](SIGO_CONFLICT_SCREENING_AS_A_NODE_2026-12-22.md).

## Summary

The processes the office reports to Brainlaw are the same cases the ofícios workflow opens: each `Pasta` is a process
of the client in which ofícios arrive, are answered and eventually closed. In Andar 42 the client is a **carteira** of
the ofícios project, and Brainlaw is **that carteira's own system**: the client wants every one of its cases, with
the office's assessment of it, kept up to date there.

Today this runs beside the workflow, by hand and by a bot. The office keeps a master spreadsheet of the portfolio
(about 380 processes), copies it into a new file named `..._Status_ready` for each submission, marks in an `Action`
column whether each row is an insert, an update or a delete, and the bot (`main.py`, a systemd service) sends every
row to Brainlaw. The whole portfolio is resent each time (881 inserts against 19,354 updates in its history), and its
December incident (37 errors 404 for 11 `Pasta`s) came from the one thing the bot cannot know: whether Brainlaw
already holds a process.

The proposal is to make the submission the **last step of a case's life in the workflow**, not a separate program:

- **The case is the unit.** A case carries its `Pasta`, the key Brainlaw knows it by, and a **client record**: the
  fields the client asks for, some found in the ofício, some confirmed or written by people.
- **The workflow feeds the client record.** The Leitor (the Controladoria's AI agent) suggests the fields it can read
  in the ofício and classifies them into the client's value lists, each with its excerpt; a person confirms them with
  the deadlines. Opening a case, a new ofício on it, an answer sent and a closing mark the case **pending at the
  client**, an internal step with no outside call.
- **A new desk delivers.** *Relato ao cliente*, with its agent the **Remetente** (`kind: rules`), runs in its own flow
  on the office's calendar: it reads Brainlaw's inventory, gathers the cases pending at the client, checks them, and
  asks a person to approve the lote; then it delivers only what changed, one approved effect per case, and records
  the answer on the case. Brainlaw being down or refusing a case never holds up an ofício's deadline or answer.
- **The platform decides insert or update**, from what Brainlaw's inventory and its own ledger say it holds; the
  `Action` column disappears, and a deletion becomes a protected, confirmed request.
- **The master spreadsheet stays the source of the office's assessments during the transition** (contingency,
  values, causes, risk), read by `Pasta`; later the client record holds them and the spreadsheet becomes a register
  the platform writes.

Two things come first, before any delivery: deciding how a case carries its `Pasta`, and **importing the existing
portfolio as cases**, so that an ofício on one of the 380 known processes is linked to its case instead of opening a
new one (and screened as new). The bot keeps running until Andar 42 has computed, in simulation, the same deliveries
over several real submissions.

## What Google Submissions is today

The office maintains a master spreadsheet of the client's portfolio (one row per process, identified by `Pasta`, for
example `Proc - 0000403`). To submit, someone copies it into a new Google Sheet in the shared Drive named
`PlanilhaCasos_DataEnvio_<yyyy-mm-dd>_Status_<workinprogress|ready>`, fills the `Action` column, and renames it to
`ready`. The bot does the rest.

| Piece | What it does | Where |
| --- | --- | --- |
| Scheduler | Runs the job at start and every 20 minutes, with a lock so two jobs never overlap. Deployed as `googlesubmission.service`. | `main.py` |
| Discovery | Lists the shared Drive, parses date and status from the **file name**, keeps the `ready` ones. | `modules/gsheets.py` (`list_files_in_shared_drive`, `filename_pattern`) |
| Already processed? | A sheet whose **file name** is in `control/sheet_control.csv` is skipped for ever. | `modules/control.py`, `modules/read_control_data.py` |
| Preprocessing | Accepts `Action` in any case; fills an empty `Número do Processo` from the Legal One number column. | `control.preprocess_sheet_data` |
| Per row | `Action` empty → insert; `UPDATE` → update; `DELETE` → delete. An insert answered "processo já cadastrado" (HTTP 500) is retried as an update. HTTP 429 waits 60 to 65 s and retries once. Two seconds between rows. | `modules/process_cases_modules.py` |
| Payload | Column → field map, ISO dates, Brazilian numbers, `;` lists, the `parties` array built from Autor, Réu, Corréu and the plaintiff's lawyer, state names to UF. | `modules/payload_manager.py`, `state_mapper.py`, `config/field_mappings.yaml`, `config/payloads.yaml` |
| Checks | Required columns; types; `n/a` cleaned where the field is optional and flagged where it is not; CPF/CNPJ length; contingency date not before filing date. Mostly warnings: the row is sent anyway and Brainlaw has the last word. | `field_validator.py`, `dtype_validator.py`, `payload_validator.py` |
| Brainlaw client | Token from e-mail and password, `POST`/`PUT /api/v1/ProcessoGoogle`, `DELETE /ProcessoGoogle/{Id_SistemaOrigem}`. | `modules/API_class.py` |
| Results | One XLSX per sheet with a line per row (status, checks, answer); uploaded to the Drive folder `cases_log`; a control tab `bot_log_sheet_level`; daily CSV logs. | `validation_reporter.py`, `gsheets.upload_*` |

**What the contract is.** Brainlaw's `ProcessoGoogle` API (swagger in `docs/UPDATE_API_2026-10-02/swagger.json`,
checked against the live one on 2026-11-26): a process is known by `id_SistemaOrigem`, which is the office's `Pasta`.
Insert and update take the same body (about 40 fields; required: `id_SistemaOrigem`, `caseNumber`, and a `parties`
array with a Réu). Thirteen fields must use the client's vocabularies (`docs/API_TAXONOMY_2025-10-11.md`: área do
direito, produto, tipo de caso, resultado, risco, seguro garantia, situação, órgão, instância, pedido, determinações,
causa raiz, causa real). Three optional fields arrived in July 2026: `RiskLevel` (00, 0 to 6, mapped from the office's
own labels), `ClientFolderNumber` and `ClassAction`. `GET /ProcessoGoogle?page=N` returns the whole inventory the
integration account can see, 200 per page; `GET` and `DELETE /ProcessoGoogle/{id}` read and delete one.

**Volumes.** About 380 rows a submission, a few submissions a week in December 2026 (five between 07/12 and 15/12).
Production history until 2026-11-26: 881 inserts, 19,354 updates, no delete; the first delete ran on 2026-11-27.

## What goes wrong today

The bot's own roadmaps list its defects one by one (R1 to R7 in the 404 incident, R1 to R5 in the delete feature).
Seen from Andar 42, they come from five design choices, and those are what must not be carried over.

1. **The spreadsheet carries the operation, and nobody knows what Brainlaw holds.** Insert, update or delete is a cell
   people fill. The bot keeps no record of what Brainlaw accepted, so a wrong mark is executed as written: the
   December incident is 11 `Pasta`s marked `UPDATE` that Brainlaw never accepted (their inserts had been rejected with
   422, or never sent), answered 404 on every submission, 38 times in all. Until 2026-11-26 the opposite happened: the
   column was matched as `action` only, so `Action` was ignored and every row was inserted. The fallback "insert
   answered *já cadastrado* → update" reads an error message text and turns an HTTP 500 into a business rule.
2. **Everything is resent every time.** With no memory of what was sent, each submission repeats the whole portfolio:
   371 identical updates out of 382 rows on 2026-12-15. It costs 14 minutes of Brainlaw's quota per submission, hides
   the few rows that matter among hundreds of 200s, and multiplies the chance that an old, wrong value overwrites a
   correction made in Brainlaw by someone else.
3. **State is kept by file name, in flat files.** `sheet_control.csv` skips a sheet by name; on 2026-12-14 two sheets
   with the same name were processed and the report of the second never reached Drive (R1). A listing that fails is
   handled as an empty listing (R6), a report that fails to save can coexist with "job completed" (R7).
4. **Results are files, not answers.** Per-row results go to an XLSX in a Drive folder, in technical terms: a 404 was
   classified `PENDING` or `PAYLOAD_ISSUES` (R2), the operation actually executed was dropped (R3), and an invalid
   `Action` fell through to a generic 500 (R4). The people who must fix a row learn it from a document written for
   another reader.
5. **The rules are checks the bot does not act on.** Most validations are warnings; the row is sent and Brainlaw's 422
   is the real check. Brainlaw's own limits are worked around in the sheet: a `Pasta` containing `/` (7% of the
   inventory) cannot be read or deleted by id, because the server treats `/` as a path separator (open question Q1 to
   Brainlaw); a deleted process may not be insertable again (Q2, seen in homologação).

Two hygiene points, outside the design, were found in the repository during this analysis and handled there on
2026-12-22: a login and password of the Brainlaw homologação environment, committed in clear in ten files (bug
reports, curl scripts, notebooks), and real request and answer files of the client's processes. Both were redacted
or untracked and removed from the whole history (rewritten and force-pushed). What remains is outside the repository:
the homologação password must be changed with Brainlaw, and the production server's copy reset to the new history.

## What Andar 42 already covers

| Google Submissions | Andar 42 today | Gap |
| --- | --- | --- |
| A process (`Pasta`) in a spreadsheet | A **case** with code, CNJ `reference`, parties, carteira (`models/cases.py`), opened by the ofícios flow | The `Pasta` as an external key; the client record; importing the existing portfolio |
| People typing the process's fields | The **Leitor** reads the ofício with the office's model, each field kept only when its excerpt is in the original; a person confirms (`case.extract`, `confirm_deadlines`) | The client's fields and value lists in the extraction |
| Shared Drive access with a key in `_credentials/` | The Workspace connection; Sheets and Drive act as `operator_subject` (`connectors/workspace.py`) | None |
| A new file per submission, found by name | **Sheet bindings** read by business id, header by name, a duplicated id refused (`services/sheets.py`) | A `portfolio` purpose for the transition |
| `sheet_control.csv` | `sheet_rows` (what each row held, what the platform wrote) | What was **delivered** to Brainlaw, and what Brainlaw holds |
| Scheduler and lock | The intake and flow workers, `wait.timer` | A calendar per carteira to start a lote |
| Insert / update / delete calls | The **effects contract**: fingerprint, intent with idempotency key, receipt, lookup, a person reconciles (`flows/effects.py`) | A Brainlaw connector |
| The login in `config/config.yaml` | The secret store (Workspace key, the office's model key) | A connection kind for Brainlaw |
| XLSX reports in `cases_log` | The case page, the panel, a `register` tab written by business id, office events | The "No cliente" block and the lote page |
| `Action = DELETE` | Protected capabilities, approval by another person (as the answer's review) | A protected removal |
| Validation as warnings | Template policies and publication rules (H17) | The Brainlaw rules as a policy |

As for SIGO, the platform has the machinery and lacks the domain: the connector, the memory of the other side, and
the rules; and here also the link between a case and the client's own key for it.

## Where it sits in the ofícios workflow

One workflow, one project, one case per process. The ofícios flow (`templates/juridico_oficios/flows/oficio_intake.yaml`)
stays as it is; it gains two steps that only touch the platform's own records, and a separate delivery flow reads
what they leave. The conflict screening of the [SIGO analysis](SIGO_CONFLICT_SCREENING_AS_A_NODE_2026-12-22.md) is
shown too, since both arrive together.

```
Entrada (e-mail, planilha)
   │
Recepção · Triador (rules) ── propõe vínculo pelo CNJ, também contra a carteira importada
   ├─ caso existente ──► anexa ──────────────────────────────────────┐
   └─ novo ──► [SIGO] triagem de conflito (regras, base de clientes)  │
                 └─► Conflitos (pessoa) decide, vendo os achados     │
                       ├─ bloqueia ──► fim; nada sai do escritório   │
                       └─ libera ──► Cadastro · Cadastrador: código,  │
                                     Pasta, caso aberto, planilha;    │
                                     Arquivo · Arquivista: original   │
   ◄─────────────────────────────────────────────────────────────────┘
Controladoria · Leitor (ai) ── lê o ofício: campos e prazos
                               [NOVO] sugere a ficha do cliente, com o trecho de cada campo
   └─► Controladoria (pessoa) confirma os prazos e a ficha
         └─► [NOVO] caso "pendente no cliente"
Assistência · Secretaria ── minuta, aprovação, envio (sem mudança)
   └─► resposta enviada, encerramento ──► [NOVO] caso "pendente no cliente"

Em paralelo, para cada carteira que tem sistema próprio:
[NOVO] Relato ao cliente · Remetente (rules), no calendário do escritório
   lê o inventário do Brainlaw ─► junta os casos pendentes ─► confere
   ─► lote ─► pessoa aprova ─► entrega só o que mudou ─► retorno no caso
```

### Who does what

| Agent | Desk | Kind | New work |
| --- | --- | --- | --- |
| Triador | Recepção | rules | Links an ofício on a known process to its imported case (by CNJ); runs the conflict screening on new ones (SIGO). |
| Cadastrador | Cadastro | rules | Gives the new case its `Pasta` (see below) with its code. |
| Leitor | Controladoria | **ai** | Proposes the client record's fields it can read in the ofício, and classifies them into the client's value lists. |
| Remetente | Relato ao cliente (new) | rules | Compares, checks, asks for the lote's approval, delivers, records the answer. |

**Why the Remetente is not an AI agent.** It writes into the client's system, so what it sends must be exactly what a
person approved, and it must be repeatable after a failure (fingerprint, idempotency key, lookup). Nothing is left to
judge at that point: the judgement was made when a person confirmed the client record. The model's place is upstream,
with the Leitor, where reading and classifying the ofício saves people work and each suggestion still goes through a
person.

**Why delivery is a separate flow.** The ofícios flow runs per entry and has deadlines; the client's system has its
own pace (30 calls a minute, outages, the office's submission days). If delivering were a node of the ofícios flow, a
refusal from Brainlaw would stop an ofício's run on a step that has nothing to do with answering it. Marking the case
"pendente no cliente" is instant and internal; the Remetente's flow picks it up, and its failures are its own desk's.

**The carteira decides whether any of this runs.** The delivery is configured on the carteira (this carteira →
the Brainlaw connection, its field map, its calendar). A case of a carteira with no system of its own is never marked
pending, and another client's system later is configuration plus, at most, a new connector.

## The case and its Pasta

Brainlaw knows a process by `id_SistemaOrigem`, which is the office's `Pasta` (for example `Proc - 0000403`, some with
a suffix such as `/001`). An Andar 42 case today has a code from the project's counter, `PREFIX-YYYY-NNNN`
(`services/cases.py`, `OF-2026-0042`), a `reference` (the CNJ number, used for linking), a `carteira_id` and its parties.
Nothing on it can carry the `Pasta`. Two ways (D-GS1):

| Option | How | For | Against |
| --- | --- | --- | --- |
| **The case keeps its code and gains an external key** | A `case_keys` table: (case, system, key), unique per (project, system, key). The Cadastrador asks for the `Pasta` when the carteira's system needs one: taken from the office's numbering (Legal One or the master sheet), typed by a person on the opening, or reserved by a rule. | Works for any carteira, any system, several keys per case; the platform's code and folder names stay stable. | One more field to fill at opening until the office's numbering is connected. |
| The case code *is* the `Pasta` | The template's code format becomes the office's (`Proc - NNNNNNN`), from the office's counter. | One identifier everywhere. | The office's counter lives elsewhere (its legal system); two systems giving numbers collide; the code also names Drive folders and documents. |

The first is proposed. Until the office's numbering is connected, the conflict task's clearance asks for the `Pasta`
when the case belongs to a carteira with a system, and the delivery blocks a case without one with that reason.

## Bringing the existing portfolio in

On the first day, the client's processes exist in the master spreadsheet and in Brainlaw, and none in Andar 42. Without
them, an ofício on a known process finds no case to link to, goes to the conflict screening as new, and opens a second
case for a process the office has handled for years. The portfolio is therefore imported **before** the carteira's
ofícios are read for real:

- **What is imported.** Per row of the master tab: `Pasta`, CNJ number (`Número do Processo`, or the Legal One number
  when empty, as the bot does today), title, parties with their documents, status (open or closed). Imported cases
  are marked as such (`origin: import`), with no folder created and nothing written outside; a folder is created only
  when an ofício arrives for one.
- **Checked against Brainlaw.** After the import, the inventory read (`GET /ProcessoGoogle?page=N`) is compared with
  the imported `Pasta`s: every process Brainlaw holds should be a case, and the 11 `Pasta`s of the December incident
  should be the only cases Brainlaw lacks. Differences go to a person before the carteira goes live.
- **How.** A script under `scripts/` (decoupled from the app, as the repository's rules ask), reading the bound tab
  through the sheets service and writing through `services/cases.py`, idempotent by `Pasta`, run in simulation first.
  It is also how a second carteira with an existing portfolio is brought in.

After the import, the Triador's link by CNJ covers the known processes, and the SIGO screening runs only on what is
really new.

## The client record of a case

Brainlaw takes about forty fields per process. The ofícios workflow knows some of them by itself; the rest are the
lawyers' assessment of the case, which lives today in the master spreadsheet. The client record is the set of those
fields on the case, each with **where its value came from** (ofício, person, spreadsheet, import) and who confirmed
it.

| Fields | Where they come from |
| --- | --- |
| `id_SistemaOrigem` (`Pasta`), `caseNumber` | The case's external key and its reference (CNJ). |
| `parties` (Autor, Réu, Corréu, with CPF/CNPJ) | The case's parties: from the entry that opened it, or the import. |
| `authority` (Órgão), `court` (Vara), `judge`, `state`, `city` | **Leitor**: read in the ofício, with the excerpt; a person confirms. |
| `request` (Pedido), `orders` (Determinações da Decisão), `areaOfLaw`, `matterType`, `product` | **Leitor**: read and **classified into the client's value lists** (`vocabularies/brainlaw.yaml`), with the excerpt and the term chosen; a person confirms or picks another term from the list. |
| `riskLevel` | **Leitor** suggests a level from the client's own risk table (the "4 - Casos de ..." labels), with its reason; a person decides. |
| `dateOfServiceOfProcess`, `dateFilling` | Leitor when the ofício says them; otherwise the spreadsheet. |
| `status` (Situação), `dateClosed` | The case's life in Andar 42: answered, closed. |
| `dateOfContingency`, `caseValue`, `contingencyAmount`, `outcomeSettlementAmount`, `totalAmount`, `bond`, `outcome`, `rootCause*`, `realCause*`, `summary`, `primaryMatter`, `ClaimantsAttorney`, `classAction`, `clientFolderNumber` | **People**: the lawyers' assessment. During the transition, the master spreadsheet; later, the case page. |

**The Leitor's new work** is an extension of what it already does for deadlines: the template's `extraction` section
gains these fields, the value lists are given to it as closed choices, and each answer counts only when its excerpt
is found in the original. It runs after the case is open and after the conflict is cleared, on documents it already
reads today, so the model sees nothing it did not see before; the carteira's `model_restrictions` (D-10) apply as
they do to every model call.

**Confirmation** joins the existing deadline task (`confirm_deadlines`, role `controladoria`) as a second part, "Ficha
do cliente", rather than a new task: the same person, reading the same ofício, confirms the dates and the client
fields together. A field left unconfirmed is not sent; the delivery lists it as missing.

**The transition with the master spreadsheet.** The office keeps filling its assessment where it does today. The
tab is bound to the project with a sheet purpose `portfolio`, key column `Pasta`, and the template's field map. When
the Remetente builds a lote, each case's record is completed from its spreadsheet row for the fields people own. Two
rules keep this honest:

- a field the workflow confirmed (from the ofício, or set on the case page) is **not** overwritten by the spreadsheet;
  when the two differ, the lote shows both and the person approving chooses;
- a row with no case (a `Pasta` the import did not see) and a case with no row are listed on the lote, never sent.

Later, the assessment fields move to the case page, the spreadsheet becomes a `register` the platform writes (as
`sheet.register_case` does today for the case register), and the `portfolio` binding is dropped (D-GS3).

**Pending at the client.** An internal capability, `client_record.mark_pending`, marks the case when something the
client sees may have changed: the case opened (its first delivery is an insert), the client record confirmed or
edited, another ofício attached, the answer sent, the case closed. It writes nothing outside and cannot fail on the
client's account. The Remetente compares the case's record with what was last delivered; a case marked pending whose
record did not change is not sent.

## The delivery: Relato ao cliente and its Remetente

### The desk

A desk and a station in the ofícios template's `office.yaml`:

```yaml
desks:
  - key: relato
    title: Relato ao cliente
    nodes: [read_inventory, read_portfolio, gather, approve, release, unreadable, deliver, record]
    agent: {name: Remetente, kind: rules, does: "Junta os casos pendentes no sistema do cliente, confere cada um e entrega só o que mudou, depois da aprovação do lote."}
stations:
  - key: relato
    title: Relato ao cliente
    roles: [relato]
    agents: [relato]
```

The office room is a fixed scene of six desks, three by two; a seventh needs a place in it (D-GS6). Whether the
`relato` role is a new team or the Controladoria's people with one more role is the office's call; the role exists so
the approval of what goes to the client can be given to some people only.

### What Brainlaw holds: the inventory and the ledger

The operation is decided by the platform, never read from a cell. A tenant table `delivered_records`, one row per
(case, system):

| Column | Meaning |
| --- | --- |
| `case_id`, `system` | The case, and `brainlaw` |
| `remote_state` | `present`, `absent`, `unknown`, as last observed |
| `delivered_digest` | Digest of the payload Brainlaw last accepted (none if never) |
| `remote_seen_at` | When the inventory last confirmed `remote_state` |
| `last_outcome`, `last_message` | The last answer, in the platform's words and Brainlaw's |

It is seeded by the import, from Brainlaw's inventory: every `Pasta` listed is `present` with no digest, so its first
lote sends it once to align contents, and from then on only changes. The inventory is read again before each lote
(two pages for 371 processes), so a process added or removed in Brainlaw by someone else is seen.

| Case | Brainlaw | Proposed |
| --- | --- | --- |
| Pending, record digest equals `delivered_digest` | `present` | Nothing (unchanged) |
| Pending, digest differs or none | `present` | **Update** |
| Pending | `absent` | **Insert** |
| Pending, fails the template's checks, or has no `Pasta` | either | **Blocked**, with the reason, sent nowhere |
| Removal requested on the case (D-GS4) | `present` | **Removal proposed**, confirmed apart, never automatic |
| Closed in Andar 42 | `present` | **Update** with its `status` and `dateClosed`; closing is not removing |
| Any | `unknown` (inventory unreadable) | The lote does not start; it says why |

The bot's fallback "insert answered *já cadastrado* → update" goes away: such an answer means the ledger was stale,
so the case is marked `present` and goes to the **next** lote as an update, approved again.

### The lote

A run of a new flow in the ofícios template, started on the carteira's calendar (the office's submission days) or by
a person from the panel ("Preparar envio"):

```yaml
id: relato_lote
version: 1
title: Relato ao cliente
inputs:
  lote: reference
start: read_inventory
nodes:
  read_inventory:
    type: connector.call
    title: Ler o inventário do sistema do cliente
    capability: brainlaw.inventory       # every page of GET /ProcessoGoogle
    inputs: {lote: inputs.lote}
    routes: {ok: read_portfolio, unknown: unreadable, denied: unreadable}
  read_portfolio:
    type: connector.call
    title: Ler a planilha da carteira
    capability: portfolio.read           # the bound tab, whole, during the transition; a failed read is an error
    inputs: {lote: inputs.lote}
    routes: {ok: gather, unknown: unreadable, denied: unreadable}
  gather:
    type: connector.call
    title: Juntar e conferir os casos pendentes
    capability: lote.gather              # pending cases, completed from the tab just read; one line per case
    inputs: {lote: inputs.lote}
    routes: {ok: approve, nothing: nothing}
  approve:
    type: human.task
    title: Aprovar o lote
    role: relato
    decisions: [send, cancel]
    routes: {send: release, cancel: cancelled}
    due: P1D
  release:
    type: connector.call
    title: Liberar os casos aprovados
    capability: lote.release             # one delivery run per approved line, with the digest approved
    inputs: {lote: inputs.lote}
    routes: {ok: released}
  unreadable:
    type: human.task
    title: Sistema do cliente ou planilha ilegível
    role: relato
    decisions: [retry, cancel]
    routes: {retry: read_inventory, cancel: cancelled}
  released: {type: conclusion, outcome: released}
  nothing: {type: conclusion, outcome: nothing}
  cancelled: {type: conclusion, outcome: cancelled}
```

The approval task shows the lote as the office would check it: so many inserts, updates and removals, so many cases
blocked with their reasons; per case, its `Pasta`, process number and, for an update, **which fields change and where
each new value came from** (ofício, person, spreadsheet). Cases unchanged are counted, not listed. A person can take
cases out before approving; removals are never in the "approve all" default.

### One delivery per case

The effects contract is one effect per call, approved on a fingerprint, so each approved line runs a small flow:

```yaml
id: relato_entrega
version: 1
title: Entrega de um caso ao cliente
inputs:
  case: reference
start: deliver
nodes:
  deliver:
    type: connector.call
    title: Entregar ao sistema do cliente
    capability: brainlaw.upsert          # insert or update, as the lote decided
    inputs: {case: inputs.case}
    routes: {ok: record, denied: record, changed: record}
  record:
    type: connector.call
    title: Registrar o retorno no caso
    capability: client_record.record_outcome
    inputs: {case: inputs.case}
    routes: {ok: recorded}
  recorded: {type: conclusion, outcome: recorded}   # the case's own outcome is in the ledger
```

- **The fingerprint is the approved payload.** If the case's record changed after the lote was approved, the
  fingerprint differs, nothing is sent, and the line ends `changed`: it goes to the next lote, approved again.
- **Idempotency and lookup.** The intent is written before the call; a call without an answer is `unknown`, and on
  recovery the connector reads the process back (`GET /ProcessoGoogle/{id}`) and compares it with the approved
  payload. For a `Pasta` with `/` it cannot (Brainlaw's open question Q1): `LookupUnsupported`, and a person
  reconciles, as the contract provides.
- **Pace.** The connector keeps a per-connection budget of 30 calls a minute; a run that finds it spent waits and
  resumes. A week with five changed cases costs two inventory reads and five calls, not 380.

**Removals** are asked on the case ("Excluir no sistema do cliente", D-GS4), never inferred from a row that
disappeared, and go through a protected capability, `brainlaw.remove`, in a third small flow: a task shows the
`Pasta`, process number and parties **as Brainlaw returns them** (`GET` by id), so a typo cannot delete another
process; a second person confirms; only then is the call made. A `Pasta` with `/` is blocked with Brainlaw's
limitation as the reason.

## The Brainlaw connector

A new connection kind, declared in code as the RA0 contract requires (a template cannot add a system):

```python
BRAINLAW = "brainlaw"
SYSTEMS_BY_CONNECTION = {
    INTERNAL: ("andar42",),
    WORKSPACE: ("gmail", "drive", "sheets", "docs"),
    BRAINLAW: ("brainlaw",),
}

"brainlaw.inventory": Capability(BRAINLAW, _LOTE, {"present": "number"}, reads=True, verb="confirmed", object="case",
                                 touches=(Touch("brainlaw", "read"),)),
"portfolio.read": Capability(WORKSPACE, _LOTE, {"rows": "number"}, reads=True, verb="received", object="case",
                             touches=(Touch("sheets", "read"),)),
"lote.gather": Capability(INTERNAL, _LOTE, {"lines": "number", "status": "text"}, verb="validated", object="case",
                          touches=_RECORDS),
"lote.release": Capability(INTERNAL, _LOTE, {"count": "number"}, verb="routed", object="case", touches=_RECORDS),
"brainlaw.upsert": Capability(BRAINLAW, _CASE, {"operation": "text", "status": "text"},
                              verb="sent", object="case", touches=(Touch("brainlaw"),)),
"brainlaw.remove": Capability(BRAINLAW, _CASE, {"status": "text"}, protected=True,
                              verb="cancelled", object="case", touches=(Touch("brainlaw"),)),
"client_record.mark_pending": Capability(INTERNAL, _CASE, verb="updated", object="case", touches=_RECORDS),
"client_record.record_outcome": Capability(INTERNAL, _CASE, verb="recorded", object="case", touches=_RECORDS),
```

A capability has one `connection`, so the lote reads Brainlaw and the spreadsheet in two steps, and works on the
platform's own records in a third; each read is a separate, visible line on the access map. `portfolio.read` and its
`portfolio` binding exist only during the transition.

What the connector holds and does:

- **Connection.** Kind `brainlaw`, one per project; the **environment** is chosen from a closed list kept in the
  server's `.env` (production and homologação base URLs), never typed by the office, so the platform cannot be pointed
  at an arbitrary host. The integration login (e-mail and password Brainlaw issued to the office) goes to the secret
  store, as the Workspace key does. The connection check authenticates and reads the first inventory page.
- **Token.** Requested once and kept in memory per connection until it expires or a call answers 401; a 401 after a
  fresh token suspends the connection ("credencial recusada") and the runs wait, as for refused Workspace scopes.
- **Answers, in the platform's words.** Each Brainlaw answer is mapped once, in the connector, to an outcome and a
  sentence the carteira team can act on:

| Brainlaw answers | Outcome | Ledger | What the person reads |
| --- | --- | --- | --- |
| 200 | `ok` | `present`, digest stored | Entregue |
| 422 or 400, with field messages | `denied` | unchanged | The field, with the name the office uses for it, and what Brainlaw expects |
| 404 on update | `denied` | `absent` | "O caso não está no sistema do cliente; o próximo lote o propõe como inclusão" |
| "já cadastrado" on insert (500 or 409) | `denied` | `present` | "O caso já existe no sistema do cliente; o próximo lote o propõe como atualização" |
| 429 | none: the run waits for the budget | unchanged | Nothing; the lote shows "aguardando o limite do cliente" |
| 401 twice | connection suspended | unchanged | On the connection: "credencial recusada" |
| Other 5xx, network error | retried with backoff, then `unknown` and lookup | unchanged until known | "Sem resposta do sistema do cliente; conferindo" |

  The 404 and "already exists" lines correct the ledger and send the case to the **next** lote with the right
  operation, approved again: the platform never switches an approved update into an insert by itself.
- **Payload.** Built from the case's client record by the template's field map (next section), so the fingerprint,
  the payload sent and the comparison shown on the approval task are the same object.


## The rules: a versioned policy in the template

What the bot knows about turning a row into a Brainlaw payload lives today in two YAML files outside git
(`config/field_mappings.yaml`, `config/payloads.yaml`) and three validators. In Andar 42 it is a section of the
ofícios template, versioned and published like the rest; the installation says which carteira uses it.

```yaml
client_systems:
  brainlaw:
    key: {field: id_SistemaOrigem, from: case_key}           # the case's Pasta
    fields:                                                  # Brainlaw field -> client record field, and how to read it
      caseNumber:        {from: reference, required: true}
      authority:         {from: ficha.orgao, suggest: leitor}
      request:           {from: ficha.pedido, suggest: leitor, as: list, vocabulary: pedido}
      orders:            {from: ficha.determinacoes, suggest: leitor, as: list, vocabulary: determinacoes}
      areaOfLaw:         {from: ficha.area_do_direito, suggest: leitor, vocabulary: area_do_direito}
      riskLevel:         {from: ficha.risco, suggest: leitor, allowed: ["00", "0", "1", "2", "3", "4", "5", "6"]}
      status:            {from: case.status, map: {open: "Ativo", closed: "Encerrado"}}
      dateClosed:        {from: case.closed_at, as: date}
      contingencyAmount: {from: ficha.valor_contingencia, sheet: "Valor da Contingência", as: amount_br}
      dateOfContingency: {from: ficha.data_contingencia, sheet: "Data da Contingência", as: date}
      # ... about forty fields in all; `sheet` names the master tab's column used during the transition
    parties:
      - {type: AUTOR,  role: autor,  tax_id_na: empty}
      - {type: RÉU,    role: reu,    required: true}
      - {type: CORRÉU, role: correu}
    checks:
      - {rule: tax_id_digits}                                # 11 or 14 digits, and check digits (D-GS5)
      - {rule: not_before, field: dateOfContingency, than: dateFilling}
      - {rule: not_applicable_is_empty, fields: [request, realCause1]}
    vocabularies: vocabularies/brainlaw.yaml                 # the client's thirteen lists
```

The values (`Ativo`, `Encerrado`) are placeholders until checked against the client's `Situação` list. A case has a
`closed` status but no closing date today; `closed_at` is a new column, set when a case is closed.

- **Conversions** (`as`) are a closed list in code, each a pure function with tests: `date`, `amount_br`, `uf` (the
  bot's `state_mapper.py` table), `list` (`;` separated in the spreadsheet), `code_prefix` (the office's "4 - Casos de
  ..." labels reduced to their code). A template names them; it cannot add one.
- **`suggest: leitor`** adds the field to the Leitor's extraction for cases of a carteira using this system, with the
  vocabulary as its closed choices. Fields without it are never sent to the model.
- **A check blocks the case, not the lote.** A case that fails a check is listed with the field and the reason and is
  not sent; the rest of the lote goes on. A value outside a vocabulary is a check like the others, so the 422s Brainlaw
  returns today are caught before the call.
- **Publication rules.** A carteira bound to `brainlaw` without the connection, a field that names an unknown
  conversion or vocabulary, or a required field with no source blocks publication, as a missing connection does
  (H17).

## What people see

- **On the case page**, a "No cliente" block: the `Pasta`, the state in Brainlaw (entregue, pendente, recusado,
  bloqueado, ausente), the last delivery (date, lote) and, when refused or blocked, the sentence of the answer table
  with the field to fix. The client record's fields show their source (ofício, pessoa, planilha) and who confirmed them.
- **In the deadline task**, the "Ficha do cliente" part: the Leitor's suggestions with their excerpts, the value
  lists to choose from, the risk level with its reason.
- **The lote page** (the approval task, then the lote's history): counts by state, the cases with their changed fields
  and sources, the blocked cases with their reasons, and each case's outcome after release. It replaces the XLSX
  reports in `cases_log`; a lote is known by its id, never by a file name.
- **In the master spreadsheet, during the transition**, three columns the platform owns, written by `Pasta` with the
  `register` rules (a value a person changed there is not overwritten): *Situação no cliente*, *Última entrega*,
  *Mensagem*.
- **In the office room**, the Remetente's desk shows the lote waiting for approval and the deliveries in progress; its
  failures (inventory unreadable, connection suspended) are its desk's, not the Controladoria's.
- **Office events**: one per lote step and one per delivery, with the case code as the business id and no field
  values. Party names and CPF/CNPJ never go to events, alerts or logs.

## Governance

- **The office writes into its client's system.** Every write to Brainlaw is an effect approved by a person of the
  `relato` role, executed only on the approved content, with intent and receipt. A removal is protected, confirmed on
  what Brainlaw itself shows, by a second person. Today the only approval is renaming a file to `ready`.
- **Accounts.** Three act for this carteira: the Workspace operator account (reads the master tab, writes its three
  columns), the office's model key (the Leitor), and the Brainlaw integration account (reads the inventory, writes
  processes). In the [access map](ROADMAPS/ROADMAP_ACCESS_MAP_2026-12-22.md) Brainlaw is the first system that is not
  Google; its account mode, an integration account issued by the client's system to the office, is a new line in
  AM0's table, and each case delivered is a touched record at the file level (AM2, AM4).
- **Data.** Client records hold party names, CPF/CNPJ and case values: tenant tables under forced row-level security,
  visible under the case's carteira grants. The ledger keeps digests and outcomes, not payloads. The model reads only
  the fields marked `suggest: leitor`, after the conflict is cleared, under the carteira's `model_restrictions`.
- **Credentials.** The integration login is in the secret store only: not in `.env`, the template or a document. It
  is changed when the bot is switched off (the current one also lives on the bot's server).
- **Audit.** Lote approvals and cancellations, removal confirmations, client record confirmations and the
  connection's changes go to the trail with their author; deliveries are in the effects' receipts.
- **"Nothing to send" and "could not check" never look alike.** An unreadable inventory or spreadsheet stops the lote
  with its reason; an empty read is an error, never an empty portfolio. The bot's R6 and SIGO's September incident
  taught the same lesson.

## What to bring, rewrite or leave

| Google Submissions | Verdict | Where it goes |
| --- | --- | --- |
| `config/field_mappings.yaml`, `config/payloads.yaml` (outside git) | **Rewrite** as the template's `client_systems.brainlaw` section; the spreadsheet column names become the transition's `sheet` sources. | `templates/juridico_oficios/template.yaml` |
| `docs/API_TAXONOMY_2025-10-11.md` | **Bring** the thirteen lists as data, checked against the live swagger and a recent inventory before use. | `templates/juridico_oficios/vocabularies/brainlaw.yaml` |
| `modules/payload_manager.py` | **Rewrite** as the payload builder and the closed list of conversions. Keep its date, number, `;` list and parties logic, and the Legal One fallback of `control.preprocess_sheet_data` (used by the import too). | `services/client_payload.py` |
| `modules/state_mapper.py` | **Copy** the state table (pure data), recorded as a copy. | the `uf` conversion |
| `modules/payload_validator.py`, `field_validator.py`, `dtype_validator.py` | **Rewrite** as the template's `checks`, which block a case instead of warning. Keep: `n/a` per party, CPF/CNPJ length, contingency not before filing. | `services/client_checks.py` |
| `modules/API_class.py` | **Rewrite** as `connectors/brainlaw.py` under the effects contract: token cache, tolerant token parsing, headers per call, answer table, lookup by `GET`, `httpx` (already pinned, used by `connectors/gemini.py`). | `connectors/brainlaw.py` |
| `modules/process_cases_modules.py` | **Keep the knowledge, leave the code**: its classification of answers (incident R2 to R5) becomes the answer table; the loop, the sleeps and the insert-then-update fallback are not brought. | |
| `main.py`, `control.py`, `read_control_data.py`, `yellowpages_class.py`, `log_funcs.py`, `gsheets.py`, `validation_reporter.py`, `verify_drive_upload.py` | **Leave.** Workers, bindings, the ledger, the case page and the lote page replace them. | |
| `tests/test_payload_new_fields.py`, `test_delete_flow.py`, `test_error_reporting.py` | **Port the cases**, not the files: each behaviour becomes a parametrized case of the new services' unit tests, on synthetic data. | `tests/test_client_*.py` |
| `stress_test_responses/*.json` | **Use** as recorded answers for the connector's tests (401, 404, 409, 422, 400), after checking they hold no real data. | test fixtures |
| `docs/` incident, delete and update roadmaps, `docs/UPDATE_API_2026-10-02/swagger.json` | **Keep as references** in the bot's repository; link them from the connector's docstring. | |
| Notebooks, `old_codes/` | **Leave.** | |

No new dependency: the connector uses `httpx`, and everything else extends services that exist.

## Bringing it over

Small steps, each verifiable on its own. The bot keeps running, untouched, until the last one. The first two serve the
whole ofícios project, not only the delivery: without them, the founder customer's ofícios on known processes open
duplicate cases.

| Step | Work | Verified by |
| --- | --- | --- |
| GS0 · Sample and contract | With the office: an anonymized extract of the master tab (every column, and the known failures: `n/a`, empty Réu, `/` in `Pasta`, contingency before filing, a risk label), a few ofícios of the carteira with the client fields people would fill for them, and the expected payload or block for each. Brainlaw's answers to Q1 to Q3 asked again. | The sample and its expected results written down before any code. |
| GS1 · Pasta and import | `case_keys` (D-GS1), the `Pasta` asked at clearance for a carteira with a system, the import script, the check against the inventory (read-only). | Tests: import is idempotent by `Pasta`; an ofício on an imported CNJ links instead of opening; another tenant sees nothing. In simulation on the real tab: every Brainlaw `Pasta` is a case, the 11 incident `Pasta`s are the only ones Brainlaw lacks. |
| GS2 · Rules | `services/client_payload.py` and `services/client_checks.py` from `client_systems.brainlaw`. Pure, no I/O. | Unit tests per conversion and check; the bot's cases ported; the sample gives the bot's payloads for the rows it accepts. |
| GS3 · Client record | The record on the case with each field's source, `client_record.mark_pending` on the flow's events, the Leitor's new fields with the vocabularies, the "Ficha do cliente" part of the deadline task. | A synthetic run: an ofício opens a case, the Leitor proposes órgão, pedido and determinações from the lists with excerpts, a person confirms, the case is pending. |
| GS4 · Connector and ledger | Connection kind `brainlaw`, `.env` environments, the login in the secret store, `connectors/brainlaw.py` (token, budget, answers, lookup), `delivered_records` seeded from the inventory. | Tests on recorded answers; a read-only check in production: the inventory read matches the 371 `Pasta`s of the 2026-12-18 evidence. |
| GS5 · Delivery | `relato_lote`, `relato_entrega`, the removal flow, the desk and station, the `portfolio` binding of the transition, the publication rules. | A synthetic lote with one insert, one update, one blocked case and one removal; a case edited after approval ends `changed`; nothing is sent before approval; a refusal does not touch the ofício's run. |
| GS6 · Panel | The "No cliente" block, the lote page, the three columns in the master tab, the desk in the room. | Frontend tests on what the person sees; no field value in events or alerts. |
| GS7 · Parallel run | The carteira in **simulation** on the real tab and inventory (both reads run for real in simulation; nothing is written). | Over two to four weeks of the bot's real submissions: the lote Andar 42 would have sent against the rows the bot sent that were not identical repeats; every difference explained; the 11 incident `Pasta`s proposed as inserts. |
| GS8 · Switch | First real lote approved in Andar 42 with the office; the bot's service stopped; its control files and reports archived read-only; the integration login changed. | A week of lotes in Andar 42 only, the inventory after each matching the ledger. |

GS0 and GS2 can start now. GS1 belongs before the founder customer's ofícios are read for real (FC7's parallel
pilot), whatever is decided about the delivery. GS3 to GS6 extend pieces already built locally (sheets FC4, flows and
effects FC3, extraction and deadlines FC5, the room FC6); their timing is a matter of priority (D-GS7).

## Decisions to take

Decided on 2026-12-22: the submission is part of the ofícios project, for the client's carteira, not a project of its
own.

| Id | Decision | Proposed | Who |
| --- | --- | --- | --- |
| D-GS1 | How a case carries its `Pasta`: an external key, or a case code in the office's numbering. | An external key (`case_keys`); the office's numbering connected later. | Product and the office |
| D-GS2 | What starts a lote: the carteira's calendar, a person, or every change. | The calendar (the office's submission days), plus "Preparar envio" for urgent cases. Every change would send half-confirmed records. | The office |
| D-GS3 | When the assessment fields leave the master spreadsheet for the case page. | After GS8, once the office trusts the case page; the spreadsheet then becomes a register the platform writes. | The office |
| D-GS4 | How a removal is asked, and whether a second person confirms it. | Asked on the case, never inferred from a missing row; confirmed by someone other than who asked. | The office |
| D-GS5 | Whether checks go beyond the bot's: CPF/CNPJ check digits, vocabulary as a block. | Yes to both, measured on GS0's sample first, so no case Brainlaw accepts today is blocked without a reason the office agrees with. | The office and engineering |
| D-GS6 | Where the seventh desk goes in the room (three by two today), and whether `relato` is a new team. | A seventh desk in a row of four; the role given to some of the Controladoria's people. | Product and the office |
| D-GS7 | When GS3 to GS6 happen relative to the ofícios homologation (FC7). | GS1 before FC7's pilot; GS3 to GS6 after it starts, since both need the same people. | Product |
| D-GS8 | What to do with the bot's history (`case_processing_log.csv`, reports since 2025-10-30). | Import nothing but the portfolio itself (GS1); keep the history read-only for audit. | The office |
| D-GS9 | Whether the Leitor suggests the risk level, or only the descriptive fields. | Suggests it, with its reason from the client's table; a person always decides. Revisit after GS7 with how often people kept the suggestion. | The office |
