"""The template builder's one way through (roadmap BM, §6): the offices' pipeline (`pipeline.py`) for a platform
operator instead of a member's roles. In order, and no tool can skip a step because it does none of them:

who (person and tenant from the token, never from an argument), may they (the platform operator role, read again on
every call, so a person who loses it loses the builder at their next call), how often (a bucket per operator), what
(the spec's model), run (the handler, in a savepoint), answer (one envelope for refusals, with the draft's problems
when it has them and a next step), record (`builder.tool_called` or `builder.tool_refused` in the platform's trail,
with the assistant's client).
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.orm import Session

from .. import error_codes
from ..config import get_settings
from ..core.access import Principal
from ..core.crypto.tokens import content_digest
from ..core.database import tenant_transaction
from ..services import assistant, platform_console
from ..services.oauth_server import Sessions, is_operator
from ..services.rate_limit import check_rate_limit
from ..services.template_store import TemplateRefused
from .builder_tools import TOOLS
from .pipeline import Outcome
from .tool_spec import ToolRefusal, ToolSpec

logger = logging.getLogger(__name__)
_BUCKETS: dict = {}

SPECS: dict[str, ToolSpec] = {spec.name: spec for spec in TOOLS}

#: A template refusal as the assistant reads it: status, reason code, message, next step.
_TEMPLATE_REFUSALS = {
    "invalid": ("invalid", error_codes.VALIDATION_FAILED, "Check the key, the name and the office.", None),
    "conflict": ("invalid", error_codes.CONFLICT, "That conflicts with what is stored.",
                 "A key in use, a template with a draft already, or a version that is not a draft."),
    "not_found": ("not_found", error_codes.NOT_FOUND, "Not found.", "List the templates (list_templates)."),
    "problems": ("invalid", error_codes.TEMPLATE_INVALID, "The file was refused.", "Fix the problems listed and save again."),
    "stale": ("invalid", error_codes.TEMPLATE_DRAFT_STALE, "The draft changed since you read it.",
              "Read the draft again (read_draft), apply your change to the current file and save with its revision."),
}


def operator_of(db: Session, tenant_id: int, user_id: int) -> Principal | None:
    """The person a token acts for, while they still hold the platform operator role; None otherwise."""
    principal = assistant.principal_of(db, user_id, tenant_id)
    return principal if principal is not None and is_operator(db, user_id) else None


def _refusal(status: str, reason_code: str, message: str, next_step: str | None = None,
             problems: list[dict[str, Any]] | None = None) -> Outcome:
    envelope: dict[str, Any] = {"status": status, "reason_code": reason_code, "message": message}
    if next_step:
        envelope["next_step"] = next_step
    if problems:
        envelope["problems"] = problems
    return Outcome(status, envelope, reason_code)


def _run(db: Session, operator: Principal, spec: ToolSpec, arguments: dict[str, Any]) -> Outcome:
    try:
        check_rate_limit(_BUCKETS, operator.user_id, max_requests=get_settings().mcp_calls_per_minute, window_seconds=60)
    except HTTPException:
        return _refusal("denied", error_codes.RATE_LIMITED, "Too many calls.", "Wait a minute and go on.")
    try:
        args = spec.model.model_validate(arguments)
    except ValidationError as invalid:
        fields = sorted({".".join(str(p) for p in error["loc"]) or "arguments" for error in invalid.errors()})
        return _refusal("invalid", error_codes.VALIDATION_FAILED, f"Invalid arguments: {', '.join(fields)}.",
                        "Check the tool's input schema.")
    try:
        with db.begin_nested():
            return Outcome("ok", spec.handler(db, operator, args, datetime.now(timezone.utc)))
    except TemplateRefused as refused:
        status, code, message, next_step = _TEMPLATE_REFUSALS[refused.reason]
        return _refusal(status, code, message, next_step, refused.problems)
    except ToolRefusal as refused:
        return _refusal(refused.status, refused.reason_code, refused.message, refused.next_step)
    except Exception:
        logger.exception("builder tool %s failed", spec.name)
        return _refusal("invalid", error_codes.INTERNAL_ERROR, "The tool could not answer now.", "Try again later.")


def _trail(arguments: dict[str, Any], outcome: Outcome) -> dict[str, Any]:
    """What a call touched, beside who made it: the template, version, file and the revision a save produced."""
    touched = {name: arguments[name] for name in ("key", "version", "path", "flow") if isinstance(arguments.get(name), str)}
    if not outcome.error and isinstance(outcome.payload, dict) and isinstance(outcome.payload.get("revision"), int):
        touched["revision"] = outcome.payload["revision"]
    return touched


def call(sessions: Sessions, tenant_id: int, user_id: int, client_id: str, name: str,
         arguments: dict[str, Any]) -> Outcome | None:
    """One call, recorded. None when the tool does not exist or the person is no longer an operator, which answers
    as an unknown tool."""
    started = time.perf_counter()
    with tenant_transaction(sessions, tenant_id) as db:
        operator = operator_of(db, tenant_id, user_id)
        spec = SPECS.get(name)
        if operator is None or spec is None:
            platform_console.record(db, "builder.tool_refused", user_id, None,
                                    {"tool": name[:100], "client_id": client_id})
            return None
        outcome = _run(db, operator, spec, arguments)
        platform_console.record(db, "builder.tool_called", user_id, None, {
            "tool": spec.name, "version": spec.version, "client_id": client_id,
            "args_sha256": content_digest(arguments), "status": outcome.status, "reason_code": outcome.reason_code,
            "latency_ms": round((time.perf_counter() - started) * 1000), **_trail(arguments, outcome)})
        return outcome


def listed(sessions: Sessions, tenant_id: int, user_id: int) -> list[ToolSpec]:
    with tenant_transaction(sessions, tenant_id) as db:
        return list(SPECS.values()) if operator_of(db, tenant_id, user_id) is not None else []


def may_read(sessions: Sessions, tenant_id: int, user_id: int) -> bool:
    """Whether the guide, as a resource, may be read: the same check as a tool."""
    with tenant_transaction(sessions, tenant_id) as db:
        return operator_of(db, tenant_id, user_id) is not None
