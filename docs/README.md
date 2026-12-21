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

## How a flow runs

The [flow layer reference](FLOW_LAYER_2026-12-21.md) is for whoever writes a flow definition or changes the
machinery. It explains the definition format and the rules a definition must pass before it is published, how the
worker moves a run from task to timer to effect, why the product tables and not the LangGraph checkpoint are the truth,
how an effect waits for its approval and what happens when its outcome is unknown, and how versions and simulated runs
behave.

## How work arrives and a case opens

The [intake and cases reference](INTAKE_AND_CASES_2026-12-21.md) is for whoever connects a project to a customer's
Google Workspace or changes how a case is opened. It explains the Workspace connection and its states, how Gmail and
Drive notifications are checked or quarantined, why every mailbox and spreadsheet is also read on an interval, how an
entry is linked to a case or opens a new one without ever writing twice, the ofícios template with its labelled
samples, the panel's API, and what still waits for a test against the real Google.

## How a case is dated, answered and sent

The [deadlines, answers and alerts reference](DEADLINES_ANSWERS_AND_ALERTS_2026-12-21.md) covers what happens after
a case opens. It is for whoever changes how a document is read, dated, answered or sent, or sets up the tenant's model
and the office's Docs template. It explains:

- how Gemini is called with the tenant's own key, and how its failures are told apart;
- why a field counts only when its excerpt is found in the original;
- how the three deadlines are computed and confirmed, and revised without losing a value;
- how alerts reach people and escalate once;
- how a draft is written from the office's template;
- why an approval binds one exact version, and why the approver's access is checked again at send time;
- how a send without an answer is found instead of repeated;
- how a send is reconstructed for an audit.

## How the work is seen, checked and read by an assistant

The [office, flow view, health and MCP reference](OFFICE_FLOW_VIEW_HEALTH_AND_MCP_2026-12-21.md) covers the screens
that read the work rather than change it, and the one door for software outside the browser. It is for whoever
changes the office's layout, adds a health check, or connects the customer's AI assistant. It explains why the
panel's queue and the virtual office are counts over one projection with one revision, how the desks come from the
template, how a run's path is drawn on its flow, what the health panel reports and how pausing stops a project, and
how the AI assistant connects through OAuth and reads with the person's own access, with what was ported from Kirya
and what was cut.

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
roles and their scopes, inviting people, changing roles, and creating projects and carteiras. The
[panel guide](PLATFORM_GUIDE/PANEL_GUIDE_PTBR_2026-12-21.md) is for the people who do the work: how entries arrive,
what the queue's marks mean, deciding a triage or a conflict, and the case page with its history. The
[platform console guide](PLATFORM_GUIDE/PLATFORM_CONSOLE_GUIDE_PTBR_2026-12-21.md) is for Kognita's platform operators,
not the offices: who holds the role, creating an office, suspending one, and the console's own trail.
