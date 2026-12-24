"""A flow definition: the typed form of a flow's YAML file (project document, "Da edição à execução de um fluxo").

The models check the shape of one definition. Rules that need the whole graph, the catalog of capabilities or the
tenant's connections (an unreachable node, a loop without limit, an effect without approval) are publication rules,
in `flows.validator`. `flow_definition.schema.json`, beside this file, is the published JSON Schema of these models,
kept in step by `scripts/export_flow_schema.py` and checked by a test.

Values pass between nodes as references: `inputs.<name>` for an input of the run, `<node>.<output>` for an output
of a node. A run's state holds references and short values only, never document content.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated, Literal, Union

import yaml
from pydantic import (BaseModel, ConfigDict, Field, PositiveInt, StrictFloat, StrictInt, StrictStr, StringConstraints,
                      ValidationError, model_serializer, model_validator)

#: A node, input, output, role or outcome name. No double underscore: inlined subflow nodes use it as separator.
Key = Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)]
#: `inputs.<name>` or `<node>.<output>`.
Ref = Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*\.[a-z](?:_?[a-z0-9])*$", max_length=127)]
#: The types a value can have (roadmap ON2): the scalars, `money` (a decimal string), `ref<type>` (the id of a record of
#: a kernel or declared type, `ontology/`), and `external` (a pointer the ontology does not type: content outside
#: Andar 42, such as a Drive folder, or a platform record that is not a kernel type). `reference`, the untyped
#: reference of the versions published before ON2, is still read so those versions run to their end; publication
#: refuses it (rule `unknown_type`).
SCALAR_TYPES = ("text", "number", "date", "flag", "choice", "money", "external")
LEGACY_REFERENCE = "reference"
ValueType = Annotated[str, StringConstraints(
    pattern=r"^(text|number|date|flag|choice|money|external|reference|ref<[a-z](?:_?[a-z0-9])*>)$", max_length=70)]


def ref_type(value_type: str) -> str | None:
    """The type a `ref<type>` points to; None for any other value type."""
    return value_type[4:-1] if value_type.startswith("ref<") else None
Scalar = Union[str, int, bool]

#: The outcomes of a connector call (project document, "Catálogo mínimo de componentes": receipt, refusal or
#: uncertain effect).
CONNECTOR_OUTCOMES = ("ok", "unknown", "denied")


class _Shape(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _Step(_Shape):
    """What every node but a conclusion has: a title, and an optional limit on how often a run passes through it."""

    title: str = Field(default="", max_length=200)
    #: A note about the node, kept by the definition and shown on the editor's canvas (decision D-WB4).
    note: str = Field(default="", max_length=500)
    max_visits: PositiveInt | None = None
    on_limit: Key | None = None

    @model_validator(mode="after")
    def _limit_has_a_way_out(self) -> _Step:
        if (self.max_visits is None) != (self.on_limit is None):
            raise ValueError("max_visits and on_limit go together")
        return self


#: The comparisons a test of a decision makes (roadmap MS1). `equals` and `in` compare with literals; `above` and
#: `below` order numbers, money and dates; `present` asks whether the value was set at all (an extracted field found).
OPERATORS = ("equals", "in", "above", "below", "present")


class Comparison(_Shape):
    """One comparison of the referenced value: exactly one operator."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True, serialize_by_alias=True)

    ref: Ref | None = None
    equals: Scalar | None = None
    in_: list[Scalar] | None = Field(default=None, alias="in", min_length=1, max_length=50)
    above: Union[StrictInt, StrictFloat, StrictStr] | None = None
    below: Union[StrictInt, StrictFloat, StrictStr] | None = None
    present: bool | None = None

    @property
    def operator(self) -> str | None:
        return next((op for op in OPERATORS if self.operand_of(op) is not None), None)

    @property
    def operand(self) -> object:
        return self.operand_of(self.operator) if self.operator else None

    def operand_of(self, operator: str) -> object:
        return getattr(self, "in_" if operator == "in" else operator)

    @model_validator(mode="after")
    def _one_operator(self) -> Comparison:
        compared = sum(self.operand_of(op) is not None for op in OPERATORS)
        if type(self) is Comparison and (self.ref is None or compared != 1):
            raise ValueError("a test names a ref and exactly one of equals, in, above, below, present")
        return self

    @model_serializer(mode="wrap")
    def _without_unused(self, handler):
        """The operators not used are left out, so a condition published before MS1 dumps as it did (its digest)."""
        return {key: value for key, value in handler(self).items() if value is not None}


