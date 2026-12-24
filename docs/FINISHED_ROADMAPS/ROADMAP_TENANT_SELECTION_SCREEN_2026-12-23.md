# Roadmap: The Tenant Selection Screen ("Escritórios")

**Date:** 2026-12-23
**Status:** Built on 2026-12-23 (TS0 to TS5). D-TS1 and D-TS2 decided by the product lead on 2026-12-23; D-TS3 and
D-TS4 taken as proposed. Departures from the plan are in §6.
**Related:** [founder customer roadmap](../ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md) (§5.9 FC7 step 0, the
platform console and the operator role "held by people and not by any tenant membership"), [visual flow builder
roadmap](../FINISHED_ROADMAPS/ROADMAP_VISUAL_FLOW_BUILDER_AND_TENANT_LABELS_2026-12-22.md) (D-WB1: the operator acts
as itself, not as a tenant member), [platform console guide](../PLATFORM_GUIDE/PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md).
Reference implementation, read only: Kirya's `frontend-next/src/TenantSelectionPage.tsx`.
**Effort:** about 1 week for one engineer across backend and frontend. Indicative.

## Summary

Today a person changes tenant only from the pill in the header (`OfficeMenu`, `frontend/src/auth/TenantSwitcher.tsx`).
It lists the tenants where the person has an active membership, and nothing else. Two things are confusing:

1. **The platform admin expects every tenant and every card.** The start page ("Por onde você quer começar?",
   `frontend/src/home/ChooserPage.tsx`) shows its cards from the person's roles *in the current tenant*
   (`startAreas()` in `frontend/src/auth/roles.ts`). Only the **Plataforma** card comes from the global
   `platform_operator` flag. So the development administrator sees three cards in "Andar 42 (desenvolvimento)"
   (`tenant_admin`), two in "Andar 42 · sandbox" (`operator`, `external_approver`, no `tenant_admin`), and does not
   see "Volume de indicadores" at all (no membership). This is the intended access model, but nothing on screen
   says so.
2. **There is no overview of the tenants.** A person with several offices, and an operator who looks after all of
   them, has no page that lists them with their state and what they can do in each.

**Objective.** A full-page tenant selection screen at `/offices` ("Escritórios"), inspired by Kirya's:

- after sign-in, anyone with more than one tenant, and every platform operator, lands on it (D-TS2);
- **Meus escritórios**: the tenants where the person is a member, each with the person's roles in it, opened with
  one click (the existing switch);
- **Outros escritórios** (operators only): the tenants where the operator is not a member, with an **Administrar**
  menu that runs the console's actions (status, installations) *without entering the tenant and without seeing its
  data* (D-TS1);
- the header pill keeps the quick switch and gains a link to the screen.

The access model does not change. No one gains access to a tenant's cases, tasks or trail.

## 1. Decisions

| Id | Question | Decision | Owner |
| --- | --- | --- | --- |
| D-TS1 | May a platform operator open a tenant where they are not a member? | **Decided 2026-12-23: no.** The screen keeps FC7 step 0 and D-WB1: the operator role is the person's, not a membership; the console shows no tenant's data. For a tenant where the operator is not a member, the screen offers only the console's actions. Rejected: a time-boxed "support access" like Kirya's impersonation (reverses the earlier decision, and the offices' professional confidentiality would need contract cover), and automatic `tenant_admin` membership for every operator (standing access with no explicit step). | Product |
| D-TS2 | When is the screen shown? | **Decided 2026-12-23: after sign-in and from the header.** Sign-in lands on `/offices` when the person has more than one usable tenant or is a platform operator; otherwise it lands on `/` as today. The header pill gets a "Ver todos os escritórios" item. | Product |
| D-TS3 | Which tenants appear under Outros escritórios? | **Taken as proposed, 2026-12-23:** active and suspended ones (a suspended one with "Reativar"); retired ones hidden, as their key is already renamed `*-retired-N`; the platform's sandbox never (it is not a customer, `platform_console.list_tenants`). | Product |
| D-TS4 | Does the screen show why the start page has fewer cards in some tenants? | **Taken as proposed, 2026-12-23: yes**, by listing the person's roles in each tenant as chips ("Administrador do escritório", "Operador", ...), with the same labels as the Papéis page. No new text explaining the model. | Product |

## 2. What already exists and is reused

| Piece | Where | Used for |
| --- | --- | --- |
| The person's tenants | `GET /api/v1/auth/tenants` (`backend/app/api/auth.py`) | Meus escritórios. Extended with roles (step 1). |
| Switching tenant | `POST /api/v1/auth/tenant`, `useTenantSwitch()` | The "Abrir" button. Unchanged: checks membership, records `auth.tenant_switched`, new cookies. |
| Every tenant | `GET /api/v1/platform/tenants` (operators, 404 for others) | Outros escritórios. |
| Suspend / resume | `PUT /api/v1/platform/tenants/{id}/status` | The Administrar menu. |
| Installations | `InstallationsCard` in `/platform?tab=installations` | The Administrar menu links there with the tenant chosen (step 4). |
| New tenant | `NewTenant` form in `/platform` | A "Novo escritório" button on the screen links to it. |
| Role labels | Papéis page (`src/admin/RolesPanel.tsx`) and its i18n | The role chips. |
| UI pieces | `Card`, `Badge`, `DropdownMenu`, `Button` in `src/components/ui` | The tenant cards, in the start page's style (`CARD` in `ChooserPage.tsx`). |

Kirya's screen gives the layout: a heading, a section label, a grid of tenant cards (an initial-letter badge, name,
key, status, counts), and a footer with "Administrar" and "Abrir". Kirya's governance dialogs, its impersonation and
its re-authentication are **not** taken (D-TS1).

