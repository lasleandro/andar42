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


@dataclass(frozen=True)
class Capability:
    """An operation on a connected system. `connection` is the kind of connection the project must have. A capability
    that only `reads` changes nothing outside, so a simulation runs it for real."""

    connection: str
    inputs: Mapping[str, ValueType] = field(default_factory=dict)
    outputs: Mapping[str, ValueType] = field(default_factory=dict)
    protected: bool = False
    reads: bool = False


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
