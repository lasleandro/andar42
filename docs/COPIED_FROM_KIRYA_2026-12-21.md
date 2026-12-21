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
| `backend/app/core/crypto/keyring.py` | same path | as is | None. `SecretStoreKeyring` needs the secret store, ported in FC2; until then only `StaticKeyring` is usable. | Kirya's keyring test comes with the secret store in FC2. |
| `backend/app/core/crypto/passwords.py`, `tokens.py`, `transport.py` | same paths | as is | None. | `test_core_crypto_primitives.py`, `test_api_skeleton.py` |
| `backend/app/core/crypto/__init__.py` | same path | strip | `legacy` and `signatures` not exported. | |
| (not copied) | `core/crypto/legacy.py`, `core/crypto/signatures.py` | | `legacy.py` reads formats from before Kirya's envelope; Andar 42 has none. `signatures.py` verifies Ed25519 documents; no use in Andar 42. | |
| `backend/app/core/crypto/tenant.py` | (new) | | Envelope with the tenant always in the authenticated context. | `test_core_crypto_envelope.py` |
| `scripts/check_runtime_tls_stack.py` | same path | strip | Reads the OpenSSL bundled in `psycopg-binary` (psycopg 3) instead of psycopg2. | `test_runtime_tls_stack_check.py` |
| (not copied) | `scripts/report_pg_sslmode.py` | | Reports Kirya's stored data-source connections; Andar 42 has none. The `sslmode` policy itself is applied by `config.py`. | |
| `backend/app/services/csrf.py` | same path | as is | Refusal through `error_responses.api_error` with code `CSRF_TOKEN_INVALID`. | `test_csrf.py` (new) |
| `backend/app/services/rate_limit.py` | same path | as is | Refusal with code `RATE_LIMITED`. | `test_rate_limit.py` |
| `backend/app/log_redaction.py` | same path | strip | Kirya's sign-in callback paths removed; the sign-in port adds its own. | `test_api_skeleton.py`, `test_observability.py` |
| `backend/app/observability.py` | same path | as is | Comments; excluded paths are the two health probes. | `test_observability.py` (Entra callback cases cut) |
| `backend/app/services/readiness.py` | same path | strip | Help-corpus check cut; migrations under `backend/migrations`. | `test_api_skeleton.py` |
| `backend/app/spa_static.py` | same path | as is | `health` added to the paths that never fall back to the app shell. | `test_spa_static.py` (bundle-resolution cases rewritten) |
| `backend/app/main.py` | blocks of `main.py` | pattern | Security headers, error containment, health probes and the two access-log filters, rewritten in an application factory. Content-Security-Policy enforced (Kirya: report only). | `test_api_skeleton.py` (new) |
| `backend/app/error_responses.py`, `error_codes.py` | `error_codes.py` | pattern | Same body shape (`code`, `message`), this product's codes. | |
| `backend/app/models/platform.py` | `models/database.py`: `User`, `Tenant`, `TenantMembership`, `UserInvitation`, `AuditEvent` | strip | Everything tied to the ontology graph cut. `User`: global role, recovery e-mail and onboarding fields cut; `is_active` is a boolean; sign-in by identity provider is the default. `Tenant`: MFA policy default and data sources cut. `UserInvitation`: e-mail job link cut (comes with the e-mail port in FC2). `AuditEvent`: Metamorph and app event indexes, application and credential columns cut. Row-level security added in the migration. | `test_tenant_isolation.py` (new) |
| `requirements.txt` | `requirements.txt` | pattern | Kirya's pins for every library both use. psycopg 3 instead of psycopg2. | |

## Frontend

Kirya paths are under `frontend-next/`; Andar 42 paths under `frontend/`. Kirya's `apiService.ts` (8,557 lines) was
not copied: `src/services/api.ts` is a new 12-line wrapper. The session service, sign-in pages and account menu
come with the sign-in port in FC2.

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