## 3. Steps

Each step ends with a check. Tests follow the suite's budget (unit tests on in-memory SQLite, one HTTP test per
endpoint for wiring and authorization).

### TS0. The person's roles in each tenant (backend)

`GET /api/v1/auth/tenants` returns, for each membership, `roles` (sorted role names, with `function_key` for
`operator` grants) and `status` of the tenant. Grants are under row-level security by `tenant_id`
(`access_grants.tenant_isolation`), so the service reads them one tenant at a time with `set_tenant_context`
(`backend/app/core/database.py`) and puts the session's own tenant back before returning. A person has few
memberships and the list stays capped at `MAX_TENANTS_LISTED`. The read goes into a small function in a service
(for example `tenant_choices(db, user_id, current_tenant_id)` in `backend/app/services/team.py` or a new
`backend/app/services/tenant_choices.py`), so the route only shapes the answer.

Check: a unit test with two tenants and grants in each returns each tenant's own roles only; the tenant context after
the call is the caller's; a tenant where the membership is not `active`, or the tenant is not `active`, is left out.
The existing HTTP test of the route gains the `roles` field.

### TS1. Sign-in lands on the screen (backend and frontend)

A function `lands_on_selection(db, user_id) -> bool`: true when the person is a platform operator or has more than one
usable tenant. The Google callback (`_back_to_app` in `backend/app/api/auth.py`) returns to `/offices` when it is
true and no `return_to` was given (an assistant's consent page still wins). The local development sign-in answers
204 as today; the frontend's sign-in form then opens `/offices` or `/` from the same rule, read from the session and
`/auth/tenants`. `/` keeps its behaviour: the start page, or the chooser, of the current tenant.

Check: unit tests for the rule (operator with one tenant: true; member of two: true; member of one: false); the
callback's HTTP test with each case asserts the redirect target; `return_to` still takes precedence.

### TS2. The Escritórios page (frontend)

`frontend/src/home/OfficesPage.tsx` at `/offices`, inside `AppShell` (the header stays still between pages, see the
UI continuity rule). Content:

- **Heading:** "Escolha um escritório" and one line under it; on the right, for operators, "Novo escritório" (link to
  `/platform`, tenants tab) and "Trilha da plataforma" (link to `/platform?tab=trail`).
- **Meus escritórios:** one card per membership, in the start page's card style: the tenant's initial in a soft
  coloured square, its name, a "Atual" badge on the current one, the role chips (D-TS4), and **Abrir**. Abrir on the
  current tenant goes to `/`; on another it calls `switchTo()` and the page reloads at `/`.
- **Outros escritórios** (operators only, D-TS3): the tenants from `/platform/tenants` that are not in Meus
  escritórios. The card has the name, the key, a status badge, a short line "Você não é membro deste escritório",
  and an **Administrar** dropdown (TS3). No Abrir.
- States: loading, the list could not be read (with "Tentar de novo"), and no tenant at all.

Strings in `home.pt-BR.json` and `home.en-US.json`; icons from `lucide-react` (no emoji). Bright style as the rest
of the app.

Check: Vitest for the page: a member of two tenants sees both under Meus escritórios with their roles and no Outros
section; an operator sees Outros escritórios without Abrir; Abrir on another tenant calls the switch; Abrir on the
current one opens `/`. The translation check passes.

### TS3. The Administrar menu (frontend)

The menu on an Outros escritórios card holds only what the console already does without a tenant's data:

- **Suspender / Reativar**: the existing `setTenantStatus`, confirmed in a dialog that names the tenant; the card's
  badge updates from the server's answer.
- **Instalações**: opens `/platform?tab=installations&tenant=<id>`. `InstallationsCard` reads the `tenant`
  parameter as its initial choice (a one-line change; today it starts on the first tenant).
- **Modelos**: opens `/platform?tab=templates`.

Operators who are also members of a tenant see the same menu on its card under Meus escritórios, beside Abrir, as
Kirya does.

Check: Vitest: the menu shows the two status actions according to the tenant's status, and the installations link
carries the tenant; a test of `InstallationsCard` starts on the tenant named in the address. The console's existing
tests stay green. The platform trail records the suspension exactly as from the console (no new event).

### TS4. The header pill links to the screen (frontend)

`OfficeMenu` gains a "Ver todos os escritórios" item (link to `/offices`) under the radio list, shown when the menu
already opens (more than one tenant, or settings) or the person is an operator. The pill itself does not move or
change size when the item is added.

Check: Vitest in the existing `TenantSwitcher` tests: the item is present for an operator with one tenant and for a
member of two, absent for a member of one without settings.

### TS5. Documentation

- `docs/PLATFORM_GUIDE/PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md`: a section "A tela Escritórios" for operators: what
  appears in each list, why there is no Abrir on a tenant where they are not a member, and how to become a member
  when an office asks for help (the office's administrator invites them).
- `docs/PLATFORM_GUIDE/ADMINISTRATION_GUIDE_PTBR_2026-12-21.md`: one paragraph for people with several offices, and
  why the start page shows different cards in each office (the roles).

Check: both guides describe the screen as built; the roadmap moves to `docs/FINISHED_ROADMAPS/`.

## 4. Security review

| Risk (OWASP) | Where | Mitigation |
| --- | --- | --- |
| Broken access control | Outros escritórios | Listed only from `/platform/tenants`, which answers 404 to non-operators. No route is added that opens a tenant: Abrir uses `POST /auth/tenant`, which still requires an active membership. |
| Cross-tenant data exposure | TS0 reads grants of several tenants | Only the caller's own grants, filtered by their membership ids; the tenant context is restored before returning, and a test asserts it. |
| Open redirect | TS1 | The callback's target is one of two fixed paths (`/offices`, `/`) or the existing `RETURN_TO` pattern. |
| CSRF | Suspend / resume, switch | Unchanged routes, already behind `require_csrf_header` and rate limits. |
| Audit | All writes | No new write. Switch and status changes keep their existing events (`auth.tenant_switched`, the platform trail). |

## 5. Out of scope

- Entering a tenant without being a member, in any form (D-TS1). If it is wanted later, it is its own roadmap with
  the contract and confidentiality questions first.
- Kirya's governance dialogs (configuration, connectors, members, LLM of a tenant from outside it): in Andar 42 those
  are tenant data and settings that the console does not touch.
- Counts on the cards (members, connectors, projects). Easy to add to `/platform/tenants` later; not needed to pick
  a tenant.
- A tenant search box. Worth it only past a few dozen tenants.

## 6. As built

- **TS0.** `backend/app/services/tenant_choices.py` (`tenant_choices`, `lands_on_selection`); `GET /api/v1/auth/tenants`
  now answers `roles` per tenant. Roles are role names only, without the operator's function: a function's label
  lives in the project's words, which belong to the other tenant. The tenant's `status` is not returned, as the
  list holds active tenants only.
- **TS1.** The Google callback returns to `/offices` through `_back_to_app(offices=...)`. The local development
  sign-in opens `/offices` directly, because the development administrator is always a platform operator
  (`platform_admin.sign_in`); the frontend repeats no rule.
- **TS2 and TS3.** `frontend/src/home/OfficesPage.tsx` at `/offices`, with the Administrar menu in the same file;
  `useTenantSwitch().switchTo(id, '/')` opens the start page of the office chosen. `InstallationsCard` starts on
  `?tenant=`.
- **TS4.** `OfficeMenu` takes `operator` and links to `/offices` without reloading the document.
- **TS5.** The console guide has "A tela Escritórios"; the administration guide explains the page and why the start
  page's cards differ between offices.
- **Tests.** `tests/test_auth_api.py` (roles per tenant and the session's tenant kept, where sign-in lands, the consent
  page still first); `frontend/src/home/offices.test.tsx`; the header link in `frontend/src/auth/auth.test.tsx`; the
  installations tenant in `frontend/src/platform/builder/builder.test.tsx`.
