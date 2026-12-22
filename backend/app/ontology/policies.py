"""A template's declared policies: `templates/<directory>/policies.yaml` (roadmap ON4 step 1).

Cedar's idea in the template's YAML, evaluated by our own code (D-ON4): a policy only **forbids** or **requires**;
nothing permits beyond roles, grants and row-level security. Forbid wins.

- `forbids: decide` on `{task_approves: capability}`: the approval task of a call of that capability may not be
  decided, `when` its condition holds, `unless` its exception holds.
- `requires: {approvals: n, separate_from: [creator]}` on `{action: capability, type, to_state}`: a call of that
  capability (on that type, to that state) runs only after `n` approvals by distinct people, none of them the object's
  creator, `when` its condition holds.

Conditions are closed: an attribute of the object compared (`eq`, `gt`, `lt`, `in`) with a literal or a declared
parameter (`param.name`), the object's `state`, or a relation-following principal in the Zanzibar sense:
`holder_of(case)` (who follows the case: the template's case-holder role on its project or carteira), `creator`
(who created the object) and `role_in(carteira, role)`. A tenant administrator sets the parameters per project.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Iterable, Literal

import yaml
from pydantic import Field, StringConstraints, ValidationError, model_validator

from .declaration import EMPTY, Key, Ontology, OntologyError, _Shape

Capability = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$", max_length=127)]
PARAMETER_RANGES = ("money", "number", "text")
_ROLE_IN = re.compile(r"^role_in\(carteira, ([a-z](?:_?[a-z0-9])*)\)$")
PRINCIPALS = ("holder_of(case)", "creator")
_ORDERED = ("money", "number", "date")
Literal_ = str | int | float | bool


def role_in(principal: str) -> str | None:
    """The role of a `role_in(carteira, role)` principal; None for another principal."""
    match = _ROLE_IN.match(principal)
    return match.group(1) if match else None


class Parameter(_Shape):
    """A value a tenant administrator may change per project; the policy reads `param.<name>`."""

    range: Literal["money", "number", "text"]
    default: Literal_
    description: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _default_fits(self) -> Parameter:
        if parameter_value(self, self.default) is None:
            raise ValueError(f"default does not fit {self.range}")
        return self


def parameter_value(parameter: Parameter, value: Any) -> Any:
    """The value as the parameter's range holds it, or None when it does not fit."""
    if parameter.range == "text":
        return value if isinstance(value, str) and 0 < len(value) <= 200 else None
    if isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    if not number.is_finite() or (parameter.range == "money" and number != number.quantize(Decimal("0.01"))):
        return None
    return str(number.quantize(Decimal("0.01"))) if parameter.range == "money" else float(number)


class Condition(_Shape):
    """One fact about the object or the principal. An attribute takes exactly one comparison."""

    attribute: Key | None = None
    eq: Literal_ | None = None
    gt: Literal_ | None = None
    lt: Literal_ | None = None
    in_: list[Literal_] | None = Field(default=None, alias="in", min_length=1, max_length=50)
    state: Key | None = None
    principal: str | None = None

    @model_validator(mode="after")
    def _one_fact(self) -> Condition:
        facts = [self.attribute is not None, self.state is not None, self.principal is not None]
        if sum(facts) != 1:
            raise ValueError("a condition names one of attribute, state or principal")
        compared = [op for op in ("eq", "gt", "lt", "in_") if getattr(self, op) is not None]
        if (self.attribute is not None) != (len(compared) == 1) or len(compared) > 1:
            raise ValueError("an attribute takes exactly one of eq, gt, lt, in; nothing else takes one")
        if self.principal is not None and self.principal not in PRINCIPALS and role_in(self.principal) is None:
            raise ValueError(f"unknown principal {self.principal!r}")
        return self

    @property
    def operator(self) -> str | None:
        return next((op.rstrip("_") for op in ("eq", "gt", "lt", "in_") if getattr(self, op) is not None), None)

    @property
    def operand(self) -> Any:
        return next((getattr(self, op) for op in ("eq", "gt", "lt", "in_") if getattr(self, op) is not None), None)


class On(_Shape):
    """What a policy guards: a call of a capability (`action`, with the type and target state of a parametrized
    one), or the approval task of a call (`task_approves`)."""

    action: Capability | None = None
    type: Key | None = None
    to_state: Key | None = None
    task_approves: Capability | None = None

    @model_validator(mode="after")
    def _one_target(self) -> On:
        if (self.action is None) == (self.task_approves is None):
            raise ValueError("on names one of action or task_approves")
        if self.to_state is not None and self.type is None:
            raise ValueError("to_state needs the type")
        return self


