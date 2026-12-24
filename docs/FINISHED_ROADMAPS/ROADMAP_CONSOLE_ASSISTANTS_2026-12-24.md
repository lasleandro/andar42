# Roadmap: Assistants on the Platform Console (registering the AI clients the platform knows)

**Date:** 2026-12-24
**Status:** Built on 2026-12-24 (§10). Written after the template builder (roadmap BM) left two steps outside the
screens: registering an assistant (`scripts/register_ai_client.py`) and naming the builder's assistants in `.env`
(`MCP_BUILDER_CLIENTS`). After a study of how Kirya Core handles the same rows (§2), the product lead chose on
2026-12-24 a console screen with the one dangerous change guarded (D-CA1), and accepted the other recommendations of
§7. One plan changed while building: Google cannot be asked to prompt for the password again (§5.2, D-CA5).
**Related:** [MCP template builder](../FINISHED_ROADMAPS/ROADMAP_MCP_TEMPLATE_BUILDER_2026-12-24.md) (the builder and its
list of assistants, D-BM3), [office flow view, health and MCP](../OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) (the
offices' MCP server, the OAuth server and the office's assistant policy), [workflow studio](../WORKFLOW_STUDIO_2026-12-23.md)
§12 (the builder as built), [platform console guide](../PLATFORM_GUIDE/PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md).

## Summary

An AI assistant reaches Andar 42 as an OAuth client: a row of `oauth_clients` with its id, its name and its exact
return addresses. Today the platform's assistants (Claude, Gemini CLI, Claude Code) are registered only by a script
run on the server, and the template builder's assistants are a list in `.env` that needs a restart to change. The
offices then allow, on their own page, the assistants the platform registered.

This roadmap gives the Andar 42 team an **Assistentes** tab on the platform console:

- the platform's assistants listed, with what each may be used for and how far it reaches (how many offices allow it,
  how many connections are open);
- registering a new one, and changing its name and return addresses;
- choosing its **uses**: offered to the offices (`andar42:read`, as today) and usable in the template builder
  (`andar42:build`), the second replacing `MCP_BUILDER_CLIENTS`;
- disabling one, which ends every connection at its next call, and enabling it again;
- the values to paste in the assistant's own settings.

One change is not like the others. An assistant's **return addresses** decide where the login codes of every person
who connects it are sent, in every office that allows it: a return address added to Claude by a stolen operator
session would send those codes to an attacker. Kirya Core keeps its assistants in reviewed configuration for that
reason (§2). Here the screen keeps the convenience and guards that change alone: it needs a fresh Google sign-in and
the assistant's name typed, and every operator sees a notice of it on the console (§3, §6).

The script stays, calling the same service, for a new environment and for automation. An office's own client (its
Gemini Enterprise, issued on the office's page) stays the office's and is not shown here.

## 1. What exists

