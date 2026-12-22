"""Declared policies (roadmap ON4): the loader's refusals, the publication rule `policy_unmet`, the checks of a
decision and of an effect, and the parameters a project's administrator sets."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.app import error_codes
from backend.app.flows import validator as rules
from backend.app.flows.catalog import Catalog
from backend.app.flows.definition import FlowDefinition
from backend.app.flows.object_capabilities import OBJECT_CAPABILITIES
from backend.app.models import AccessGrant, AuditEvent, FlowRun, FlowTask, FlowVersion, TenantMembership
from backend.app.ontology.declaration import OntologyError
from backend.app.ontology.policies import parse_policies
from backend.app.services import object_review, object_view, objects, policy_check
from backend.app.services.office_events import member
from test_objects import ONTOLOGY, Office

CAPABILITIES = OBJECT_CAPABILITIES.keys()
TWO_APPROVALS = """
parameters:
  large_amount: {range: money, default: "50000.00"}
policies:
  - id: two_approvals_for_large_invoices
    requires: {approvals: 2, separate_from: [creator]}
    on: {action: object.transition, type: invoice, to_state: approved}
    when: {attribute: amount, gt: param.large_amount}
"""
HOLDER_APPROVES = """
policies:
  - id: only_case_holder_approves
    forbids: decide
    on: {task_approves: object.transition, type: invoice}
    unless: {principal: holder_of(case)}