class Condition(Comparison):
    """`when` the test holds, go to `then`. The test is the condition's own `ref` and operator, or `all` of several
    tests (each with its ref and operator)."""

    all: list[Comparison] | None = Field(default=None, min_length=2, max_length=10)
    then: Key

    @model_validator(mode="after")
    def _a_test(self) -> Condition:
        compared = sum(self.operand_of(op) is not None for op in OPERATORS)
        if self.all is None and (self.ref is None or compared != 1):
            raise ValueError("a condition names a ref and exactly one of equals, in, above, below, present, or all")
        if self.all is not None and (self.ref is not None or compared):
            raise ValueError("a condition with all names no ref and no operator of its own")
        return self

    @property
    def tests(self) -> list[Comparison]:
        """The comparisons that must all hold."""
        return list(self.all) if self.all is not None else [self]


#: How much of a task a person sees (roadmap MS4): `always` (every time), `on_doubt` (only when the rule cannot
#: decide: the model step before it had a doubt, or a condition does not hold), `never` (the rule decides both ways).
LEVELS = ("always", "on_doubt", "never")
Level = Literal["always", "on_doubt", "never"]


class Automation(_Shape):
    """When a rule decides a task instead of a person. The rule takes `decision` when the model step named in `after`
    ended without a doubt and every comparison of `when` holds (an operand may be `param.<name>`, a parameter of the
    template's policies the tenant sets). Otherwise a person decides, or, at the level `never`, the rule takes
    `doubt_decision`. `level` is the author's choice; `levels` the ones the tenant may choose instead (none: only
    `level`)."""

    level: Level = "always"
    levels: list[Level] = Field(default_factory=list)
    decision: Key
    doubt_decision: Key | None = None
    after: Key | None = None
    when: list[Comparison] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _consistent(self) -> Automation:
        if self.levels and self.level not in self.levels:
            raise ValueError("the level must be one of the levels the tenant may choose")
        if "never" in self.allowed and self.doubt_decision is None:
            raise ValueError("the level never needs a doubt_decision")
        if self.after is None and not self.when:
            raise ValueError("a rule reads a model step (after) or a condition (when)")
        return self

    @property
    def allowed(self) -> list[str]:
        """The levels the task may run at: the tenant's choices, or the author's level alone."""
        return list(self.levels or [self.level])


class HumanTask(_Step):
    """A task for a person holding `role`, answered with one of `decisions`. `bind` lists the values the decision
    approves: changing any of them after the decision invalidates it. Whoever decided a task named in
    `separate_from` may not decide this one (separation between who requests and who approves). `automation` lets a
    rule decide it (roadmap MS4)."""

    type: Literal["human.task"]
    role: Key
    decisions: list[Key] = Field(min_length=1)
    routes: dict[Key, Key]
    due: timedelta
    bind: list[Ref] = Field(default_factory=list)
    separate_from: list[Key] = Field(default_factory=list)
    #: Left out of the dump when not set, so a task published before MS4 dumps as it did (its digest).
    automation: Automation | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def _one_route_per_decision(self) -> HumanTask:
        if len(set(self.decisions)) != len(self.decisions):
            raise ValueError("decisions repeat")
        if set(self.routes) != set(self.decisions):
            raise ValueError("routes must name each decision once")
        if self.due <= timedelta(0):
            raise ValueError("due must be positive")
        taken = {self.automation.decision, self.automation.doubt_decision} - {None} if self.automation else set()
        if not taken <= set(self.decisions):
            raise ValueError("the automation decides only decisions the task offers")
        return self


class Decision(_Step):
    """A rule: the first condition that holds names the next node; otherwise `otherwise`."""

    type: Literal["decision"]
    when: list[Condition] = Field(min_length=1)
    otherwise: Key | None = None


