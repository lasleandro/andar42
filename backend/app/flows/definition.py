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
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, ValidationError, model_validator

#: A node, input, output, role or outcome name. No double underscore: inlined subflow nodes use it as separator.
Key = Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*$", max_length=63)]
#: `inputs.<name>` or `<node>.<output>`.
Ref = Annotated[str, StringConstraints(pattern=r"^[a-z](?:_?[a-z0-9])*\.[a-z](?:_?[a-z0-9])*$", max_length=127)]
#: The types a value can have. A value of type `reference` points at content kept elsewhere (a document, a message).
ValueType = Literal["text", "number", "date", "flag", "reference", "choice"]
Scalar = Union[str, int, bool]

#: The outcomes of a connector call (project document, "Catálogo mínimo de componentes": receipt, refusal or
#: uncertain effect).
CONNECTOR_OUTCOMES = ("ok", "unknown", "denied")


class _Shape(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _Step(_Shape):
    """What every node but a conclusion has: a title, and an optional limit on how often a run passes through it."""

    title: str = Field(default="", max_length=200)
    max_visits: PositiveInt | None = None
    on_limit: Key | None = None

    @model_validator(mode="after")
    def _limit_has_a_way_out(self) -> _Step:
        if (self.max_visits is None) != (self.on_limit is None):
            raise ValueError("max_visits and on_limit go together")
        return self


class HumanTask(_Step):
    """A task for a person holding `role`, answered with one of `decisions`. `bind` lists the values the decision
    approves: changing any of them after the decision invalidates it. Whoever decided a task named in
    `separate_from` may not decide this one (separation between who requests and who approves)."""

    type: Literal["human.task"]
    role: Key
    decisions: list[Key] = Field(min_length=1)
    routes: dict[Key, Key]
    due: timedelta
    bind: list[Ref] = Field(default_factory=list)
    separate_from: list[Key] = Field(default_factory=list)

    @model_validator(mode="after")
    def _one_route_per_decision(self) -> HumanTask:
        if len(set(self.decisions)) != len(self.decisions):
            raise ValueError("decisions repeat")
        if set(self.routes) != set(self.decisions):
            raise ValueError("routes must name each decision once")
        if self.due <= timedelta(0):
            raise ValueError("due must be positive")
        return self


class Condition(_Shape):
    """`when` the referenced value `equals` the given one, go to `then`."""

    ref: Ref
    equals: Scalar
    then: Key


class Decision(_Step):
    """A rule: the first condition that holds names the next node; otherwise `otherwise`."""

    type: Literal["decision"]
    when: list[Condition] = Field(min_length=1)
    otherwise: Key | None = None


class WaitTimer(_Step):
    """Wait for `duration`. `owner` is the role that answers for the wait when it runs late."""

    type: Literal["wait.timer"]
    duration: timedelta
    owner: Key | None = None
    next: Key

    @model_validator(mode="after")
    def _positive(self) -> WaitTimer:
        if self.duration <= timedelta(0):
            raise ValueError("duration must be positive")
        return self


class ConnectorRoutes(_Shape):
    ok: Key
    unknown: Key
    denied: Key


class ConnectorCall(_Step):
    """An operation on a connected system. A protected capability needs `approval`: the human task whose
    `approved` decision authorizes it."""

    type: Literal["connector.call"]
    capability: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$", max_length=127)]
    inputs: dict[Key, Ref] = Field(default_factory=dict)
    approval: Key | None = None
    routes: ConnectorRoutes


class Subflow(_Step):
    """Another published flow, run in place. `inputs` maps the subflow's inputs to values of this flow; `routes`
    maps each of its conclusions' outcomes to the next node here."""

    type: Literal["subflow"]
    flow: Key
    version: PositiveInt
    inputs: dict[Key, Ref] = Field(default_factory=dict)
    routes: dict[Key, Key] = Field(min_length=1)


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
