# Roadmap: Founder Customer, Ofícios e Controladoria

**Date:** 2026-12-21
**Status:** proposed 2026-12-21; nothing built. The repository holds only documents. Phase FC0 can start now; later
phases wait on the decisions listed in §9.
**Related:** [Andar 42 project document v2.0](../Andar-42-Projeto-v2-0_2026-12-21.md) (the source of every
requirement here; its decision register uses the same D-01 to D-19 numbers).
**Effort:** 13 to 17 weeks to pilot acceptance for a small team (product lead, one or two backend engineers, one
frontend engineer, part-time infrastructure, one person from the office's controladoria). Indicative; re-estimate
after Phase FC1.

## Summary

The founder customer is a law office that runs on Google Workspace. Its controladoria receives ofícios by e-mail,
checks conflict in one spreadsheet, opens the case in another, files documents in Drive, controls three deadlines
and sends a recommendation to the client. Today a person rebuilds that picture from several tools for every
message.

**Objective.** One team at the office can receive an ofício, decide whether the case may be opened, validate the
deadlines against the source, send an approved recommendation and show what was done, in Andar 42, with their
current process running beside it until they accept the result.

**Why this roadmap is the minimum.** It builds only what that journey needs, plus the six things decided on
2026-12-21 as required from the first delivery: hosting on Azure, Gemini with the customer's own key (BYOK),
read-only access for the customer's AI assistant over MCP (BYOA), flows as typed definitions executed by LangGraph,
the virtual office view, and post-quantum cryptography from the first commit (§4.4). A node type, a connector
or a screen enters only when the ofícios flow uses it.

This roadmap:

- **FC0:** project setup and the first ports from Kirya, so code can start (1 to 2 weeks, the second overlapping FC1).
- **FD:** discovery with the office, in parallel with FC0 and FC1 (1 to 2 weeks of calendar time).
- **FC1:** seven technical proofs that close the engineering decisions (2 weeks).
- **FC2:** platform core: tenant, project, carteira, access, trail (about 2 weeks).
- **FC3:** flow layer: definition, validation, LangGraph execution, tasks, approvals, timers, simulation (about 2 weeks).
- **FC4:** intake and case opening, first panel (2 to 3 weeks, overlapping FC3).
- **FC5:** deadlines, drafting, review, approved send, providência, alerts (about 3 weeks).
- **FC6:** virtual office, flow view, MCP, health panel (about 3 weeks, overlapping FC5).
- **FC6b:** gestor de configuração role, interface on shadcn/ui, settings and connectors, network view, pixel
  avatars (4 to 5 weeks).
- **FC7:** homologation and parallel pilot at the office (2 to 4 weeks).
- **FC8:** staged activation, after acceptance.

Every work package is tagged **[P]** (platform, reused by the next customer) or **[C]** (specific to this
customer). The tags are the basis for separating Kognita's product investment from the customer's setup fee in
the commercial proposal (§10).

## 1. Current state

### 1.1 The repository

- `docs/` holds the project document (v1.0, v2.0 and the PDF of v1.0). `scripts/` is empty. There is no code, no
  `requirements.txt`, no `README.md` and no commit yet.
- The conda environment `andar42` does not exist. No local PostgreSQL container for `andar42db` is running.
- `.env` has the local database settings. The database name variable is still called `PANOPTICON_LOCAL_DATABASE`,
  a name from another project.
- The "Running tests" part of `CLAUDE.md` describes another project (the `panopticon` environment,
  `scripts/select_tests.py`, `frontend-next`). It needs this project's own commands once the test suite exists.

### 1.2 What is decided

| Decision (2026-12-21) | Consequence for this roadmap |
| --- | --- |
| Hosted on Azure, frontend and backend in one App Service Web App. | Azure Database for PostgreSQL and Key Vault. Workers in a second Web App on the same plan (decided 2026-12-21, §4.5). A small Google Cloud project only for Pub/Sub. |
| Gemini only, with the customer's key. | A Gemini provider written on Kirya Core's provider protocol and secret store. No Kognita key as fallback in production. |
| The customer's AI assistant can query from the start. | Kirya Core's MCP server and OAuth server are ported; four read-only tools. |
| Flows are typed definitions executed by LangGraph. | A compiler from the definition to a LangGraph graph, one graph per published version. No interpreter of our own. |
| The virtual office is in the first delivery. | Six desks, same state as the panel, no layout editor. |
| Google Workspace push from the start. | Gmail and Drive notifications, a channel registry, periodic reconciliation, alerts through a Google Chat app. |
| Post-quantum cryptography from the start. | Kirya Core's crypto module is ported in FC0 without its legacy reader. OpenSSL 3.5 or later everywhere. Every network link is measured for hybrid key exchange (§4.4). |

### 1.3 What Kirya already has

Kirya Core has a sign-in system, tenant and membership models, an audit table, a secret store, a crypto module
built for the post-quantum transition, a model provider per tenant, an MCP server with its own OAuth server, platform plumbing, a frontend shell, test infrastructure
and Azure deployment modules. §4 lists each one with its files, how it is brought over and in which phase.
Reuse is by copying code, with an inventory of every copy (D-01). Andar 42 does not call a running Kirya service.

### 1.4 What is not known about the office

Volume of ofícios, which mailboxes are in scope, the columns of the two spreadsheets, the deadline rules, who may
approve an external send, which AI assistant the team uses, and what the handwritten "Trix" tool is. Phase FD
collects these. Until then the roadmap uses the defaults of the decision register.

## 2. Scope

### 2.1 The journey delivered

1. A message arrives in the controladoria mailbox, or a row is released in the conflict spreadsheet.
2. The entry is deduplicated and linked to an existing case, or proposed as a new one.
3. A person with authority confirms or blocks the conflict check.
4. The case is opened: a row in the ofícios spreadsheet, a folder in Drive, the original filed.
5. Gemini proposes the three deadlines with page and excerpt; a person validates each one.
6. A recommendation is drafted from the office's template; a lawyer reviews and approves one exact version.
7. The approved version is sent from the mailbox; the send is confirmed or reconciled.
8. The confirmed send creates the follow-up task (providência).
9. The team follows all of it in the panel or in the virtual office, is alerted in Google Chat, and can ask their
   AI assistant what is waiting for them.

### 2.2 Out of this roadmap

Drag-and-drop flow editing, office layout editor, Legal One, case transfer, billing, memorandum for other case
types, any provider other than Gemini, actions through MCP, federation with Kirya, historical migration, court
filing.

### 2.3 Acceptance

The 17 scenarios of "Homologação e critérios de ativação" in the project document are the acceptance list. They
are numbered here in the order of that table and assigned to the phase that first makes them pass.

| # | Scenario | Phase |
| --- | --- | --- |
| H01 | E-mail and spreadsheet arrive together | FC4 |
| H02 | Two parties with the same name | FC4 |
| H03 | Conflict blocked | FC4 |
| H04 | Document unreadable or date ambiguous | FC5 |
| H05 | Case arrives at the limit | FC5 |
| H06 | Attachment changed or permission removed after approval | FC5 |
| H07 | Timeout followed by a sent event | FC5 |
| H08 | Workspace notification lost or channel expired | FC4 |
| H09 | Notification of unknown origin | FC4 |
| H10 | OAuth or model failure | FC5 |
| H11 | Gemini key revoked or out of quota | FC5 |
| H12 | User of another carteira | FC2 (API), FC6 (desk, assistant) |
| H13 | Customer's AI assistant through MCP | FC6 |
| H14 | Update with a case waiting | FC3 |
| H15 | Panel and office side by side | FC6 |
| H16 | Reconstruction of a send | FC5 |
| H17 | Installation with a missing dependency | FC3 |

A phase is done when its scenarios pass as automated tests with synthetic mailboxes and documents, on two
tenants. FC7 repeats all of them on the office's homologation data.

## 3. Repository layout to create in FC0

The layout is close to Kirya Core's, so ported files keep recognisable paths. One repository, one backend package with flat modules, separate processes for the API and the workers.

```
andar42/
  backend/
    app/
      main.py            FastAPI app, routers, security headers
      config.py          settings read from .env
      error_codes.py     every error the API can return
      api/               v1 routers: projects, flows, cases, tasks, events, hooks, admin
      core/              database session, tenant context, security, crypto
      models/            SQLAlchemy models
      services/          cases, entries, tasks, approvals, effects, deadlines, trail, access
      flows/             definition schema, validator, compiler to LangGraph, node types, scheduler
      connectors/        google: gmail, drive, sheets, docs, chat; channel registry
      llm/               provider protocol, Gemini provider, secret store
      mcp_adapter/       MCP server and OAuth server, ported from Kirya Core
      workers/           entry points: event processor, scheduler, reconciler
    migrations/          Alembic
  templates/
    juridico_oficios/    flow definition, form schemas, office layout, test cases
  frontend/              React, TypeScript, Vite, Tailwind
  scripts/               proofs/ (FC1), seed and operations scripts
  tests/                 unit, api, isolation (PostgreSQL), flows
  deploy/                OpenTofu for Azure
  docs/
  requirements.txt       pinned
  compose.yaml           local PostgreSQL
  .env.example
```

`templates/juridico_oficios/` is the versioned project template. Nothing under `backend/app/` may contain the
office's name, its counting rules or its column names.

## 4. Porting from Kirya

The first code in this repository is copied, not written. This section is the port plan. It comes from a read
of Kirya Core at revision `e0b3e487` (2026-12-20) and of Kirya Agency at `aba21304`; line counts are from that
read.

### 4.1 Rules of the port

- Copy from one pinned revision. Record every copied file in `docs/COPIED_FROM_KIRYA_2026-12-21.md` in the same
  commit, with what was cut.
- Bring the tests with the code. A ported module is done when its ported tests pass here.
- No import of a Kirya package and no call to a Kirya service. A copied file that still imports the ontology,
  the cost modules or the connector registry is not finished.
- **Extract the models first.** In Core almost every model lives in one file, `models/database.py` (3,105 lines),
  together with the ontology graph (`Node`, `Relationship`), and some platform tables point at it. Andar 42 needs
  its own models file with only the platform tables. Every other port depends on this one.
- Do not touch the Kirya repositories.

### 4.2 What is ported, how, and when

Mode is one of: **as is** (copy, adjust names and paths), **strip** (copy, then cut the listed dependencies),
**pattern** (too tied to Core to copy; write new code following it).

| Capability | Source in Kirya Core (`backend/app/` unless noted) | Mode | Cut or add | Phase |
| --- | --- | --- | --- | --- |
| Platform models | `models/database.py`: `User`, `Tenant`, `TenantMembership`, `UserInvitation`, `AuditEvent` | strip | Cut everything tied to `Node`. Add project, carteira and row-level security. | FC0 |
| Crypto | `core/crypto/` (751 lines), its tests (`test_core_crypto_*.py`, `test_crypto_boundary.py`, `test_runtime_tls_stack_check.py`), `scripts/check_runtime_tls_stack.py`, `scripts/report_pg_sslmode.py` | as is | Leave out `legacy.py` (71 lines, reads Kirya's old formats). Callers always pass the tenant in the envelope context. See §4.4. | FC0 |
| Durable step queue | `services/run_control.py` (739 lines), `workers/operation_worker.py` | pattern | Claim with `SKIP LOCKED`, lease, heartbeat, attempt limit, recovery of orphaned steps. Cut the ontology models and handlers. Add a due time for timers. See §4.5. | FC3 |
| CSRF, log redaction, tracing, rate limit | `services/csrf.py`, `log_redaction.py`, `observability.py`, `services/rate_limit.py` | as is | Rate limit is in memory; enough for the pilot. | FC0 |
| Security headers, error redaction, health and readiness | Blocks inside `main.py`; `services/readiness.py` | as is | Copy the blocks, not the 841-line file. | FC0 |
| Error codes | `error_codes.py` | pattern | Same shape (`code` and `message`), this product's own codes. | FC0 |
| Translations | `presentation_locale.py`, `presentation_messages.py`, `i18n/`; frontend `locale.tsx`, `messages.ts`, `i18n/` | as is | pt-BR is already the default language. Start with empty catalogues. | FC0 |
| Test infrastructure | `tests/conftest.py` (template SQLite database copied per test), `tests/marker_rules.py`, `tests/pg_fixture.py`, `scripts/select_tests.py`, `scripts/flaky_tests.py`, `.github/workflows/tests.yml` | strip | Cut the Kirya-specific fixtures. | FC0 |
| Azure deployment | `deploy/terraform` modules `postgres`, `keyvault`, `identity`; `.github/workflows/deploy-azure.yml` | strip | Skip AKS, Helm, the OpenAI and Metamorph modules. | FC0 |
| Frontend shell | `frontend-next/src`: `AppShell.tsx`, `AuthenticatedHeader.tsx`, `AccountMenu.tsx`, `services/authService.ts`, `tenant/ui.tsx`, the toast and dialog components, `index.css` variables | strip | New navigation and theme. Do not copy `apiService.ts` (8,557 lines in one file); write a small client per domain. | FC0 |
| Sign-in and session | `api/auth.py`, `services/auth_service.py`, `middleware/auth_middleware.py`, `api/google.py`, `services/google_oidc.py`, `google_link.py`, `google_provisioning.py`, `tenant_google_jit.py`, `models/google_federation.py`; tests `test_google_oidc`, `test_google_link`, `test_csrf_cookie_routes`, `test_invitations_api` | strip | Cut Microsoft Entra, the Metamorph provider, e-mail recovery and the link to ontology principals. **Add tenant switching:** Core always takes a person's first membership. | FC2 |
| Second factor | `api/mfa.py`, `services/mfa_*.py`, `models/mfa.py` | strip | Only if local passwords are kept (see §9). | FC2 |
| Authorization | `services/authorization.py` (first 220 of 501 lines) | strip | Cut the ontology permissions. New roles of this product. Core has no row-level security; that part is new. | FC2 |
| Audit trail, write side | `AuditEvent` model with its request-context listener, `services/audit_conventions.py`, `services/request_context.py`; tests `test_audit_conventions`, `test_audit_client_address` | as is | Add case and cause to the event. | FC2 |
| Audit trail, reading | `services/activity_trail.py` (974 lines) | pattern | Tied to the ontology and to Kirya's pending work. Write a simple reader with the same filters and cursor paging. | FC2 |
| Secret store | `services/connector_secrets.py` (300 lines) | as is | Imports only config and crypto. | FC2 |
| Invitation e-mail | `workers/password_email_worker.py`, `services/password_email_queue.py` (Azure Communication Services) | strip | Keep invitations only. | FC2 |
| Members and invitations screens | `frontend-next/src/tenant/MembersPage.tsx`, `InvitationLink.tsx`, `TenantConfigurationPage.tsx` | strip | Add carteira assignment. | FC2 |
| Approval bound to content, receipts | Kirya Agency `approvals/service.py`, `receipts/action_receipts.py` | strip | Cut personas, mandates and the Temporal workflow id. Core's own `approval_requests.py` is tied to ontology restrictions and is not the source. | FC3 |
| Google client | `google_drive_module/drive_client.py` (delegated credentials, service builders), the pagination and `changes.list` code in `drive_fetch.py` | strip | Widen the scopes from read-only. Add retries; Core has none. | FC4 |
| Connector contract | `connectors/contracts.py` (`ConnectionTestResult`, runtime protocol) | pattern | The registry and credentials service are tied to the ontology graph. Keep the idea of a connection test and a typed context. | FC4 |
| Model provider per tenant | `common/llm_provider.py` (1,418 lines), `common/llm_models.py` | strip | Keep the protocol and resolution by tenant. Cut the usage and cost modules and the other providers. **Add the Gemini provider.** | FC5 |
| Key registration screen | `frontend-next/src/tenant/LLMConfiguration.tsx` | strip | One provider. | FC5 |
| MCP server | `mcp_adapter/` (about 7,000 lines without the developer tools): `principal_server.py`, `oauth_routes.py`, `oauth_provider.py`, `token_verifier.py`, `auth_middleware.py` | strip | Cut Kirya's tools and `server.py`'s links to the ontology. Keep the server, the token check and the principal. Add four tools. | FC1 proof, FC6 |
| OAuth server for AI clients | `services/oauth_server.py` (900 lines), `models/oauth.py`, `services/tenant_ai_client_policy.py` | strip | Register the Gemini client. | FC1 proof, FC6 |
| AI clients screen | `frontend-next/src/tenant/AiClientsPage.tsx` and the `AiClient*.tsx` files (about 1,200 lines) | strip | Read-only access level only. | FC6 |

### 4.3 What Kirya does not have

These are written new, and they are most of FC3 to FC6:

- Gmail reading and sending. Core has no Gmail code.
- Any write to Drive, Sheets or Docs, and Google Chat. Core's Google connectors only read.
- Push notifications from Workspace (watch channels, Pub/Sub).
- Row-level security in PostgreSQL. Core isolates tenants in application code only.
- Switching between tenants for a person with two memberships.
- Project and carteira as access scopes.
- A Gemini provider and a registered Gemini AI client.
- The flow layer, tasks, timers, deadlines, drafting, the panel and the virtual office.

Core's other connectors (AWS, Azure, GCP, GitHub, GitLab, Asana, Databricks, SQL databases) feed the ontology
graph and are not used here.

### 4.4 Post-quantum cryptography: start where Kirya ended

Kirya Core finished its post-quantum work on 2026-12-14
(`docs/FINISHED_ROADMAPS/ROADMAP_POST_QUANTUM_CRYPTOGRAPHY_2026-12-14.md` in Core). Most of that roadmap was
migration: old formats, old rows, old libraries. Andar 42 has none of those, so it takes the end state and skips
the migration. The guide that roadmap follows, `CRYPTOGRAPHY-PQC.md`, was not found on disk; the rules below were
read from the roadmap and from the code.

**What is ported in FC0.** `core/crypto/` without `legacy.py`: the versioned AES-256-GCM envelope
(`envelope.py`), key resolution from the secret store (`keyring.py`), JWT handling with PyJWT and named
algorithms (`jwk.py`, `signatures.py`), opaque tokens, passwords, and the PostgreSQL `sslmode` policy
(`transport.py`). With it come its tests, the boundary test that fails when another module imports a crypto
library, and the build check that fails when the interpreter or the database driver links OpenSSL older than 3.5.

**Rules from the first commit.**

1. Only `core/crypto` imports crypto libraries. The boundary test enforces it.
2. Algorithms, versions and sizes live in `core/crypto/config.py` and nowhere else.
3. Every encrypted value is a versioned envelope with a key identifier. Reads accept every listed version;
   writes use the current one.
4. The data key is derived per purpose, and the authenticated context always carries the tenant. Kirya uses a
   narrower form because of rows written before the rule; Andar 42 has no such rows.
5. Symmetric keys are 256 bits. Minimum secret lengths are checked at startup.
6. PyJWT with algorithms always named. No `python-jose`, no Fernet, no SHA-1.
7. Opaque tokens are stored as digests and compared in constant time.
8. No secret in browser storage.
9. OpenSSL 3.5 or later in development, CI and the runtime image. Kirya's development environment links 3.0,
   which has no ML-KEM; the `andar42` environment must not repeat that.
10. `docs/CRYPTO_INVENTORY_2026-12-21.md` lists every use of cryptography and every network link, and changes in
    the same commit as the code.

**Links to measure.** Hybrid key exchange (`X25519MLKEM768`) needs both ends. What is known on 2026-12-21:

| Link | Known | Measured in |
| --- | --- | --- |
| Browser and AI assistant to Andar 42 | App Service, where the application runs, has been receiving hybrid key exchange since November 2026. | FC0 step 9, on the Web App |
| Andar 42 to Google (Gmail, Drive, Sheets, Docs, Chat, Gemini, Pub/Sub) | Measured 2026-12-21 from a development machine: all nine Google endpoints the product calls negotiated `X25519MLKEM768` (`scripts/probe_tls_groups.py`). | Again from Azure, FC0 step 9 |
| Google to Andar 42 (Pub/Sub push, Drive channels, Chat clicks) | Unknown whether Google's client offers the hybrid group. | FC1, PR2, PR3 and PR6 |
| Andar 42 to PostgreSQL | psycopg 3.3.9 bundles OpenSSL 3.5.9. No public statement that the Azure server negotiates the hybrid group. The link is on a private network. | FC0 step 9 |
| Andar 42 to Key Vault | Not measured. | FC0 step 9 |

App Service ends TLS before the application, so the application cannot see which group an incoming call
negotiated. For the calls that come from Google, FC1 points the same push subscription at a throwaway endpoint
that logs the negotiated group.

**What stays classical, and why it is accepted.** Signatures owned by others: Google's identity tokens, the
service-account credential, the Pub/Sub token and TLS certificates. Andar 42 issues no public-key signature in
this roadmap (the session uses a symmetric code; agent tokens are opaque). If one is added later, it is
hybrid, Ed25519 with ML-DSA-65, and both must verify. Azure Key Vault has no ML-KEM or ML-DSA key types; the
design does not need them, because master keys are 256-bit secrets held in the vault. Passwords stay on bcrypt,
following Kirya's decision.

**What this does not make true.** The product is not "quantum-proof". The claim the proposal can make is narrower
and checkable: no classical public-key cryptography under Andar 42's control, and hybrid key exchange on every
link where the other end offers it, with the date each link was measured. The office's documents stay in its
Google Workspace under Google's encryption.

### 4.5 Workers and timers on App Service

The application runs in one Web App. Flow runs, timers, channel renewal and reconciliation run outside the
process that serves the browser, because the notification endpoints must answer Pub/Sub in seconds and Google
Chat within 30 seconds. Decided on 2026-12-21:

- **Host.** A second Web App on the same App Service plan, same image, started with the worker command. No
  public route. Always On is enabled; without it App Service suspends an app that receives no requests. A small
  health endpoint lets the platform restart it. The plan is shared, so the machine is the same; what is
  separate is restart, logs and instance count. Moving the worker to its own plan later needs no code change.
- **Timers.** Rows in a PostgreSQL table (due time, purpose, run, tenant), written in the same transaction as
  the flow state. The worker reads due rows every 30 seconds and claims each one before acting, so two copies
  never fire the same timer. Periodic work (renewing Gmail and Drive channels, reconciling the mailbox) uses the
  same table and writes its own next due time. There is no second scheduler.
- **Queue.** Ported from Kirya Core's durable step queue, which in Kirya runs inside the API container (daemon
  threads, and a shell loop in `startup.sh` for the e-mail worker). No due time was found on its steps; that is
  the addition.
- **Watchdog.** A timer that does not fire raises no error; the deadline just passes. Azure Monitor alerts
  Kognita when the worker heartbeat stops, when a timer is overdue by more than a few minutes, and when a
  Workspace channel is close to expiry without renewal.

Azure services considered for this job and left out of P0: Service Bus scheduled messages (not queryable by the
panel, cancelling needs a stored number per message, and the write is no longer atomic with the flow state),
a Functions timer trigger (a second runtime whose OpenSSL version the product does not control, against rule 9
of §4.4), and Durable Task Scheduler (an orchestration engine beside LangGraph; it stays a reserve with Temporal
if PR1 fails).

## 5. Phases

Each step ends with the check that shows it is done.

### 5.1 Phase FC0: project setup and first ports (1 to 2 weeks, the second overlapping FC1) [P]

Depends on nothing. Its result is an empty application that runs, is tested and can be deployed. Most of this
phase is the first set of ports of §4.2; the model extraction in step 4 comes before any other port.

1. **Environment.** Create the conda environment `andar42` with Python 3.11. Create `requirements.txt` with every
   version pinned, starting from Kirya Core's pins for FastAPI, Pydantic, SQLAlchemy, Alembic, `mcp`,
   `pydantic-ai-slim`, the Google client libraries and the Azure identity and Key Vault libraries, plus
   `langgraph` and `langgraph-checkpoint-postgres`. The environment's OpenSSL is 3.5 or later (§4.4).
   Check: `pip install -r requirements.txt` succeeds in a clean environment, `pip-audit` reports no known
   vulnerability, and `python -c "import ssl; print(ssl.OPENSSL_VERSION)"` prints 3.5 or later.
2. **One PostgreSQL driver.** LangGraph's PostgreSQL checkpointer uses psycopg 3; Kirya Core uses psycopg2. Use
   psycopg 3 for SQLAlchemy as well, so the project has one driver. Pin `psycopg-binary` at a version that
   bundles OpenSSL 3.5 or later (3.3.9 does).
   Check: SQLAlchemy and the checkpointer both connect with the same driver in a smoke test; the ported
   `check_runtime_tls_stack.py` passes for the interpreter and the driver.
3. **Local database.** `compose.yaml` with PostgreSQL 16 and a database named `andar42db`. Settings come from
   `.env`; add `.env.example` without values. Rename `PANOPTICON_LOCAL_DATABASE` to a name of this project.
   Check: `alembic upgrade head` runs against the container from a clean volume.
4. **Platform models, extracted from Kirya.** A new models file with user, tenant, membership, invitation and
   audit event, taken out of Core's single models file and freed from the ontology graph. First Alembic
   migration.
   Check: the models import with no Kirya module present; the migration creates the tables on a clean database.
5. **Backend skeleton, ported.** New `main.py` and `config.py`. Ported from Core: the crypto module without
   its legacy reader (§4.4), CSRF, log redaction, tracing, the rate limiter, the security-header and
   error-redaction blocks, health and readiness, the translation files. `error_codes.py` in Core's shape with
   this product's codes. The database session sets the tenant per transaction. A probe script under `scripts/`
   opens a TLS connection to each Google endpoint the product uses and records the negotiated group.
   Check: `GET /health/ready` returns 200; the ported tests for crypto, CSRF and redaction pass; the boundary
   test fails when a crypto library is imported outside `core/crypto`; an envelope written for one tenant does
   not decrypt under another; a test shows an unhandled error returns a generic message and logs the detail.
6. **Frontend skeleton, ported.** Vite, React, TypeScript, Tailwind. Ported from Core: the shell, header and
   account menu, the session service with refresh, the translation setup, the small UI set (field, toggle,
   dialog, toast). New theme from the project document. Icons from `lucide-react`; no emojis.
   Check: `npm run build` and `npx tsc -b` pass; the ported shell renders in pt-BR and en-US in a Vitest test.
7. **Tests and CI, ported.** Core's `conftest.py` with the template SQLite database, the marker rules, the
   PostgreSQL fixture for what SQLite cannot show (row-level security, the checkpointer), the test selection
   and flaky-test scripts, and the `Tests` workflow. Replace the "Running tests" part of `CLAUDE.md` with this
   project's commands.
   Check: the workflow is green on the first pull request.
8. **Inventory of copies.** `docs/COPIED_FROM_KIRYA_2026-12-21.md`: repository, revision, path, reason, what
   was cut, tests brought, condition for removal. Every copied file adds a row in the same commit.
   Check: every file ported in steps 4 to 7 and 9 has a row; the pull request template asks for it.
9. **Azure base, ported.** Core's OpenTofu modules for PostgreSQL, Key Vault and identity, and its deploy
   workflow, which targets an App Service Web App, the decided host. A second Web App on the same plan runs
   the same image with the worker command, Always On, no public route and a health endpoint (§4.5).
   Homologation only. The image build runs `check_runtime_tls_stack.py`. The database connection uses
   `sslmode=verify-full`.
   Check: `tofu plan` is clean and the skeleton answers `/health` on Azure; a client on OpenSSL 3.5 negotiates
   `X25519MLKEM768` with the public endpoint; the groups negotiated with PostgreSQL and Key Vault are recorded
   in the crypto inventory, whatever they are.
10. **Documents.** `README.md` at the root and `docs/README.md` that put the project document and this roadmap in
   context. `docs/CRYPTO_INVENTORY_2026-12-21.md` with every use of cryptography and every link of §4.4.
   Check: all three exist and link correctly; every row of the §4.4 table that FC0 measures has a result and a
   date.

### 5.2 Phase FD: discovery with the office (1 to 2 weeks of calendar time, parallel to FC0 and FC1) [C]

Proposed as a short paid phase before the fixed price. Product leads it; engineering attends the technical session.

1. **Workshop with controladoria.** Walk one real ofício from arrival to follow-up task. Collect an anonymised
   conflict row, an ofício row, one complete folder, an ambiguous deadline, an urgent case, a client reply with a
   reservation, and the e-mail that triggers a providência.
   Result: the labelled sample set that FC4 and FC5 use as test cases.
2. **Baseline.** Monthly volume of ofícios, people involved, minutes per activity today (D-09).
   Result: the numbers the proposal and the pilot report compare against.
3. **Rules.** The three deadlines, calendar, who validates each, who approves an external send, substitutes
   (D-11). Carteiras and any restriction on sending documents to the model (D-10). What "Trix" is (D-12).
   Result: a rules sheet signed by the controladoria.
4. **Technical session with the office's IT.** Mailboxes in scope (D-06), Workspace administrator and
   domain-wide delegation, Gemini credential and billing (D-04), AI assistant in use (D-05), Google Chat and
   permission to install an app (D-19), the official system for each piece of information (D-08).
   Result: owners and dates for each prerequisite.
5. **Commercial points.** Template ownership (D-14) and the homologation scenarios as the acceptance annex.
   Result: the proposal can be written.

Exit: the ofícios specification (journey, fields, rules, sample set) is approved by the office.

### 5.3 Phase FC1: technical proofs (2 weeks) [P]

Throwaway code under `scripts/proofs/`, one folder per proof, each with a short result note. Nothing here is
merged into `backend/`. A proof passes or fails on the stated criterion.

| Proof | What it shows | Pass criterion | Closes |
| --- | --- | --- | --- |
| PR1 Durable flow | LangGraph with the PostgreSQL checkpointer, a timer table and a recovery worker. | Worker killed during a wait resumes without touching the database by hand. The old version finishes on its own graph. One effect. A duplicate decision is refused. A decision that arrives before the wait starts is not lost. | D-02 |
| PR2 Gmail push | `users.watch` on a test mailbox, Pub/Sub push to an HTTPS endpoint with the token verified, then `history.list`. | A sent test message becomes one stored entry. A replayed notification creates nothing. Whether the topic must be in the credential's project is answered. | D-18 |
| PR3 Drive and Sheets | `changes.watch` on a folder and `files.watch` on a spreadsheet; row comparison by business ID. | A released row and a reordered sheet are both read correctly. Channel renewal overlaps without a gap. | |
| PR4 Gemini with the tenant's key | A Gemini provider on Pydantic AI: structured output, PDF input, a scanned PDF. | Fields come back with page and excerpt. An invalid key, an exhausted quota and an unavailable model are told apart. | D-04, D-16 |
| PR5 MCP with a Gemini client | Kirya Core's MCP and OAuth server standing alone, outside Core, with one read tool and a Gemini client connected. Also measures how much of the 7,000 lines must be cut. | The client lists the tasks of the signed-in person and is refused for another tenant. | D-05 |
| PR6 Google Chat alert | A Chat app posts a card with a link and an acknowledge button; the click reaches our endpoint. | The acknowledgement is recorded with person and time. Whether the endpoint may sit outside Google Cloud is answered. | D-19 |
| PR7 Tenant isolation | Row-level security with composite keys and a pooled connection reused across two tenants. | A query without tenant context fails closed. A cross-tenant reference is rejected. | |

PR1 runs first, since FC3 depends on it. If PR1 fails a criterion, repeat it with LangGraph on Temporal before
FC3 starts. PR2, PR3 and PR6 need a Google Workspace test domain and a Google Cloud project for Pub/Sub; use
Kognita's own for the proofs. The same three proofs record whether Google's calls offer hybrid key exchange,
on a throwaway endpoint that logs the negotiated group (§4.4). That result does not pass or fail the proof; it
goes into the crypto inventory and into D-21.

Exit: D-02, D-03 and D-18 are decided and written into the project document; the effort of FC2 to FC6 is
re-estimated.

### 5.4 Phase FC2: platform core (about 2 weeks) [P]

The parts every later phase stands on. No ofício yet. Sign-in, the audit write side, the secret store and the
members screens are ports (§4.2); row-level security, tenant switching, project and carteira are new.

**Progress on 2026-12-21.**
- Step 1 is done.
- Step 2 is done for Google, with two parts still open:
  - The invitation e-mail is not built yet. An invitation is redeemed when the invited address signs in with Google, which proves the address, so no token travels.
  - Local passwords wait for D-20.
  - Invitations from any tenant are redeemed, not only from the tenant of the account's own domain.
  - `scripts/create_tenant.py` maps a tenant to its Workspace domain and invites the first administrator.
- Step 3 is done.
- Step 4 has its guard and its route-walking test. Project and carteira scopes come with the first routes that use them.
- Step 5 is done. The reader (`/api/v1/audit/events`) is open to tenant administrators only. Auditors are scoped to a project, and events do not carry their project until cases arrive in FC3.
- Step 6 is done. Tenant secrets are kept in a Key Vault of their own, which the app may write; the platform vault stays read-only to it. `services/tenant_secrets.py` keeps only references in the database.
- Step 7 is done. Every creation route requires an `Idempotency-Key`; a retry replays the first answer, including a concurrent retry.
- Step 8 is built, with two parts open:
  - The administration page (`/admin`) covers members and their roles, invitations, and projects from the template with their carteiras.
  - The walkthrough on homologation waits for the Azure deploy.
  - The invitation e-mail is still not sent; the administrator tells the person.

1. **Tenant, project, carteira, membership.** Project and carteira added to the models extracted in FC0.
   Composite keys that include the tenant, row-level security policies, an application role without ownership
   of the tables. Kirya has no row-level security, so this is new work.
   Check: the isolation suite of PR7, now against the real models, on two synthetic tenants.
2. **Sign-in, ported.** Core's session (cookies, refresh, CSRF, logout by session version), Google OIDC and
   just-in-time provisioning, invitations with their e-mail worker. Microsoft Entra, the Metamorph provider and
   e-mail recovery are cut. Which sign-in methods are kept is a decision of §9.
   Check: the ported sign-in, Google and CSRF tests pass here.
3. **Tenant switching, new.** Core always uses a person's first membership. Add an explicit switch that issues a
   new session context and clears cached data.
   Check: a person with two memberships switches tenant and sees nothing of the first one.
4. **Access roles.** The base of Core's `authorization.py`, with this product's roles per project and carteira:
   tenant administrator, project administrator, operator of a function, external approver, auditor. The tenant
   is taken from the validated session, never from the request body. Every endpoint declares its role check.
   Check: a test walks every registered route and fails if one has no role check (H12, API part).
5. **Trail.** Core's audit event, its naming conventions and its request context (who, what, when, from
   where), with case and cause added. Written in the same transaction as the change it records. A simple reader
   with filters and cursor paging; Core's reader is tied to the ontology and is not ported.
   Check: the ported convention tests pass; every state-changing endpoint in the test suite leaves exactly one
   trail row.
