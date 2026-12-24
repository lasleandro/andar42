# Roadmap: The Platform Home and the Tenant Scope of Each Page

**Date:** 2026-12-24
**Status:** Built on 2026-12-24 (PH0 to PH5). As built in §4.
**Related:** [tenant selection screen roadmap](ROADMAP_TENANT_SELECTION_SCREEN_2026-12-23.md)
(the Escritórios page this one extends; D-TS1, no access to a tenant without a membership, still holds), [founder
customer roadmap](../ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md) (§5.9 FC7 step 0, the platform console),
[platform console guide](../PLATFORM_GUIDE/PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md).
**Effort:** 3 to 4 days for one engineer, mostly frontend. Indicative.

## Summary

The Escritórios page (`/offices`) gave the platform operator a home outside any tenant, but the rest of the shell
still mixes two scopes:

- **Global pages wear a tenant's frame.** The platform console (`/platform`), the template builder and `/offices`
  itself show the current tenant's pill, its tabs (Início, Painel, Escritório, Rede, Eventos), the case search and the
  inbox. None of them is about that tenant.
- **The console holds a tenant list that `/offices` now holds better**, and its other tabs are global (Modelos,
  Operadores, Trilha) except one (Instalações), which is about one tenant at a time.
- **Inside a tenant, the operator's card on the start page** ("Configuração da plataforma: os escritórios clientes e
  o estado da plataforma") points at the global console, so the tenant has no page for what the platform does *in
  it*.
- Smaller cases of the same confusion: the console's list repeats retired tenants under the same names; "Suspender"
  is missing on one tenant with no reason given; the platform's sandbox looks like a customer office on `/offices`;
  three pages repeat a small list of the person's other offices; and the operator has no way back to `/offices` in
  the account menu.

**Objective.** Every page belongs to one scope, and the header says which:

