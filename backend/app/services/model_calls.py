"""Calls to the tenant's models, with the tenant's own key (roadmap FC5 step 1, MS5).

The key is read from the tenant's secrets on every call, inside the tenant's transaction: a call for tenant B can
only ever find tenant B's key, and there is no platform key to fall back on. A tenant without a key gets
`not_configured`, and the flow takes its manual path (H11).

The tenant registers several models under its key, one of them the default (roadmap MS5). A step that names a model
profile of its template uses the model its project maps the profile to (`settings.model_profiles`); a step without
one, or a profile not mapped, uses the default. A mapped model that is not registered is `not_configured`: a step is
never silently given another model than the one chosen for it.

Every call is recorded (`ModelCall`): its purpose, model, outcome, tokens and time, with its case, run and step when
it has them. A failure a person must fix (the key refused, the quota spent) turns the model's credential `failing`
with that reason, which the health data shows; the next call that works turns it `ok` again. No transaction stays
open during a call.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..connectors.gemini import GeminiProvider
from ..connectors.model import Completion, ModelError, ModelProvider, Request
from ..core.database import tenant_transaction
from ..models import ModelCall, ModelCredential, Project
from .audit import record_event
from .tenant_secrets import delete_secret, resolve_secret, store_secret

SECRET_PURPOSE = "model.gemini"
SECRET_LABEL = "default"
#: Failures a person must fix; the others pass by themselves or come from the content.
CREDENTIAL_FAILURES = frozenset({"authentication_failed", "quota_exhausted"})

ProviderFor = Callable[[str, str], ModelProvider]
#: The project setting that maps each model profile of its template to one of the tenant's models (roadmap MS5).
PROFILES_SETTING = "model_profiles"


class ModelRefused(Exception):
    """A change to the tenant's models that cannot be made; `code` is an error code."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code


@dataclass(frozen=True)
class Step:
    """Where a model call is made: the project, the flow, the node, and the model profile the node names."""

    project_id: int
    flow_key: str
    node: str
    profile: str | None = None


def gemini_for(settings: Settings) -> ProviderFor:
    return lambda key, model: GeminiProvider(key, model, settings.gemini_base_url, settings.ai_timeout_seconds)


def credentials(db: Session, tenant_id: int) -> list[ModelCredential]:
    """The tenant's registered models, the default first."""
    return list(db.scalars(select(ModelCredential).where(ModelCredential.tenant_id == tenant_id)
                           .order_by(ModelCredential.is_default.desc(), ModelCredential.model)))


def credential(db: Session, tenant_id: int, model: str | None = None) -> ModelCredential | None:
    """The tenant's registered `model`, or its default model."""
    query = select(ModelCredential).where(ModelCredential.tenant_id == tenant_id)
    query = query.where(ModelCredential.model == model) if model else query.where(ModelCredential.is_default)
    return db.scalars(query).first()


def set_key(db: Session, tenant_id: int, actor_user_id: int, api_key: str, model: str) -> ModelCredential:
    """Store the tenant's key, with `model` as its default model (registered when it was not); the caller commits.
    Every model is `unchecked` again until a check or a call: the key changed."""
    store_secret(db, tenant_id=tenant_id, actor_user_id=actor_user_id, purpose=SECRET_PURPOSE, label=SECRET_LABEL,
                 value=api_key)
    registered = credentials(db, tenant_id)
    for other in registered:
        other.is_default, other.state, other.last_error = False, "unchecked", None
    db.flush()  # the previous default gives way before the new one takes its place
    found = next((c for c in registered if c.model == model), None)
    if found is None:
        found = ModelCredential(tenant_id=tenant_id, provider="gemini", model=model)
        db.add(found)
    found.is_default, found.state, found.last_error, found.set_by = True, "unchecked", None, actor_user_id
    db.flush()
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="model.key_set",
                 resource_type="model_credential", resource_id=found.id, details={"model": model})
    return found


def remove_key(db: Session, tenant_id: int, actor_user_id: int) -> bool:
    """Remove the key and every model registered under it."""
    registered = credentials(db, tenant_id)
    if not registered:
        return False
    delete_secret(db, tenant_id=tenant_id, actor_user_id=actor_user_id, purpose=SECRET_PURPOSE, label=SECRET_LABEL)
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="model.key_removed",
                 resource_type="model_credential", resource_id=registered[0].id, details={})
    for found in registered:
        db.delete(found)
    return True