6. **Secrets.** Core's secret store, as it is: encrypted local file for development, Azure Key Vault on Azure.
   The domain stores only references.
   Check: the ported tests pass; no secret value appears in a database dump or in the logs of the test run.
7. **API hardening.** CSRF and rate limits arrive with the ports of FC0. Add idempotency keys on creation.
   Check: tests for a missing CSRF token, a rate limit hit and a repeated idempotency key.
8. **Administration screens.** Core's members, invitation and tenant configuration screens, with carteira
   assignment added. New: create a project from the template.
   Check: a product walkthrough on homologation with two tenants.

Exit: H12 passes at the API level.

### 5.5 Phase FC3: flow layer (about 2 weeks) [P]

Turns the result of PR1 into product code. The first flow used to test it is a three-node synthetic flow, not
the ofícios flow.

**Progress on 2026-12-21.** Steps 1 to 8 are built and tested locally; what waits on Azure is listed per step.
- Step 1 is done. `backend/app/flows/definition.py` is the typed definition; `flow_definition.schema.json`, beside it,
  is the published JSON Schema, kept in step by `scripts/export_flow_schema.py`. The table of bad definitions is in
  `tests/test_flow_definition.py`.
- Step 2 is done (`flows/validator.py`), with one test per rule. H17 holds: a capability whose connection the tenant
  lacks blocks publication. Until FC4 registers connectors, the product catalog is empty and no flow with a
  connector call can be published.
