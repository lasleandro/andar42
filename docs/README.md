# Andar 42 documentation

Andar 42 runs a team's work as a flow over the tools it already uses. The documents here explain what is being
built, in what order, and under which technical rules. Each one is dated in its file name.

## What the product is

Start with the [project document, version 2.0](Andar-42-Projeto-v2-0_2026-12-21.md) (in Portuguese). It describes
the domain (tenant, project, carteira, case, demand, run), the founder customer and its ofícios flow, the panel and
the virtual office, the flow machinery built on LangGraph, the Azure topology, Gemini with the customer's own key,
and the register of decisions, both made and open. Version 1.0 is kept beside it for the record.

## How it is being built

The [founder-customer roadmap](ROADMAPS/ROADMAP_FOUNDER_CUSTOMER_OFICIOS_2026-12-21.md) turns the project document
into phases, from project setup (FC0) to the staged activation at the law office (FC8). Each step ends with the check
that shows it is done. Its §4 is the plan for porting code from Kirya, and its §4.4 and §4.5 cover post-quantum
cryptography and the workers and timers that run on App Service.

## Rules the code follows

- **Cryptography.** The [cryptographic inventory](CRYPTO_INVENTORY_2026-12-21.md) lists every use of cryptography
  and every network link, with what each link was measured to negotiate and when. Any change that touches
  cryptography updates it in the same commit.
- **Code from Kirya.** Andar 42 copies code from Kirya instead of depending on it. The
  [inventory of copies](COPIED_FROM_KIRYA_2026-12-21.md) records the source revision of each file, what was cut and
  which tests came with it, so a later fix in Kirya can be found and carried over.

## For the people who use it

`PLATFORM_GUIDE/` is written for the office's team, in Portuguese. It starts with
[how to sign in](PLATFORM_GUIDE/SIGN_IN_GUIDE_PTBR_2026-12-21.md): Google accounts of the office's Workspace,
invitations, what each refusal notice means, and what signing out ends. The
[administration guide](PLATFORM_GUIDE/ADMINISTRATION_GUIDE_PTBR_2026-12-21.md) is for the office's administrators: the
roles and their scopes, inviting people, changing roles, and creating projects and carteiras.
