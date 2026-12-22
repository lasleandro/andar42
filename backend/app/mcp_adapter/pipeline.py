"""One way through for every tool call (roadmap MR4 step 2). In order, and no handler can skip a step because it does
none of them:

who (person and tenant from the token, never from an argument), may they (the tool's `role_catalog` action, and the
office has not switched it off for this assistant, `mcp_tool_access`), how often
(a rate per person and tenant), what (the spec's model), run (the handler, in the tenant's transaction), answer (one
envelope for refusals, with a next step), record (`mcp.tool_called` or `mcp.tool_refused`, whatever the outcome).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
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
from ..services import assistant
from ..services.mcp_tool_access import tools_off
from ..services.audit import record_event
from ..services.oauth_server import Sessions
from ..services.rate_limit import check_rate_limit
from ..services.role_catalog import ACCESS_ACTIONS
from .tool_registry import SPECS
from .tool_spec import ToolRefusal, ToolSpec

logger = logging.getLogger(__name__)
_ROLES = {action.key: action.roles for action in ACCESS_ACTIONS}
_BUCKETS: dict = {}


@dataclass
class Outcome:
    """A call's answer: the handler's payload when `status` is ok, else the refusal's envelope."""

    status: str
    payload: Any
    reason_code: str | None = None

    @property
    def error(self) -> bool:
        return self.status != "ok"


def allowed(principal: Principal, spec: ToolSpec) -> bool:
    return bool(principal.roles & _ROLES[spec.action])


def tools_for(principal: Principal, off: frozenset[str] = frozenset()) -> list[ToolSpec]:
    """The tools a person's roles allow and the office did not switch off for the assistant, in the registry's order."""
    return [spec for spec in SPECS.values() if allowed(principal, spec) and spec.name not in off]


def _refusal(status: str, reason_code: str, message: str, next_step: str | None = None) -> Outcome:
    envelope = {"status": status, "reason_code": reason_code, "message": message}
    if next_step:
        envelope["next_step"] = next_step
    return Outcome(status, envelope, reason_code)


def _count(payload: Any) -> tuple[int | None, bool]:
    if isinstance(payload, list):
        return len(payload), False
    if isinstance(payload, dict) and "total" in payload:
        return payload["total"], bool(payload.get("truncated"))
    return None, False


def _run(db: Session, principal: Principal, spec: ToolSpec, arguments: dict[str, Any]) -> Outcome:
    try:
        check_rate_limit(_BUCKETS, (principal.tenant_id, principal.user_id),
                         max_requests=get_settings().mcp_calls_per_minute, window_seconds=60)
    except HTTPException:
        return _refusal("denied", error_codes.RATE_LIMITED, "Too many calls.", "Wait a minute and ask again.")
    try:
        args = spec.model.model_validate(arguments)
    except ValidationError as invalid:
        fields = sorted({".".join(str(p) for p in error["loc"]) or "arguments" for error in invalid.errors()})
        return _refusal("invalid", error_codes.VALIDATION_FAILED, f"Invalid arguments: {', '.join(fields)}.",
                        "Check the tool's input schema.")
    try:
        with db.begin_nested():
            return Outcome("ok", spec.handler(db, principal, args, datetime.now(timezone.utc)))
    except ToolRefusal as refused:
        return _refusal(refused.status, refused.reason_code, refused.message, refused.next_step)
    except Exception:
        logger.exception("tool %s failed", spec.name)
        return _refusal("invalid", error_codes.INTERNAL_ERROR, "The tool could not answer now.", "Try again later.")


def call(sessions: Sessions, tenant_id: int, user_id: int, client_id: str, name: str,
         arguments: dict[str, Any]) -> Outcome | None:
    """One call, recorded. None when the tool does not exist for this person, which answers as an unknown tool."""
    started = time.perf_counter()
    with tenant_transaction(sessions, tenant_id) as db:
        principal = assistant.principal_of(db, user_id, tenant_id)
        spec = SPECS.get(name)
        if principal is None or spec is None or not allowed(principal, spec) or name in tools_off(db, client_id):
            record_event(db, tenant_id=tenant_id, actor_user_id=user_id, action="mcp.tool_refused", resource_type="mcp_tool",
                         resource_id=name[:100], details={}, client_id=client_id)
            return None
        outcome = _run(db, principal, spec, arguments)
        count, truncated = _count(outcome.payload) if not outcome.error else (None, False)
        record_event(db, tenant_id=tenant_id, actor_user_id=user_id, action="mcp.tool_called", resource_type="mcp_tool",
                     resource_id=spec.name, client_id=client_id, details={
                         "version": spec.version, "args_sha256": content_digest(arguments), "status": outcome.status,
                         "reason_code": outcome.reason_code, "result_count": count, "truncated": truncated,
                         "latency_ms": round((time.perf_counter() - started) * 1000)})
        return outcome


def listed(sessions: Sessions, tenant_id: int, user_id: int, client_id: str) -> list[ToolSpec]:
    with tenant_transaction(sessions, tenant_id) as db:
        principal = assistant.principal_of(db, user_id, tenant_id)
        return [] if principal is None else tools_for(principal, tools_off(db, client_id))