- Step 3 is done (`flows/compiler.py`). Subflows are inlined before compiling. The synthetic flow runs with the
  in-memory checkpointer in unit tests and with PostgreSQL through the worker.
- Step 4 is done: `POST /api/v1/tasks/{id}/decisions`, under the person's grants for the run's project and carteira.
  The decision lives in the task row (no separate decision table): a conditional update under a row lock makes it
  single. The check holds two requests on the task's lock and releases them together.
- Step 5 is done. An approval binds a connector's fingerprint of the exact content; it is compared again before the
  call. Separation of duties is a task's `separate_from`. The intent is committed before the call; a timeout is
  `unknown`, never called again; a crash between call and receipt is settled by asking the provider by the key.
- Step 6 is built: the timer table, the worker (`flow_worker.py`) behind `/health/live` (`worker_app.py`), and two
  `SECURITY DEFINER` functions as the worker's only way across tenants. Recovery is the expired lease: no separate
  pass. The Azure Monitor alerts (heartbeat stopped, timer overdue) are in Terraform with `alert_email`; the check
  in homologation, with the worker stopped, waits for the Azure deploy.
- Step 7 is done: `POST /api/v1/projects/{id}/flows` publishes the next immutable version, `POST .../runs` starts
  a run on one. H14 holds (`tests/test_flows_api.py`).
