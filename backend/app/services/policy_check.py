"""Declared policies at run time (roadmap ON4 step 3): the decision of a task and the call of an effect are checked
against the template's policies (`ontology/policies.py`) with the object's current revision and the person deciding.

A refusal names the policy and the facts it used: each condition, its outcome and the object's id, never a value
(the amount compared stays out of the trail). A condition on a value the object lacks is taken at its worst case: a
`when` holds, an `unless` does not.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from ..flows.definition import ConnectorCall, FlowDefinition
from ..flows.validator import APPROVED, guards
from ..models import (AccessGrant, Case, DeclaredObject, FlowRun, FlowTask, FlowVersion, ObjectRevision, Project,
                      TenantMembership)
from ..ontology.policies import Condition, Parameter, Policies, Policy, parameter_value, role_in
from .alerts import recipients
from .audit import record_event
from .object_review import task_objects
from .office_events import run_scope
from .templates import template_ontology, template_policies, template_ref, template_settings

#: Where a project keeps the values its administrator gave the policies' parameters.
PARAMETERS_SETTING = "policy_parameters"


@dataclass(frozen=True)
class Refusal:
    policy: str
    facts: list[dict[str, Any]]


@dataclass
class Facts:
    """What a policy may read: the object acted on (if any), the run's case, and who acts."""

    project: Project
    run: FlowRun
    obj: DeclaredObject | None
    attributes: dict[str, Any]
    user_id: int | None


def parameters(project: Project) -> dict[str, Any]:
    """The project's parameter values: each declared default, replaced by the value the administrator set."""
    declared = template_policies(template_ref(project)).parameters
    chosen = (project.settings or {}).get(PARAMETERS_SETTING, {})
    return {name: parameter_value(spec, chosen[name]) if name in chosen else parameter_value(spec, spec.default)
            for name, spec in declared.items()}


def creators(db: Session, obj: DeclaredObject) -> set[int]:
    """The people who created the object or wrote one of its values."""
    authors = set(db.scalars(select(ObjectRevision.actor_user_id).where(
        ObjectRevision.object_id == obj.id, ObjectRevision.actor_user_id.is_not(None))))
    return authors | ({obj.created_by_user_id} if obj.created_by_user_id else set())


def _case(db: Session, facts: Facts) -> Case | None:
    case_id = facts.obj.case_id if facts.obj is not None and facts.obj.case_id else run_scope(db, facts.run).case_id
    return db.get(Case, case_id) if case_id else None


def _holds_role(db: Session, facts: Facts, role: str) -> bool:
    return db.scalar(select(AccessGrant.id).where(
        AccessGrant.tenant_id == facts.run.tenant_id, AccessGrant.project_id == facts.run.project_id,
        AccessGrant.membership_id.in_(_memberships(facts)),
        or_(AccessGrant.carteira_id.is_(None), AccessGrant.carteira_id == facts.run.carteira_id),
        or_(AccessGrant.function_key == role, and_(AccessGrant.role == role, AccessGrant.role != "operator")))
        .limit(1)) is not None


def _memberships(facts: Facts):
    return select(TenantMembership.id).where(TenantMembership.tenant_id == facts.run.tenant_id,
                                             TenantMembership.user_id == facts.user_id,
                                             TenantMembership.status == "active")


def _principal(db: Session, facts: Facts, principal: str) -> bool:
    if facts.user_id is None:
        return False
    if principal == "creator":
        return facts.obj is not None and facts.user_id in creators(db, facts.obj)
    if principal == "holder_of(case)":
        case = _case(db, facts)
        holder_role = (template_settings(template_ref(facts.project)).get("alerts") or {}).get("holder_role")
        return case is not None and holder_role is not None and facts.user_id in recipients(db, case, holder_role)
    return _holds_role(db, facts, role_in(principal))


def _ordered(range_: str, value: Any) -> Any:
    return Decimal(str(value)) if range_ in ("money", "number") else str(value)


def _compare(condition: Condition, range_: str, value: Any, operand: Any) -> bool:
    if condition.operator == "in":
        return _ordered(range_, value) in {_ordered(range_, item) for item in operand}
    left, right = _ordered(range_, value), _ordered(range_, operand)
    return {"eq": left == right, "gt": left > right, "lt": left < right}[condition.operator]


def _operand(condition: Condition, values: dict[str, Any]) -> Any:
    def one(item: Any) -> Any:
        return values.get(item[len("param."):]) if isinstance(item, str) and item.startswith("param.") else item
    operand = condition.operand
    return [one(item) for item in operand] if isinstance(operand, list) else one(operand)


def holds(db: Session, condition: Condition, facts: Facts, values: dict[str, Any]) -> bool | None:
    """Whether the condition holds; None when the object lacks what it reads."""
    if condition.principal is not None:
        return _principal(db, facts, condition.principal)
    if facts.obj is None:
        return None
    if condition.state is not None:
        return facts.obj.state == condition.state
    value = facts.attributes.get(condition.attribute)
    if value is None:
        return None
    spec = template_ontology(template_ref(facts.project)).types[facts.obj.type_key]
    return _compare(condition, spec.attributes[condition.attribute].range, value, _operand(condition, values))


def _fact(condition: Condition, outcome: bool | None) -> dict[str, Any]:
    if condition.principal is not None:
        return {"principal": condition.principal, "outcome": outcome}
    if condition.state is not None:
        return {"state": condition.state, "outcome": outcome}
    return {"attribute": condition.attribute, "op": condition.operator, "outcome": outcome}


