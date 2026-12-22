# Roadmap: the office's navigation, the two kinds of role, and the team's profile

Date: 2026-12-21. Status: TP0 to TP5 built (see Progress).

## Why

Three requests from the founder, after the menu changes of the same day:

1. **The Painel belongs to the office.** The office page already switches between **Painel** and **Escritório**; the
   Painel tab in the top bar was a second way to the same place. The top bar keeps **Início** and **Escritório**, and
   the Painel is one of the office's views.
2. **Platform roles and office roles are different things, and should look different.** The data already keeps them
   apart (the operator flag on the person; the access grants on the office membership), but nothing on screen says
   so, and operators are granted only by a script.
3. **Each team member has a profile**: a profession (advogado, estagiário, financeiro, administrativo...) and a
   seniority (júnior, pleno, sênior, sócio). Agents too, as they are treated like people in the room.

Decision D-TP1 (founder, 2026-12-21): **the profile describes; it does not authorize.** Profession and seniority are
shown and filtered on; no access check, no flow rule and no warning of the room reads them. What a person may do stays
with their office role and function.

## The four things that describe a person

| What | Answers | Held by | Values | Who changes it |
|---|---|---|---|---|
| **Papel na plataforma** | what the person may do across Andar 42 | the person (`users.platform_operator`) | operador da plataforma | another operator, in the platform's settings (TP2); the script stays for the first one |
| **Papel no escritório** | what the person may do in one office | the membership's access grants, optionally per project or carteira | administrador do escritório, gestor de configuração, administrador do projeto, operador, aprovador externo, auditor | the office's administrator or gestor de configuração |
| **Função** | where the flow's work reaches the person | an `operator` grant's `function_key`: a seat at a station | Controladoria, Conflitos, Redação... (from the template) | the same; the room moves it (roadmap OR) |
| **Perfil** (new) | who the person is in the firm | the membership (people) and the project (agents) | a profession and a seniority from the office's own lists | the office's administrator or gestor de configuração |

The profile is per office, not per person: the same person can be an advogado in one office and a consultor in
another. Each office keeps its own lists, because firms name professions and levels differently; a new office starts
with a default list it can change.

Only a platform operator ever sees a platform role. The office's pages say "papel no escritório" where they said
"papel de acesso", and no longer say the roles are "da plataforma".

## Steps

### TP0: the Painel as an office view (frontend)

- The top bar lists **Início** and **Escritório**. **Escritório** is the current tab on `/office`, `/panel` and every
  case page (`/cases/...`).
- The tab opens the view the person used last (`/panel` or `/office`), remembered in this browser, as the office's
  look already is.
- `/panel` keeps its address, so links and bookmarks keep working.
- Verify: the shell tests list the areas and the current tab; the last view is remembered.

### TP1: the names of the roles (frontend, docs)

- The roles page says **Papéis no escritório** (was "Papéis de acesso") and its lead no longer calls them "da
  plataforma".
- The platform's settings show the operators under **Papéis na plataforma** (TP2).
- The guides use the two names.
- Verify: the admin tests read the new headings.

### TP2: the platform's operators in the platform's settings

- `GET /api/v1/platform/operators`: the people holding the platform role (id, e-mail).
- `PUT /api/v1/platform/operators` with `{email}`: grant it to a person who has signed in once (400 otherwise).
- `DELETE /api/v1/platform/operators/{user_id}`: remove it. An operator cannot remove their own role, so the platform
  is never left without one by mistake (409).
- Platform operators only (404 for anyone else), CSRF and rate limit as the console's other writes; each change goes
  to the console's trail (`operator.granted`, `operator.removed`), which the script already wrote.
- A section **Papéis na plataforma** in the platform's settings lists them, adds one by e-mail and removes one.
- Verify: API tests for list, grant, unknown person, removing oneself, not an operator; a frontend test of the section.

### TP3: the office's lists of professions and seniorities