- Step 8 is done per run (`simulation: true`): recording connectors, timers due at once, the intended effects in
  the run's effect rows. Simulation as a state of the whole project waits for intake (FC4), which starts runs.
- Open: LangGraph's checkpoints have their own schema (`lg`) but not yet their own database credential; the
  application role creates and uses them.

1. **Definition schema.** The YAML definition of the project document, with a published JSON Schema. Node types
   at this point: human task, decision, wait with timer, connector call, subflow, native step, conclusion.
   Check: the schema rejects each invalid example in a table of bad definitions.
2. **Validator.** The publication rules of the project document: missing reference, incompatible output and
   input, unreachable node, condition without alternative, loop without limit, wait without owner, and every path
   to a protected effect passing through the right decision.
   Check: one test per rule; a missing required connection blocks publication (H17).
3. **Compiler to LangGraph.** One generic function from a validated definition to a LangGraph graph, registered
   under a name that includes the version. Execution state holds references only, never document content.
   Check: the synthetic flow runs end to end with the in-memory checkpointer in unit tests and with PostgreSQL in
   the marked suite.
4. **Tasks and decisions.** A task is a row with function, carteira, person, due date and expected decision.
   `POST /v1/tasks/{id}/decisions` writes the decision, the trail row and the pending resume in one transaction,
   and answers 409 when the task is already decided or stale.
   Check: two simultaneous decisions on one task produce one decision and one 409.
5. **Approvals and effects.** Approval bound to a hash of the exact content, recipients and attachments;
   separation between who requests and who approves; an intent record before each external call; a receipt after
   it; "unknown result" as a first-class outcome with reconciliation. Ported from Kirya Agency's approval and
   receipt services, without personas, mandates and the Temporal link.
   Check: changing one byte after approval invalidates it; a simulated timeout ends in "unknown", never in a
   second call.
6. **Timers and recovery.** The timer table and the two workers from PR1: one fires due timers, one finds
   interrupted runs and resumes them. Built on the step queue ported from Kirya, with a due time added (§4.5).
   The worker writes a heartbeat; Azure Monitor alert rules cover a stopped heartbeat and an overdue timer.
   Check: a run survives a worker restart during a wait; a timer set for the past fires once; two worker copies
   fire a due timer once; with the worker stopped in homologation, the alert reaches Kognita within 10 minutes.
