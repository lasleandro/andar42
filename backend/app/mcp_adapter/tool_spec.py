"""A tool of the assistant, as one value (roadmap MR4 step 1): everything the server needs, so `server.py` names none.

A family of tools is one module under `tools/` exporting `TOOLS` (a tuple of `ToolSpec`) and `INSTRUCTIONS` (a line or
two for the assistant). `tool_registry.py` lists the families. A handler holds only the tool's logic: who calls, may
they, how often, the arguments' validation and the trail are the pipeline's (`pipeline.py`), so no handler can skip
them.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal

Status = Literal["ok", "invalid", "not_found", "denied"]


@dataclass(frozen=True)
class ToolSpec:
    """`action` is the `role_catalog.ACCESS_ACTIONS` key whose roles may call it (the builder's tools name
    `platform_operator`: the role is the person's, not a grant in a tenant). `model` validates the arguments
    (`extra="forbid"`, every field bounded). `handler(db, principal, args, now)` answers a dict or a list.
    `destructive` marks a write that replaces or removes what was there."""

    name: str
    version: str
    description: str
    action: str
    model: type[BaseModel]
    handler: Callable[[Session, Principal, Any, datetime], Any]
    read_only: bool = True
    destructive: bool = False


class ToolRefusal(Exception):
    """A handler's answer that is not a result: `status` and `reason_code` (from `error_codes`), with what to try."""

    def __init__(self, status: Status, reason_code: str, message: str, next_step: str | None = None):
        super().__init__(message)
        self.status, self.reason_code, self.message, self.next_step = status, reason_code, message, next_step


def not_found(what: str) -> ToolRefusal:
    """Hidden and missing answer alike: the assistant cannot tell them apart."""
    return ToolRefusal("not_found", error_codes.NOT_FOUND, f"{what} not found.",
                       "It may not exist, or be outside what you can see.")
