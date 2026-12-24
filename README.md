# Andar 42

Andar 42 is a multi-tenant SaaS platform for workflow automation. A team describes its work as a flow (who does
what, which deadlines apply, what needs approval before anything leaves the office), and the platform runs it over
the tools the team already uses, starting with Google Workspace. The first customer is a law office; its first
flow is the handling of ofícios, from the e-mail that arrives to the approved recommendation sent to the client.

What the product is, and why it is built this way, is in the
[project document](docs/Andar-42-Projeto-v2-0_2026-12-21.md) (in Portuguese). The work in progress is planned in
the [founder-customer roadmap](docs/ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md). The
[documentation index](docs/README.md) puts the other reference documents in context.

## Running it locally

Requirements: conda, Node.js 22, and a PostgreSQL 16 server (the team uses a local Docker container).

1. **Environment.** `conda env create -f environment.yml` creates `andar42` with Python 3.11 linked to OpenSSL 3.5
   or later, which the product requires (see the [cryptographic inventory](docs/CRYPTO_INVENTORY_2026-12-21.md)).
   Check with `conda run -n andar42 python scripts/check_runtime_tls_stack.py`.
2. **Settings.** Copy `.env.example` to `.env` and fill in the database values. Every server and database parameter
   is read from there. Also set `JWT_SECRET_KEY` (at least 32 bytes) and `ENCRYPTION_KEY` (32 random bytes,
   base64url): `python -c "import secrets,base64;print(secrets.token_urlsafe(48));print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"`.
3. **Database.** Create two roles, neither superuser nor exempt from row-level security: an owner role
   (`PG_MIGRATION_USER`) that owns the databases `andar42db` and `andar42db_test` and runs the migrations, and an
   application role (`PG_LOCAL_USER`) with only `CONNECT` on both; the migrations grant it data access. The tests
   rebuild `andar42db_test` on every run. Then `conda run -n andar42 python -m alembic upgrade head`, and
   `PYTHONPATH=$PWD conda run -n andar42 python scripts/seed_templates.py` to publish the repository's templates
   (each folder of `templates/` as its version, never overwriting a stored one).
4. **Start.** `conda activate andar42 && python start_server.py` starts the API, the flow worker and the frontend
   together; Ctrl+C stops all three. (Avoid `conda run` here: it does not pass Ctrl+C on to the script.) The
   frontend is at `http://localhost:5142`, the API documentation at `http://127.0.0.1:8042/docs`. The worker fires
   timers and moves flow runs on; its health is at `http://127.0.0.1:8043/health/live`, and it looks for work every
   `FLOW_WORKER_POLL_SECONDS` (30 by default; lower it locally to see runs move faster).
