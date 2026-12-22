"""A template's case plan: `templates/<directory>/plan.yaml` (roadmap ON5), CMMN's sentries and milestones without the
notation.

- A **trigger** starts a flow on a case `on` an office event (`verb` and `object`, narrowed by the declared `type` for
  an object), or on an object entering a `state` (`type` and `state`). It fires at most once per case unless
  `repeat: true`. The started flow takes what the trigger gives it: `case` (`ref<case>`), `entry` (`ref<entry>`, for an
  event about an entry) and `object` (`ref<type>`, for an object's trigger).
- The trigger `on: {verb: received, object: entry}` is the project's intake: it starts the flow for each new entry,
  before any case. `intake_flow` in `template.yaml` is its shorthand.
- A **milestone** is a named condition on the case, computed when read: an object of a type in a state, or an
  effect of a capability done in one of the case's runs. `closes_when` names the milestone that closes the case.
"""

from __future__ import annotations

from typing import Annotated, Mapping

import yaml
from pydantic import Field, StringConstraints, ValidationError, model_validator

from ..flows.definition import FlowDefinition
from .declaration import Key, Ontology, OntologyError, _Shape
from .policies import _Loader

Capability = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$", max_length=127)]
#: The intake trigger's event.
INTAKE = ("received", "entry")


class TriggerOn(_Shape):
    verb: Key | None = None
    object: Key | None = None
    type: Key | None = None
    state: Key | None = None

    @model_validator(mode="after")
    def _one_kind(self) -> TriggerOn:
        event = self.verb is not None or self.object is not None
        if event and (self.verb is None or self.object is None):
            raise ValueError("an event's trigger names its verb and object")
        if not event and (self.type is None or self.state is None):
            raise ValueError("a trigger names an event (verb, object) or an object entering a state (type, state)")
        if event and self.state is not None:
            raise ValueError("an event's trigger takes no state")
        return self

    @property
    def is_intake(self) -> bool:
        return (self.verb, self.object) == INTAKE


class Trigger(_Shape):
    id: Key
    on: TriggerOn
    start: Key
    repeat: bool = False

    def gives(self) -> dict[str, str]:
        """The inputs the trigger gives the flow it starts, by name and type."""
        given = {} if self.on.is_intake else {"case": "ref<case>"}
        if self.on.object == "entry":
            given["entry"] = "ref<entry>"
        if self.on.type is not None:
            given["object"] = f"ref<{self.on.type}>"
        return given


class Milestone(_Shape):
    type: Key | None = None
    state: Key | None = None
    effect: Capability | None = None

    @model_validator(mode="after")
    def _one_condition(self) -> Milestone:
        if (self.effect is None) == (self.type is None or self.state is None) or (self.effect and self.type):
            raise ValueError("a milestone is an object's state (type, state) or an effect done (effect)")
        return self


class Plan(_Shape):
    triggers: list[Trigger] = Field(default_factory=list)
    milestones: dict[Key, Milestone] = Field(default_factory=dict)
    closes_when: Key | None = None

    @property
    def intake(self) -> Trigger | None:
        return next((trigger for trigger in self.triggers if trigger.on.is_intake), None)


def _trigger_problems(trigger: Trigger, flows: Mapping[str, FlowDefinition], ontology: Ontology) -> list[str]:
    spec = ontology.types.get(trigger.on.type) if trigger.on.type else None
    if trigger.on.type and spec is None:
        return [f"{trigger.id}: {trigger.on.type!r} is not a declared type"]
    if trigger.on.state and trigger.on.state not in spec.states:
        return [f"{trigger.id}: {trigger.on.type} has no state {trigger.on.state!r}"]
    flow = flows.get(trigger.start)
    if flow is None:
        return [f"{trigger.id}: starts {trigger.start!r}, which the template does not publish"]
    given = trigger.gives()
    return [f"{trigger.id}: {trigger.start} takes {name} ({kind}), which the trigger does not give"
            for name, kind in flow.inputs.items() if given.get(name) != kind]


def check(plan: Plan, flows: Mapping[str, FlowDefinition], ontology: Ontology) -> list[str]:
    """What the plan names that the template does not have, or gives a flow less than it takes."""
    problems = [p for trigger in plan.triggers for p in _trigger_problems(trigger, flows, ontology)]
    if sum(trigger.on.is_intake for trigger in plan.triggers) > 1:
        problems.append("the plan has more than one intake trigger")
    for key, milestone in plan.milestones.items():
        spec = ontology.types.get(milestone.type) if milestone.type else None
        if milestone.type and (spec is None or milestone.state not in spec.states):
            problems.append(f"milestone {key}: {milestone.type} has no state {milestone.state!r}")
    if plan.closes_when is not None and plan.closes_when not in plan.milestones:
        problems.append(f"closes_when names {plan.closes_when!r}, which is not a milestone")
    return problems


def parse_plan(text: str, flows: Mapping[str, FlowDefinition], ontology: Ontology,
               intake_flow: str | None = None) -> Plan:
    """The plan in a YAML text (empty for None), checked against the template's flows and types, or `OntologyError`.
    `intake_flow` (the shorthand of `template.yaml`) adds the intake trigger when the plan has none."""
    try:
        data = yaml.load(text or "", Loader=_Loader) or {}  # noqa: S506 - safe, with YAML 1.2 booleans (`on`)
    except yaml.YAMLError:
        raise OntologyError(["not YAML"]) from None
    try:
        plan = Plan.model_validate(data)
    except ValidationError as exc:
        raise OntologyError([f"{'.'.join(str(part) for part in error['loc']) or 'plan'}: {error['msg']}"
                             for error in exc.errors()]) from None
    if plan.intake is None and intake_flow:
        intake = Trigger(id="intake", on=TriggerOn(verb=INTAKE[0], object=INTAKE[1]), start=intake_flow, repeat=True)
        plan = plan.model_copy(update={"triggers": [intake, *plan.triggers]})
    problems = check(plan, flows, ontology)
    if problems:
        raise OntologyError(problems)
    return plan
