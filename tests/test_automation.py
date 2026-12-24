"""A rule that decides a person's task (roadmap MS4): the rule, its publication rules, and an invoice whose review the
rule accepts until the tenant sets it back to a person."""

from __future__ import annotations

import pytest
import yaml
from sqlalchemy import select

from backend.app.flows import validator as rules
from backend.app.flows.automation import level_of, rule_decision
from backend.app.flows.catalog import Capability, Catalog, Touch
from backend.app.flows.definition import Automation, FlowDefinition
from backend.app.models import DeclaredObject, FlowEffect, FlowTask, ObjectRevision, OfficeEvent
from backend.app.ontology.policies import Policies
from backend.app.services import flow_runs
from backend.app.services.templates import template_flows

RULE = Automation.model_validate({"level": "on_doubt", "levels": ["always", "on_doubt", "never"], "decision": "ok",
                                  "doubt_decision": "no", "after": "read",
                                  "when": [{"ref": "read.amount", "below": "param.limit"}]})


@pytest.mark.parametrize("level, outcome, amount, expected", [
    ("always", "complete", "10.00", None),        # a person, whatever the rule would say
    ("on_doubt", "complete", "10.00", "ok"),      # the rule decides
    ("on_doubt", "incomplete", "10.00", None),    # a doubt goes to a person
    ("on_doubt", "complete", "900.00", None),     # a condition that does not hold goes to a person
    ("on_doubt", "complete", None, None),         # a value not set never holds
    ("never", "incomplete", "10.00", "no"),       # at never, the rule takes the doubt's decision too
], ids=["always", "on_doubt decides", "on_doubt doubt", "on_doubt condition", "on_doubt unset", "never doubt"])
def test_rule_decision_at_each_level(level, outcome, amount, expected):
    values = {"read.outcome": outcome, "read.amount": amount}

    assert rule_decision(RULE, level, values, {"limit": "500.00"}) == expected


def test_rule_decision_without_the_parameter_goes_to_a_person():
    assert rule_decision(RULE, "on_doubt", {"read.outcome": "complete", "read.amount": "1.00"}, {}) is None


def test_level_of_ignores_a_choice_the_template_does_not_allow():
    strict = Automation.model_validate({"level": "on_doubt", "decision": "ok", "after": "read"})

    assert level_of(RULE, "never") == "never"
    assert level_of(strict, "never") == "on_doubt"  # the author allows no other level


# ── Publication rules ───────────────────────────────────────────────────────

CATALOG = Catalog(
    capabilities={
        "doc.read": Capability("andar42", outputs={"outcome": "text", "amount": "money"}, reads=True,
                               touches=(Touch("model", "read"),)),
        "rows.read": Capability("andar42", outputs={"outcome": "text", "amount": "money"}, reads=True),
        "pay.send": Capability("andar42", inputs={"amount": "money"}, protected=True),
    },
    policies=Policies.model_validate({"parameters": {"limit": {"range": "money", "default": "500.00"}}}),
)


def _problems(automation: dict, reader: str = "doc.read", approves: bool = False) -> set[tuple[str, str | None]]:
    review = {"type": "human.task", "role": "team", "decisions": ["approved", "denied"],
              "routes": {"approved": "pay" if approves else "done", "denied": "done"}, "due": "P1D",
              "bind": ["read.amount"], "automation": automation}
    nodes = {"read": {"type": "connector.call", "capability": reader,
                      "routes": {"ok": "review", "unknown": "done", "denied": "done"}},
             "review": review, "done": {"type": "conclusion", "outcome": "done"}}
    if approves:
        nodes["pay"] = {"type": "connector.call", "capability": "pay.send", "approval": "review",
                        "inputs": {"amount": "read.amount"}, "routes": {"ok": "done", "unknown": "done", "denied": "done"}}
    data = {"id": "pay", "version": 1, "title": "Pay", "start": "read", "nodes": nodes}
    return {(p.rule, p.node) for p in rules.validate(FlowDefinition.model_validate(data), CATALOG, {"andar42"})}


@pytest.mark.parametrize("automation, reader, approves, problem", [
    ({"level": "on_doubt", "decision": "approved", "after": "read"}, "doc.read", False, None),
    ({"level": "on_doubt", "decision": "approved", "after": "read"}, "rows.read", False, rules.MISSING_REFERENCE),
    ({"level": "on_doubt", "decision": "approved", "when": [{"ref": "read.amount", "below": "param.nothing"}]},
     "doc.read", False, rules.MISSING_REFERENCE),
    ({"level": "on_doubt", "decision": "approved", "after": "read"}, "doc.read", True, rules.UNSAFE_AUTOMATION),
    ({"level": "on_doubt", "levels": ["on_doubt", "never"], "decision": "approved", "doubt_decision": "denied",
      "when": [{"ref": "read.amount", "below": "param.limit"}]}, "doc.read", True, rules.UNSAFE_AUTOMATION),
    ({"level": "on_doubt", "decision": "approved", "after": "read",
      "when": [{"ref": "read.amount", "below": "param.limit"}]}, "doc.read", True, None),
], ids=["after a model step", "after a step without the model", "an undeclared parameter",
        "an approval without a condition", "an approval the rule could refuse alone", "an approval below a limit"])