5. **Sign-in.** Sign-in is with Google only (a Workspace account). Create an OAuth client of type "Web application"
   in a Google Cloud project, with the redirect URI `http://localhost:5142/api/v1/auth/google/callback`, and put
   its id and secret in `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Then map a tenant to your Workspace domain
   and invite its first administrator:
   `python scripts/create_tenant.py --key demo --name "Demo" --domain example.com --admin-email you@example.com`.
   The administrator joins the first time they sign in with that address.

   To try the platform without a Google client, set `PLATFORM_ADMIN_EMAIL` and `PLATFORM_ADMIN_PASSWORD` (12
   characters or more) in `.env`. The home page then shows a "Conta de administrador (desenvolvimento)" form; the
   account is the administrator of the office "Andar 42 (desenvolvimento)", created at its first sign-in. The
   settings refuse these values outside `ENVIRONMENT=development`.

   To see the virtual office with work on it, stop `start_server.py` and run `python scripts/demo_office.py`. It
   loads a second office, "Escritório de demonstração", whose cases went through the real flow with an in-memory
   Google, and makes the development administrator its administrator; switch to it from the office name in the
   header. Its Google connection is left paused, so nothing is called outside: a task decided there moves its case
   on until the next step that needs Google, where the run stops and shows on the health page.
   `python scripts/demo_office.py --retire` sets it aside, so the next run loads a new one.

## Tests

- Backend: `conda run -n andar42 python -m pytest tests -q -n 3`. Tests marked `postgres` use `andar42db_test` and
  skip when the server cannot be reached. Google is faked in the tests; no Google client is needed.
- Frontend: `npm run test:unit` and `npx tsc -b` in `frontend/`.
- The `Tests` workflow runs both on every pull request, plus the TLS stack check and the dependency audit.

## Layout

| Path | What it holds |
| --- | --- |
| `backend/app/` | The API (FastAPI). `core/crypto` is the only place that uses cryptography; `models/` the tables. |
| `backend/app/flows/` | The flow layer: the definition and its JSON Schema, the publication rules, the compiler to LangGraph. [docs/FLOW_LAYER_2026-12-21.md](docs/FLOW_LAYER_2026-12-21.md) explains it. |
| `backend/app/ontology/` | The ontology: the kernel types, the loaders of a template's declared types, policies and case plan. [docs/ONTOLOGY_SYSTEM_2026-12-22.md](docs/ONTOLOGY_SYSTEM_2026-12-22.md) explains it, with the generic capabilities on declared objects. |
| `backend/app/mcp_adapter/` | The MCP server for the customer's AI assistant and its OAuth routes, off unless `MCP_ENABLED`. [docs/OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md](docs/OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) explains it, with the virtual office, the flow view and the health panel. The same folder holds the template builder for the Andar 42 team's own assistants (`/mcp-build/`, off unless `MCP_BUILDER_ENABLED`; the assistants it answers are chosen on the platform console's Assistentes tab), explained in §12 of [docs/WORKFLOW_STUDIO_2026-12-23.md](docs/WORKFLOW_STUDIO_2026-12-23.md). |
| `backend/app/connectors/` | The narrow interfaces to Google Workspace (Gmail, Drive, Sheets, Docs), Google Chat and Gemini. |
| `backend/app/flow_worker.py`, `intake_worker.py`, `alert_worker.py`, `worker_app.py` | The worker process: fires timers and moves runs on, reads the Workspace mailboxes and spreadsheets, sends and escalates alerts, behind `/health/live`. [docs/INTAKE_AND_CASES_2026-12-21.md](docs/INTAKE_AND_CASES_2026-12-21.md) explains intake; [docs/DEADLINES_ANSWERS_AND_ALERTS_2026-12-21.md](docs/DEADLINES_ANSWERS_AND_ALERTS_2026-12-21.md) the deadlines, answers and alerts. |
| `templates/` | Project templates: settings, declared types, flows, case plan, policies, the office layout, words and samples. `juridico_oficios/` is the founder customer's; `contas_a_pagar/` is a synthetic second template, written with no platform change. |
| `backend/migrations/` | Alembic migrations, including the row-level security policies. |
| `frontend/` | The web application (React, TypeScript, Vite, Tailwind). `src/platform/builder/` is the workflow studio, where the Andar 42 team builds templates; [docs/WORKFLOW_STUDIO_2026-12-23.md](docs/WORKFLOW_STUDIO_2026-12-23.md) explains it, with the template drafts, simulation and publication behind it. |
| `scripts/` | Tools decoupled from the application: TLS checks and probes, tenant creation, the demonstration office, AI assistant registration, the flow schema export. |
| `tests/` | Backend tests. |
| `deploy/` | Azure infrastructure (OpenTofu) and the container start script. [deploy/README.md](deploy/README.md) lists the first-deployment steps. |
| `docs/` | Project document, roadmaps and reference documents. |

Code brought over from Kirya is listed, file by file, in [docs/COPIED_FROM_KIRYA_2026-12-21.md](docs/COPIED_FROM_KIRYA_2026-12-21.md).