| Piece | Today | Where |
|---|---|---|
| The table | `oauth_clients`: `client_id` (unique), `client_name`, `redirect_uris` (JSON), `status` (`active`, `disabled`), `created_at`, `created_by`; an office's own client also has `tenant_id`, `host` and `secret_digest` | `backend/app/models/oauth.py` |
| Registering, changing, disabling | A script: adds or updates a public client, checks each return address (https, or loopback for an assistant on the person's machine), or disables it | `scripts/register_ai_client.py` (`register`, `_valid_redirect`) |
| Who may use the builder | `MCP_BUILDER_CLIENTS` in `.env`, read at start | `backend/app/config.py`; `services/oauth_server.py` (`client_permitted`) |
| What the offices are offered | Every active platform client (`tenant_id` null) | `services/ai_client_policy.py` (`platform_clients`) |
| The office's choice | The office's administrator allows or stops each platform assistant, acknowledging that answers leave the platform | `/settings/assistants`; `api/oauth.py`; `tenant_ai_clients` (row-level security per tenant) |
| A disabled client | Refused at consent, exchange, refresh and on every call: `get_client` reads active clients only | `services/oauth_server.py` (`get_client`, `access_owner`) |
| The console | Tabs: templates, installations, operators, trail. Writes behind `operator_write` (CSRF and a rate limit), every change a platform event | `frontend/src/platform/PlatformPage.tsx`; `api/platform.py` |
| Copying setup values | `CopyField`, used by the office's assistants page for the MCP address, the authorization and token addresses and the scopes | `frontend/src/ui/CopyField.tsx`; `frontend/src/admin/AiClientPanel.tsx` (`AiSetup`) |
| When the person signed in | Not kept: a session token's `iat` is renewed on every refresh, so it says when the token was issued, not when the person last proved who they are | `services/sessions.py` (`_sign`) |
| Sign-in | Google only (and a local sign-in in development). `/google/start` takes a `return_to` and seals the flow in a cookie; the callback validates Google's ID token | `api/auth.py`; `services/google_signin.py` |
| Telling the operators | No platform e-mail; the console's trail tab lists the platform's events | `api/platform.py` (`/events`) |

What is missing is a screen and an API over the same rows, the uses of each assistant as data, a way to count an
assistant's reach without reading any office's rows, and a proof that the person changing a return address signed in a
moment ago.

## 2. What Kirya Core does, and what is taken

Kirya Core was read for this on 2026-12-24: `backend/app/config.py` (`oauth_preregistered_clients`),
`services/oauth_server.py` (`get_client`, `client_scope_ceiling`), `models/oauth.py`, `services/oauth_client_metadata.py`,
the tenant's `AiClientsPage.tsx`, the platform's `PlatformGoogleSettings.tsx` and `useLocalProof.ts`, and the reasons
given in `MCP_OAUTH_FLOW_FEASIBILITY_2026-10-01.md` and `ROADMAP_AI_CLIENT_ACCESS_LEVELS_PER_TENANT_2026-11-26.md` §6.7.

**How Kirya Core does it.** Its platform's assistants are **deployment configuration**: a default list in
`config.py`, overridable in `.env` (`OAUTH_PREREGISTERED_CLIENTS`). Each entry has its id, name and exact return
addresses, `allowed_scopes` (the most it may ever hold), `kind` (`local`, a coding agent on the person's machine, or
`cloud`, a hosted chat client) and `domain` (shown on the consent page). The configuration wins: `get_client` creates
the row on first use and rewrites its name and return addresses from the configuration on every call, so a client
taken out of the list is no longer served. No screen registers or edits one. Its roadmap says why: the list "remain[s]
deployment configuration, set by the platform operator in `.env`", the ceiling every tenant shares; and its feasibility
study names the risk of a lookalike client a victim consents to. Screens exist only for what a tenant decides: the
level of each client, its tools, its connections. The two ways a client registers itself are narrow: a tenant's
dedicated client, whose ceiling is its host's, and a client named by a metadata URL on a trusted domain, held to the
lowest scope.

| Kirya Core | Taken here? |
|---|---|
| The list as configuration, reviewed and deployed | **No**, by the product lead's choice (D-CA1): the screen is kept for everyday changes, and the one change that can redirect every office's sign-ins, the return addresses, is guarded instead (§3, §6). |
| `allowed_scopes`, a ceiling per client, checked at `/authorize`, consent and every call | **Yes**, as the assistant's **uses**: its scopes, `andar42:read` (offered to the offices) and `andar42:build` (the template builder), in one `scopes` column like Kirya's own for its stored clients. It replaces `MCP_BUILDER_CLIENTS` (§5). |
| A recent proof before a sensitive platform change (`useLocalProof`: password and code, `/reauthenticate`) | **Yes, adapted.** Andar 42 has no password nor second factor of its own: the proof is a sign-in through Google made a moment ago (§5.2; Google cannot be asked to prompt for the password again). Kirya does not count a Google sign-in as a proof (its decision G4), since its accounts have a local factor; here Google is the only one (D-CA5). |
| The platform settings strip and dialog (`PlatformGoogleSettings.tsx`), each server refusal mapped to its field | **Yes**, for the screen: one line per assistant, one dialog to register and edit, the refused field marked. |
| `SCOPE_LABEL`, a scope in plain words | **Yes**: each use reads as a sentence on the screen and on the consent page. |
| `McpConnectionInstructions.tsx`, what to paste in the assistant | **Yes**: the setup values of each use, copied with `CopyField`. |
| `kind` and `domain` | **Not now**: Andar 42's consent page names the assistant, and no rule depends on where it runs. They come with a rule that needs them. |
| Client ID metadata documents (register by URL) | **No** (D-CA8): outbound fetches under SSRF guards, for a handful of assistants registered by hand. |
| A `version` on platform settings, a stale save refused | **No**: one small team, few changes, every one in the trail. |

## 3. The screen

A fifth tab on the console, **Assistentes** (`/platform?tab=assistants`), between Operadores and Registro. One card,
in the console's style: a lead line, the list, and the button to register.

```
 Assistentes de IA
 Os assistentes que o Andar 42 conhece. Cada escritório escolhe quais permite; o construtor de templates
 usa só os marcados para ele.                                              [ + Registrar assistente ]

 ┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
 │ Claude              claude-ai     Ativo   Escritórios        3 escritórios · 12 conexões  [ ... ] │
 │ Claude Code         claude-code   Ativo   Construtor        —            · 2 conexões    [ ... ] │
 │ Gemini CLI          gemini-cli    Desativado  Escritórios   1 escritório · 0 conexões    [ ... ] │
 └──────────────────────────────────────────────────────────────────────────────────────────────────┘
```

Each row: the name, the client id, the status, a badge for each use, and the reach (offices that allow it, open
connections, counted, never listed). Its menu: **Editar**, **Configurar no assistente** (the setup values),
**Desativar** or **Ativar**.

**The dialog** (registering and editing are the same form; the client id is fixed once registered, and the return
addresses of a registered assistant change in their own step, below):

- **Nome**, as the consent page will show it ("Permitir que {nome} ...").
- **Client ID**: letters, digits and `._:-`, as the assistant expects it (Claude's is given by Anthropic, a local one
  is chosen here).
- **Endereços de retorno**, when registering: one per line, each exact; https, or `http://127.0.0.1:<porta>/...` for
  an assistant on the person's computer. A refused one is marked on its line.
- **Usos**: two switches, each with its sentence (§2): *Oferecido aos escritórios* and *Construtor de templates*.
  Neither is on by default for a new assistant: registering offers nothing until a use is chosen.

**Changing the return addresses** of a registered assistant is its own step, **Alterar endereços de retorno**, with
the reason in one line ("Estes endereços recebem o código de entrada de cada pessoa que conecta este assistante, em
todos os escritórios que o permitem."). It shows the addresses added and removed, the reach, and asks for the
assistant's name typed. When the operator's last sign-in is older than five minutes, saving is refused and the step
offers a link to sign in again with Google, which brings them back to this step, the addresses kept; the server checks
the sign-in's time, not the screen. After the change, every operator sees on the console, for seven days, a notice naming the assistant,
the addresses added and removed, who changed them and when; the trail keeps it for good.

**Disabling** asks for the name when the assistant has reach ("3 escritórios o permitem e 12 conexões estão abertas.
Ao desativar, todas param na próxima chamada."), and says it can be enabled again. Taking the *offices* use away asks
the same. Enabling, and the builder use, ask nothing more than the click.

**Setup**: the client id, and for each use it has, the MCP address (`/mcp/` or `/mcp-build/`), the authorization and
token addresses and the scope, each copied with `CopyField`; one line says where to paste them in Claude Code or
Claude Desktop.

Every change shows the console's "Salvo" and reloads the trail, as the operators tab does.

Why only the return addresses are guarded: a new assistant reaches no office until an office's administrator allows
it, and no operator until one consents to it; disabling only takes access away; the uses only offer what an office or
an operator still has to accept. Changing the return addresses of an assistant people already use takes effect at
once, everywhere, with nobody else's consent.

## 4. The API

Under the console's prefix, behind its guards: `platform_operator` to read (anyone else gets 404), `operator_write`
to write (CSRF header and the console's rate limit). Bodies are Pydantic models with `extra="forbid"`; every field is
bounded.

| Route | What it does |
|---|---|
| `GET /api/v1/platform/ai-clients` | The platform's assistants (not an office's own), each with its uses, status, return addresses and reach |
| `POST /api/v1/platform/ai-clients` | Register one: `client_id`, `name`, `redirect_uris`, `scopes`. 409 `CONFLICT` for an id in use |
| `PUT /api/v1/platform/ai-clients/{client_id}` | Change `name` and `scopes` |
| `PUT /api/v1/platform/ai-clients/{client_id}/redirect-uris` | Replace the return addresses: `redirect_uris` and `confirm_name`. Needs a sign-in younger than five minutes; otherwise 403 `RECENT_SIGN_IN_REQUIRED`, which the screen answers by sending the operator to sign in again |
| `PUT /api/v1/platform/ai-clients/{client_id}/status` | `active` or `disabled`; `confirm_name` when the assistant has reach |
| `GET /api/v1/platform/ai-clients/notices` | The return-address changes of the last seven days, for the console's notice |

A refusal names its field: 400 `VALIDATION_FAILED` with `field` (`client_id`, `name`, `redirect_uris` and the line,
`scopes`, `confirm_name`), so the dialog marks it (§2). An office's own client answers 404 here, as an unknown one
does. `RECENT_SIGN_IN_REQUIRED` is a new code in `error_codes.py`.

One service holds the rules, `services/platform_ai_clients.py`: the checks now in the script (`_valid_redirect`, the id
pattern), registering, changing, the return addresses, the status, the reach and the notices. The routes and the
script call it; the script keeps its flags and gains `--scope` (repeatable), and changing return addresses from the
script is not guarded (it already needs the server).

Every change is a platform event, with the operator and the request's origin: `ai_client.registered`,
`ai_client.changed` (name, and each scope added or removed), `ai_client.redirects_changed` (the addresses added and
removed, and the sign-in's time), `ai_client.disabled`, `ai_client.enabled`. The notices are read from these events;
no table is added for them.

## 5. The data, and the proof of a recent sign-in

### 5.1 The uses as scopes

One migration, applied locally first and then on Azure without destructive actions:

- `oauth_clients.scopes` (text, not null, default empty): the scopes the assistant may hold, space-separated, each
  `andar42:read` or `andar42:build`, as Kirya Core's ceiling (§2). Every row that exists today is a platform assistant
  offered to the offices, so the migration sets it to `andar42:read`; a new one starts empty, offering nothing until a
  use is chosen.
- The OAuth server reads it: `/authorize` refuses a scope the client does not hold; `client_permitted` replaces the
  `MCP_BUILDER_CLIENTS` list by the client's scopes, so a change applies at the next call, without a restart;
  `platform_clients` (what the offices' page offers) and `is_client_allowed` require `andar42:read`. An office's own
  client keeps `andar42:read` only, by a check constraint: the builder is the team's.
- `MCP_BUILDER_CLIENTS` is removed from the code and from `.env.example` in the same phase. No environment uses the
  builder yet, so nothing is lost; the operator marks the builder's assistants on the console once.
  `MCP_BUILDER_ENABLED` stays: whether an environment serves the builder at all is a deployment choice, not a list.
- `ai_client_reach(client_id)`, a `SECURITY DEFINER` function in the manner of `oauth_token_tenant`: the number of
  offices whose policy allows the client, and the number of live token families (a refresh token not revoked, not
  expired). It answers two numbers, never an office's id or name.

An office's choice survives a use taken away: its `tenant_ai_clients` row stays, so giving `andar42:read` back
restores it. Disabling leaves every row as it is; the client is refused everywhere until enabled.

### 5.2 A sign-in a moment ago

The session learns when the person last signed in:

- The session's tokens carry `auth_time`: the time of the sign-in to Andar 42 (through Google, or the local sign-in in
  development), copied unchanged on every refresh and tenant switch. A token without it (issued before this change)
  counts as signed in long ago.
- `recent_operator_write` (in `api/platform.py`) guards the return-address route: a sign-in of the last five minutes,
  or 403 `RECENT_SIGN_IN_REQUIRED`. The step then offers a link to sign in again with Google,
  `google/start?return_to=/platform?tab=assistants&redirects=<client id>` (a fixed shape added to `RETURN_TO`), and
  reopens on return with the addresses typed, kept in the page's session storage.

**What Google allows, found while building.** The plan was to ask Google to prompt for the password again
(`prompt=login`, `max_age=0`) and read back Google's `auth_time`. Google's documentation says it "does not support
Google Account reauth requests": its `prompt` takes `none`, `consent` and `select_account`, and `auth_time` comes only
to a verified app that turns on "Session age claims" and asks for it with the `claims` parameter. So the proof is a new
sign-in to Andar 42 through Google, which needs the operator's own Google session in their browser: a session cookie
of Andar 42 taken from that browser cannot produce one. It does not prove the person typed their password again.
Asking Google for `auth_time` (and `amr`, how they signed in) once the app is verified would add that; it is left for
then (D-CA5).

## 6. Security review

| Risk (OWASP) | What could go wrong | How it is closed |
|---|---|---|
| Broken access control | A member of an office registers an assistant, or gives one the builder | Every route needs the platform operator role (404 otherwise); the builder scope is honoured only for a platform operator's consent, as today. An office's own client is not reachable through these routes, and a check constraint keeps it to `andar42:read`. |
| Broken access control | The console reads an office's data to show the reach | `ai_client_reach` answers two counts, never which office; no route lists an office's connections. |
| Identification and authentication | A stolen or unattended operator session moves an assistant's return address to an attacker, and the next person to connect sends their code there | The return addresses are their own step: the name typed, a sign-in through Google within the last five minutes (§5.2), which a stolen session cookie cannot produce, and a notice to every operator for seven days, so a change nobody made is seen. An unattended browser still signed in to Google is not closed by the sign-in; the notice is what shows it. |
| Identification and authentication | A return address lets a code reach an attacker by its form (code interception, open redirect) | Exact addresses only, https or loopback, no fragment, checked by the service on every save (the script's rule, moved); PKCE stays required by the SDK. |
| Security misconfiguration | A new assistant is offered to every office by mistake | A new assistant holds no scope until one is chosen; offering it to the offices still needs each office's administrator to allow it, with the egress acknowledgment. |
| Security misconfiguration | Disabling by mistake cuts every office's assistant | The reach is shown and the name typed before disabling; enabling again restores every office's choice, since no row is deleted. |
| Injection, XSS | A name or address with markup or SQL | Pydantic bodies with bounded fields and patterns; the ORM; names and addresses rendered as text by React. |
| CSRF, abuse | A forged or repeated write | `operator_write`: the CSRF header and the console's write rate limit. |
| Logging and monitoring | A change nobody can attribute | Each change is a platform event with the operator, the origin and what changed, old and new addresses included. No secret exists for a public client; an office's own client's secret is never shown here. |

What the guard does not close: an operator who is careless, an unattended browser still signed in to Google, or a
Google account itself taken. The first two are the trail's and the notices' to show; the third is the Google
Workspace's second factor. A second operator's approval would close all three, at the cost of a slower change
(D-CA6).

## 7. Decisions

| # | Decision | Status |
|---|---|---|
| D-CA1 | Platform assistants are registered and changed on the console, with the return addresses guarded (§3), rather than in reviewed configuration as Kirya Core does, or on the screen without a guard. | Decided by the product lead, 2026-12-24 |
| D-CA2 | The uses are one `scopes` column (`andar42:read` offered to the offices, `andar42:build` the builder), Kirya Core's `allowed_scopes`, replacing `MCP_BUILDER_CLIENTS`. Existing assistants keep `andar42:read`; a new one holds nothing until chosen. Recommendation: yes. | Decided by the product lead (2026-12-24), as recommended |
| D-CA3 | An office's own client (Gemini Enterprise, with its secret) is not shown on the console. Recommendation: not shown; it is issued, rotated and revoked by the office, and its secret never leaves the office's page. | Decided by the product lead (2026-12-24), as recommended |
| D-CA4 | Disabling, or taking the offices' use away, from an assistant with reach asks to type its name, with the reach shown (taken from Kirya Core's `affected`). Recommendation: yes. | Decided by the product lead (2026-12-24), as recommended |
| D-CA5 | A sign-in to Andar 42 through Google within the last five minutes is the proof for changing return addresses. Kirya Core's G4 refuses a Google sign-in as proof because it has passwords and a second factor of its own; Andar 42 has neither. Google cannot be asked to prompt for the password again (§5.2), so the proof is that the person holds the operator's Google session, which a stolen Andar 42 cookie does not give; Google's `auth_time` and `amr` can be added once the app is verified. Recommendation: yes. | Decided by the product lead (2026-12-24), as recommended |
| D-CA6 | A second operator approves a return-address change before it takes effect. Recommendation: not now; with a small team it blocks a change for hours, and the notice to every operator shows a change nobody made. Worth taking when the team grows or a customer asks for it. | Decided by the product lead (2026-12-24), as recommended |
| D-CA7 | No deletion: an assistant is disabled, never deleted, since tokens, consents and the trail name it. The script stays, calling the same service, for a new environment and automation. Recommendation: yes. | Decided by the product lead (2026-12-24), as recommended |
| D-CA8 | No registration by a client ID metadata document (Kirya Core's "paste one URL") for now. Recommendation: not now; it needs outbound fetches under SSRF guards for a handful of assistants the team registers by hand. | Decided by the product lead (2026-12-24), as recommended |

## 8. Out of scope

- **An office's own clients** on the console (D-CA3), and the office's assistants page, which does not change except
  that it lists only assistants holding `andar42:read`.
- **Listing the connections themselves** on the console (who connected, from which office). The console shows counts;
  a person ends their own connections, and an office's administrator its people's.
- **A second operator's approval** of a return-address change (D-CA6), and a recent sign-in for any other console
  change: only the return addresses can send a code elsewhere.
- **Registration by URL** (D-CA8) and **dynamic registration** (refused since FC6, and still refused).
- **The assistants' own setup** beyond the values to paste: no downloadable kit or skill, as Kirya Core's
  `AiClientKit` offers for its Claude organization.

## 9. Phases

Each phase ends with a check; the backend first, so the screen is built on rules already tested.

1. **CA1, the scopes and the service.** The migration (§5.1) with `ai_client_reach`; `services/platform_ai_clients.py`
   with the script's checks moved into it; `client_permitted`, `/authorize` and `platform_clients` reading the
   column; `MCP_BUILDER_CLIENTS` removed; the script calling the service, with `--scope`.
   *Check:* unit tests of the address and id rules (parametrized: https, loopback, a fragment, plain http elsewhere);
   PostgreSQL tests that an assistant without `andar42:read` is not offered to an office, that `andar42:build` takes
   effect at the next call without a restart, that a disabled assistant is refused at the next call and enabled again
   keeps the offices' choices, that an office's own client cannot hold `andar42:build`, and that the reach counts
   without exposing an office. The builder's tests of roadmap BM pass with the column instead of the list.
   `alembic upgrade head` run locally.
2. **CA2, the recent sign-in.** `auth_time` in the session's tokens, kept on refresh and tenant switch (§5.2);
   `/google/start` returning to the console's step; `recent_operator_write` and the `RECENT_SIGN_IN_REQUIRED` code.
   (Planned with `fresh=1`, `prompt=login` and `max_age=0`, which Google does not support: §5.2.)
   *Check:* a unit test that `auth_time` is carried and that a token without it counts as long ago; an HTTP test that
   a refresh keeps the sign-in's time.
3. **CA3, the API.** The routes of §4, their refusals with `field`, the events and the notices.
   *Check:* one HTTP test per route for the wiring, the 404 for a member and for an office's own client, the CSRF
   refusal, the events written; the return addresses refused without a recent sign-in or with a wrong name, accepted
   with both, and the notice listed for seven days.
4. **CA4, the tab and the dialog.** `AssistantsCard.tsx` in `frontend/src/platform/`, the tab in `PlatformPage.tsx`,
   `services/platform.ts` gaining the calls, the notice strip, the words in both languages.
   *Check:* Vitest against a stubbed API: the list with its uses and reach, registering with a refused return address
   marked on its line, editing the uses, disabling with the name typed, the return-address step sending to the sign-in
   and reopening with the addresses kept, the notice shown, the setup values copied. `npx tsc -b`.
5. **CA5, the documents.** The platform console guide (pt-BR): registering an assistant, choosing its uses, changing
   its return addresses and why it asks to sign in again; the reference docs (`OFFICE_FLOW_VIEW_HEALTH_AND_MCP`
   settings and OAuth section, `WORKFLOW_STUDIO` §12 "Connecting an assistant"); `.env.example`; `docs/README.md` and
   `NOTAS_LEANDRO.md`.

The roadmap is done when an operator registers Claude Code on the console, gives it the builder, connects it to
`/mcp-build/` without touching `.env` or a script, changes its return address after signing in again while every
other operator sees the notice, and every step of that is in the console's trail.

## 10. As built (2026-12-24)

| Piece | Where |
|---|---|
| The uses as scopes, two check constraints (the scope sets, and an office's own client on `andar42:read` only), `ai_client_reach` | `backend/migrations/versions/20261224_f8b0d2e4a6c7_ai_client_scopes.py`; `models/oauth.py` (`OAuthClient.scopes`, `CLIENT_SCOPE_SETS`); `migrations/env.py` (the function granted to the application role) |
| The OAuth server reading them, `MCP_BUILDER_CLIENTS` removed | `services/oauth_server.py` (`holds`, `client_permitted`, `start_authorization`); `mcp_adapter/oauth_provider.py` (the client's own scopes to the SDK); `services/ai_client_policy.py` (`platform_clients`: `andar42:read` only); `config.py`; `.env.example` |
| The rules, the reach, the notices | `services/platform_ai_clients.py` |
| The sign-in's time | `services/sessions.py` (`auth_time`, `signed_in_at`); `core/access.py` (`Principal.signed_in_at`); `api/auth.py` (set at sign-in, kept on refresh and switch; `RETURN_TO` admits the console's step) |
| The routes | `api/platform.py` (`/ai-clients`, `/ai-clients/notices`, `recent_operator_write`); `error_codes.py` (`RECENT_SIGN_IN_REQUIRED`) |
| The script | `scripts/register_ai_client.py` (calls the service; `--scope`) |
| The tab | `frontend/src/platform/AssistantsCard.tsx`, `AssistantDialog.tsx`, `RedirectsDialog.tsx`; `PlatformPage.tsx` (the tab and the notices above the tabs); `services/platform.ts`; `services/api.ts` (a refused write carries its `field`) |
| Tests | `tests/test_platform_ai_clients.py`, `test_register_ai_client.py`, `test_sessions.py`, `test_auth_api.py`, `test_platform_console.py`, `test_mcp_builder.py`; `frontend/src/platform/assistants.test.tsx` |

Departures from the plan:

- **The recent sign-in** is a new sign-in to Andar 42 through Google, not a password prompted again: Google does not
  support re-authentication requests (§5.2, D-CA5).
- **The return-address step does not leave the page by itself**: refused for an old sign-in, it shows why and a link
  to sign in again, so the operator knows why they leave.
- **One button per action** on each row (edit, return addresses, setup, disable or enable) instead of a menu, so each
  has its name for a screen reader.
- **The reach function** reads the offices' rows through a policy for the owner role that holds only while the
  function runs (`app.ai_client_reach`, turned on and off inside it), so even where the application and owner roles
  are one, no other query reads across offices.
- **The list route** also answers the setup values (the offices' and the builder's MCP addresses, the authorization
  and token addresses), the builder's only where `MCP_BUILDER_ENABLED` is on.

Still to do outside the code: apply the migration on Azure (it adds a column and a function, and changes no row but
the new column's value); give `andar42:build` to the team's assistant on the console where the builder is turned on.
