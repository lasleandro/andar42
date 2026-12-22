# Roadmap: The Access Map, from Connectors to Accounts, Resources and Files

**Date:** 2026-12-22
**Status:** Proposed, nothing built. The defaults in §4 are recommendations waiting for the product lead.
**Related:** [office actor network roadmap](../FINISHED_ROADMAPS/ROADMAP_OFFICE_ACTOR_NETWORK_2026-12-22.md) (RA0, the
systems each capability touches; the Rede this map complements), [intake and cases](../INTAKE_AND_CASES_2026-12-21.md)
(the Workspace connection, its checks and the sheet bindings), [flow layer](../FLOW_LAYER_2026-12-21.md) (capabilities,
effects and office events), [SIGO conflict screening analysis](../SIGO_CONFLICT_SCREENING_AS_A_NODE_2026-12-22.md)
(a new resource, the client base, used here as the test of a second template's needs), [project
document](../Andar-42-Projeto-v2-0_2026-12-21.md) (§Como criar o projeto, step 4 "Conexões" and step 7 "Manifesto de
publicação"; §Isolamento, sigilo e ciclo de vida).
**Effort:** 6 to 7 weeks for one backend and one frontend engineer. Indicative.

## Summary

An office that installs Andar 42 hands it a service account with domain-wide delegation. From that moment the
platform can act as several of the office's accounts, in several systems, on many files. Today nobody can see that
reach in one place:

- the **Workspace settings page** lists the operator account, the monitored mailboxes as one line of text, and a
  table of granted scopes per account, but not what each one is used for;
- the **Rede** (actor network) draws which agent read or wrote which system in a period, at the level of a place in
  the template's words ("Drive · pasta do caso"), but not through which account, not in which spreadsheet or
  mailbox, and not before anything has run;
- the **files** the agents touched are scattered over five tables (`cases.drive_folder_id`,
  `document_references.drive_file_id`, `drafts.document_id`, `sheet_rows`, `entries.source_key`), and an effect's
  receipt records some of them in different shapes (`drive:<folder>`, `docs:<id>`, `sheet:<outcome>` with no sheet
  or row).

**Objective.** One **access map** per project that answers, for the office's administrators, its IT and its
auditors, three questions at three levels:

| Level | Question | Example |
| --- | --- | --- |
| **Accounts** | As whom does Andar 42 act, in which system, with which granted scopes? | "Lê o Gmail **como** controladoria@escritorio; escreve no Drive e nas planilhas **como** andar42-operador@escritorio." |
| **Resources** | Which mailboxes, spreadsheets, folders, documents and model can each agent read or write, through which account, and who sees what comes out? | "O Arquivista escreve na **pasta raiz Casos / Ofícios**; o Leitor envia o original ao **modelo do escritório**; só Controladoria vê o resultado." |
| **Files** | Which exact files, rows and messages were touched, by which agent, when, for which case? | "Original OF-2026-0042.pdf: gravado pelo Arquivista às 9h14 como andar42-operador; lido pelo Leitor às 9h15 e enviado ao modelo." |

The first two levels are **declared**: they come from the template, the platform's catalog, the project's mappings
and the connection, so they can be shown and exported before the first entry arrives, which is what an office's IT
asks for before it grants delegation. The third is **observed**: it comes from what the agents actually did, recorded
once per touch.

This roadmap:

- **AM0:** the contract: how each system is reached (account mode), the template's resource slots, and the place
  words bound to them (about 1 week).
- **AM1:** the declared map: a read model joining connection, mappings, template and catalog (about 1 week).
- **AM2:** the touch ledger: every file, row and message an agent reads or writes, recorded once (about 1.5 weeks).
- **AM3:** the view in the settings: accounts, resources, agents and people, with the access manifest (about 1.5 weeks).
- **AM4:** the file level: a resource's files, a file's history, and the case page's "Arquivos" (about 1 week).
- **AM5:** declared against observed: drift, unused reach and excess scopes in the project's health (about 0.5 week).

## 1. Starting point

| Piece | Today | Where |
| --- | --- | --- |
| The connection | One Workspace connection per project: the service account key (in the tenant's secret store), `operator_subject`, the list `mailboxes`, a checked `state`, `checks` (each account against each scope: granted or denied), `paused`. | `models/intake.py` (`Connection`), `services/connections.py` |
| How each system is reached | Fixed in the connector, said nowhere else: **Gmail as the mailbox itself** (delegated subject = the mailbox: reading, watching, sending, finding a send); **Drive, Sheets and Docs as the operator**. Alerts by e-mail go from the project's **first** mailbox; an answer goes from the mailbox the ofício came to (`drafts.mailbox`). | `connectors/workspace.py` (`_gmail`, `_drive`, `_sheets`, `_docs`), `services/alerts.py` (`_sender`), `services/answer_actions.py` |
| The project's mappings | The Drive root folder and the answer template (project settings), the intake and register spreadsheets (sheet bindings: spreadsheet, tab, key column, columns, release column). Set on the Workspace page; changes in the trail by name. | `services/project_mappings.py`, `models/intake.py` (`SheetBinding`) |
| The model | The tenant's model key and model (`model_credentials`); each call recorded with purpose, case and run, never content (`model_calls`). | `models/ai.py`, `services/model_calls.py` |
| External assistants | The AI clients the tenant allows (`tenant_ai_clients`); each token issued to one person and tenant, read-only, the person's own reach. | `models/oauth.py`, `mcp_adapter/` |
| What a capability touches | `touches`: a system and `read` or `write`, closed per connection kind (RA0). Not the account, not the resource. | `flows/catalog.py`, `flows/registry.py` |
| The template's places | `vocabulary.yaml` names a place term per node and system (`where`: `pasta_caso`, `planilha_casos`, `documento_minuta`, `envio_resposta`). A word only: nothing binds `planilha_casos` to the register binding. | `templates/juridico_oficios/vocabulary.yaml` |
| Files and rows | The case folder (`cases.drive_folder_id`), each original filed (`document_references.drive_file_id`, `sha256`), each draft (`drafts.document_id`, `sent_reference`), each message read (`entries.source_key` = mailbox and message id), each sheet row seen or written (`sheet_rows`, by business id). | `models/cases.py`, `models/drafts.py`, `models/intake.py` |
| Effect receipts | One per external effect, with a `reference` in the connector's own shape: `drive:<folder>`, `docs:<document>`, `sheet:<outcome>` (no spreadsheet, no row), a message id. Reads (`case.extract`, `draft.check`, `mail.confirm_sent`) leave no file reference. | `models/flows.py` (`FlowEffect`), `services/intake_actions.py`, `services/answer_actions.py` |
| Office events | Per node: actor, generic verb, object type and id, place term (`term_key`), details. Keys and ids only. Read under the reader's visibility. | `models/events.py`, `services/office_events.py`, `services/event_feed.py` |
| The views | Settings › Google Workspace (forms, the scope table); the project's health; the Rede with Pessoas · Agentes · Sistemas; the case page's history and Rede tab. | `admin/WorkspacePanel.tsx`, `panel/HealthPage.tsx`, `panel/ActorNetwork.tsx` |

So the parts are there; what is missing is the **join**. Three links do not exist in data:

1. a system to the **account mode** the connector uses for it (Gmail: the mailbox; Drive: the operator);
2. a template's place word to the **project's concrete resource** (`planilha_casos` to the register binding,
   `pasta_caso` to a folder under the Drive root);
3. an agent's step to the **file** it touched, uniformly, for reads as well as writes.

## 2. Principles

- **Declared first, observed second.** The account and resource levels are computed from configuration and code,
  so the map exists before the first entry and changes only when the configuration does. The file level is what the
  agents actually did. Both appear side by side, never mixed: a resource the template declares but no agent has used
  yet is drawn, with "nenhum acesso no período".
- **The platform owns systems and account modes, the template owns slots and words.** As with the event verbs and
  RA0's systems: how a connector authenticates per system (as the mailbox, as the operator, as the tenant's model
  key, as a person) is closed in the platform's catalog. The template declares the **resource slots** it needs (a
  mailbox to read, a spreadsheet to register in, a folder per case) and names them in its words. The installation
  fills the slots with the office's resources. A new connector (Microsoft 365, the office's legal system) adds its
  systems and account modes in code review; a new template adds slots, never systems.