7. **Version pinning.** Publishing creates an immutable version. Running cases stay on their graph.
   Check: with a case waiting on version 1, publish version 2; the old case finishes on 1 and a new case starts
   on 2 (H14).
8. **Simulation mode.** A project in simulation runs the same graph with connectors that record what they would
   do.
   Check: a simulated run produces the path and the list of intended effects and makes no external call.

Exit: H14 and H17 pass.

### 5.6 Phase FC4: intake and case opening (2 to 3 weeks, overlapping FC3)

Starts on the connectors while FC3 is in progress; the flow itself is assembled when FC3 is done. Needs the
sample set and the spreadsheet columns from FD, and D-06.

**Progress on 2026-12-21.** Steps 1 to 7 are built and tested locally against an in-memory Google Workspace
(`tests/fake_workspace.py`). No call has reached the real Google yet: that waits for the office's Workspace and the
proofs PR2 to PR6. [The intake and cases reference](../INTAKE_AND_CASES_2026-12-21.md) explains the result.
- Step 1 is done: `connectors/google_client.py` (ported), `services/connections.py`, the connection API. A check asks
  Google for a token per scope and sets `ok`, `read_only` or `failing`. A run whose next step needs an unusable
  connection is suspended, not failed; only the flows that use it stop. The revocation check runs on a fake.
- Step 2 is done: the two hooks, the channel registry with renewal, quarantine. H09 holds
  (`tests/test_intake_channels.py`). Pub/Sub push tokens are checked against Google's keys.
- Step 3 is done (`services/mailbox_sync.py`). H08 holds (`tests/test_intake_mailbox.py`).
- Step 4 is done (`services/sheets.py`): reads and writes by business id; a divergent row is refused, not overwritten.
- Step 5 is done (`services/cases.py`, `services/case_folders.py`): a retry completes the same folder.
- Step 6 is done: the ofícios template (`templates/juridico_oficios/`), linking, the product's capabilities, runs
  started per entry. H01, H02, H03 and milestone A (simulation) hold on the labelled synthetic samples
  (`tests/test_intake_scenarios.py`). The office's anonymised samples replace them in FC7.
- Step 7 is built: the panel (`/panel`, `/cases/{id}`) with the queue ordered by due time, the task review with the
  entry and its documents, the case choice in triage, the case page with its history, and a 15-second refresh as
  the live update. The check with a controladoria member waits for homologation.
- Open: the Pub/Sub and hook settings are not in the Terraform stack yet; publishing the template's flow is done
  through the flows API (no screen); a message and a row about one new process open two conflict tasks (one case).

1. **Workspace connection [P].** A connection per project: service account with domain-wide delegation,
   restricted to the scopes and mailboxes of the project. Core's Google client (delegated credentials, service
   builders, pagination) is ported with write scopes and retries added. A connection test that checks read and
   write separately, in the shape of Core's connection test result. Gmail, every write and the push channels of
   the next steps have no Kirya source.
   Check: revoking the delegation turns the connection red in the health data and suspends only the flows that
   depend on it.
2. **Event intake [P].** The endpoints for Pub/Sub push and for Drive channels, the channel registry with
   expiry, the renewal job, quarantine for unknown channels. Notifications are stored and acknowledged; a worker
   processes them.
   Check: a notification with a wrong channel secret is quarantined with no call to Google (H09).
3. **Gmail reader [P].** Sync from the last confirmed cursor, attachments, deduplication by account and message
   ID, full resync when the history is gone, and the same sync on a fixed interval without any notification.
   Check: with the notification dropped on purpose, the interval sync stores the message once; the late
   notification adds nothing (H08).
4. **Sheets reader and writer [P].** Read rows and compare by business ID after a Drive notification; write by
   business ID and column map; never by row number.
   Check: a reordered sheet produces no change; a divergent manual edit opens a review instead of being
   overwritten.
5. **Drive writer [P].** Create the case folder and subfolders, file the original, record IDs. Reserve the case
   ID before writing; repair a half-finished opening.
   Check: with the link write failing after folder creation, a retry completes the same folder instead of
   creating a second one.
6. **Entries, linking and conflict [C on P].** The ofícios template: trigger, deduplication, proposed parties
   and reference, link confirmed / new / doubtful, manual triage, conflict decision, open or block.
   Check: H01, H02 and H03 with the labelled sample set.
7. **Panel, first version [P].** Queue ordered by risk and due date, the case page with timeline and source
   document, the review component, live updates.
   Check: a controladoria member completes a case opening on homologation without help.

Exit: H01, H02, H03, H08 and H09 pass. **Milestone A:** an ofício sent to the test mailbox becomes an opened
case with folder and spreadsheet row, in simulation and with real writes on a test Workspace.

### 5.7 Phase FC5: deadlines, drafting, review and send (about 3 weeks)

Needs the rules sheet (D-11), the recommendation template and the office's Gemini credential for homologation
(D-04).

**Progress on 2026-12-21.** Steps 1 to 8 are built and tested locally, against an in-memory Workspace and a mock
transport for Gemini. No call has reached the real Google or Gemini yet.
[The deadlines, answers and alerts reference](../DEADLINES_ANSWERS_AND_ALERTS_2026-12-21.md) explains the result.

- Step 1 is done: Gemini with the tenant's key and no fallback, failures by category, every call recorded, and the
  "Modelo de IA" tab. A revoked key or spent quota turns the credential `failing`, and the flow takes its manual path
  (H11, `tests/test_model_calls.py`).
- Step 2 is done: only released material goes in, and an excerpt counts only when it is found in the original. An
  injected instruction changes nothing (`tests/test_extraction.py`).
- Step 3 is done: suggest, confirm, activate and revise; the border test holds (`tests/test_calendar.py`). H04 and
  H05 hold (`tests/test_deadlines.py`). The policy is the template's default until D-11.
- Step 4 is done: Chat card or e-mail, acknowledgement in Andar 42, escalation once, and no case content in any
  alert (`tests/test_alerts.py`). Changed from the plan: the Chat card has a link, not an acknowledge button, so Chat
  calls nothing back into Andar 42.
- Steps 5 and 6 are done: the draft from the office's Docs template, with markers for fields without source; the
  approval bound to one version; the send refused when the content or the approver's access changed (H06); a send
  without an answer found in the mailbox, never repeated (H07). With no model and no Docs, the lawyer links a draft
  written by hand (H10). See `tests/test_answers.py`.
- Step 7 is done: one providência per rule, only after a confirmed or reconciled send.
- Step 8 is done: the case page reconstructs each send without its body (H16).
- Milestone B holds on the synthetic samples: the whole journey runs in simulation, with nothing written to Docs and
  nothing sent (`tests/test_answers.py`). With the office's own sample set it waits for FD.
- Open: the Chat app must be configured in the customer's Google Cloud project.

1. **Gemini provider [P].** Core's provider protocol and resolution by tenant are ported without the usage and
   cost modules and without the other providers. The Gemini provider of PR4 is written on that protocol: the
   tenant's credential from the secret store, no fallback key, failure kinds told apart, tokens recorded per
   call and per case. The key screen is Core's, reduced to one provider.
   Check: a call for tenant B never uses tenant A's key; with the key revoked, tasks go to the manual path and
   the health data shows why (H11).
2. **Extraction with evidence [P].** The AI extraction node: only material released for the case goes in; each
   field comes back with value or null, document, page, excerpt and reason for doubt; the excerpt is located in
   the original before it is shown. Instructions inside documents are treated as content.
   Check: a PDF carrying an injected instruction changes nothing; an unreadable document opens a manual task
   with the original (H04).
3. **Deadline subflow [C on P].** Suggest, confirm, monitor, revise, for the three deadlines of the office. No
   deadline becomes active without validation by the right person; a revised deadline keeps the previous value.
   Check: H04 and H05, plus the border test of the project document (Friday evening, local holiday, Monday).
4. **Alerts [P].** The Google Chat app: card with case code, task type, due date and a protected link; an
   acknowledge button; e-mail as fallback. Creation, delivery and acknowledgement recorded separately.
   Escalation to the substitute when there is no acknowledgement in time.
   Check: an unacknowledged alert escalates once; no party name or subject appears in any alert.
5. **Drafting [C on P].** Copy the office's Docs template, fill fields, mark fields without a source, keep the
   revision.
   Check: with the model unavailable, the lawyer can write the draft by hand and the flow continues (H10).
6. **Review and approved send [P].** The review screen with differences between versions and recipients; the
   send through Gmail under the approved content only; authorization re-checked at send time.
   Check: H06 and H07; the negative case of the project document (reviewer loses access between approval and
   send).
7. **Providência [C on P].** The rule that turns a confirmed outgoing message into one follow-up task, by class
   of message; a manually sent message is recorded as manual.
   Check: one task per rule for a confirmed send; none for an unknown result until it is reconciled.
8. **Audit view [P].** For any send: rule, author, version, approval and receipt, without opening the message
   body.
   Check: H16.

Exit: H04, H05, H06, H07, H10, H11 and H16 pass. **Milestone B:** the whole journey of §2.1 runs in simulation
with the office's sample set; external send is still off.

### 5.8 Phase FC6: virtual office, flow view, MCP and health (about 3 weeks, overlapping FC5) [P]

Mostly frontend, plus the MCP port. Can start when the panel of FC4 exists.

1. **Shared projection.** One read model for desks and queue: case, task, desk, owner, state, priority, due
   date, last revision, allowed actions. Filtered by permission before it is aggregated.
   Check: counts in the panel and in the office are equal under the same revision.
2. **Virtual office.** The fixed scene of the ofícios template in SVG and HTML: six desks, state and counter per
   desk, select a desk and a task, the same detail panel and review component, a short handoff animation with
   reduced-motion support, a list for small screens and screen readers. The layout file lives in the template.
   Check: H15; keyboard-only walkthrough; contrast measured against WCAG 2.2 AA.
3. **Flow view.** Read-only graph of the published flow with the path of a case or of a simulation highlighted,
   in React Flow.
   Check: the path shown for a finished case matches its trail.
