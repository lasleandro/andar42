"""The contract a connector offers for an external effect: fingerprint, execute, look up.

An effect is approved on a fingerprint of the exact content (body, recipients, attachments) and executed only while the
fingerprint is still the same. Before the call an intent is written with an idempotency key; after it, a receipt. A
call that ends without an answer (a timeout) is "unknown", never retried: a run that finds an intent without a receipt
asks the provider by the key, and if the provider cannot say, a person reconciles it (project document, "O que fazer
quando o envio é incerto"). Pattern of Kirya Agency's approvals and action receipts, without personas or mandates.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from ..core.crypto.tokens import content_digest


@dataclass(frozen=True)
class CallResult:
    """What the provider answered. `reference` identifies the effect at the provider (a message id)."""

    outcome: Literal["ok", "denied"]
    outputs: dict[str, Any] = field(default_factory=dict)
    reference: str | None = None


class EffectUncertain(Exception):
    """The call ended without an answer: the effect may or may not have happened."""


class LookupUnsupported(Exception):
    """The provider cannot say whether an effect with this key happened."""


class ConnectionSuspended(Exception):
    """The connection a capability needs is not usable now (refused scopes, paused). Nothing was called; the run
    waits until the connection is usable again."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


class Connector(Protocol):
    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        """A digest of the exact content the inputs point at, as the provider holds it now."""

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        """Do the effect once. Raises `EffectUncertain` when the outcome is not known."""

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        """The effect done with this key, or None when the provider has no record of it. Raises `LookupUnsupported`."""


class RecordingConnector:
    """The connector of a simulated run (FC3 step 8): it calls nothing. Its fingerprint is the digest of the inputs, so
    an approval in a simulation binds what the run would send; executing returns placeholder references for the
    capability's outputs. The effect row is the record of what the run would have done."""

    def __init__(self, outputs: Mapping[str, str]):
        self.outputs = outputs

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def _result(self, key: str) -> CallResult:
        return CallResult("ok", {name: f"simulated:{key}:{name}" for name in self.outputs}, reference=f"simulated:{key}")

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        return self._result(key)

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return self._result(key)