class WaitTimer(_Step):
    """Wait for `duration`, or `until` a date value of the run less `before` (roadmap ON7: an object's due date).
    `owner` is the role that answers for the wait when it runs late."""

    type: Literal["wait.timer"]
    duration: timedelta | None = None
    until: Ref | None = None
    before: timedelta = timedelta(0)
    owner: Key | None = None
    next: Key

    @model_validator(mode="after")
    def _positive(self) -> WaitTimer:
        if (self.duration is None) == (self.until is None):
            raise ValueError("a wait takes a duration or a date to wait until, one of them")
        if self.duration is not None and self.duration <= timedelta(0):
            raise ValueError("duration must be positive")
        if self.before < timedelta(0) or (self.before and self.until is None):
            raise ValueError("before is a positive margin of an until")
        return self


class ConnectorRoutes(_Shape):
    ok: Key
    unknown: Key
    denied: Key


class ConnectorCall(_Step):
    """An operation on a connected system. A protected capability needs `approval`: the human task whose
    `approved` decision authorizes it. A parametrized capability names what it acts on in `params`
    (`{type: invoice}`). A step that works with the model may name `model`, one of the model profiles of
    `template.yaml` (roadmap MS5): the installation says which of the tenant's models the profile uses."""

    type: Literal["connector.call"]
    capability: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$", max_length=127)]
    inputs: dict[Key, Ref] = Field(default_factory=dict)
    #: The parameters of a parametrized capability (roadmap ON3): the declared type, state or link it acts on.
    params: dict[Key, Key] = Field(default_factory=dict)
    approval: Key | None = None
    #: Left out of the dump when not set, so a call published before MS5 dumps as it did (its digest).
    model: Key | None = Field(default=None, exclude_if=lambda value: value is None)
    routes: ConnectorRoutes


class Subflow(_Step):
    """Another published flow, run in place. `inputs` maps the subflow's inputs to values of this flow; `routes`
    maps each of its conclusions' outcomes to the next node here. With `library`, the flow is one of a library's
    (roadmap MS6) and `version` names the library's published version, whose flow is copied into the template."""

    type: Literal["subflow"]
    flow: Key
    version: PositiveInt
    #: Left out of the dump when not set, so a subflow published before MS6 dumps as it did (its digest).
    library: Key | None = Field(default=None, exclude_if=lambda value: value is None)
    inputs: dict[Key, Ref] = Field(default_factory=dict)
    routes: dict[Key, Key] = Field(min_length=1)

    @property
    def called(self) -> str:
        """The id the catalog holds the called flow under: a library's flow is `<library>/<flow>`, which no flow of
        the template can be named."""
        return f"{self.library}/{self.flow}" if self.library else self.flow


class NativeStep(_Step):
    """A registered and tested Python function, with typed inputs and outputs (project document, "Saída para o que
    o catálogo não expressa")."""

    type: Literal["native.step"]
    function: Key
    inputs: dict[Key, Ref] = Field(default_factory=dict)
    next: Key


class Conclusion(_Shape):
    """The end of a run, with its outcome."""

    type: Literal["conclusion"]
    title: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=500)
    outcome: Key


Node = Annotated[
    Union[HumanTask, Decision, WaitTimer, ConnectorCall, Subflow, NativeStep, Conclusion],
    Field(discriminator="type"),
]


class FlowDefinition(_Shape):
    """One version of a flow."""

    id: Key
    version: PositiveInt
    title: str = Field(min_length=1, max_length=200)
    inputs: dict[Key, ValueType] = Field(default_factory=dict)
    start: Key
    nodes: dict[Key, Node] = Field(min_length=1)

    @model_validator(mode="after")
    def _start_is_a_node(self) -> FlowDefinition:
        if self.start not in self.nodes:
            raise ValueError("start must name a node")
        return self


class DefinitionError(ValueError):
    """The text is not a flow definition. `problems` says where and why, without echoing the text."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def parse_definition(text: str) -> FlowDefinition:
    """The definition in a YAML text, or `DefinitionError`."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        raise DefinitionError([f"not YAML (line {mark.line + 1})" if mark else "not YAML"]) from None
    try:
        return FlowDefinition.model_validate(data)
    except ValidationError as exc:
        problems = [f"{'.'.join(str(part) for part in error['loc']) or 'definition'}: {error['msg']}" for error in exc.errors()]
        raise DefinitionError(problems) from None


def definition_json_schema() -> dict:
    """The published JSON Schema of a flow definition."""
    schema = FlowDefinition.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    return schema