4. **MCP server, ported.** Core's MCP server, OAuth server, client policy per tenant and AI clients screen, as
   proved in PR5, mounted on the API. Kirya's own tools and the server's links to the ontology are cut. Tools
   `list_workflows`, `get_run_status`, `list_my_tasks`, `explain_execution`, calling the same access service as
   the web. The tenant's list of allowed clients. Every call in the trail.
   Check: H13; H12 through the assistant; an attempt to approve through MCP is refused.
5. **Health panel.** Per connection: validity, last successful call, channel expiry, last notification, oldest
   pending item. Pause per connection and per project.
   Check: each failure injected in FC4 and FC5 appears here with its cause and who acts.

Exit: H12, H13 and H15 pass. **Milestone C:** all 17 scenarios pass on two synthetic tenants.

**Progress on 2026-12-21.** Steps 1 to 5 are built and tested locally. No real AI assistant has connected yet.
[The office, flow view, health and MCP reference](../OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) explains the result.

- Step 1 is done: one projection for the queue and the office, filtered before it is counted, with a revision; the
  counts are equal under the same revision (`tests/test_projection.py`).
- Step 2 is done: six desks from the template's `office.yaml`, state and counters, the same review component, the
  Painel/Escritório switch that keeps the task (H15, `office.test.tsx`), the handoff animation with reduced motion,
  a list on small screens, and the palette measured against WCAG 2.2 AA (`contrast.test.ts`). The keyboard-only
  walkthrough is to be done by a person.
- Step 3 is done: the read-only graph in React Flow with the run's path highlighted; the path of a finished case
  matches its trail (`tests/test_flow_view.py`).
- Step 4 is done as a reduced port: Core's OAuth provider, routes and rules, the tenant's allowed clients and an
  "Assistentes de IA" tab, four read-only tools on the same access rules, every call in the trail. H13, H12
  through the assistant, and an approval attempt refused hold (`tests/test_mcp.py`). What was cut is listed in the
  reference.
- Step 5 is done: per connection, the model key, stopped runs, undelivered alerts and unknown sends, each with its
  cause and who acts; pause per connection and per project (`tests/test_health.py`).
- Milestone C (all 17 scenarios on two synthetic tenants) is not yet run as one suite.

### 5.8b Phase FC6b: interface and the office's settings (4 to 5 weeks) [P]

The screens of FC2 to FC6 prove each function but look like separate pages. Before the office sees them in FC7,
they move to one structure, the one in the mockups of `docs/mockups_2026-12-21/`. That structure is a global
header, app tabs, list views, record pages with a stage path, and a settings area. The palette stays Andar 42's
own; no third party's colours, icons or marks.

0. **The gestor de configuração role.** Today the office's administrator (`tenant_admin`) both sets the office up
   and sees every case: the visibility filters skip it (`visible_cases`, `visible_projects`, `visible_runs`). The
   person who holds the keys, often the office's IT, should not read the ofícios. A new tenant-wide role,
   `settings_admin`, shown as "Gestor de configuração", sets the office up without seeing its work:
   - it may manage people, invitations and grants, the connectors and their keys, the projects' mappings and desk
     names (step 5), and read the health panel;
   - it sees no case, task, run, draft, deadline or office view. Health shows it codes and causes, not case
     content, and the trail shows it the setup events only;
   - it gives people their project roles, so it can bring the team in, but it cannot give the administrator role,
     change its own access or membership, or change an administrator; every grant it makes is in the trail;
   - `tenant_admin` is unchanged and keeps both areas, every case included (D-22, decided on 2026-12-21).
   The role is in the access constraints and in `access_grants.py`, and each settings endpoint accepts
   `tenant_admin` or `settings_admin` explicitly.
   Check:
   - a gestor de configuração sets up the demo office's connection, key, mappings and desk names;
   - it gets 404 on every case, task, run, office and flow route, and the case search returns nothing;
   - a test lists every route and its roles, so a new route without an explicit decision fails;
   - as a gestor de configuração, giving `tenant_admin`, changing its own grants or an administrator gets 403;
   - the trail records each change, with who, what, when and from where.
1. **Shell and tokens, on shadcn/ui.** The components are copied into the repository and themed with the
   look of the commercial proposal (v4): cream page, mint panels, teal headings, and the three role colours. Green
   is the platform's agents, lavender the AI agents, peach the office's team. Its tables use TanStack Table.
   A global header with search, the office switcher, alerts and settings. Tabs per area. Cards, tables and
   badges used the same way on every page. Search finds cases by process, party or code, in the session's tenant
   only.
   Where each person lands after sign-in:
   - a gestor de configuração goes straight to the settings home (step 5);
   - an office administrator sees two cards, "Configuração" and "Escritório", and can switch later from the
     header without coming back to them;
   - everyone else goes straight to the office or their tasks.
   Check: every page uses the shell; the contrast test covers the new tokens; each role lands where listed, and a
   person who holds no role in the tenant sees the screen for other offices, as today.
2. **Tasks as a list view.** It replaces the panel's queue: saved views, quick filters, a sortable table and a
   preview pane where the task is decided.
   Check: the list and the office still count the same work under one revision (H15).
3. **The case page.** Highlights, the path through the desks, the next step with who acts, tabs (draft,
   details, deadlines, documents, trail) and the activity timeline.
   Check: the two user tests of the project document, run on the demo office, in both screen modes.
4. **The office.** Desks as cards with their state, counts and next tasks; my tasks and the project's health
   beside them. The "Escritório" card opens it; when an office has more than one project, the card lists them.
5. **Settings.** `/admin` becomes a settings area. It opens on a home of cards, like Kirya's main screen
   (`TenantHomePage`: grouped cards with icon, title and description) without its data cards: people and roles,
   invitations, projects and carteiras, desks, connectors, AI assistants, project health, the audit trail. Each
   card opens its page, with a side menu to move between them.
   - **Desk names.** The office administrator and the gestor de configuração rename a project's desks. Only the
     name shown changes; the desk's key (`controladoria`) stays, because grants and flow nodes point to it. The
     name is stored on the project, over the template's, and shows in the office, the lists, the network, the
     pixel room and the alerts. Adding or removing desks changes the flow and is not part of this step.
   Check: a renamed desk shows its new name in the office; its operators keep their tasks; the trail records the
   old and new names; a name is required and at most 40 characters.
6. **Connectors.** One card per connector the office can use: Google Workspace, Gemini, AI assistants and Chat
   alerts. Each card shows its state; its page shows configuration, checks and activity, following Kirya's
   connectors page.
   - The Workspace connection is created, tested, paused and resumed there (the API exists since FC4).
   - The project's mappings are new in the API: intake and register spreadsheets, the Drive root folder, the
     answer template, the Chat space. Today the installation sets them.
   - The key is uploaded and replaced, never shown.
   Check:
   - an administrator sets up the demo office's Workspace connection and mappings from the screen alone;
   - a member who is not an administrator gets 404;
   - the trail records each change.

