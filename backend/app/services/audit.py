"""The audit trail: conventions and the one function that writes an event.

Every state-changing operation writes exactly one event, in the same transaction as the change it records, so the
two commit or roll back together. Events carry no secret and are never updated or deleted. The vocabulary (actions
and resource types) is closed: a reader can offer filters only if the writers agree on one. Pattern and forbidden
keys ported from Kirya Core's `audit_conventions.py`; the vocabulary is this product's.
"""

from __future__ import annotations

import re
from typing import Any, Final

from sqlalchemy.orm import Session

from ..models import AuditEvent

#: `family.verb`, lower snake case, past tense for completed effects.
ACTION_PATTERN: Final = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")

#: Families of actions. A new family is a code review decision.
AUDIT_FAMILIES: Final[frozenset[str]] = frozenset({
    "auth", "tenant", "membership", "invitation", "access_grant", "project", "carteira", "secret", "flow", "task",
    "connection", "case", "entry", "model", "deadline", "alert", "draft", "oauth", "mcp", "user", "message", "reports",
    "object", "policy",
})

#: What an event can be about.
AUDIT_RESOURCE_TYPES: Final[frozenset[str]] = frozenset({
    "session", "tenant", "user", "membership", "invitation", "access_grant", "project", "carteira", "secret_reference",
    "flow_version", "flow_run", "task", "connection", "case", "entry", "model_credential", "alert", "draft",
    "oauth_client", "mcp_tool", "message", "indicator", "object",
})

#: Keys that would carry a secret into the trail, refused at any depth of `details`.
FORBIDDEN_DETAIL_KEYS: Final[frozenset[str]] = frozenset({
    "authorization", "client_secret", "password", "private_key", "secret",
    "token", "access_token", "refresh_token", "api_key", "id_token", "code",
})

#: What set a change in motion, beyond the person: `kind:id`, for example `run:42` or `notification:7`.
CAUSE_PATTERN: Final = re.compile(r"^[a-z][a-z_]*:[A-Za-z0-9_-]{1,100}$")


class AuditConventionError(ValueError):
    """An audit event that breaks a convention. A programming error: never shown to a client."""


def forbidden_detail_keys(details: Any) -> set[str]:
    """Every forbidden key present in `details`, at any depth."""
    found: set[str] = set()
    if isinstance(details, dict):
        for key, value in details.items():
            if isinstance(key, str) and key.lower() in FORBIDDEN_DETAIL_KEYS:
                found.add(key)
            found |= forbidden_detail_keys(value)
    elif isinstance(details, (list, tuple)):
        for item in details:
            found |= forbidden_detail_keys(item)
    return found


def validate_event(action: str, resource_type: str, details: Any = None, cause: str | None = None) -> None:
    if not ACTION_PATTERN.match(action):
        raise AuditConventionError(f"action {action!r} is not lower snake case `family.verb`")
    if action.split(".", 1)[0] not in AUDIT_FAMILIES:
        raise AuditConventionError(f"unknown audit family in {action!r}")
    if resource_type not in AUDIT_RESOURCE_TYPES:
        raise AuditConventionError(f"unknown resource_type {resource_type!r}")
    leaked = forbidden_detail_keys(details)
    if leaked:
        raise AuditConventionError(f"details may not contain {sorted(leaked)!r}")
    if cause is not None and not CAUSE_PATTERN.match(cause):
        raise AuditConventionError(f"cause {cause!r} is not `kind:id`")


def record_event(db: Session, *, tenant_id: int, actor_user_id: int | None, action: str, resource_type: str,
                 resource_id: str | int, details: dict | None = None, case_id: int | None = None,
                 cause: str | None = None, client_id: str | None = None) -> AuditEvent:
    """Add one event to the session; the caller's commit writes it together with the change.

    Where the request came from is stamped by the model's `before_insert` listener."""
    validate_event(action, resource_type, details, cause)
    event = AuditEvent(tenant_id=tenant_id, actor_user_id=actor_user_id, action=action, resource_type=resource_type,
                       resource_id=str(resource_id), details=details or {}, case_id=case_id, cause=cause,
                       client_id=client_id)
    db.add(event)
    return event