class Requires(_Shape):
    approvals: int = Field(ge=1, le=5)
    separate_from: list[Literal["creator"]] = Field(default_factory=list)


class Policy(_Shape):
    id: Key
    forbids: Literal["decide"] | None = None
    requires: Requires | None = None
    on: On
    when: Condition | None = None
    unless: Condition | None = None

    @model_validator(mode="after")
    def _one_effect(self) -> Policy:
        if (self.forbids is None) == (self.requires is None):
            raise ValueError("a policy forbids or requires, one of them")
        if self.forbids and self.on.task_approves is None:
            raise ValueError("forbids: decide guards a task: on task_approves")
        if self.requires and self.on.action is None:
            raise ValueError("requires guards a call: on action")
        if self.requires and self.unless is not None:
            raise ValueError("requires takes when, not unless")
        return self

    def conditions(self) -> list[Condition]:
        return [c for c in (self.when, self.unless) if c is not None]


class Policies(_Shape):
    parameters: dict[Key, Parameter] = Field(default_factory=dict)
    policies: list[Policy] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_ids(self) -> Policies:
        ids = [policy.id for policy in self.policies]
        if len(ids) != len(set(ids)):
            raise ValueError("policy ids repeat")
        return self


NONE = Policies()


class _Loader(yaml.SafeLoader):
    """YAML 1.2 booleans: only `true` and `false`. YAML 1.1 would read the key `on` as a boolean."""


_Loader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:bool"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf"))


def _operand_problems(policy: Policy, condition: Condition, parameters: dict[str, Parameter]) -> list[str]:
    values = condition.operand if isinstance(condition.operand, list) else [condition.operand]
    used = [v[len("param."):] for v in values if isinstance(v, str) and v.startswith("param.")]
    return [f"{policy.id}: parameter {name!r} is not declared" for name in used if name not in parameters]


def _condition_problems(policy: Policy, condition: Condition, ontology: Ontology,
                        parameters: dict[str, Parameter]) -> list[str]:
    spec = ontology.types.get(policy.on.type) if policy.on.type else None
    if condition.principal == "creator" and spec is None:
        return [f"{policy.id}: creator needs the type the policy acts on"]
    if condition.state is not None:
        if spec is None or condition.state not in spec.states:
            return [f"{policy.id}: state {condition.state!r} is not a state of {policy.on.type}"]
    if condition.attribute is None:
        return []
    attribute = spec.attributes.get(condition.attribute) if spec else None
    if attribute is None:
        return [f"{policy.id}: {policy.on.type} has no attribute {condition.attribute!r}"]
    if condition.operator in ("gt", "lt") and attribute.range not in _ORDERED:
        return [f"{policy.id}: {condition.attribute} is not ordered: compare it with eq or in"]
    return _operand_problems(policy, condition, parameters)


def check(policies: Policies, ontology: Ontology, capabilities: Iterable[str]) -> list[str]:
    """What the policies name that the template or the catalog does not have."""
    known = set(capabilities)
    problems = []
    for policy in policies.policies:
        capability = policy.on.action or policy.on.task_approves
        if capability not in known:
            problems.append(f"{policy.id}: unknown action {capability!r}")
        spec = ontology.types.get(policy.on.type) if policy.on.type else None
        if policy.on.type and spec is None:
            problems.append(f"{policy.id}: {policy.on.type!r} is not a declared type")
        elif policy.on.to_state and policy.on.to_state not in spec.states:
            problems.append(f"{policy.id}: {policy.on.type} has no state {policy.on.to_state!r}")
        for condition in policy.conditions():
            problems += _condition_problems(policy, condition, ontology, policies.parameters)
    return problems


def parse_policies(text: str, ontology: Ontology = EMPTY, capabilities: Iterable[str] = ()) -> Policies:
    """The policies in a YAML text, checked against the template's types and the catalog, or `OntologyError`."""
    try:
        data = yaml.load(text, Loader=_Loader)  # noqa: S506 - a safe loader with YAML 1.2 booleans
    except yaml.YAMLError:
        raise OntologyError(["not YAML"]) from None
    try:
        policies = Policies.model_validate(data or {})
    except ValidationError as exc:
        raise OntologyError([f"{'.'.join(str(part) for part in error['loc']) or 'policies'}: {error['msg']}"
                             for error in exc.errors()]) from None
    problems = check(policies, ontology, capabilities)
    if problems:
        raise OntologyError(problems)
    return policies
