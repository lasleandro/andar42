"""The model provider contract (roadmap FC5 step 1), in the shape of Kirya Core's `common/llm_provider.py`.

One protocol, one implementation (Gemini, `connectors/gemini.py`). A failure is a `ModelError` with a safe category,
never the provider's raw message, which can carry request fragments. The categories tell apart what a person can fix
(the key, the quota) from what passes (the provider down) and from what the content caused.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

ModelErrorCategory = Literal[
    "not_configured",          # the tenant has no key: no fallback key exists
    "authentication_failed",   # the key is invalid, revoked or lacks permission
    "quota_exhausted",         # the key's quota or rate limit
    "content_blocked",         # the provider refused the content (safety)
    "output_limit",            # the answer was cut, or the input is too long
    "output_invalid",          # the answer is not what was asked (not JSON, not the schema)
    "provider_unavailable",    # timeouts, network, 5xx
    "unknown_provider_error",
]


class ModelError(Exception):
    def __init__(self, category: ModelErrorCategory, status_code: int | None = None):
        super().__init__(f"model call failed: {category}")
        self.category = category
        self.status_code = status_code


@dataclass(frozen=True)
class Attachment:
    """A document given to the model with the prompt, as bytes."""

    mime_type: str
    data: bytes


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class Request:
    prompt: str
    system: str = ""
    attachments: tuple[Attachment, ...] = ()
    #: A JSON Schema the answer must follow; None for free text.
    json_schema: dict | None = None
    temperature: float = 0.1
    max_tokens: int = 2048


class ModelProvider(Protocol):
    @property
    def model_id(self) -> str: ...

    def complete(self, request: Request) -> Completion:
        """One completion. Raises `ModelError`."""
        ...

    def check(self) -> None:
        """Whether the key may use the model, without spending tokens. Raises `ModelError`."""
        ...
