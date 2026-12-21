"""Calls to the tenant's model, with the tenant's own key (roadmap FC5 step 1).

The key is read from the tenant's secrets on every call, inside the tenant's transaction: a call for tenant B can
only ever find tenant B's key, and there is no platform key to fall back on. A tenant without a key gets
`not_configured`, and the flow takes its manual path (H11).

Every call is recorded (`ModelCall`): its purpose, model, outcome, tokens and time, with its case and run when it
has them. A failure a person must fix (the key refused, the quota spent) turns the credential `failing` with that
reason, which the health data shows; the next call that works turns it `ok` again. No transaction stays open
during a call.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..connectors.gemini import GeminiProvider
from ..connectors.model import Completion, ModelError, ModelProvider, Request
from ..core.database import tenant_transaction
from ..models import ModelCall, ModelCredential
from .audit import record_event
from .tenant_secrets import delete_secret, resolve_secret, store_secret

SECRET_PURPOSE = "model.gemini"
SECRET_LABEL = "default"
#: Failures a person must fix; the others pass by themselves or come from the content.
CREDENTIAL_FAILURES = frozenset({"authentication_failed", "quota_exhausted"})

ProviderFor = Callable[[str, str], ModelProvider]


def gemini_for(settings: Settings) -> ProviderFor:
    return lambda key, model: GeminiProvider(key, model, settings.gemini_base_url, settings.ai_timeout_seconds)


def credential(db: Session, tenant_id: int) -> ModelCredential | None:
    return db.scalars(select(ModelCredential).where(ModelCredential.tenant_id == tenant_id)).first()


def set_key(db: Session, tenant_id: int, actor_user_id: int, api_key: str, model: str) -> ModelCredential:
    """Store the tenant's key for `model`; the caller commits. The key is checked by `check`, not here."""
    store_secret(db, tenant_id=tenant_id, actor_user_id=actor_user_id, purpose=SECRET_PURPOSE, label=SECRET_LABEL,
                 value=api_key)
    found = credential(db, tenant_id)
    if found is None:
        found = ModelCredential(tenant_id=tenant_id, provider="gemini", model=model)
        db.add(found)
    found.model, found.state, found.last_error, found.set_by = model, "unchecked", None, actor_user_id
    db.flush()
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="model.key_set",
                 resource_type="model_credential", resource_id=found.id, details={"model": model})
    return found


def remove_key(db: Session, tenant_id: int, actor_user_id: int) -> bool:
    found = credential(db, tenant_id)
    if found is None:
        return False
    delete_secret(db, tenant_id=tenant_id, actor_user_id=actor_user_id, purpose=SECRET_PURPOSE, label=SECRET_LABEL)
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="model.key_removed",
                 resource_type="model_credential", resource_id=found.id, details={})
    db.delete(found)
    return True


def _key_and_model(sessions, tenant_id: int) -> tuple[str, str]:
    with tenant_transaction(sessions, tenant_id) as db:
        found = credential(db, tenant_id)
        key = resolve_secret(db, tenant_id=tenant_id, purpose=SECRET_PURPOSE, label=SECRET_LABEL) if found else None
        if found is None or key is None:
            raise ModelError("not_configured")
        return key, found.model


def _record(sessions, tenant_id: int, model: str, purpose: str, outcome: str, started: float,
            completion: Completion | None, case_id: int | None, run_id: int | None) -> None:
    now = datetime.now(timezone.utc)
    with tenant_transaction(sessions, tenant_id) as db:
        db.add(ModelCall(tenant_id=tenant_id, purpose=purpose, model=completion.model if completion else model,
                         outcome=outcome, input_tokens=completion.input_tokens if completion else 0,
                         output_tokens=completion.output_tokens if completion else 0,
                         latency_ms=int((time.monotonic() - started) * 1000), case_id=case_id, run_id=run_id))
        found = credential(db, tenant_id)
        if found is None:
            return
        found.checked_at = now
        if outcome == "ok":
            found.state, found.last_error, found.last_success_at = "ok", None, now
        elif outcome in CREDENTIAL_FAILURES:
            found.state, found.last_error = "failing", outcome


def complete(sessions, tenant_id: int, request: Request, *, purpose: str, provider_for: ProviderFor,
             case_id: int | None = None, run_id: int | None = None) -> Completion:
    """One call to the tenant's model, recorded. Raises `ModelError` (also recorded, unless no key is configured)."""
    key, model = _key_and_model(sessions, tenant_id)
    started = time.monotonic()
    try:
        completion = provider_for(key, model).complete(request)
    except ModelError as failed:
        _record(sessions, tenant_id, model, purpose, failed.category, started, None, case_id, run_id)
        raise
    _record(sessions, tenant_id, model, purpose, "ok", started, completion, case_id, run_id)
    return completion


def check(sessions, tenant_id: int, provider_for: ProviderFor) -> str:
    """Ask the provider whether the key may use the model, without spending tokens; `ok` or the failure's category."""
    try:
        key, model = _key_and_model(sessions, tenant_id)
    except ModelError as failed:
        return failed.category
    started = time.monotonic()
    try:
        provider_for(key, model).check()
    except ModelError as failed:
        _record(sessions, tenant_id, model, "check", failed.category, started, None, None, None)
        return failed.category
    _record(sessions, tenant_id, model, "check", "ok", started, None, None, None)
    return "ok"


def case_tokens(db: Session, case_id: int) -> tuple[int, int]:
    """Input and output tokens spent on a case."""
    row = db.execute(select(func.coalesce(func.sum(ModelCall.input_tokens), 0),
                            func.coalesce(func.sum(ModelCall.output_tokens), 0))
                     .where(ModelCall.case_id == case_id)).one()
    return int(row[0]), int(row[1])