"""


def _task(name: str, following: str) -> dict:
    return {"type": "human.task", "role": "approver", "decisions": ["approved", "denied"], "due": "P1D",
            "bind": ["inputs.invoice"], "routes": {"approved": following, "denied": "end"}}


def _flow(second_approval: bool, separated: bool = True) -> dict:
    nodes = {"approve": _task("approve", "second" if second_approval else "move"),
             "move": {"type": "connector.call", "capability": "object.transition", "approval": "approve",
                      "params": {"type": "invoice", "state": "approved"}, "inputs": {"object": "inputs.invoice"},
                      "routes": {"ok": "end", "unknown": "end", "denied": "end"}},
             "end": {"type": "conclusion", "outcome": "done"}}
    if second_approval:
        nodes["second"] = _task("second", "move") | ({"separate_from": ["approve"]} if separated else {})
    return {"id": "approval", "version": 1, "title": "Approval", "inputs": {"invoice": "ref<invoice>"},
            "start": "approve", "nodes": nodes}


# ── The loader ──────────────────────────────────────────────────────────────


def test_parse_policies_valid_declaration_reads_parameters_and_conditions():
    policies = parse_policies(TWO_APPROVALS, ONTOLOGY, CAPABILITIES)

    [policy] = policies.policies
    assert policies.parameters["large_amount"].range == "money"
    assert (policy.requires.approvals, policy.when.operator, policy.when.operand) == (2, "gt", "param.large_amount")


@pytest.mark.parametrize("text, problem", [
    (TWO_APPROVALS.replace("object.transition", "object.vanish"), "unknown action 'object.vanish'"),
    (TWO_APPROVALS.replace("attribute: amount", "attribute: weight"), "invoice has no attribute 'weight'"),
    (TWO_APPROVALS.replace("param.large_amount", "param.huge_amount"), "parameter 'huge_amount' is not declared"),
    (TWO_APPROVALS.replace("requires:", "permits: everyone\n    requires:"), "Extra inputs are not permitted"),
    (TWO_APPROVALS.replace("attribute: amount, gt", "attribute: number, gt"), "number is not ordered"),
    (HOLDER_APPROVES.replace("holder_of(case)", "anyone"), "unknown principal 'anyone'"),
])
def test_parse_policies_naming_what_does_not_exist_refused(text, problem):
    with pytest.raises(OntologyError) as refused:
        parse_policies(text, ONTOLOGY, CAPABILITIES)
    assert any(problem in line for line in refused.value.problems), refused.value.problems


# ── At publication ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("second_approval, separated, seated, fewest", [
    (False, True, None, 1),
    (True, False, None, 1),  # the same person could give both: the run counts people
    (True, True, frozenset({"clerk"}), 0),  # nobody in the room holds the approving role
    (True, True, None, None),
    (True, True, frozenset({"approver"}), None),
])
def test_validate_guarded_action_without_the_required_approvals_refused(second_approval, separated, seated, fewest):
    catalog = Catalog(capabilities=OBJECT_CAPABILITIES, ontology=ONTOLOGY,
                      policies=parse_policies(TWO_APPROVALS, ONTOLOGY, CAPABILITIES), seated=seated)
    problems = rules.validate(FlowDefinition.model_validate(_flow(second_approval, separated)), catalog, {"andar42"})

    expected = [] if fewest is None else [(rules.POLICY_UNMET, "move", "two_approvals_for_large_invoices needs 2 "
                                           f"approvals by different people before it; a path has {fewest}")]
    assert [(p.rule, p.node, p.detail) for p in problems if p.rule == rules.POLICY_UNMET] == expected


# ── At run time ─────────────────────────────────────────────────────────────


class Approvals(Office):
    """An office with an invoice its member created, and a run whose `approve` task binds it."""

    def start(self, amount: str) -> None:
        with self.db() as db:
            supplier = self.supplier(db)
            invoice = objects.create(db, tenant_id=self.tenant, project_id=self.project, type_key="invoice",
                                     case_id=self.case, actor=member(self.user),
                                     attributes={"number": "NF-1", "supplier": str(supplier.id), "amount": amount})
            version = FlowVersion(tenant_id=self.tenant, project_id=self.project, flow_key="approval", version=1,
                                  title="Approval", definition=_flow(True), digest="0" * 64)
            db.add(version)
            db.flush()
            run = FlowRun(tenant_id=self.tenant, project_id=self.project, flow_version_id=version.id,
                          inputs={"inputs.invoice": str(invoice.id)})
            db.add(run)
            db.flush()
            self.invoice, self.run = invoice.id, run.id
            self.tasks = {}
            for node in ("approve", "second"):
                task = FlowTask(tenant_id=self.tenant, run_id=run.id, node=node, visit=1, title=node, role="approver",
                                decisions=["approved", "denied"], bound={"inputs.invoice": str(invoice.id)},
                                bound_digest="0" * 64, due_at=datetime.now(timezone.utc) + timedelta(days=1))
                db.add(task)
                db.flush()
                self.tasks[node] = task.id
            db.commit()

    def grant(self, user_id: int, function: str) -> None:
        with self.db() as db:
            membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user_id))
            db.add(AccessGrant(tenant_id=self.tenant, membership_id=membership, role="operator", function_key=function,
                               project_id=self.project))
            db.commit()


@pytest.fixture
def declared(monkeypatch):
    """`declared(text)`: the template's policies are those of `text`; the case holder is the `holder` function."""
    from backend.app.api import projects as projects_api

    monkeypatch.setattr(policy_check, "template_settings", lambda key: {"alerts": {"holder_role": "holder"}})
    for module in (objects, object_view, object_review, policy_check):
        monkeypatch.setattr(module, "template_ontology", lambda key: ONTOLOGY)

    def declare(text: str) -> None:
        policies = parse_policies(text, ONTOLOGY, CAPABILITIES)
        for module in (policy_check, projects_api):
            monkeypatch.setattr(module, "template_policies", lambda key: policies)
    return declare


@pytest.fixture
def office(pg_engine, make_member, declared):
    office = Approvals(pg_engine, make_member)
    office.grant(office.user, "approver")
    return office


def _decide(api_client, office, node: str, headers: dict, key: str):
    return api_client.post(f"/api/v1/tasks/{office.tasks[node]}/decisions", headers=headers | {"Idempotency-Key": key},
                           json={"decision": "approved", "bound_digest": "0" * 64})


def _refusals(office) -> list[dict]:
    with office.db() as db:
        return list(db.scalars(select(AuditEvent.details).where(AuditEvent.tenant_id == office.tenant,
                                                               AuditEvent.action == "policy.refused")))