- Kept in the tenant's `configuration` under `team_profile`: `{professions: [{key, name}], seniorities: [{key,
  name}]}`, in the office's order. An office that never changed them reads the default lists:
  - professions: Advogado, Estagiário, Paralegal, Financeiro, Administrativo;
  - seniorities: Júnior, Pleno, Sênior, Sócio.
- `GET /api/v1/team-profile` (the settings' readers) and `PUT /api/v1/team-profile` (the settings' writers: the
  administrator and the gestor de configuração), replacing both lists. A new entry gets a key from its name; a renamed
  entry keeps its key, so the people holding it keep it. An entry someone (person or agent) holds cannot be removed
  (409, naming it). At most 30 entries per list, names of 1 to 40 characters, no two alike.
- Recorded in the office's trail (`tenant.team_profile_changed`).
- A card **Perfis da equipe** in the settings' **Pessoas** group edits the two lists.
- Verify: service tests for the default, keys, renames, removal in use and limits; an API test for who may write.

### TP4: each member's and agent's profile

- People: `tenant_memberships.profession` and `seniority` (the lists' keys, nullable), one migration.
  `PUT /api/v1/members/{id}/profile` with `{profession, seniority}` (either may be null); an unknown key is 400.
- Agents: the project's `settings.agent_profiles[desk_key]`, as the desks' names are kept.
  `PUT /api/v1/projects/{id}/agents/{desk_key}/profile`, same body.
- Settings' writers only; CSRF and rate limit as the other settings writes; recorded in the trail
  (`membership.profile_changed`, `project.agent_profile_changed`) with the old and new values.
- **Membros** shows and edits each person's profession and seniority; **Mesas** does the same for each desk's agent.
- Verify: service and API tests; the members list returns the profile; frontend tests of both editors.

### TP5: the profile in the office

- The stations' members carry `profession` and `seniority` (the names, or null), people and agents alike.
- The seat card shows them as tags under the name; the team dialog shows them on each line and filters by profession
  and seniority.
- Nothing else reads them (D-TP1).
- Verify: the stations test returns them; office tests of the seat card tags and the team filter.

## Not now

- Rules on the profile (who may approve, warnings on a move): D-TP1.
- More platform roles (for example read-only support for Kognita's staff): one role is enough until such a person
  exists.
- A professional registration number (OAB): personal data the flows do not need (LGPD: only what is needed).

## Progress

All of it built on 2026-12-21.

- **TP0.** `AreaNav` lists Início and Escritório; Escritório is current on `/office`, `/panel` and `/cases/...` and
  opens the last view (`andar42.office.view`). The unused `panel.nav` label is gone.
- **TP1.** The roles page says "Papéis no escritório"; the guides use both names.
- **TP2.** `GET`, `PUT /api/v1/platform/operators` and `DELETE /api/v1/platform/operators/{user_id}`, with the
  console's trail; the **Papéis na plataforma** card (`platform/OperatorsCard.tsx`). The console's suspension test
  now reads its own office's events: it read the newest two of a database shared by parallel tests.
- **TP3.** `services/team_profile.py`, `api/team_profile.py`; the **Perfis da equipe** section. The audit actions use
  the existing families: `tenant.team_profile_changed`, `membership.profile_changed`,
  `project.agent_profile_changed`. Settings paths accept a hyphen (`/settings/team-profile`).
- **TP4.** Migration `4e7b2d9c1a05` adds `tenant_memberships.profession` and `seniority`; the members list returns
  them; the desks list returns each agent with its profile; **Membros** and **Mesas** edit them
  (`admin/ProfileFields.tsx`).
- **TP5.** The stations' members carry the names; `MemberLine` shows them as tags (seat card, team, drawer); the team
  dialog filters by profession and seniority.

Tests: `tests/test_team_profile.py`, the operator cases of `tests/test_platform_console.py`, and the shell, auth,
admin, platform and office Vitest files.
