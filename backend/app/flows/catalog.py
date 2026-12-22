"""What a flow can call: connector capabilities, native functions and published flows used as subflows.

Capabilities are explicit and narrow (project document, "Capacidades explícitas"): reading a message, creating a
draft and sending one are three capabilities. A protected capability is an external effect that only an approval
authorizes. The connectors of FC4 register the real ones.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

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

    def flow(self, flow_id: str, version: int) -> FlowDefinition | None:
        return self.flows.get((flow_id, version))