| Scope | Pages | Header |
| --- | --- | --- |
| **Platform** | `/offices` (the operator's home), `/platform` (Modelos, Instalações, Operadores, Trilha), the template builder | Logo to `/offices`, a "Plataforma" label in place of the tenant's pill, tabs Escritórios and Configuração da plataforma; no case search, no inbox. |
| **Tenant** | Everything else, including the new "Plataforma neste escritório" (`/platform/office`) | As today: the tenant's pill, its tabs, the case search and the inbox. |

The access model does not change: no API route is added, and no one sees a tenant's data without a membership.

## 1. Decisions

| Id | Question | Decision | Owner |
| --- | --- | --- | --- |
| D-PH1 | Where do the console's global functions live? | **Decided 2026-12-24.** The tenant list and "Novo escritório" move to `/offices`; the console's Escritórios tab goes away. Modelos, Operadores and Trilha stay in `/platform`, reached from a **Plataforma** section on `/offices`. Instalações stays there too, with its tenant selector, because it is the operator's tool across tenants (and the only way to reach a tenant they are not a member of). | Product |
| D-PH2 | What is "Configuração da plataforma" inside a tenant? | **Decided 2026-12-24.** Inside a tenant the operator's card is **"Plataforma neste escritório"** (`/platform/office`): the tenant's situation and its installations, the same platform routes as the console, locked to the current tenant. The global console keeps the name "Configuração da plataforma", so the two are never confused. | Product |
| D-PH3 | Does the header change between scopes? | **Decided 2026-12-24: yes.** Platform pages get the platform header (§Summary). The logo and the account menu stay at the same place in both, and the second row keeps its height, so switching scope moves nothing that both share. | Product |
| D-PH4 | How does the operator go back to `/offices`? | **Decided 2026-12-24.** An **Escritórios** item in the account menu, for operators, beside "Configuração da plataforma"; and, in platform pages, the Escritórios tab and the logo. In tenant pages the logo still goes to the tenant's start page. | Product |
| D-PH5 | Retired tenants | **Decided 2026-12-24.** Hidden by default on `/offices`; an operator's **Mostrar encerrados** switch shows them under Outros escritórios, with no actions. | Product |
| D-PH6 | The tenant the session is in cannot be suspended (it would end the operator's own session) | **Decided 2026-12-24.** The rule stays; the Administrar menu shows "Suspender" disabled with the reason, instead of hiding it. | Product |
| D-PH7 | The platform's sandbox | **Decided 2026-12-24.** It stays under Meus escritórios when the operator is a member, with a **Sandbox da plataforma** badge; `GET /auth/tenants` says which tenant it is. | Product |
| D-PH8 | The "Você também participa de outros escritórios" buttons on Painel, Escritório and Eventos | **Decided 2026-12-24.** Replaced by one link to `/offices` when the person has more than one office. | Product |

## 2. Steps

### PH0. The platform header (D-PH3, D-PH4)

`AppShell` takes a `scope` (`'tenant'` by default, `'platform'`), set in `App.tsx` for `/offices`, `/platform` and the
template builder. In the platform scope `AppHeader` draws the logo linking to `/offices`, a "Plataforma" label where
the tenant's pill is, and the account menu; no case search, no inbox. The second row is `AreaNav` with the platform's
tabs: **Escritórios** (`/offices`) and **Configuração da plataforma** (`/platform`, current also on the builder).

Check: Vitest: on `/platform` the header has the Plataforma label and the two tabs and no tenant pill, case search or
Painel tab; on `/panel` it is unchanged.

### PH1. The account menu goes back to the offices (D-PH4)

`SessionMenu` gains **Escritórios** (`/offices`) for operators, above "Configuração da plataforma".

Check: Vitest: present for an operator, absent for anyone else.

### PH2. The tenant list leaves the console (D-PH1, D-PH5, D-PH6)

- `PlatformPage` loses the Escritórios tab; its tabs are Modelos, Instalações, Operadores, Trilha, Modelos first.
  `NewTenant` is exported and opened from `/offices` in a dialog ("Novo escritório").
- `/offices` gains, for operators, the **Plataforma** section (cards to Modelos, Instalações, Operadores, Trilha), the
  **Mostrar encerrados** switch, and "Suspender" disabled with its reason on the current tenant.
- The console's lead and the guide stop calling the console "the offices of the platform".

Check: Vitest: the console has no Escritórios tab and opens on Modelos; `/offices` creates a tenant from the dialog,
hides retired tenants until the switch is on, and shows the disabled Suspender on the current tenant.

### PH3. "Plataforma neste escritório" (D-PH2)

`/platform/office` in the tenant scope, for operators: the current tenant's name and situation, and
`InstallationsCard` locked to it (no tenant selector when it is given one tenant). The start page's operator card
becomes "Plataforma neste escritório" and points there (`StartArea` `/platform/office`). A tenant that is not in the
console's list (the sandbox) gets a short note instead.

Check: Vitest: the start page's card links to `/platform/office`; the page lists only the current tenant's
installations and has no tenant selector; a non-operator gets "Página não encontrada".

### PH4. The sandbox badge and the other offices link (D-PH7, D-PH8)

- `tenant_choices` returns `sandbox` per tenant; `/offices` shows the badge.
- `OtherOffices` becomes one link "Ver todos os escritórios" to `/offices`, shown when the person has more than one
  office.

Check: backend: the sandbox flag in the HTTP test of `/auth/tenants`; Vitest: the badge, and the link on the Painel
in place of the buttons.

### PH5. Documentation

The console guide (the console's tabs, the platform header, the page inside a tenant), the administration guide (the
link on Painel, Escritório and Eventos), and this roadmap's §3 as built; then it moves to `FINISHED_ROADMAPS`.

## 3. Out of scope

- Any new access for operators (D-TS1).
- Moving the console's tabs to separate pages: the tabs, kept in the address, already give each one a link.

## 4. As built

- **PH0.** `AppShell` takes `scope`; `App.tsx` puts `/offices`, `/platform` and the template builder in the platform
  scope. `AppHeader` draws the "Plataforma" label and no case search or inbox there; `AreaNav` takes `platform` and
  draws `PLATFORM_AREAS` (Escritórios, Configuração da plataforma).
- **PH1.** `SessionMenu` has **Escritórios** for operators, opened in the same document.
- **PH2.** `PlatformPage` has the tabs Modelos (the default), Instalações, Operadores and Trilha. The new tenant form
  is `frontend/src/platform/NewTenantDialog.tsx`, opened from `/offices`. `/offices` has the Plataforma section (four
  cards, one per console tab), the Mostrar encerrados switch, and the disabled Suspender with its reason. The
  messages the console's tenant table used (`admin.platform.column.*`, `suspendOf`, `resumeOf`, `tab.tenants`,
  `tenants`) and `auth.tenant.goTo` were removed.
- **PH3.** `frontend/src/platform/OfficePlatformPage.tsx` at `/platform/office`; `InstallationsCard` hides its tenant
  selector when given one tenant; `StartArea` is `/platform/office`, and the start page's card is "Plataforma neste
  escritório".
- **PH4.** `tenant_choices` returns `sandbox`; `OtherOffices` is one link to `/offices`.
- **PH5.** The console guide describes the two parts of the platform, the platform header, the account menu item and
  "Plataforma neste escritório"; the administration guide mentions the link on Painel, Escritório and Eventos.
- **Tests.** Backend: the sandbox flag in `tests/test_auth_api.py`. Frontend: the platform header and the account menu
  item in `src/shell.test.tsx`; the console's tabs and `/platform/office` in `src/platform/platform.test.tsx`; the
  new tenant dialog, the retired switch, the Plataforma section, the disabled Suspender and the sandbox badge in
  `src/home/offices.test.tsx`; the other offices link in `src/panel/office.test.tsx`.
