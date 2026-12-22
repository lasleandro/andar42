# SIGO's conflict screening as an Andar 42 node

**Date:** 2026-12-22
**For:** the Andar 42 team deciding how the founder customer's current conflict screening (the SIGO project
`sigo_orders_info_retrieval`, a.k.a. "TheCupid") becomes part of the ofícios template.
**Status:** analysis and proposal. Nothing is built; the SIGO repository was read, not changed.
**Sources:** `sigo_orders_info_retrieval` at `origin/master` 038ce37; Andar 42 at `main` 066622c plus the working tree
of 2026-12-22. Companion analysis, with the whole workflow both proposals fit in:
[Google Submissions in the ofícios workflow](GOOGLE_SUBMISSIONS_AS_A_FLOW_2026-12-22.md).

## Summary

SIGO is two long-lived Python scripts that already run for the founder customer: a **collector** that copies the
controladoria mailbox into MySQL and a local folder, and a **matcher** that OCRs every attachment, looks for the
office's clients, process numbers, órgãos and e-mail addresses in the text, labels each document with a risk level,
and appends the result to the "conflitos" Google Sheet, where people do the actual conflict review.

Andar 42 already does everything around that search, and does it on stronger ground: mailbox reading with a history
cursor and Pub/Sub (`services/mailbox_sync.py`), entries stored once, linking by CNJ number (`services/linking.py`),
a conflict decision taken by a person (`conflict` task in `templates/juridico_oficios/flows/oficio_intake.yaml`),
and nothing written outside before that decision clears (H03). What Andar 42 does **not** have is the search itself:
today the `conflitos` person decides with nothing but the entry in front of them. The Recepção desk's agent (Triador)
is even described in `office.yaml` as "cruza a entrada com os casos e a planilha de conflitos", which no capability
does yet.

So the proposal is not to port SIGO as a service. It is to bring its **one valuable idea, the search of the client
base, as one read-only capability** (`conflict.screen`) run by the Triador before the conflict task, with:

