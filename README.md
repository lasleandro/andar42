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
   rebuild `andar42db_test` on every run. Then `conda run -n andar42 python -m alembic upgrade head`.
4. **Start.** `conda activate andar42 && python start_server.py` starts the API and the frontend together; Ctrl+C
   stops both. (Avoid `conda run` here: it does not pass Ctrl+C on to the script.) The frontend is at `http://localhost:5142`, the API documentation at `http://127.0.0.1:8042/docs`.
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

## Tests

- Backend: `conda run -n andar42 python -m pytest tests -q -n 3`. Tests marked `postgres` use `andar42db_test` and
  skip when the server cannot be reached. Google is faked in the tests; no Google client is needed.
- Frontend: `npm run test:unit` and `npx tsc -b` in `frontend/`.
- The `Tests` workflow runs both on every pull request, plus the TLS stack check and the dependency audit.

## Layout

| Path | What it holds |
| --- | --- |
| `backend/app/` | The API (FastAPI). `core/crypto` is the only place that uses cryptography; `models/` the tables. |
| `backend/migrations/` | Alembic migrations, including the row-level security policies. |
| `frontend/` | The web application (React, TypeScript, Vite, Tailwind). |
| `scripts/` | Tools decoupled from the application: TLS checks and probes. |
| `tests/` | Backend tests. |
| `deploy/` | Azure infrastructure (OpenTofu) and the container start script. [deploy/README.md](deploy/README.md) lists the first-deployment steps. |
| `docs/` | Project document, roadmaps and reference documents. |

Code brought over from Kirya is listed, file by file, in [docs/COPIED_FROM_KIRYA_2026-12-21.md](docs/COPIED_FROM_KIRYA_2026-12-21.md).