@pytest.mark.postgres
def test_decide_approval_by_the_creator_refused_and_trail_names_the_policy(api_client, office, declared):
    declared(TWO_APPROVALS)
    office.start(amount="60000.00")

    response = _decide(api_client, office, "approve", office.headers, "creator-approves")

    assert (response.status_code, response.json()["detail"]["code"]) == (403, error_codes.POLICY_FORBIDS)
    [trail] = _refusals(office)
    assert trail["policy"] == "two_approvals_for_large_invoices"
    assert {"attribute": "amount", "op": "gt", "outcome": True} in trail["facts"]
    assert "60000" not in str(trail)  # the facts carry the outcome, never the amount
    with office.db() as db:
        assert db.get(FlowTask, office.tasks["approve"]).status == "open"


@pytest.mark.postgres
def test_decide_forbidden_unless_case_holder_refuses_others_and_lets_the_holder(api_client, office, declared,
                                                                                 make_member):
    declared(HOLDER_APPROVES)
    office.start(amount="100.00")
    _, holder, holder_headers = make_member((), tenant_id=office.tenant)
    office.grant(holder, "approver")
    office.grant(holder, "holder")

    outsider = _decide(api_client, office, "approve", office.headers, "outsider-approves")
    by_holder = _decide(api_client, office, "approve", holder_headers, "holder-approves")

    assert (outsider.status_code, outsider.json()["detail"]["code"]) == (403, error_codes.POLICY_FORBIDS)
    assert by_holder.status_code == 201
    assert [trail["policy"] for trail in _refusals(office)] == ["only_case_holder_approves"]


@pytest.mark.postgres
def test_effect_needs_two_approvals_once_the_parameter_lowers_the_threshold(api_client, office, declared, make_member):
    declared(TWO_APPROVALS)
    office.start(amount="20000.00")
    _, approver, _ = make_member((), tenant_id=office.tenant)
    move = FlowDefinition.model_validate(_flow(True)).nodes["move"]
    with office.db() as db:
        task = db.get(FlowTask, office.tasks["approve"])
        task.status, task.decision, task.decided_by, task.decided_at = "decided", "approved", approver, datetime.now(timezone.utc)
        db.commit()

    def refusal():
        with office.db() as db:
            return policy_check.effect_refusal(db, db.get(FlowRun, office.run), move, {"object": str(office.invoice)})

    below_threshold = refusal()
    changed = api_client.put(f"/api/v1/projects/{office.project}/policy-parameters", headers=office.headers,
                             json={"values": {"large_amount": "10000"}})
    above_threshold = refusal()

    assert below_threshold is None
    assert changed.status_code == 200 and changed.json()["data"][0]["value"] == "10000.00"
    assert above_threshold.policy == "two_approvals_for_large_invoices"
    assert {"approvals": 1, "needed": 2} in above_threshold.facts


@pytest.mark.postgres
def test_policy_parameters_set_audited_and_unknown_or_unfit_refused(api_client, office, declared, make_member):
    declared(TWO_APPROVALS)
    _, _, member_headers = make_member((), tenant_id=office.tenant)
    path = f"/api/v1/projects/{office.project}/policy-parameters"

    listed = api_client.get(path, headers=office.headers)
    unknown = api_client.put(path, headers=office.headers, json={"values": {"tiny_amount": "1"}})
    unfit = api_client.put(path, headers=office.headers, json={"values": {"large_amount": "10.001"}})
    by_member = api_client.put(path, headers=member_headers, json={"values": {"large_amount": "1"}})
    api_client.put(path, headers=office.headers, json={"values": {"large_amount": 75000}})

    assert listed.json()["data"] == [{"name": "large_amount", "range": "money", "description": "",
                                      "default": "50000.00", "value": "50000.00"}]
    assert (unknown.status_code, unfit.status_code, by_member.status_code) == (400, 400, 403)
    with office.db() as db:
        [details] = db.scalars(select(AuditEvent.details).where(AuditEvent.tenant_id == office.tenant,
                                                               AuditEvent.action == "policy.parameters_set")).all()
    assert details == {"changed": {"large_amount": {"old": "50000.00", "new": "75000.00"}}}