- the client base read through a new **sheet binding** (later, other sources such as the office's legal system),
  indexed in a tenant table instead of reread from Sheets every five minutes;
- the document text taken from what Andar 42 already reads, plus an **OCR step** for scans, which is the open
  decision D-16 and which SIGO proves the office needs;
- the matching rules written as a **versioned policy in `template.yaml`**, with each hit carrying its evidence
  (source, page, excerpt), shown to the person in the conflict task, never deciding for them.

The collector, the MySQL tables, the flat control files, the Sheets writer and the schedulers are not brought over:
each has a counterpart in Andar 42 already. The matcher's rules are brought over only after the precision problems
listed in [How SIGO matches](#how-sigo-matches) are fixed, and only once they are measured against SIGO's own
history in a parallel run.

## What SIGO is today

Two processes, each a `schedule` loop of five minutes started by hand, each writing its PID and redirecting its
stdout to a file:

```
Gmail (OAuth token of one user)
   │  DataCollector_v3.py: list ids "after:today" (or since 2018, at random 1 in 5 ticks),
   │  diff against MySQL, fetch new messages in chunks of 100
   ▼
MySQL Screening (one row per message) + Attachment ; files in _attachments/<mail_id>/
   │  TheCupid.py: read the whole Screening table every tick, minus one internal sender,
   │  minus ids in _match_control/verified_emails.dat and those failed twice
   ▼
per attachment: pdfium/pdf2image → pytesseract (default English model) → unidecode, lower case
   │
   ▼
match against the "clientes" Google Sheet, reread every tick
   │
   ▼
risk label per document → append to the "conflitos" sheet + local CSV ; failures → "erros" sheet
```

| Part | Files | What it does |
| --- | --- | --- |
| Collector | `DataCollector_v3.py`, `_modules_mail/orchestra_module.py`, `Gmail_module.py`, `db_functions.py` | Lists Gmail ids by date range, keeps them in `_collect_control/mid_base.csv`, stores new messages and attachments (all but `.jpg`/`.png`) in MySQL and on disk. Extracts `case_id` from `[n-nnn]` in the subject and process numbers from the body with six regexes. |
| Client base | `_modules/genfuncs.py`, `read_sheets.py`, `gsheets.py` | Reads the "clientes" sheet: `Pasta`, `Número de CNJ`, `Cliente principal / Contato / Nome/razão social`, `Órgão`, `Cliente principal / ... / E-mail`. Normalizes (no accents, lower case) and builds six lookup lists. The column names look like an export of the office's legal system (to confirm: D-SC4 below). |
| Text | `_modules/extraction_funcs.py`, `regex_funcs.py` | OCR of every page (500 dpi up to five pages, 2x scale above), then process numbers and e-mail addresses found by regex. |
| Matching | `_modules/match_rules.py`, `thematchjob.py` | Six searches and a four-level risk rule (next section). Maps each hit back to the client rows (`Pasta`) it came from. |
| Control | `_modules/themainjob.py` | Oldest first, two tries per run with backoff, two runs at most; processed and failed ids kept in flat files. |
| Output | `_modules/write_sheets.py` | Appends one row per document to "conflitos" (33 columns: message metadata, every hit list, `customer_ids`, `risk`, OCR size and pages, timing); failed messages to "erros". |
| Outside the running loop | `EmailsMatching.py` (TF-IDF classifier of standard e-mails), `RememberAdvModule.py` (most frequent internal lawyer per case), `themainjob_old.py`, `themainjob_stable.py`, `logging_match_stable.py`, `TheCupid_firstrun.py` (batch backfill) | The first two import modules that are not in the repository and cannot run as they are. Their ideas are noted in [What to bring, rewrite or leave](#what-to-bring-rewrite-or-leave). |

State lives in five places: MySQL, the attachments folder, the control files under `_collect_control/` and
`_match_control/`, the three Google Sheets, and the daily CSVs under `_data/`. Credentials are files under
`_credentials/` (a Gmail user token, a Sheets service account, MySQL credentials in a Python module). There is no
tenant: the office's domain and an internal address are written in the code.

The repository records one serious incident (`docs/roadmap-sheet-data-loss-fix.md`): a failed read of "conflitos"
came back as an empty table, the writer took it for an empty sheet and resized it, and the sheet lost its history
(2026-09-02). The code was fixed; the restore of the lost rows was still pending when the document was written.

## How SIGO matches

Both the OCR text and the client base are reduced to plain lower case without accents. Then, per attachment:

| Search | Rule in the code | Counts toward |
| --- | --- | --- |
| Full client name | the client's name is a substring of the text | high |
| Process number, as written | a number found by the six regexes equals one in the base | high |
| Process number, digits only | the same without `.`, `-`, `/` | high |
| E-mail address | an address found in the text equals one in the base | high |
| First name | a word of the text equals the first word of a client's name | medium, only with an órgão |
| Órgão | the órgão is a substring of the text | medium (with a first name) or low (alone) |

`risk_assessment` returns `high risk` when any "high" search hits, `medium risk` when an órgão and a first name both
hit, `low_risk` when only an órgão hits, and `zero_risk` otherwise. Every hit is mapped back to the `Pasta` of the
rows it came from (`customer_ids`), and the row written to "conflitos" carries all of it, so a person reviews the
hits, not only the label.

### What not to carry over as it is

Reading the code against the office's material, these are the problems to fix before the rules run in Andar 42.
None of them is a reason to doubt the approach; each is a defect of the implementation.

1. **Substring without word boundaries.** `customer in clean_text` and `orgao in clean_text` match inside other
   words: a client named "Sol" hits "solicita", a company "Ita" hits "itaú" and "capital". Short or common names flood
   the review with false positives; long names miss after a single OCR error.
2. **First names are a homonym generator.** "maria", "jose" or "joao" match almost every ofício. The code already
   keeps them out of "high", but in the "conflitos" sheet they still appear in `customer_ids` for every row. Andar 42
   decided the same principle for linking (H02: a name does not tell two people apart).
3. **Unescaped regular expressions.** `detect_customer` joins the hits with `|` and passes them to
   `str.contains` as a regular expression. A `.` in a process number matches any character, so the `Pasta` list can
   name rows that do not hold the number; a name with `(` or `+` raises and sends the message to the retry and error
   path.
4. **Only attachments are read.** The message body is never matched. A message without an attachment is marked
   processed with no result row, so an ofício pasted in the body is never screened.
5. **Every attachment is treated as a PDF.** Only `.jpg` and `.png` are left out at download. A `.docx`, `.xlsx`,
   `.zip` or `.p7s` (signed documents) makes pdfium fail, which costs two runs of retries before the message lands in
   "erros".
6. **OCR in the wrong language.** `lang` is never set, so Tesseract reads Portuguese with its English model. Accents
   are dropped later anyway, but `ç`, `ã` and the ordinal marks become noise inside names and numbers.
7. **Scanned and digital PDFs are OCR'd alike.** A PDF that already has a text layer is rendered and read again,
   which is slower and less exact than taking its text.
8. **Four labels spelled two ways** (`high risk`, `low_risk`). Harmless in a sheet, a trap for any consumer.
9. **Times shifted by three hours by hand** instead of being stored in UTC and shown in São Paulo time.
10. **Personal data in logs and stdout.** Hit lists (client names, e-mail addresses) are printed and logged on
    every document. Andar 42's rule is no party names or message text in logs (FC roadmap §7).

What SIGO gets right, and Andar 42 should keep: the client base is the office's own, curated by the people who do the
review; every hit is shown with the value that matched; the person, not the program, decides; and process numbers are
compared both as written and as digits only, which survives OCR punctuation errors.

## What Andar 42 already covers

Most of SIGO has a counterpart in Andar 42, built on the platform's guarantees (tenant, row-level security, trail,
idempotency). Only the search and the OCR are missing.

| SIGO | Andar 42 | Gap |
| --- | --- | --- |
| Collector: date-range listing, diff against MySQL, chunks of 100 | `services/mailbox_sync.py`: history cursor, Pub/Sub push, periodic resync, entries unique by mailbox and message id (H08) | None. |
| `Screening` and `Attachment` tables, `_attachments/` folder | `entries` and `document_references` (`models/cases.py`); bytes read from Gmail on demand (`Workspace.read_attachment`), filed in Drive with their sha256 after clearance | None. No local copy of documents is needed. |
| `case_id` from `[n-nnn]` in the subject, process numbers from the body | `services/linking.py`: the template's CNJ pattern in the subject and text, or the `reference` field of a spreadsheet entry | SIGO's six regexes accept older and partial formats; worth comparing on the office's sample (D-SC3). |
| `_match_control/*.dat`, retries with backoff, "erros" sheet | The flow worker: leased wake-ups, growing delay, `FLOW_MAX_ATTEMPTS`, run marked `failed` for a person; a connector's `unknown` route | None. |
| Schedulers, PID files, stdout redirect | `worker_app.py` behind `/health/live`, heartbeat, Azure Monitor rules | None. |
| "clientes" sheet read with a service account | Sheet bindings (`services/sheets.py`): a mapped tab, rows keyed by business id, never by row number | The purposes are `intake` and `register` only (`SHEET_PURPOSES`). A read-only client base is a new purpose. |
| OCR (Tesseract) | `services/extraction.py`: `pypdf` text layer only; a scan is `unreadable` and goes to a person (H04). D-16 chooses Gemini reading or an OCR step | **Missing.** SIGO shows that the office's ofícios arrive as scans. |
| The six searches and the risk label | Nothing. `entry.propose_link` searches Andar 42's own cases by reference, then by `party_name` of a spreadsheet entry | **Missing.** This is the node. |
| "conflitos" sheet as the review screen | The `conflict` human task (role `conflitos`, decisions `cleared` / `blocked`, due P1D) in the panel and the office | The task shows the entry but no search result. |
| `RememberAdvModule`: the lawyer who usually handles a case | `services/assignment.py`: continuity (the member who already follows the case), queue or distribution | None. Continuity covers the idea. |
| `EmailsMatching`: TF-IDF class of standard e-mails | Nothing yet. Close to "Recepção: identify the kind of entry" in the project document | Out of scope here; note for the Recepção desk. |

The conflict decision in Andar 42 is already where the project document wants it: "Buscar partes e possíveis
conflitos. A pesquisa ajuda a decidir. Exigir decisão do habilitado" (Projeto v2, "Regras de reconciliação"). And the
Cadastro function is specified as "IA, regras e pessoa: propor partes, buscar conflitos e confirmar liberação"
(Projeto v2, "As dez funções"). Today only the "pessoa" part exists.

## The node: `conflict.screen`, run by the Triador

### What "agent" means here

In Andar 42 an agent is a desk's worker that runs **explicit, narrow capabilities over the project's connections**
(`office.yaml`: `agent: {name, kind: rules | ai, does}`). It never picks its own actions, credentials or recipients;
the flow names the capability, the catalog declares what it reads and writes (`touches`), and a person decides.
External assistants reach Andar 42 by MCP, read-only (BYOA). So "SIGO as an agent connecting to systems" becomes:

- one capability, `conflict.screen`, that **only reads**: the entry's message and attachments (Gmail), the
  office's client base (Sheets, through an index), and Andar 42's own cases and parties;
- run by the **Triador** at the Recepção desk, whose description in `office.yaml` already promises it
  ("cruza a entrada com os casos e a planilha de conflitos");
- its result shown to the `conflitos` person in the conflict task, who still clears or blocks.

Each further system the office's conflict search should reach (the legal system the "clientes" sheet seems to be
exported from, a CRM) is a new **source** of the same index, behind its own connection kind, not a new node.

### Where it sits in the flow

A new version of `oficio_intake` adds one node before the conflict task, on both paths that reach it:

```yaml
  by_link:
    when:
      - {ref: propose.link, equals: confirmed, then: attach}
      - {ref: propose.link, equals: new, then: screen}      # was: conflict
    otherwise: triage
  triage:
    routes: {existing: attach, new: screen, discard: discard}   # was: new: conflict
  screen:
    type: connector.call
    title: Pesquisar conflitos
    capability: conflict.screen
    inputs: {entry: inputs.entry}
    routes: {ok: conflict, unknown: conflict, denied: conflict}
```

Every route leads to the person: the screening never clears or blocks, and a failure (base unavailable, document
unreadable) only makes the task say so. This keeps H03 intact (nothing written outside before clearance) and needs
no change to the publication rules. A `decision` on `screen.level` could later give a `high` result a shorter due
time through a second task node; that waits for the office to ask for it (D-SC5).

**Only new processes reach it, once the portfolio is imported.** On the first day the founder customer's existing
processes (about 380 in its client's carteira alone) are not cases in Andar 42. Without them, every ofício on a known
process finds no link, goes to `screen` and to the conflict task as new, and opens a duplicate case. The Google
Submissions analysis therefore imports the existing portfolio as cases before the ofícios are read for real (its step
GS1): an ofício on an imported process is then linked by its CNJ number, attached, and not screened (D-SC6), and the
screening and the conflitos team see only what is really new.

`office.yaml` adds `screen` to the Recepção desk's nodes. `vocabulary.yaml` adds its phrase and place, for example
`screen: {term: entrada, where: {sheets: base_clientes, gmail: caixa}, phrase: {pt-BR: pesquisou conflitos da
entrada}}`. The capability is declared in `flows/registry.py`:

```python
"conflict.screen": Capability(WORKSPACE, _ENTRY, {"level": "text", "screening": "reference"}, reads=True,
                              verb="validated", object="entry",
                              touches=(Touch("gmail", "read"), Touch("sheets", "read"), Touch("andar42", "read"))),
```

Because it only reads, a run in simulation executes it for real. That is what makes the parallel run with SIGO
possible ([Bringing it over](#bringing-it-over)).

### The client base: a sheet binding and an index

- **A third sheet purpose, `clients`**, read-only, next to `intake` and `register` (`SHEET_PURPOSES`). The binding
  maps the office's columns to field names: key column `folder` (SIGO's `Pasta`), and `reference`, `client_name`,
  `issuer` (órgão), `email`. Mapping, not code, absorbs the office's column names, as for the other sheets.
- **An index table**, `conflict_index_rows` (tenant, project, source, business id, normalized values, `read_at`),
  refreshed by the intake worker on `MAILBOX_SYNC_SECONDS` and when the Drive channel of the sheet fires, as the
  intake spreadsheet already is. Screening reads the index, never Sheets, so a run does not wait on Google and
  thousands of runs do not reread the base.
- **A failed read keeps the last good index.** It never replaces it with an empty one: that is exactly the SIGO
  data-loss incident. A layout error (a mapped column missing) stops the refresh and appears in the project's health.
  The screening records the index's `read_at`, so the person sees "base lida há 3 dias" when the refresh is stuck.
- **Andar 42's own cases are a second source**: `cases.reference` and `parties.name_key` of the project's earlier
  cases, which grow as the office uses the product and in time can replace the sheet. With the portfolio import
  (Google Submissions, GS1) this source holds the imported processes and their parties from the first day.

### The text: one reader for screening and extraction

Screening needs the text of the message and of every attachment **before** anything is filed, while
`services/extraction.py` reads the case's documents **after** filing. Both should share one function, page by page:

1. a text document: its text;
2. a PDF with a text layer: `pypdf`, as `extraction.pdf_pages` does today;
3. a PDF without one, or an image (`.jpg`, `.png`, `.tif`, which SIGO drops but scanned ofícios often are): OCR;
4. anything else (`.docx`, `.zip`, `.p7s`): not read, and listed as such in the result, so the person knows the
   screening did not see it.

The OCR step is decision D-16. For screening, a **local Tesseract with the Portuguese model** (`por`) in the worker
image is the better default: the material of an entry not yet cleared stays in Andar 42 (see
[Governance](#governance)), it costs nothing per page, and SIGO's use on this office's ofícios since 2023 shows it is good
enough to find names and numbers. D-16 can still choose Gemini for extraction after clearance; the two are
independent. Page texts can be kept per document (sha256-keyed, tenant-scoped, same protection as `entries.body_text`)
so the extraction after clearance does not OCR the same pages again.

### The rules: a versioned policy in the template

The searches are a pure function over (text, index) in a new `services/conflict_screening.py`, configured by the
template, so another office's template can change the weights without code:

```yaml
conflict_screening:
  policy_version: "default-1"
  read: [message, attachments]
  ocr_language: por
  searches:
    - {name: reference, level: high}           # CNJ number, compared as its 20 digits
    - {name: email, level: high}                # exact address
    - {name: client_name, level: high, min_tokens: 2}
    - {name: first_name_with_issuer, level: medium}
    - {name: issuer, level: low}
```

The fixes from [What not to carry over](#what-not-to-carry-over-as-it-is) are part of the function, not options:
names compared as whole token sequences (no substring), a name of one token never "high", process numbers normalized
to digits with the CNJ check digit validated, no regular expressions built from data, labels from a closed list
(`high`, `medium`, `low`, `none`), and the levels of the policy computed from hits, never the other way round.

**The carteira's own client is context, not a hit.** In a carteira whose client is the **addressee** of the ofícios
(the founder customer's main carteira: the client company is the defendant or the recipient of every order), the
client's name, CNPJ and e-mail domain are in every document, so SIGO's `client_name` search would mark every entry
`high` and the level would mean nothing. The question the conflitos team actually asks there is about the **other**
parties: is the requesting authority, the person or account the order targets, or another company named in it also a
client of the office, or adverse to one? So:

- each carteira may declare its client's identities (names, CNPJs, e-mail domains) as `addressee`, in the
  carteira's settings, not in the template;
- when the entry's carteira is known (by its mailbox, or by the link proposal), hits on that carteira's own
  identities are recorded as context ("destinatário: cliente da carteira") and do not count toward the level;
- when it is not known, they stay hits, labelled with the carteira they belong to, at `low`: an ofício addressed to
  another client that names this one is exactly what the search is for.

What counts as a conflict for an addressee carteira is the conflitos team's to say (D-SC1, D-SC8).

### What it records and what the person sees

- `conflict_screenings`: one per run of the node (tenant, entry, policy version, index `read_at`, level, documents
  read and not read).
- `conflict_hits`: one per hit (search, the matched value, the index row or case it points at, the document, page
  and an excerpt of the text around it, at most a few hundred characters).
- The flow gets `screen.level` and `screen.screening` (a reference). The run state carries no names, as the flow
  layer requires.
- The panel's task detail (`services/panel.py`, `task_detail`) adds the screening to the conflict task: the level,
  the hits grouped by client row or case with their excerpts, what was not read, and how old the base is. The
  decisions stay `cleared` and `blocked`. The office may want a reason required to clear a `high` result
  (story 03 of the project document asks for a justification): D-SC5.
- The office event says "Triador pesquisou conflitos da entrada" with the level and counts, never a name.

## Governance

- **Reading before clearance.** The project document asks for "uma entrada restrita antes de abrir o caso" and a
  search of parties and possible conflicts on it. Screening reads that restricted entry inside Andar 42 and writes
  nothing outside, which fits. Sending its documents to the office's model before the conflict is cleared is a
  different matter: it is the office's call (D-SC2), and the default above (local OCR, rules, no model) does not need
  it.
- **Who sees the hits.** Hits name clients and other parties. They are shown only on the conflict task, to whoever may
  decide it, and on the case page once the case exists, under the same grants as `parties`. They never go to events,
  alerts, logs or the run state. The MCP channel does not return them in P0 (answers without document content).
- **Tenant.** The index, screenings and hits are tenant tables under forced row-level security, like every other
  table. The client base of one office is never searched for another's entry.
- **Audit.** A refresh of the index and each screening go to the trail (who: the agent; what: the policy version and
  counts). The decision on the task is already audited, with its author.
- **No silent empty base.** A screening against an index never read, or read longer ago than a limit, returns its
  `unknown` route with a reason, and the task says the search did not run. "Nothing found" and "could not search"
  must never look alike: SIGO's incident came from that confusion.

## What to bring, rewrite or leave

Andar 42 reuses other projects by copying code and recording each copy (`docs/COPIED_FROM_KIRYA_2026-12-21.md`).
From SIGO almost nothing is copied as it is: the rules are kept and the code rewritten. File by file:

| SIGO | Verdict | Where it goes |
| --- | --- | --- |
| `_modules/match_rules.py` | **Rewrite** from its rules, with the fixes above. It is 58 lines; the value is the rule table, not the code. | `services/conflict_screening.py`, tested on synthetic samples |
| `_modules/genfuncs.py` (`read_customer_database`) | **Rewrite** as the sheet binding's mapping and the index refresh. Keep its normalization (accents, case, digits of process numbers) and its refusal to run on a failed read. | `services/sheets.py` (purpose `clients`), new `services/conflict_index.py` |
| `_modules/extraction_funcs.py` | **Rewrite** as the OCR branch of the shared text reader. Keep the page-by-page render and the resolution choices; add `lang="por"` and skip pages with a text layer. | `services/document_text.py`, used by screening and `extraction.py` |
| `_modules/regex_funcs.py`, `_modules_mail/regex_funcs_mail.py` | **Compare, then decide.** Run SIGO's six process patterns and the template's CNJ pattern over the office's sample; add to `template.yaml` only the formats that occur. | `template.yaml` `link.reference_pattern` |
| `_modules/thematchjob.py` | **Leave.** Its loop and the `Pasta` mapping become the screening function's output; the DataFrame plumbing has no counterpart. | |
| `_modules/themainjob*.py`, `TheCupid*.py`, `DataCollector_v3.py` | **Leave.** The flow worker and the intake worker replace them. | |
| `_modules_mail/*` (Gmail, MySQL, orchestration, logging) | **Leave.** `mailbox_sync.py`, `connectors/workspace.py` and the platform's logging replace them. | |
| `_modules/write_sheets.py`, `gsheets.py`, `read_sheets.py` | **Leave**, with one lesson kept: a failed read is an error, never an empty table. | |
| `_modules_mail/RememberAdvModule.py` | **Leave**; `services/assignment.py` covers continuity. | |
| `_modules_mail/EmailsMatching.py` | **Leave for now.** A classifier of entry kinds belongs to the Recepção desk later, if the office wants it. | |
| Notebooks, diagnostics, conda files | **Leave.** | |

What is brought over is therefore three small modules' worth of logic, rewritten under Andar 42's conventions
(type hints, tests at the lowest layer, no data in logs), plus one system dependency in the worker image
(`tesseract-ocr` with `tesseract-ocr-por`), `pytesseract`, and `pypdfium2` (or an equivalent page renderer), each added to
`requirements.txt` pinned.

## Bringing it over

Small steps, each verifiable on its own. SIGO keeps running, untouched, until the last one.

| Step | Work | Verified by |
| --- | --- | --- |
| SC0 · Sample | With the office: an anonymized extract of "clientes" (a few dozen rows), 20 to 30 ofícios SIGO screened, with its "conflitos" rows and the decision people took on each. | The sample and its expected results written down before any code (as `samples/intake_samples.yaml` does). |
| SC1 · Rules | `services/conflict_screening.py`: normalization, the five searches, the levels from the template's policy. Pure, no I/O. | Unit tests per search, including SIGO's false positives (substring, first names, `.` in numbers) as cases that must not hit, and a mention of the entry's own addressee client recorded as context, not as a hit. |
| SC2 · Text | `services/document_text.py`: text layer, OCR fallback in Portuguese, unread types listed. `extraction.py` moves to it with no change of behaviour. | Tests on one digital PDF, one scan, one image and one `.docx`; the existing extraction tests unchanged. |
| SC3 · Index | Sheet purpose `clients`, `conflict_index_rows`, refresh in the intake worker, last good index kept on failure, migration with row-level security. | Tests: a failed read keeps the index; a missing column is a layout error; another tenant sees nothing. |
| SC4 · Node | `conflict.screen` in the catalog, its connector, `conflict_screenings` and `conflict_hits`, `oficio_intake` version 2, Recepção desk, vocabulary. | A synthetic run: a new entry naming a client reaches the conflict task with a `high` screening; the flow still waits for the person; nothing is written outside (H03). |
| SC5 · Panel | The screening on the conflict task (level, hits with excerpts, unread documents, base age) and on the case page. | Frontend tests on what the person sees; no name in events or alerts. |
| SC6 · Parallel run | The founder customer's project in simulation, reading the same mailbox as SIGO, **after the portfolio import** (Google Submissions GS1), so known processes are linked rather than screened. | For two to four weeks, every entry's level compared with SIGO's row for the same message: what Andar 42 finds that SIGO missed, what it drops, why. Agreement on `high` before going on. |
| SC7 · Switch | The `conflitos` team decides in the panel instead of the sheet; SIGO is stopped; its "conflitos" sheet kept read-only as history. | A week of decisions in Andar 42 only, with SIGO's sheet unchanged. |

SC1 to SC5 fit in the FC roadmap after FC4 (intake) and before FC7 (homologation); SC6 is naturally part of FC7's
parallel pilot. The "conflitos" sheet's history, including the rows lost in September 2026 if they are restored, is
also the best labelled set Andar 42 will have for measuring the rules (the project document's "avaliação contínua").

## Decisions to take

| Id | Decision | Proposed | Who |
| --- | --- | --- | --- |
| D-SC1 | What the office calls a conflict here. SIGO flags any mention of a client; a conflict of interest proper is a new matter **adverse** to a client. The rules find mentions; only people know the side. | Keep "mention" as the search, and say so on the task: "pontos de atenção", not "conflito encontrado". In an addressee carteira, mentions of the carteira's own client are context, not hits (see the rules). | The office's conflitos team |
| D-SC2 | May an entry's documents go to the office's model before the conflict is cleared? | No in the first version: local OCR and rules. Revisit if the model is needed to propose parties. | The office; ties to D-04 and D-16 |
| D-SC3 | Which process number formats occur besides CNJ. | Measure on the SC0 sample; keep only what occurs. | Engineering |
| D-SC4 | The source of the client base: the "clientes" sheet as it is, or the legal system it seems to come from. | The sheet first (a binding, no new connector); the legal system as a second source of the index when the office adopts it in Andar 42. | The office's IT and product |
| D-SC5 | Whether a `high` level changes the task: a shorter due time, a required reason to clear. | Not at first; decide after the parallel run, with the numbers. | The office |
| D-SC6 | Whether entries linked to an existing case are screened too (SIGO screens every message; a known case may bring a new party). | Not at first: a confirmed link already went through the conflict check when its case opened. | The office |
| D-SC7 | Whether OCR runs in the worker (Tesseract) or a document service. Part of D-16. | Tesseract in the worker image for screening. | Engineering, after SC2 on the sample |
| D-SC8 | For a carteira whose client is the addressee of the ofícios: which parties the screening looks for (the requesting authority, the person or account targeted, other companies named), and where the carteira's own identities are declared. | The carteira's settings declare its client's names, CNPJs and e-mail domains; the screening looks for every other party; measured on the SC0 sample. | The office's conflitos team |