- **Keys and ids, never content.** The map and the ledger store account addresses, resource ids, file ids, business
  ids, digests and counts. Never a file name read from Drive, a subject, a party name or a cell value. A label is
  built when read from what Andar 42 already knows (the case code, the document's recorded name under the case's
  visibility, the slot's term).
- **Two audiences, two visibilities.** The declared map is configuration: shown to tenant administrators, the
  gestor de configuração and auditors, like the Workspace page. The file level is case data: a file's touches are
  shown only to whoever may see the case, like Eventos. An auditor sees the declared map of every project and the
  files of the cases their grants cover, nothing more.
- **One touch, one row, written where the work is.** A connector reports what it touched in its result; the runtime
  writes it in the same transaction as the effect's receipt or the node's event. No scan of Drive, no second source.
  A touch the code did not report does not exist; the fix is the report, never a guess in the view.
- **Every line says what it means**, and the same map exists **in words** and as an **export**: the access manifest
  an office's IT can file with its delegation approval.
- **Still between views.** The settings side menu, the period and the layer toggles stay in place, pixel for pixel,
  when the reader switches between accounts, resources and files; the previous drawing stays until the next is ready.

## 3. Phases

### AM0. The contract: account modes, resource slots, bound places

1. **Account modes, per system, in the platform** (`flows/catalog.py`). Beside `SYSTEMS_BY_CONNECTION`, a closed
   table says as whom each system is reached:

   | Connection kind | System | Account mode | The account, in the project |
   | --- | --- | --- | --- |
   | `google_workspace` | `gmail` | `mailbox` | the mailbox of the entry or draft (one of `connection.mailboxes`) |
   | `google_workspace` | `drive`, `sheets`, `docs` | `operator` | `connection.operator_subject` |
   | `andar42` | `andar42` | `platform` | the platform itself, under the tenant's row-level security |
   | model key | `model` | `tenant_key` | the tenant's model credential and its model |
   | MCP | `andar42` (read) | `person` | the signed-in person, through an allowed AI client |

   The connector (`connectors/workspace.py`) reads the same table instead of hard-coding the subject, so the map
   and the code cannot disagree. Alerts sent by e-mail declare their account too (today the first mailbox).
   Check: a test calls each `GoogleWorkspace` method on a recording client and compares the subject used with the
   table; a system without a mode is refused when the catalog is built.

2. **Resource slots, in the template** (`template.yaml`, new section `resources`). What the template needs from the
   office, in its own words, each slot of one system and one kind, and where the installation fills it:

   ```yaml
   resources:
     caixas_entrada: {system: gmail, kind: mailbox, many: true, from: connection.mailboxes}
     planilha_entrada: {system: sheets, kind: spreadsheet, from: sheet.intake, optional: true}
     planilha_casos: {system: sheets, kind: spreadsheet, from: sheet.register}
     pasta_raiz: {system: drive, kind: folder, from: setting.drive_root_folder_id}
     pasta_caso: {system: drive, kind: folder, per: case, under: pasta_raiz}
     original: {system: drive, kind: file, per: document, under: pasta_caso}
     modelo_resposta: {system: docs, kind: document, from: setting.draft_template_document_id}
     documento_minuta: {system: docs, kind: document, per: draft, under: pasta_caso}
     envio_resposta: {system: gmail, kind: message, per: draft, under: caixas_entrada}
     modelo_escritorio: {system: model, kind: model, from: model_credential}
   ```

   `from` names a configured value (fixed per project); `per` names a resource created per case, document or draft,
   `under` its parent. The kinds are closed in the platform: `mailbox`, `message`, `spreadsheet`, `row`, `folder`,
   `file`, `document`, `model`. The SIGO analysis's client base is one more line
   (`base_clientes: {system: sheets, kind: spreadsheet, from: sheet.clients}`), with no code.

3. **Places bound to slots** (`vocabulary.yaml`). A node's `where` already names a term; publication now also checks
   that the term is a slot of the template, of the system named. `casos` and `prazos_casos` (the platform's own
   records) become slots of system `andar42`.
   Check: publishing refuses a `where` that names no slot, or a slot of another system (rule `vocabulary`); the
   ofícios template publishes unchanged in behaviour.

4. **A slot without a resource blocks publication**, as a missing connection does (H17): a required slot whose `from`
   is empty in the project is a publication problem with rule `missing_resource`. Today a project without a register
   binding fails only when the run reaches `register`.
   Check: one test per slot kind; the demo office publishes.

### AM1. The declared map

1. **The read model** (`services/access_map.py`), computed, no table. For one project it joins:
   - the **accounts**: the service account (its `client_email`, kept on the connection when the key is uploaded or replaced, so the map never opens the secret), the
     operator, each mailbox, the model credential, the allowed AI clients; each with its last check per scope;
   - the **resources**: each slot of the template with what fills it (mailbox address, spreadsheet id and tab, folder
     id, document id, model name) or `unset`;
   - the **reach**: for each capability of the published flow, its node, desk and agent, the systems and access it
     touches (RA0), the account mode of each system (AM0 step 1) and the slot of its `where` (AM0 step 3). So: agent →
     capability → (read | write) → slot → resource → account;
   - the **people downstream**: for each slot, the functions whose tasks show what came from it (the task nodes after
     the capability that reads it, and their roles), and the access roles that see the case.
   Check: on the demo office, the map lists every capability of the registry exactly once per touch; a removed mapping
   turns its resource `unset` and its capabilities `blocked`.

2. **The API.** `GET /api/v1/projects/{id}/access-map?locale=` for tenant administrators, the gestor de configuração
   and auditors (`settings_admin` guard plus `auditor`); anyone else gets 403, another tenant's project 404. Answers
   keys, ids and the template's words; Drive and Docs ids are given, not resolved to names (a name is a read of the
   office's Drive the reader did not ask for). Read under the tenant's row-level security, recorded in the trail as a
   read of configuration (`access_map.viewed`) since it lists the office's accounts.

3. **The access manifest.** `GET /api/v1/projects/{id}/access-map/manifest` returns the same map as a document for an
   office's IT: per account, the scopes requested and why (which capabilities need each); per resource, who reads and
   who writes it, as which account; per AI path, what can reach the model and what external assistants can read. In
   pt-BR and en-US, Markdown and CSV. It is the "manifesto" of the project document's step 7, written before
   delegation is granted.
   Check: the manifest of the demo office names every scope the connection check asks for, and every scope it names is
   used by at least one capability.

### AM2. The touch ledger

1. **The connector reports what it touched.** `CallResult` gains `touched: list[Touched]`, where
   `Touched(slot, access, account, resource_id, file_id, business_id, digest)`: the slot of the template, `read` or
   `write`, the account used (the mailbox address or the operator), the configured resource (spreadsheet, root folder,
   mailbox), the file (folder, file, document, message id), the row's business id for a sheet, the sha256 of bytes
   read or written when there are bytes. Reads report as writes do: `case.extract` reports each original it read and
   the model it sent them to; `draft.check` the document; `mail.confirm_sent` the mailbox it searched.
   Check: a test per capability of the registry asserts its touches on the in-memory workspace; a capability whose
   declared touches (RA0) do not cover what it reports fails.

2. **The ledger** (`resource_touches`, append-only, forced row-level security): tenant, project, case, entry, run,
   node, the office event it belongs to, actor (agent key, or member for a manual step), slot, system, access,
   account, resource id, file id, business id, digest, `occurred_at`. The runtime writes the rows in the same
   transaction as the effect's receipt (writes) or the node's event (reads). No update, no delete for the
   application role, as for `office_events`. Indexed by (tenant, file id) and (tenant, case).
   Check: replaying a step (a crash between the call and the receipt) writes no second row (keyed on the effect's
   idempotency key and the touch); a session of another tenant reads nothing.

3. **The platform's own workers report too.** The intake worker's reading of a mailbox (one row per message stored as
   an entry, account = the mailbox) and of a spreadsheet (one row per business id read); the alerts worker's e-mails
   (account = the sending mailbox); the index refresh of a client base when the SIGO screening is built. Their actor
   is the platform's (`system`), as in office events.
   Check: an ofício that reaches an opened case leaves, in order: read (mailbox), read (attachment, at filing),
   write (folder), write (original), write (register row), read (original, extraction), read (model).

4. **Receipts in one shape.** Effect receipts keep their `reference` for compatibility and gain the touches; the
   register write reports the spreadsheet and the business id it wrote, which `sheet:<outcome>` does not say today.

5. **Retention.** Touches live as long as the case's events and follow the case's deletion at the end of the
   contract (project document, "Da contratação à saída"). They hold no content, so they add nothing to what a
   deletion must reach outside the database.

### AM3. The view: "Mapa de acessos"

1. **Where.** A card "Mapa de acessos" in the settings home's "Conexões e IA" group, and a link from the Workspace
   page ("Ver o que cada conta alcança") and from a system's panel in the Rede (RA3). A page per project, with the
   project picker the Workspace page already has.

2. **The drawing, four columns, left to right**, in the Rede's visual language (cards with icons, faces for people,
   the robots in their role colours; lines: write solid green, read dotted blue, the same `STROKE` table, so the two
   views read alike):

   ```
   Contas                      Recursos                        Agentes                 Pessoas
   ─────────────────────────   ─────────────────────────────   ─────────────────────   ──────────────────
   [chave] conta de serviço    [gmail] controladoria@…  ·····> Entrada (plataforma) ─> Controladoria
      ├ [@] controladoria@… ─> [gmail] envio da resposta <──── Mensageiro           ──> Aprovação
      └ [@] andar42-op@…    ─> [drive] Casos / Ofícios  <───── Arquivista
                               [sheets] Ofícios › aba Casos <─ Arquivista
                               [docs] Modelo de resposta ····> Redator              ──> Redação
                               [model] gemini-… (do escritório) <··· Leitor         ──> Controladoria
   [mcp] Assistentes permitidos ··> [andar42] o que a pessoa vê (somente leitura)
   ```

   - **Contas**: the service account, and under it each account it acts as (the operator, each mailbox), each with
     its scope chips (granted, denied) from the last check; the model key; the allowed AI assistants.
   - **Recursos**: one card per slot filled, with the system's icon, the template's word and the resource's id
     (shortened, copyable, with a link to open it in Google for those who already have access there). A `per` slot
     (case folder, original, draft) is one card "uma por caso, em Casos / Ofícios", opening the file level (AM4).
     An unset slot is a card with a warning and a link to the mapping that fills it.
   - **Agentes**: the desks' agents that touch each resource, with the capability's words ("arquiva o ofício").
   - **Pessoas**: the functions (stations) whose tasks show what came from the resource; a layer toggle shows the
     people seated there, with their faces, as the Rede does.
   - A line from an account to a resource says "como" ("lê como controladoria@…"); a line from a resource to an agent
     says what and how often in the period, when the ledger has rows ("leu 214 · última há 2 h").