def _applies(db: Session, policy: Policy, facts: Facts, values: dict[str, Any], record: list) -> bool:
    """Whether the policy's `when` holds and its `unless` does not, each at its worst case; records the facts."""
    applies = True
    if policy.when is not None:
        outcome = holds(db, policy.when, facts, values)
        record.append(_fact(policy.when, outcome))
        applies = outcome is not False
    if applies and policy.unless is not None:
        outcome = holds(db, policy.unless, facts, values)
        record.append(_fact(policy.unless, outcome))
        applies = outcome is not True
    return applies


def _object_of(objects: list[DeclaredObject], type_key: str | None) -> DeclaredObject | None:
    return next((obj for obj in objects if obj.type_key == type_key), None) if type_key else None


def _facts(db: Session, project: Project, run: FlowRun, obj: DeclaredObject | None, user_id: int | None) -> Facts:
    attributes = {}
    if obj is not None:
        attributes = db.scalars(select(ObjectRevision.attributes).where(
            ObjectRevision.object_id == obj.id, ObjectRevision.number == obj.current_revision)).one()
    return Facts(project, run, obj, attributes, user_id)


def _scope(db: Session, run: FlowRun) -> tuple[Project, Policies, FlowDefinition]:
    project = db.get(Project, run.project_id)
    definition = FlowDefinition.model_validate(db.get(FlowVersion, run.flow_version_id).definition)
    return project, template_policies(template_ref(project)), definition


def decision_refusal(db: Session, user_id: int, task: FlowTask, decision: str) -> Refusal | None:
    """The policy that forbids this person this decision of the task, if one does. `forbids: decide` guards the
    approval task of a call of its capability; `requires ... separate_from: [creator]` refuses an approval by
    whoever created the object the guarded call acts on."""
    run = db.get(FlowRun, task.run_id)
    project, policies, definition = _scope(db, run)
    if not policies.policies:
        return None
    calls = [node for node in definition.nodes.values() if isinstance(node, ConnectorCall)]
    bound = task_objects(db, task)
    values = parameters(project)
    for policy in policies.policies:
        if policy.forbids and any(c.capability == policy.on.task_approves and c.approval == task.node for c in calls):
            facts, record = _facts(db, project, run, _object_of(bound, policy.on.type), user_id), []
            if _applies(db, policy, facts, values, record):
                return Refusal(policy.id, record + _object_fact(facts))
        if (policy.requires and "creator" in policy.requires.separate_from and decision == APPROVED
                and any(guards(policy.on, c) for c in calls)):
            obj = _object_of(bound, policy.on.type)
            if obj is None or user_id not in creators(db, obj):
                continue
            facts, record = _facts(db, project, run, obj, user_id), []
            if _applies(db, policy, facts, values, record):
                return Refusal(policy.id, record + [{"principal": "creator", "outcome": True}] + _object_fact(facts))
    return None


def _object_fact(facts: Facts) -> list[dict[str, Any]]:
    return [{"object": facts.obj.id}] if facts.obj is not None else []


def effect_refusal(db: Session, run: FlowRun, spec: ConnectorCall, inputs: dict[str, Any]) -> Refusal | None:
    """The `requires` policy this call does not meet, if one: fewer distinct approvers in the run than it needs,
    the object's creators left out when it says so."""
    project = db.get(Project, run.project_id)
    guarding = [p for p in template_policies(template_ref(project)).policies if p.requires and guards(p.on, spec)]
    values = parameters(project) if guarding else {}
    for policy in guarding:
        given = str(inputs.get("object", ""))
        obj = db.get(DeclaredObject, int(given)) if given.isdigit() else None
        obj = obj if obj is not None and obj.project_id == run.project_id and obj.type_key == policy.on.type else None
        facts, record = _facts(db, project, run, obj, None), []
        if not _applies(db, policy, facts, values, record):
            continue
        approvers = set(db.scalars(select(FlowTask.decided_by).where(
            FlowTask.run_id == run.id, FlowTask.decision == APPROVED, FlowTask.decided_by.is_not(None))))
        if "creator" in policy.requires.separate_from and obj is not None:
            approvers -= creators(db, obj)
        if len(approvers) < policy.requires.approvals:
            return Refusal(policy.id, record + [{"approvals": len(approvers), "needed": policy.requires.approvals}]
                           + _object_fact(facts))
    return None


def record_refusal(db: Session, tenant_id: int, user_id: int | None, refusal: Refusal, *, resource_type: str,
                   resource_id: int, run_id: int) -> None:
    """The trail line of a refusal: the policy and the facts it used."""
    record_event(db, tenant_id=tenant_id, actor_user_id=user_id, action="policy.refused", resource_type=resource_type,
                 resource_id=resource_id, cause=f"run:{run_id}", details={"policy": refusal.policy, "facts": refusal.facts})


def set_parameters(db: Session, user_id: int, project: Project, changes: dict[str, Any]) -> dict[str, Any]:
    """Set declared parameters, each validated by its range; `ValueError` naming the first that is unknown or does
    not fit. Audited with the old and new values; the caller commits."""
    declared: dict[str, Parameter] = template_policies(template_ref(project)).parameters
    before = parameters(project)
    chosen = dict((project.settings or {}).get(PARAMETERS_SETTING, {}))
    for name, value in changes.items():
        if name not in declared:
            raise ValueError(f"{name} is not a declared parameter")
        fitted = parameter_value(declared[name], value)
        if fitted is None:
            raise ValueError(f"{name} does not fit {declared[name].range}")
        chosen[name] = fitted
    project.settings = {**(project.settings or {}), PARAMETERS_SETTING: chosen}
    after = parameters(project)
    record_event(db, tenant_id=project.tenant_id, actor_user_id=user_id, action="policy.parameters_set",
                 resource_type="project", resource_id=project.id,
                 details={"changed": {name: {"old": before[name], "new": after[name]} for name in changes}})
    return after
