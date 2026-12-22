# Code copied from Kirya

**Date:** 2026-12-21
**Source:** Kirya Core, revision `e0b3e487`, and Kirya Agency, revision `aba21304` (approvals and receipts), read with
`git show` (the Kirya working trees are never modified).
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
| `backend/app/flow_worker.py`, `models/flows.py` (`FlowWakeup`), migration `5c4912d44206` | `services/run_control.py`, `workers/operation_worker.py` | pattern | Claim with `SKIP LOCKED`, lease, attempt limit and recovery of a dead worker's step kept; the ontology models and handlers cut. Added: a due time on each wake-up, timers, a run lock (advisory), and two `SECURITY DEFINER` functions as the only way across tenants under row-level security. Runs in its own process (`worker_app.py`), not in daemon threads of the API. | `test_flow_worker.py`, `test_worker_app.py` (new) |
| `backend/app/flows/effects.py`, `services/flow_runtime.py` (effects), `services/flow_tasks.py` (separation of duties) | Kirya Agency at `aba21304`: `approvals/service.py`, `receipts/action_receipts.py` | strip | Kept: approval bound to a digest of the exact payload, separation between requester and approver enforced on the server, a receipt comparing the approved and the executed digests with the idempotency key and the provider reference. Cut: personas, mandates, delegation chains, policy decision records and the Temporal workflow id. The approval is a flow task whose decision is `approved`; the payload digest is a connector's fingerprint of the content. | `test_flow_effects.py`, `test_tasks_api.py` (new) |
| `backend/app/connectors/google_client.py` | `google_drive_module/drive_client.py` | strip | Delegated credentials and the service builder kept. Added: the Gmail, Drive, Sheets and Docs write scopes, retries on every request (`num_retries`), and a scope check that asks for a token without reading anything (`check_scope`). Kirya's read-only listing and its Drive fetch cut: `connectors/workspace.py` is new. | `test_connections.py` (new) |
| `backend/app/connectors/model.py`, `connectors/gemini.py`, `services/model_calls.py`, `models/ai.py` (`ModelCredential`, `ModelCall`) | `backend/app/common/llm_provider.py` | pattern | The provider protocol's shape kept (one call, a check, typed failures). Every provider but Gemini cut, and the factory with them; the usage and cost modules cut. Core's per-tenant LLM configuration reduced to one credential per tenant, its key in the tenant's secret store with no fallback key. Added: failure categories that tell a key or quota problem from a passing one, and a record of every call (tokens, latency, case, run). | `test_model_calls.py` (new) |
| `backend/app/models/oauth.py`, `services/oauth_server.py`, migration `ab8932c0299d` | `models/oauth.py`, `services/oauth_server.py`, `services/tenant_ai_client_policy.py` | strip | Kept: pre-registered public clients, a pending request decided on a consent page, a single-use code bound to the tenant of the session, rotating refresh tokens whose reuse revokes the family, digests only. Cut: dynamic, metadata-document (CIMD) and dedicated confidential clients, MFA policy, external applications, project links, per-host redirect exceptions. Kirya's delegated credentials replaced by one `oauth_tokens` table under row-level security, found by digest through two `SECURITY DEFINER` functions. The tenant's client policy reduced to a list of allowed clients. | `test_mcp.py`, `test_register_ai_client.py` (new) |
| `backend/app/mcp_adapter/oauth_provider.py`, `mcp_adapter/oauth_routes.py` | `mcp_adapter/oauth_provider.py`, `mcp_adapter/oauth_routes.py`, `mcp_adapter/token_verifier.py` | strip | The SDK provider's translation and the per-address rate limit kept. Cut: OpenID scope handling for hosted clients, loopback-any-port and per-app callbacks, the token-endpoint client guard, RFC 9207 `iss` on error redirects, the virtual tool endpoints. The token verifier is the SDK's protocol over `oauth_server.access_owner`. | `test_mcp.py` (new) |
| `backend/app/mcp_adapter/server.py`, `services/assistant.py` | `mcp_adapter/server.py`, `mcp_adapter/principal_server.py`, `mcp_adapter/audit.py` | pattern | New code in Core's shape: an unknown or hidden tool fails like an unknown one, and every call is audited with its client. Kirya's 1,850-line server, its tool registry and every Kirya tool cut; four read-only tools on Andar 42's access rules. The SDK's own bearer authentication instead of Core's middleware. | `test_mcp.py` (new) |
| `backend/app/services/ai_client_policy.py`, migration `f6b8d0a2c4e7` (roadmap MR5, Kirya Core revision `cd457f79`) | `services/tenant_ai_client_policy.py`, `models/oauth.py` (`TenantAiClientPolicy`) | strip | Kept: the modes `off` and `allowlist`, one rule (`is_client_allowed`) checked at consent, exchange, refresh and every call, an office's own client allowed in that office only, the egress acknowledgment asked every time a hosted assistant is allowed. Cut: the `dedicated_only` mode, the access levels, CIMD domains. | `test_ai_clients.py` (new) |
| `backend/app/services/oauth_office_clients.py`, `mcp_adapter/token_guard.py` | `services/oauth_dedicated_clients.py`, `mcp_adapter/oauth_routes.py` (`_TokenRequestGuard`) | strip | An office's own confidential client, issued from one host entry (`gemini-enterprise`, Google's return address only); secret shown once, stored as a digest, rotated and revoked, each recorded. The `/token` guard keeps the secret check (Basic header or form, constant time) and the single-valued parameters; the per-client rate limit, the resource check and the levels are cut. | `test_ai_clients.py` (new) |
| `backend/app/services/mcp_tool_access.py` | `services/tenant_mcp_tool_access.py` | strip | Sparse, default-on, one row per tool switched off for the whole office (Kirya's tenant-wide switch), and the catalogue of the MCP tools screen. Cut: the per-client narrowing, the locked tool, the external tool operations. | `test_ai_clients.py` (new) |
| `backend/app/services/oauth_connections.py`, `api/oauth.py` (connected apps) | `api/oauth.py` (`/oauth/connected-apps`), `services/oauth_server.py` | pattern | A connection is a live token family; a person lists theirs in every office and ends one, an administrator ends a person's. | `test_ai_clients.py` (new) |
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
| `src/AppHeader.tsx` | `src/AuthenticatedHeader.tsx` | strip | Brand, office switcher, language and session; the areas bar (`src/AreaNav.tsx`) and the arch logo are new (FC6b step 1). |
| `src/AppShell.tsx`, `src/App.tsx` | same | strip | Header and main area only (Kirya's shell: 498 lines). |
| `src/ui/controls.tsx` | `src/tenant/ui.tsx` | strip | `Toggle` and `Field` (without its help tooltip). |
| `src/ui/PlatformDialog.tsx`, `src/ui/ToastContext.tsx` | `src/atlas/PlatformDialog.tsx`, `src/atlas/ToastContext.tsx` | as is | Colours, radius and shadow of the light theme. |
| `src/admin/SettingsPage.tsx` | `src/TenantHomePage.tsx`, `src/tenantHomeCards.ts` | pattern | The home of grouped cards (icon, title, description) without Kirya's data cards, figures, atlas map and ETL status; then each section with a side menu (FC6b step 5). |
| `src/admin/ModelPanel.tsx` | `src/tenant/LLMConfiguration.tsx` | pattern | One provider (Gemini): the model, a key field that is never filled back, a check and the credential's state with its last error. Provider cards, the other providers and usage figures cut. |
| `src/admin/AiClientsPanel.tsx`, `AiClientPanel.tsx`, `EgressAck.tsx`, `src/auth/ConsentPage.tsx` (roadmap MR5, Kirya Core revision `cd457f79`) | `src/tenant/AiClientsPage.tsx`, `AiClientAccessControl.tsx`, `AiClientPanel.tsx`, `AiClientTools.tsx`, `OAuthConsentPage.tsx` | pattern | Restyled on Andar 42's tokens: the on/off switch, one row per assistant (Claude, ChatGPT, Gemini Enterprise), a panel with what it reads and what leaves, its people and how to set it up; Gemini's own client issued, rotated and revoked there. The consent page signs a person in and back to the same request and lets a member of several offices pick one. Cut: the levels, the coding clients' tab, the search and filters, the skill and guidelines editors. |
| `src/admin/McpToolsPanel.tsx` (Kirya Core revision `cd457f79`) | `src/tenant/ToolsMcpPage.tsx`, `McpToolsTab.tsx` | pattern | Every tool of the registry by family, with its description, "Só lê", who may use it (the role action and its roles) and one switch for the whole office. Cut: the search and filters (14 tools), the per-group switches, the guidelines tab. |
| `src/auth/ConnectedAppsDialog.tsx`, `src/ui/CopyField.tsx` | `src/ConnectedAppsDialog.tsx`, `src/ChatClientGuide.tsx` | pattern | "Assistentes conectados" in the member's menu, with how to connect their own assistant. |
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
