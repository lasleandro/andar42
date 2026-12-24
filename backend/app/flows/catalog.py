"""What a flow can call: connector capabilities, native functions and published flows used as subflows.

Capabilities are explicit and narrow (project document, "Capacidades explícitas"): reading a message, creating a
draft and sending one are three capabilities. A protected capability is an external effect that only an approval
authorizes. The connectors of FC4 register the real ones.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from ..ontology.declaration import EMPTY, Ontology
from ..ontology.kernel import KERNEL_TYPES
from ..ontology.policies import NONE, Policies
from .definition import FlowDefinition, ValueType


#: `Capability.connection` of the platform's own actions (entries, cases): always available, never suspended.
INTERNAL = "andar42"
WORKSPACE = "google_workspace"
#: The systems each kind of connection covers (roadmap RA0 step 1), closed, as the event verbs are: a template
#: cannot add one, and a new connector declares its own here, in code review. The platform's own records are the
#: system `andar42`.
SYSTEMS_BY_CONNECTION: Mapping[str, tuple[str, ...]] = {
    INTERNAL: ("andar42",),
    WORKSPACE: ("gmail", "drive", "sheets", "docs"),
}
#: The office's model key (`services/model_calls.py`): not a connection row, so any capability may touch it.
MODEL_SYSTEM = "model"
SYSTEMS: tuple[str, ...] = tuple(dict.fromkeys(s for kinds in SYSTEMS_BY_CONNECTION.values() for s in kinds)) + (MODEL_SYSTEM,)
ACCESS = ("read", "write")


@dataclass(frozen=True)
class Touch:
    """A system a capability works in, and whether it reads it or writes to it (roadmap RA0 step 2)."""

    system: str
    access: str = "write"


@dataclass(frozen=True)
class Signature:
    """What a node calling a capability gives and gets: its inputs (some optional) and its outputs."""

    inputs: Mapping[str, ValueType] = field(default_factory=dict)
    outputs: Mapping[str, ValueType] = field(default_factory=dict)
    optional: frozenset[str] = frozenset()
    #: The values a `choice` output can take (roadmap MS3), so a decision on it is checked against them.
    choices: Mapping[str, frozenset[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Capability:
    """An operation on a connected system. `connection` is the kind of connection the project must have. A capability
    that only `reads` changes nothing outside, so a simulation runs it for real.

    `verb` and `object` say what it does in the office's events (roadmap EV1): a generic verb and object type of
    `services/office_events.py`, never the tool's own word. Every capability the product registers declares them
    (`tests/test_office_events_writers.py`); a capability without them writes no event. `touches` says where it
    acts, for the office's actor network."""

    connection: str
    inputs: Mapping[str, ValueType] = field(default_factory=dict)
    outputs: Mapping[str, ValueType] = field(default_factory=dict)
    protected: bool = False
    reads: bool = False
    verb: str | None = None
    object: str | None = None
    #: The systems it works in (roadmap RA0): each one of its connection kind's, or the model. A capability that only
    #: `reads` writes to none.
    touches: tuple[Touch, ...] = ()
    #: Inputs a node may leave out.
    optional: frozenset[str] = frozenset()
    #: A parametrized capability (roadmap ON3): the parameters a node names (`params`), and how its signature follows
    #: from them and the template's declared types. Raises `ValueError` for parameters that name nothing.
    parameters: tuple[str, ...] = ()
    derive: Callable[[Mapping[str, Any], Ontology], Signature] | None = None

    def __post_init__(self) -> None:
        allowed = set(SYSTEMS_BY_CONNECTION.get(self.connection, ())) | {MODEL_SYSTEM}
        for touch in self.touches:
            if touch.system not in allowed or touch.access not in ACCESS:
                raise ValueError(f"a {self.connection} capability cannot {touch.access} {touch.system}")
            if self.reads and touch.access == "write":
                raise ValueError(f"a capability that only reads cannot write to {touch.system}")


@dataclass(frozen=True)
class NativeFunction:
    """A registered Python function. It is pure: a run may call it again after a crash."""

    run: Callable[[dict[str, Any]], dict[str, Any]]
    inputs: Mapping[str, ValueType] = field(default_factory=dict)
    outputs: Mapping[str, ValueType] = field(default_factory=dict)


@dataclass(frozen=True)
class Catalog:
    capabilities: Mapping[str, Capability] = field(default_factory=dict)
    functions: Mapping[str, NativeFunction] = field(default_factory=dict)
    flows: Mapping[tuple[str, int], FlowDefinition] = field(default_factory=dict)
    #: The project's template's declared types (roadmap ON2, ON3).
    ontology: Ontology = EMPTY
    #: The project's template's declared policies (roadmap ON4): publication refuses a flow that does not meet them.
    policies: Policies = NONE
    #: The roles seated at a station of the project's room: who can be given a task. None when the room is not known
    #: (no template, or one without stations), and then a policy's approvals are not checked against it.
    seated: frozenset[str] | None = None

    @property
    def types(self) -> frozenset[str]:
        """The types a `ref<type>` may name: the kernel's, and those the template declares."""
        return frozenset(KERNEL_TYPES) | frozenset(self.ontology.types)

    def flow(self, flow_id: str, version: int) -> FlowDefinition | None:
        return self.flows.get((flow_id, version))

    def signature(self, capability_key: str, params: Mapping[str, Any]) -> Signature | None:
        """The signature of a call: the capability's own, or the one its parameters derive. None when the capability
        does not exist; `ValueError` when its parameters are missing or name nothing."""
        capability = self.capabilities.get(capability_key)
        if capability is None:
            return None
        if capability.derive is None:
            if params:
                raise ValueError(f"{capability_key} takes no parameters")
            return Signature(capability.inputs, capability.outputs, capability.optional)
        missing = sorted(set(capability.parameters) - set(params))
        extra = sorted(set(params) - set(capability.parameters))
        if missing or extra:
            raise ValueError(f"{capability_key} takes the parameters {list(capability.parameters)}")
        return capability.derive(params, self.ontology)