7. **The network view.** People and the platform's agents as avatars, and who passes cases to whom (mockup
   `network.html`). Each agent says what it is: AI (it uses the office's model), automation (it follows rules) or
   external (an AI assistant over MCP, read only). Edges are weighted by cases passed in the period, and a dashed
   edge marks a human approval. Drawn with React Flow, already a dependency since FC6: custom nodes for the
   avatars and animated edges, with no new library unless the layout needs one.
   - The office's network: a third view beside the list and the desks, for a week, a day or 30 days. A new
     endpoint adds up hand-offs between nodes from runs, tasks and effects already stored. It counts only the
     runs the person may see.
   - A case's network: on the case page, the people and agents that touched that case, in order, with when and
     what each did. The active node is highlighted. Anyone who can see the case sees it, unlike the flow view of
     FC6, which is for tenant administrators.
   Check:
   - the office's counts equal the trail's events for the period;
   - a case's network matches its trail step by step;
   - a member without a grant on the project sees neither;
   - the view has a text equivalent (the ordered list of hand-offs) for screen readers.
8. **Pixel avatars.** Each person builds a pixel-art character (mockup `avatars.html`) from a curated subset of
   the Liberated Pixel Cup (LPC) sprites. The choices are two silhouettes, seven skin tones, nine hair styles,
   and colours for hair, shirt, trousers and shoes. The agents are not chosen: they are robots drawn for Andar 42
   in their role colours (green automation, lavender AI, grey when their connection is paused).
   - Stored as seven choices on the user, valid in every tenant the person belongs to. No photo and no upload. A
     new user gets a random character until they choose. The endpoint accepts only values from the lists and
     records the change in the trail.
   - The browser composes the sprite: each layer is recoloured by palette, the layers are stacked on a canvas,
     and the result is cached per set of choices. The head crop serves the header, chips, the task list, the
     trail and the network nodes. The full sprite sits at the person's desk.
   - The office (step 4) gets a pixel room as a second look: the six desks with the person who holds each, the
     desk's robot, the counts on the plates, and a case folder moving to the next desk on a hand-off. With
     reduced motion the room is still.
   - Licences. The LPC art is licensed per layer under CC-BY-SA 3.0, GPL 3.0 and OGA-BY 3.0, and the
     recolourings are derivatives under the same terms. Only the curated sheets ship, apart from the code,
     with a `CREDITS.csv` taken from the generator's metadata. A credits page lists every file with its authors
     and licences, linked from the avatar page. Before FC7, Kognita's counsel confirms that the share-alike terms
     cover the art and its derivatives, not the application code.
   - **The team, people and agents together.** A "Equipe" button in the office opens a dialog that puts the
     team's people and the agents side by side, grouped by desk: at each desk, the person's character next to
     the desk's robot, with name, desk and what each does. Each agent says honestly what it is: only the
     Leitor uses the model (IA); the others follow rules (automação). It shows the people of the projects the
     person may see, and no case data.
   Check:
   - the dialog lists every desk with its people and its agent, and works with the keyboard and a screen reader;
   - a person changes the avatar and sees it in the header, the task list and the office;
   - a choice outside the lists gets 400, and the change is in the trail;
   - every shipped sheet has a credits row (a test compares the folder with `CREDITS.csv`);
   - with reduced motion nothing in the room moves.
9. **The roles page.** A "Papéis" section in the settings explains what each role does, so the person who gives
   out roles sees what they give. It explains and does not edit: the roles stay fixed in the code, and an office
   cannot create its own (not asked for).
   - Two kinds. The six access roles, each with what it sees and does by area (members, projects, connections,
     health, cases, tasks...), marked as view, change or decide. The functions of each project (controladoria,
     conflitos, redação, the external approver), each with the tasks it decides, at which desk, and what the flow
     does to which tool after each decision (Drive, Sheets, Docs, Gmail, the office's model, Andar 42 itself), an
     effect that needs an approval marked as such.
   - Opening a role shows a diagram in the network view's library and colours (role, areas, actions; or function,
     desks, tasks, tools), its text equivalent, and the people who hold it with their avatars. The roles on the
     members page link to their page.
   - Nothing is written twice. The functions come from the project's installed flow and office. The access roles
     come from a catalogue in the code, which a test compares with the route guards: a route without an entry, or
     an entry whose roles differ from its route's guard, fails.
   - For the office's administrator and gestor de configuração, like the rest of the settings. No case data.
   Check:
   - every guarded route is in the catalogue with the same roles, and every capability of the template has a tool;
   - a function's page lists its tasks and the tools after each decision, read from the flow;
   - a member with another role gets 403; the page works with the keyboard and a screen reader.

Exit: FC7 installs the office from these screens. The platform console of FC7 step 0 uses the same shell.

**Progress on 2026-12-21.** Steps 0 to 9 are built. Tested locally.

- Step 0 is done: the `settings_admin` role (migration `3f1d2a7c9b40`), the settings routes open to it, its refusals
  (`refuse_escalation`), health without case content and the trail of setup events only
  (`tests/test_settings_admin.py`). The list of routes it reaches is fixed in `tests/test_route_guards.py`.
- Step 1 is done: shadcn/ui's foundations (`radix-ui`, `class-variance-authority`, `clsx`, `tailwind-merge`) with
  button, card, badge and input on the proposal's tokens (navy, mint-soft, ai, ai-soft, measured in
  `contrast.test.ts`); the global header with the office switcher and a bar of areas by role; where each role lands
  (`shell.test.tsx`); TanStack Table in the task list (step 2); the header's search over the person's cases by code,
  process number or party name, in the session's tenant and the person's grants only (`CaseSearch.tsx`, the party
  match in `services/panel.py`, `tests/test_panel.py`, `shell.test.tsx`; not offered to the gestor de configuração,
  who sees no cases); the remaining pages' buttons moved to the shared `Button` (the old `.btn` rules are gone).
  The rest of the interface is on shadcn/ui too: label, native select (the browser's own select, kept for its
  keyboard and screen-reader behaviour), textarea, switch (the on/off controls), table (the task list, the trail,
  the platform console, the credits) and the status badges (risk, simulation, document links, a member's roles);
  shadcn ships no timeline, so `components/ui/timeline.tsx` follows its pattern. The old form, tag, queue and
  timeline rules of `App.css` are gone.
- Step 2 is done. The panel is a list view on TanStack Table 9 (`src/panel/TaskList.tsx`): quick filters (all,
  late, due today, awaiting approval) with their counts, a search over task, entry, case, process and desk, sortable
  columns with `aria-sort`, and views the person saves in this browser; the task is decided in the pane beside it
  (below it on narrower screens). The rows are the shared projection's items, which now carry the desk's current
  name and the case's process number, so the list and the office count the same work under one revision
  (`tests/test_projection.py`, `panel.test.tsx`). Tasks have no assignee, so the list shows no face yet.
- Step 3 is done. The case page opens on its highlights (parties, opened, next confirmed deadline, where it is),
  its path through the desks in order (done, here now, stopped, ahead; `aria-current` on the current desk), and the
  next open task with the people who can decide it and a link to it in the panel. Below: tabs for the draft and its
  sends, details, deadlines, documents and the full history, and the recent activity beside them. The path and the
  next steps come with `GET /api/v1/cases/{id}` (`services/case_path.py`, `tests/test_panel.py`,
  `panel.test.tsx`). Still to check: the two user tests of the project document, at the office.
- Step 4 is done. The office opens on the pixel room of step 8, with the cards as a second look (the choice kept in
  the browser). Each card shows its state, counts and next three tasks. Beside the desks: the day in numbers (with
  the way to the project's health for who sees it) and the person's next five tasks, each opening its desk; an open
  desk shows instead who works there, its agent and its tasks, as in the proposal; the task's review sits below
  (`office.test.tsx`). The start page's "Escritório" card lists the projects when there is more than one
  (`shell.test.tsx`).
- Step 5 is done: `/settings` opens on cards grouped as people, office, connections and AI, each section with a
  side menu (`/admin` redirects there); desk names (`services/desks.py`, the Mesas section); the audit trail's page
  (`src/admin/TrailPanel.tsx`, group "Acompanhamento" with the project's health): who with their avatar head
  (`actor_avatar` in `GET /api/v1/audit/events`), what in words, about what (a case's event links to its page),
  from where, filtered by kind and date and paged with the cursor; the gestor de configuração is offered only the
  setup kinds (`tests/test_audit_api.py`, `admin.test.tsx`).
- Step 6 is done. The settings home's "Conexões e IA" cards show each connector's state: Workspace, the Gemini key,
  the allowed AI assistants, and the Chat alerts. The Workspace page (`src/admin/WorkspacePanel.tsx`) creates the
  connection, tests it with a result per account and scope, pauses and resumes it, and replaces its key: a new file is
  sent once, never shown, and the connection is `unchecked` until tested (`PUT /api/v1/connections/{id}/key`,
  `connection.key_replaced` in the trail). The mappings are new in the API: `GET`/`PUT /api/v1/projects/{id}/mappings`
  for the Drive root folder, the answer template (stored in the setting the template names) and the intake and
  register spreadsheets (`services/project_mappings.py`). The trail records `project.mappings_changed` with the names
  of what changed. Tests: `tests/test_connections.py` and `admin.test.tsx`. Two departures from the text above:
  - Chat alerts are direct messages from the app through the Workspace connection (FC5), so there is no Chat space to
    map. The Chat card shows whether that connection works.
  - A member who does not configure gets 403, as on every settings route (`settings_admin` guard), not 404. Another
    tenant's project or connection gets 404.
- Step 7 is done. The office's third look, "Rede" (`src/panel/NetworkView.tsx`), draws the desks with their agent and
  people, and an edge per pair of desks weighted by the hand-offs over today, 7 or 30 days
  (`GET /api/v1/office/{id}/network`, `services/network.py`). A dashed edge means a person's decision passed the case
  on. The case page has a "Rede" tab with the case's hand-offs in order, each with who passed it on and the current
  desk highlighted. Both have their text equivalent as an ordered list. Tests: `tests/test_panel.py`,
  `tests/test_projection.py`, `office.test.tsx`, `panel.test.tsx`. Two departures from the text above:
  - The hand-offs are read from the node activations the runtime stores, not from the trail, which does not record
    activations. The check is therefore that the office's count equals the case's hand-offs for the same run.
  - The nodes are desks (their agent and their people), not one node per person. Tasks have no assignee, so a person
    shows on the edge they passed on, through the case's network.
- Step 8 is done. Seven choices on the user (migration `5b7e1c3d9a24`), `GET`/`PUT /api/v1/me/avatar` (a choice
  outside the lists gets 400, the change is in the trail as `user.avatar_changed`), and a derived character until
  the person chooses (`tests/test_avatars.py`). The browser recolours and stacks the curated LPC sheets
  (`frontend/public/lpc`, `src/avatars/sprites.ts`); the head shows in the header, which links to the editor
  (`/avatar`). The room seats at each desk the person who can take its tasks (`GET /api/v1/office/{id}/team`; the
  desk's specialist first), the desk's robot from the template's `office.yaml` (only the Leitor is AI; grey when
  its run is suspended), the plates as the desks' buttons, and a folder moving on a hand-off; still with reduced
  motion. The "Equipe" dialog puts people and agents side by side by desk. The credits page (`/avatar/credits`)
  lists every shipped sheet, and a test compares the folder with `CREDITS.csv` (`credits.test.ts`). Still open:
  counsel's reading of the share-alike terms before FC7. The head in the task list comes with step 2.
- Step 9 is done. `GET /api/v1/roles` (administrator and gestor de configuração) returns the access roles with
  their actions by area and their holders, and each project's functions with their tasks, desks and the calls the
  flow makes after each decision (`services/role_catalog.py`). The access roles' actions are a catalogue
  (`ACCESS_ACTIONS`), compared with the route guards by `tests/test_role_catalog.py`; the functions are read from
  the project's latest published flows, or its template's before one is published. The page is "Papéis" in the
  settings (`src/admin/RolesPanel.tsx`): cards, then one role with its diagram on React Flow (`RoleDiagram.tsx`:
  an access role's areas as cards with their actions; a function's tasks and the tools after them, an effect that
  needs an approval dashed), the same in words, and its holders. The roles on the members page link to it.
  Departures: what follows a decision is every call until the next person's task, so an early task lists the
  automatic steps of several desks; the diagram draws task to tool without the decision, which is in the list.

### 5.9 Phase FC7: homologation and parallel pilot (2 to 4 weeks) [C]

0. **Platform console [P], before the installation.** Today a tenant is created only with `scripts/create_tenant.py`,
   and the administration page (`/admin`) works inside one tenant. The development administrator is refused outside
   development. The console is a separate area for Kognita's platform operators:
   - a platform operator role, held by people and not by any tenant membership;
   - sign-in as assumed in D-20 (local password with a second factor);
   - a list of tenants, creating one (key, name, Workspace domain, first administrator invited, as the script does
     now), and suspending or resuming one.
   It shows no tenant's data: no cases, tasks or trail entries. It writes a trail of its own (who, what, when, from
   where). The script stays for automation and reuses the same service.
   Check: an operator creates the office's tenant from the console, and its administrator joins at first sign-in.
   Someone without the role gets 404 on every console route. An office administrator cannot reach the console. The
   trail records each creation and suspension.
1. **Installation at the office.** Tenant, project from the template, people, connection, Gemini key, Chat app,
   allowed AI assistant, spreadsheet mapping, deadline rules. Mode: simulation.
   Check: the 17 scenarios on the office's homologation data; the office signs the result.
2. **Parallel operation.** For at least two weeks the team works as today and compares Andar 42's proposals with
   what they did. No automatic effect.
   Check: a divergence report with every difference classified and corrected or explained.
3. **Training.** Controladoria, lawyers, the IT owner of each connection.
   Check: the two user tests of the project document (find the most urgent case, open the source, return a
   draft), in both screen modes.
4. **Stop rehearsal.** Pause per connection and per project, manual path, model unavailable.
   Check: the rehearsal is done with the office present and recorded.

Procedural deadlines are suspended from 20 December to 20 January. If the office's volume drops in that period,
do not run the parallel operation or measure the baseline in it.

Exit: the office approves the first internal writes.

**Progress on 2026-12-21.** Step 0 is built and tested locally; steps 1 to 4 happen at the office.

- Step 0: the operator role is a flag on the person (`users.platform_operator`, migration `8a1c4e2f6b70`), granted
  with `scripts/platform_operator.py`. `/api/v1/platform` lists tenants, creates one (key, name, Workspace domain,
  first administrator invited) and suspends or resumes one (`api/platform.py`, `services/platform_console.py`, which
  `scripts/create_tenant.py` now calls). It shows no tenant's data. Its own trail is `platform_events`, which belongs
  to no tenant. A suspended tenant's sessions and assistant tokens stop being accepted (`load_principal`). The page is
  `/platform` (`src/platform/PlatformPage.tsx`). Everyone else, an office administrator included, gets 404 on every
  route (`tests/test_platform_console.py`, `platform.test.tsx`). Still open:
  - The sign-in of D-20, a local password with a second factor, is not ported yet: operators use the ordinary session
    (Google, or the development administrator locally). Porting Kirya's second-factor modules is its own step, before
    the console is used outside development.
  - Suspension stops access, not background work: the workers still read the mailboxes and run the flows of a
    suspended tenant. Pausing its projects stops them.
  - The administrator joining at first sign-in uses the invitation path tested since FC2, not a new test here.

### 5.10 Phase FC8: staged activation (after acceptance) [C]

1. Internal writes (folder and spreadsheet) for one carteira.
2. Assisted send for one mailbox, after formal acceptance.
3. Measurement against the baseline of FD, on-call owner, review at 30 days.

Check for each stage: the office signs, and the pause command has been rehearsed for that stage.

## 6. Data model by phase

Only the tables each phase needs. Every table carries the tenant in its key and is under row-level security.

| Phase | Tables |
| --- | --- |
| FC0 | user, tenant, membership, invitation, audit event (extracted from Kirya Core) |
| FC2 | Google identity, project, carteira, access grant, secret reference |
| FC3 | flow definition, flow version, run, node activation, task, decision, approval, effect intent, receipt, timer, outbox |
| FC4 | connection, notification channel, raw notification, entry, case, demand, party, document reference |
| FC5 | model credential reference, model call, evidence, deadline and its revisions, draft revision, alert and its delivery |
| FC6 | OAuth client, authorization, token (ported from Kirya Core), allowed AI client per tenant |
| FC6b | the `settings_admin` role in access grants, desk names per project, avatar choices per user |

LangGraph's checkpoint tables live in their own schema with their own credentials, apart from the domain tables.

## 7. Security and tenancy

- **Tenant from the session.** No endpoint, webhook or MCP tool takes the tenant from its input. Webhooks resolve
  it from the channel registry; MCP resolves it from the token.
- **Deny by default.** Every route has an explicit role check, enforced by the route-walking test of FC2.
- **Two isolation layers.** Row-level security in PostgreSQL and the access service in the application. The
  isolation suite runs on every pull request with two tenants.
- **Carteira inside the tenant.** A person without access to a carteira sees no case, no count and no hint that
  the case exists, in search, API, export, desk, alert or assistant.
- **The model.** Only the tenant's Gemini credential; content checked against the carteira's restriction before
  each call; document text treated as data.
- **Webhooks.** Origin verified (signed token for Pub/Sub, channel secret for Drive, request verification for
  Chat); unknown origin quarantined; handlers store and acknowledge only.
- **Effects.** No external send without a valid approval for the exact content, a current grant and an intent
  record.
- **Logs.** No party names, message text, tokens or keys in logs, traces or alerts.
- **Trail.** Every state change and every MCP call recorded with who, what, when and from where.
- **Cryptography.** Only `core/crypto` touches crypto libraries. Every encrypted field is a versioned
  AES-256-GCM envelope bound to its tenant and purpose. OpenSSL 3.5 or later is checked at build. The crypto
  inventory names every link and whether it negotiated hybrid key exchange (§4.4).
- **Dependencies.** Pinned; `pip-audit` in CI; every copied Kirya file in the inventory.

## 8. Order and timeline

```mermaid
gantt
  title Founder customer roadmap (indicative weeks)
  dateFormat X
  axisFormat %s
  section Customer
  FD discovery            :fd, 0, 2
  FC7 homologation, pilot :fc7, 13, 16
  section Platform
  FC0 setup, first ports  :fc0, 0, 2
  FC1 proofs              :fc1, 1, 3
  FC2 core                :fc2, 3, 5
  FC3 flow layer          :fc3, 5, 7
  FC4 intake, opening     :fc4, 5, 8
  FC5 deadlines to send   :fc5, 8, 11
  FC6 office, MCP, health :fc6, 10, 13
```

| Milestone | Week (indicative) | What can be shown |
| --- | --- | --- |
| Proofs closed | 3 | The seven proofs and the decisions they close. |
| A · case opening | 8 | An ofício becomes an opened case with folder and spreadsheet row. |
| B · full journey in simulation | 11 | Deadlines, draft, review and simulated send with the office's samples. |
| C · all scenarios on two tenants | 13 | Panel, virtual office, Chat alerts and the AI assistant. |
| Pilot accepted | 15 to 17 | Divergence report signed; first internal writes approved. |

FC3 and FC4 overlap, and so do FC5 and FC6; that needs two backend engineers or a longer calendar. With one
backend engineer, add three to four weeks.

The durations already count on the ports of §4. Porting removes design risk more than calendar time: each port
still has to be cut loose from Core and its tests made to pass here. The model extraction in FC0 is the first
measure of how long that takes; re-estimate FC2 after it.

## 9. Decisions and when each is needed

Numbers are those of the decision register in the project document.

| Needed before | Decision | Who decides |
| --- | --- | --- |
| FC0 ends | D-03 Azure region (the host and the workers are decided: §4.5). | Engineering and product |
| FC1 starts | D-01 Reuse by copying code (assumed). | Product |
| FC1 ends | D-18 Pub/Sub project and delivery. (D-02 closed on 2026-12-21: PR1 passed, candidate 1.) D-21 Links left without hybrid key exchange after measurement: accept and record, or change the route. | Engineering; product for D-21 |
| FC2 starts | D-20 Sign-in methods to port. Assumed: Google OIDC for the office's people; local password with a second factor only for Kognita's administrators. | Product |
| FC4 starts | D-06 Mailboxes in scope. D-09 Kind and volume of ofícios. D-10 Carteiras. Spreadsheet columns. | The office |
| FC5 starts | D-04 Gemini credential. D-11 Deadline rules. D-12 Destination of the providência. D-19 Alert channel. D-16 Document reading. | The office; engineering for D-16 |
| FC6 starts | D-05 AI assistant in use. | The office's IT |
| FC6b starts | D-22 Who holds the gestor de configuração role at the office. (Its other part closed on 2026-12-21: the office administrator keeps seeing every case.) | The office's partners |
| FC7 starts | D-20, its open part: how Kognita's platform operators sign in to the platform console (FC7 step 0), and who holds that role. | Product |
| Proposal signed | D-08 Official system per information. D-14 Template ownership. D-17 Price. | Partners and Kognita |
| Second customer | D-07 Google's verification for restricted Gmail scopes. | Engineering, with Google's answer |

D-13 (Legal One) and D-15 (billing) are outside this roadmap.

## 10. What the commercial proposal can take from this

- **Deliverables.** The journey of §2.1, shown at milestones A, B and C.
- **Acceptance annex.** The 17 scenarios of §2.3, signed at FC7.
- **Split of effort.** [P] packages are Kognita's product investment. [C] packages (FD, the ofícios template
  parts of FC4 and FC5, FC7 and FC8) are the customer's setup. Estimate both after FC1; price only the second in
  the setup fee.
- **Customer obligations.** A controladoria member with reserved hours from FD to FC8, the anonymised labelled
  sample set, the Workspace administrator's authorization, the Gemini key with billing, the Chat app
  installation.
- **Running costs to quote.** Azure hosting and database per month; the Pub/Sub topic; support hours. Gemini
  usage is paid by the customer and only estimated in the proposal.
- **Security statement.** The post-quantum posture of §4.4, worded as what was measured and when: which links
  negotiate hybrid key exchange, which depend on Google or Azure. Not a general claim of quantum safety.
- **Staging.** Discovery (FD) as a separate paid phase whose result fixes the price of the rest.

## 11. What to cut first if the calendar is short

In this order, each with what the customer loses:

1. Flow view in React Flow: show the diagram LangGraph can export instead. Loses the highlighted path.
2. Handoff animation in the virtual office. Loses nothing functional.
3. Acknowledge button in Chat: keep the link only. Acknowledgement is then recorded when the case is opened.
4. `list_workflows` and `explain_execution` in MCP: keep `list_my_tasks` and `get_run_status`.
5. E-mail fallback for alerts and the Calendar entry.
6. The second entry door (a row released in the conflict spreadsheet first): start from e-mail only. Confirm
   with the office before cutting; the notes of 17/12 describe this door.

Not to be cut: the crypto module and its boundary test (retrofitting them later means a migration), isolation
between tenants and carteiras, approval bound to content, receipt and reconciliation,
human validation of every deadline, simulation mode, periodic reconciliation of the mailbox.