def test_validate_automation(automation, reader, approves, problem):
    found = {rule for rule, node in _problems(automation, reader, approves) if node == "review"}

    assert found == ({problem} if problem else set())


# ── An invoice the rule accepts (live) ──────────────────────────────────────


def _intake_with_rule(level: str = "on_doubt") -> str:
    """The template's invoice intake as a version 2 whose review the rule may accept after a clean reading."""
    data = yaml.safe_load(template_flows("contas_a_pagar")["invoice_intake"])
    data["version"] = 2
    data["nodes"]["review"]["automation"] = {"level": level, "levels": ["always", "on_doubt"], "decision": "confirmed",
                                             "after": "extract"}
    return yaml.safe_dump(data, allow_unicode=True)


@pytest.mark.postgres
def test_rule_accepts_a_clean_reading_and_the_tenant_sets_it_back_to_a_person(api_client, pg_engine, make_member,
                                                                             memory_secrets, service_account_key,
                                                                             flow_checkpointer):
    """About 2 s: two invoices arrive, one before and one after the tenant's choice."""
    from invoices_office import INVOICE, InvoicesOffice

    office = InvoicesOffice(pg_engine, make_member, service_account_key, flow_checkpointer)
    with office.db() as db:
        flow_runs.publish(db, office.people["conferente"][2], office.project, _intake_with_rule())
        db.commit()
    office.arrive(INVOICE)

    with office.db() as db:
        review = db.scalars(select(FlowTask).where(FlowTask.node == "review")).one()
        invoice = db.scalars(select(DeclaredObject).where(DeclaredObject.type_key == "invoice")).one()
        bases = list(db.scalars(select(ObjectRevision.basis).where(ObjectRevision.object_id == invoice.id)
                                .order_by(ObjectRevision.number)))
        event = db.scalars(select(OfficeEvent).where(OfficeEvent.task_id == review.id, OfficeEvent.verb == "decided")).one()
    assert (review.decision, review.decided_by, review.decided_by_rule) == ("confirmed", None, True)
    assert bases == ["proposed", "accepted"]  # never "confirmed": no person saw it
    assert (event.actor_kind, event.details["rule"]) == ("system", "on_doubt")
    office.open_task("approve")  # the run went on to the first approval, for a person

    _, _, admin = make_member(("tenant_admin",), tenant_id=office.tenant)
    path = f"/api/v1/projects/{office.project}/automation"
    [step] = api_client.get(path, headers=admin).json()["data"]
    assert (step["flow"], step["node"], step["level"], step["by_rule"]) == ("invoice_intake", "review", "on_doubt", 1)
    refused = api_client.put(path, headers=admin, json={"flow": "invoice_intake", "node": "review", "level": "never"})
    assert refused.status_code == 400  # not among the levels the template allows
    chosen = api_client.put(path, headers=admin, json={"flow": "invoice_intake", "node": "review", "level": "always"})
    assert chosen.status_code == 200, chosen.json()
    assert chosen.json()["data"][0]["level"] == "always"

    office.arrive(INVOICE | {"number": "NF-0002"})
    assert office.open_task("review").decided_by_rule is False  # a person reviews it now


def _intake_with_second_approval_by_rule() -> str:
    """The invoice intake as a version 2 whose second approval a rule gives below the office's `large_amount`."""
    data = yaml.safe_load(template_flows("contas_a_pagar")["invoice_intake"])
    data["version"] = 2
    data["nodes"]["second_approval"]["automation"] = {
        "level": "on_doubt", "decision": "approved", "when": [{"ref": "read.amount", "below": "param.large_amount"}]}
    return yaml.safe_dump(data, allow_unicode=True)


@pytest.mark.postgres
@pytest.mark.parametrize("amount, by_rule", [("300.00", True), ("7500.00", False)], ids=["below the limit", "above it"])
def test_rule_approval_below_the_tenants_limit_authorizes_the_payment(pg_engine, make_member, memory_secrets,
                                                                      service_account_key, flow_checkpointer, amount,
                                                                      by_rule):
    """About 2 s: one invoice from arrival to its payment row."""
    from invoices_office import INVOICE, InvoicesOffice

    office = InvoicesOffice(pg_engine, make_member, service_account_key, flow_checkpointer)
    with office.db() as db:
        flow_runs.publish(db, office.people["conferente"][2], office.project, _intake_with_second_approval_by_rule())
        db.commit()
    office.arrive(INVOICE | {"amount": amount})
    office.decide("review", "confirmed", "conferente")
    office.decide("approve", "approved", "financeiro")
    if not by_rule:
        office.decide("second_approval", "approved", "diretoria")  # above the limit, a person approves

    with office.db() as db:
        second = db.scalars(select(FlowTask).where(FlowTask.node == "second_approval")).one()
        write = db.scalars(select(FlowEffect).where(FlowEffect.capability == "sheet.write_object")).one()
    assert second.decided_by_rule is by_rule
    assert (write.status, write.receipt["matches_approval"], write.receipt["approved_by_rule"]) == ("done", True, by_rule)
    assert len(office.payment_rows()) == 1