3. **Layers and focus.** Toggles for "Só IA" (the paths that reach the model or an external assistant: what an
   office's IT asks first), "Escritas" and "Leituras". Choosing a card highlights its paths and opens a side panel:
   for an account, its scopes and every capability that needs each; for a resource, who reads and writes it, as whom,
   last touches; for an agent, its resources.

4. **In words and as export.** Below the drawing, the same map as sentences ("O Arquivista grava na pasta Casos /
   Ofícios como andar42-op@…"), for screen readers. Buttons to download the access manifest (AM1 step 3).

   Check:
   - the demo office's map shows every account, slot and capability of AM1, with no line missing from the words;
   - a member without the settings role gets 403 on the page and its API; an auditor sees it;
   - a paused connection greys its accounts and resources, and the agents that depend on them;
   - keyboard and screen reader reach every card; nothing blinks when a toggle changes.

### AM4. The file level

1. **A resource's files.** From a resource card (AM3), its files in the period, from the ledger, under the reader's
   case visibility: for a mailbox, the messages read and sent (counted by day, each listed by case code and time,
   never subject or sender); for the Drive root, the case folders, each opening its originals and drafts; for a
   spreadsheet, the rows written and read by business id; for the model, the calls by purpose and case. Paged with a
   cursor, as Eventos is.
   `GET /api/v1/projects/{id}/access-map/resources/{slot}/files?since=&cursor=`.

2. **A file's history.** Choosing a file shows every touch in order: who (agent or person, with face or robot), what
   (read or write), as which account, in which step of which case, its digest, and whether the digest changed since
   the previous touch (an original edited in Drive after filing shows here, as `extraction.py` already refuses it).
   `GET /api/v1/files/{file_id}/touches`. A file whose case the reader cannot see answers 404.

3. **The case page's "Arquivos" tab.** For whoever sees the case: its folder, originals, drafts, rows and messages,
   each with its touches, in the same component. It answers "who opened this original, and did its content go to the
   model?" without the trail.

4. **Names.** A file is labelled with what Andar 42 recorded when it created or filed it (`document_references`
   name, the draft's name pattern, the case code), shown only under the case's visibility. Nothing is read from Drive
   to label it.

   Check:
   - a synthetic ofício's original shows, in order, its filing (write as the operator), its extraction (read) and the
     model call;
   - a member without a grant on the case gets 404 for its files and its file histories, and the resource's counts
     leave it out;
   - an original changed in Drive after filing shows its digest change.

### AM5. Declared against observed

1. **Drift checks** in the project's health (`services/health.py`), each with its cause and who acts:
   - a touch in the ledger on a resource the map does not declare for that capability (a bug: the code reached
     something the template did not ask for) is an error, shown to Kognita's operators and the tenant administrator;
   - a scope granted to an account that no capability of the published flows needs (excess reach the office can
     revoke) is a warning in the manifest and on the account's card;
   - a declared resource with no touch in 30 days (a monitored mailbox that brings nothing, a slot no longer used) is
     a note.
2. **On every publication**, the publication result lists what the new version adds to or removes from the map
   ("passa a ler a planilha Base de clientes como andar42-op@…"), so a template change that widens reach is seen
   before it runs. The SIGO screening's version 2 of `oficio_intake` would be the first to show it.

   Check: a test capability reporting a touch outside its slot raises the error; removing the last capability that
   needs `gmail.send` turns that scope into a warning; publishing a version that adds a slot lists it.

### Order

AM0 and AM2 step 1 can start together (both are backend contracts); AM1 needs AM0; AM3 needs AM1 and shows the
ledger's counts once AM2 lands; AM4 needs AM2; AM5 needs AM1 and AM2. AM0 to AM3 are worth doing before the founder
customer's IT approves the delegation (FC7 installation), since the manifest is what that approval needs; AM4 and AM5
can follow the parallel pilot.

## 4. Decisions

| # | Decision | Default | Needed by | Who |
| --- | --- | --- | --- | --- |
| D-AM1 | Where touches are kept. | A dedicated append-only table, `resource_touches`, indexed by file and case. The alternative, a list in each office event's `details`, adds no table but cannot answer "every touch of this file" without scanning JSON. | AM2 | Engineering |
| D-AM2 | Who sees the declared map. | Tenant administrators, the gestor de configuração and auditors, as the Workspace page plus auditors. A project administrator could see their own project's map; not by default. | AM1 | Product |
| D-AM3 | Resource ids and links to Google. | Shown and copyable; the link opens the resource in Google, where the reader's own Google access decides. Names are never fetched from Google. | AM3 | Product |
| D-AM4 | Messages not linked to a case (in triage, blocked or discarded). | Counted per mailbox and day only, without listing them: a blocked entry stays out of sight (H03). | AM4 | Product with the office |
| D-AM5 | Touches recorded before AM2. | Backfill the writes from the tables that already hold them (folders, originals, drafts, sends, register rows), marked `backfilled`; reads before AM2 are not reconstructed. | AM2 | Engineering |
| D-AM6 | The manifest's formats. | Markdown and CSV in pt-BR and en-US; a signed PDF only if an office asks (it would be a public-key signature, hybrid per the cryptography rules). | AM1 | Product |
| D-AM7 | Filling slots. | The four mappings of today's Workspace page stay as they are; a generic "fill a slot" screen waits for the second template. | AM0 | Product |

## 5. Out of scope and risks

- **Out of scope.**
  - **Changing access from the map.** Revoking a scope or a mailbox's delegation is done in the office's Google
    administration; the map shows what to revoke, it does not revoke.
  - **Files Andar 42 did not touch.** No scan of the office's Drive or mailboxes: the map shows the platform's reach
    and use, not the office's whole data.
  - **Other connectors.** The contract (account modes, slots, kinds) is written so that Microsoft 365 or the office's
    legal system fit it, but none is built here.
  - **People's own mailboxes.** Andar 42 reads only the mailboxes on the connection. If an office lists a person's
    mailbox there, the map shows it like any other mailbox; it does not tell shared from personal ones, which is the
    office's call (a mailbox card can carry the office's note).
- **Risks.**
  - **Reported touches drifting from real calls.** A connector that calls Google without reporting it would draw a
    smaller map than the truth. AM2's per-capability tests on the recording workspace and AM5's drift check reduce
    it; code review of a connector covers its touches as RA0 does.
  - **Ledger volume.** One row per message read and per file touched: a few hundred rows a day for the founder
    customer. Indexed by file and case; no aggregation table until a real office needs it.
  - **Ids that say too much.** A Drive file id is not a secret, but with a link it leads to a file the reader may
    reach in Google. The page is for administrators and auditors, and the file level only for the case's viewers.
  - **A map that looks complete but is not.** The page says what it covers ("o que o Andar 42 pode alcançar e o que
    fez"), and the manifest lists the platform's own internal records as a system too.

## Progress

**Proposed on 2026-12-22.** Nothing built.
