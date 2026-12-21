# Code copied from Kirya

**Date:** 2026-12-21
**Source:** Kirya Core, revision `e0b3e487`, read with `git show` (the Kirya working tree is never modified).
**Rule:** every file copied from a Kirya repository has a row here, added in the same commit as the file. A pull
request that copies code without a row is not finished.

Andar 42 reuses Kirya by copying code, never by importing a Kirya package or calling a running Kirya service
(decision D-01 of the project document). This inventory says where each copy came from, what was cut, which tests
came with it, and when the copy could be replaced. It is how a fix made later in Kirya is found and carried over.

Modes: **as is** (copied with names and comments adjusted), **strip** (copied, with parts cut), **pattern** (only
the shape was followed; the code is new).

## Backend

| Andar 42 | Kirya Core | Mode | What was cut or changed | Tests brought |
| --- | --- | --- | --- | --- |
| `backend/app/core/crypto/config.py` | same path | strip | HKDF label `andar42-crypto`. Signing algorithms reduced to `HS256`: Andar 42 issues no classical public-key signature. Google is the only federated provider. | `test_core_crypto_envelope.py` |
| `backend/app/core/crypto/envelope.py` | same path | as is | Authenticated-data label `andar42`. | `test_core_crypto_envelope.py` |
| `backend/app/core/crypto/errors.py` | same path | as is | None. | (through the others) |
| `backend/app/core/crypto/jwk.py` | same path | strip | `sign` refuses every algorithm outside `SIGNING_JWS_ALGORITHMS`. ES256 key generation and the JWK algorithm map cut. | `test_core_crypto_jwk.py` |
| `backend/app/core/crypto/keyring.py` | same path | as is | None. | `test_core_crypto_keyring.py` (ported; the store is built on a `StaticKeyring` instead of a Fernet key, and the MFA legacy key id case is cut) |
| `backend/app/core/crypto/passwords.py`, `tokens.py`, `transport.py` | same paths | as is | None. | `test_core_crypto_primitives.py`, `test_api_skeleton.py` |
| `backend/app/core/crypto/__init__.py` | same path | strip | `legacy` and `signatures` not exported. | |
| (not copied) | `core/crypto/legacy.py`, `core/crypto/signatures.py` | | `legacy.py` reads formats from before Kirya's envelope; Andar 42 has none. `signatures.py` verifies Ed25519 documents; no use in Andar 42. | |
| `backend/app/core/crypto/tenant.py` | (new) | | Envelope with the tenant always in the authenticated context. | `test_core_crypto_envelope.py` |
| `scripts/check_runtime_tls_stack.py` | same path | strip | Reads the OpenSSL bundled in `psycopg-binary` (psycopg 3) instead of psycopg2. | `test_runtime_tls_stack_check.py` |
| (not copied) | `scripts/report_pg_sslmode.py` | | Reports Kirya's stored data-source connections; Andar 42 has none. The `sslmode` policy itself is applied by `config.py`. | |
| `backend/app/services/csrf.py` | same path | as is | Refusal through `error_responses.api_error` with code `CSRF_TOKEN_INVALID`. | `test_csrf.py` (new) |
| `backend/app/services/rate_limit.py` | same path | as is | Refusal with code `RATE_LIMITED`. | `test_rate_limit.py` |
| `backend/app/log_redaction.py` | same path | strip | Kirya's sign-in callback paths replaced by `/api/v1/auth/google/callback`. | `test_api_skeleton.py`, `test_observability.py` |
| `backend/app/observability.py` | same path | as is | Comments; excluded paths are the two health probes. | `test_observability.py` (Entra callback cases cut) |
| `backend/app/services/readiness.py` | same path | strip | Help-corpus check cut; migrations under `backend/migrations`. | `test_api_skeleton.py` |
| `backend/app/spa_static.py` | same path | as is | `health` added to the paths that never fall back to the app shell. | `test_spa_static.py` (bundle-resolution cases rewritten) |
| `backend/app/main.py` | blocks of `main.py` | pattern | Security headers, error containment, health probes and the two access-log filters, rewritten in an application factory. Content-Security-Policy enforced (Kirya: report only). | `test_api_skeleton.py` (new) |
| `backend/app/error_responses.py`, `error_codes.py` | `error_codes.py` | pattern | Same body shape (`code`, `message`), this product's codes. | |
| `backend/app/models/platform.py` | `models/database.py`: `User`, `Tenant`, `TenantMembership`, `UserInvitation`, `AuditEvent` | strip | Everything tied to the ontology graph cut. `User`: global role, recovery e-mail and onboarding fields cut; `is_active` is a boolean; sign-in by identity provider is the default. `Tenant`: MFA policy default and data sources cut. `UserInvitation`: e-mail job link cut (comes with the e-mail port in FC2); redeemed by Google sign-in with the verified address, carrying the grants it gives. `Tenant`: Workspace domain and just-in-time switch added. `AuditEvent`: Metamorph and app event indexes, application and credential columns cut. Row-level security added in the migration. | `test_tenant_isolation.py` (new) |
| `backend/app/services/request_context.py` | same path | as is | Trusted proxy ranges read from `get_settings()`. | `test_audit.py` |
| `backend/app/services/audit.py` | `services/audit_conventions.py` | pattern | Action pattern, forbidden detail keys and the one writer kept; the vocabulary is this product's. `case_id` and `cause` added. | `test_audit.py` (new) |
| `backend/app/services/sessions.py` | `services/auth_service.py` (token helpers) | strip | Passwords, user creation and the default admin cut (local accounts wait for D-20). Tokens carry the tenant (`tid`); every token carries a `kid`, so a token without one is refused. Cookie helpers added. | `test_sessions.py` (new) |
| `backend/app/services/federated_jwks.py` | same path | as is | Docstring. | `test_google_signin.py` |
| `backend/app/services/google_signin.py` | `services/google_oidc.py` | strip | One platform registration from settings (Kirya: per deployment, in the database, with a development simulator origin). Flow sealed in a short-lived cookie (Kirya: a transaction row); legacy flow format cut. The hosted domain is required and resolved to the tenant afterwards, instead of being checked against one configured domain. | `test_google_signin.py` (new; Kirya's `test_google_oidc.py` cases rewritten against a fake Google) |
| `backend/app/services/identity.py`, `core/access.py`, `api/auth.py` | `api/google.py`, `services/federated_invitation.py`, `services/google_domain.py`, `api/dependencies.py` | pattern | New code in Kirya's shape: tenant by Workspace domain, invitation by verified e-mail, just-in-time membership, roles from access grants, a guard declared on every route. | `test_auth_api.py`, `test_route_guards.py` (new) |
| `backend/app/services/connector_secrets.py` | same path | strip | The Fernet shape of the local file, the moves between shapes and their backups cut: the file is always one envelope, sealed with the application keyring. Key Vault names prefixed `andar42-secret-`. Settings read through `get_settings()`. | `test_connector_secrets.py` (ported; the credential metadata cases belong to Kirya's connector credentials, not ported) |
| `backend/app/services/tenant_secrets.py` | `services/connector_credentials.py` | pattern | New: one reference per tenant, purpose and label; a replaced value leaves the store only after the commit. | `test_tenant_secrets.py` (new) |
| `requirements.txt` | `requirements.txt` | pattern | Kirya's pins for every library both use. psycopg 3 instead of psycopg2. | |

## Frontend

Kirya paths are under `frontend-next/`; Andar 42 paths under `frontend/`. Kirya's `apiService.ts` (8,557 lines) was
not copied: `src/services/api.ts` is a new 12-line wrapper. The session service (`src/services/session.ts`), the
session menu and the sign-in notice (`src/auth/`) are new: Kirya's sign-in pages serve local accounts, MFA and Entra,
which Andar 42 does not have yet. Kirya's members, invitation and tenant configuration screens
(`MembersPage.tsx`, `InvitationLink.tsx`, `TenantConfigurationPage.tsx`) were not copied either: they are built on
Kirya's global roles and its ontology scopes. The administration page (`src/admin/`) is new, on this product's roles
per project and carteira.

| Andar 42 | Kirya | Mode | What was cut or changed |
| --- | --- | --- | --- |
| `tsconfig.json`, `tsconfig.app.json`, `tsconfig.node.json` | same | as is | None. |
| `postcss.config.js` | same | strip | `autoprefixer` removed (Tailwind 4 prefixes). |
| `vite.config.ts` | same | strip | Port 5142, proxy of `/api` and `/health` to `VITE_API_TARGET`; sign-in, MCP and OIDC routes cut. |
| `index.html`, `.gitignore` | same | strip | Product name; shortened. |
| `src/vite-env.d.ts`, `src/localeContext.ts`, `src/main.tsx` | same | as is | Toast import path only. |
| `src/locale.tsx` | same | strip | Locale in `localStorage` (`andar42.ui.locale`) only; Kirya's cookie and its focus re-read cut. pt-BR default kept. |
| `src/messages.ts` | same | strip | `pluralMessage` cut. |
| `src/i18n/catalogRegistry.ts`, `messageParameters.ts` | same | pattern | Two catalogs (`shared`, `home`); the parameter list is written by hand (Kirya generates it). |
| `src/i18n/shared.pt-BR.json`, `shared.en-US.json` | `shared.*.json`, `core.*.json` | strip | Language, toast, dialog and toggle texts only; keys renamed under `shared.`. |
| `src/LanguageSwitcher.tsx` | same | as is | Message keys. |
| `src/AppHeader.tsx` | `src/AuthenticatedHeader.tsx` | strip | Brand, title and language switcher only; logo is a `lucide-react` icon. |
| `src/AppShell.tsx`, `src/App.tsx` | same | strip | Header and main area only (Kirya's shell: 498 lines). |
| `src/ui/controls.tsx` | `src/tenant/ui.tsx` | strip | `Toggle` and `Field` (without its help tooltip). |
| `src/ui/PlatformDialog.tsx`, `src/ui/ToastContext.tsx` | `src/atlas/PlatformDialog.tsx`, `src/atlas/ToastContext.tsx` | as is | Colours, radius and shadow of the light theme. |
| `src/App.css`, `src/index.css` | same | strip | Only the rules of the classes above, restyled; Kirya's class names kept so later ports find them. Dark theme replaced by the light one; all colours in one `@theme` block. |
| `package.json` | same | pattern | Kirya's exact versions, except three tools moved to patched releases because `npm audit` flagged them: vite 7.1.5 to 7.3.8, vitest 3.2.4 to 4.1.12, tailwindcss and `@tailwindcss/postcss` 4.1.13 to 4.3.5 (drops a flagged `tar`). |

The home page, its status card, `src/services/platformStatus.ts` and the four test files are new.

## Azure deployment

Kirya paths are at the repository root unless noted. Nothing here has been applied to Azure yet.

| Andar 42 | Kirya | Mode | What was cut or changed |
| --- | --- | --- | --- |
| `deploy/terraform/versions.tf`, `.terraform.lock.hcl` | `deploy/terraform/` | as is | Same azurerm 5.6.0 pin and lock. |
| `deploy/terraform/main.tf`, `variables.tf`, `outputs.tf` | `deploy/terraform/` | strip | AKS, Metamorph, Azure OpenAI, brownfield modes and Helm values cut. App Service plan, the Web App and the worker Web App (`worker_enabled`, off until FC3) added. Region has no default (D-03). |
| `deploy/terraform/backend.tf`, `environments/*.example` | `backend.tf.example`, `greenfield.tfvars.example` | strip | One state and one variables file per environment. |
| `deploy/terraform/modules/network` | same | strip | AKS subnet, ingress and OpenAI zone cut. App subnet delegated to App Service, an operations subnet, a NAT gateway; no subnet has default outbound access. |
| `deploy/terraform/modules/identity` | same | strip | AKS federation replaced by an application identity and a deploy identity federated to GitHub. |
| `deploy/terraform/modules/keyvault` | same | strip | Brownfield and attribute conditions cut; purge protection always on. |
| `deploy/terraform/modules/postgres` | same | strip | Password authentication (write-only, never in state) instead of Entra; minimum TLS 1.3; database `andar42db`. |
| `deploy/terraform/modules/app_service_plan`, `web_app` | `backend/app/infrastructure/modules/azure_app_service_plan`, `azure_web_app` | strip | Container from the registry through the managed identity, HTTPS only, minimum TLS 1.3, Always On, health check, deny-all inbound for the worker. |
| `deploy/startup.sh` | `startup.sh` | strip | Migrations (web app only) then uvicorn; SSH, MFA bootstrap and e-mail workers cut. |
| `Dockerfile`, `.dockerignore` | `Dockerfile.k8s`, `.dockerignore` | pattern | Same base image digests. Frontend build stage, runtime as an unprivileged user, TLS stack check at build, `PGSSLROOTCERT` for `verify-full`. |
| `.github/workflows/deploy-azure.yml` | same | strip | Manual dispatch to `homologation`; OIDC sign-in to Azure instead of publish profiles; readiness check after deploy. |
| `deploy/postgres/create_app_role.sql`, `deploy/README.md` | (new) | | One-time creation of the application role (not superuser, no row-level security bypass); operator steps. |