def add_model(db: Session, tenant_id: int, actor_user_id: int, model: str) -> ModelCredential:
    """Register another model under the tenant's key; the caller commits."""
    if credential(db, tenant_id) is None:
        raise ModelRefused("VALIDATION_FAILED", "Set the key before registering another model.")
    if credential(db, tenant_id, model) is not None:
        raise ModelRefused("CONFLICT", "This model is already registered.")
    found = ModelCredential(tenant_id=tenant_id, provider="gemini", model=model, set_by=actor_user_id)
    db.add(found)
    db.flush()
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="model.model_added",
                 resource_type="model_credential", resource_id=found.id, details={"model": model})
    return found


def models_in_use(db: Session, tenant_id: int) -> set[str]:
    """The models a project of the tenant maps a profile to."""
    projects = db.scalars(select(Project).where(Project.tenant_id == tenant_id))
    return {model for project in projects for model in ((project.settings or {}).get(PROFILES_SETTING) or {}).values()}


def remove_model(db: Session, tenant_id: int, actor_user_id: int, credential_id: int) -> bool:
    """Remove a registered model that is not the default nor mapped to a profile; False when there is no such row."""
    found = db.get(ModelCredential, credential_id)
    if found is None or found.tenant_id != tenant_id:
        return False
    if found.is_default:
        raise ModelRefused("CONFLICT", "The default model is replaced, not removed.")
    if found.model in models_in_use(db, tenant_id):
        raise ModelRefused("CONFLICT", "A project's model profile uses this model.")
    record_event(db, tenant_id=tenant_id, actor_user_id=actor_user_id, action="model.model_removed",
                 resource_type="model_credential", resource_id=found.id, details={"model": found.model})
    db.delete(found)
    return True


def _mapped(db: Session, step: Step | None) -> str | None:
    """The model the step's profile is mapped to in its project; None for the default."""
    project = db.get(Project, step.project_id) if step is not None and step.profile else None
    if project is None:
        return None
    return ((project.settings or {}).get(PROFILES_SETTING) or {}).get(step.profile)


def _key_and_model(sessions, tenant_id: int, step: Step | None = None) -> tuple[str, str]:
    with tenant_transaction(sessions, tenant_id) as db:
        mapped = _mapped(db, step)
        found = credential(db, tenant_id, mapped)
        key = resolve_secret(db, tenant_id=tenant_id, purpose=SECRET_PURPOSE, label=SECRET_LABEL) if found else None
        if found is None or key is None:
            raise ModelError("not_configured")
        return key, found.model


def _record(sessions, tenant_id: int, model: str, purpose: str, outcome: str, started: float,
            completion: Completion | None, case_id: int | None, run_id: int | None, step: Step | None = None) -> None:
    now = datetime.now(timezone.utc)
    with tenant_transaction(sessions, tenant_id) as db:
        db.add(ModelCall(tenant_id=tenant_id, purpose=purpose, model=completion.model if completion else model,
                         outcome=outcome, input_tokens=completion.input_tokens if completion else 0,
                         output_tokens=completion.output_tokens if completion else 0,
                         latency_ms=int((time.monotonic() - started) * 1000), case_id=case_id, run_id=run_id,
                         flow_key=step.flow_key if step else None, node=step.node if step else None,
                         profile=step.profile if step else None))
        found = credential(db, tenant_id, model)
        if found is None:
            return
        found.checked_at = now
        if outcome == "ok":
            found.state, found.last_error, found.last_success_at = "ok", None, now
        elif outcome in CREDENTIAL_FAILURES:
            found.state, found.last_error = "failing", outcome


def complete(sessions, tenant_id: int, request: Request, *, purpose: str, provider_for: ProviderFor,
             case_id: int | None = None, run_id: int | None = None, step: Step | None = None) -> Completion:
    """One call to the model the step's profile is mapped to (the default model when it names none, or none is
    given), recorded. Raises `ModelError` (also recorded, unless no key is configured)."""
    key, model = _key_and_model(sessions, tenant_id, step)
    started = time.monotonic()
    try:
        completion = provider_for(key, model).complete(request)
    except ModelError as failed:
        _record(sessions, tenant_id, model, purpose, failed.category, started, None, case_id, run_id, step)
        raise
    _record(sessions, tenant_id, model, purpose, "ok", started, completion, case_id, run_id, step)
    return completion


def check(sessions, tenant_id: int, provider_for: ProviderFor, model: str | None = None) -> str:
    """Ask the provider whether the key may use `model` (the default model when none is given), without spending
    tokens; `ok` or the failure's category."""
    try:
        with tenant_transaction(sessions, tenant_id) as db:
            found = credential(db, tenant_id, model)
            key = resolve_secret(db, tenant_id=tenant_id, purpose=SECRET_PURPOSE, label=SECRET_LABEL) if found else None
            if found is None or key is None:
                raise ModelError("not_configured")
            model = found.model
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
