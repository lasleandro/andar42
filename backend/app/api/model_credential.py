"""The tenant's model key and models, for its administrators (`/api/v1/model-credential`, roadmap FC5 step 1, MS5).

The key is written, replaced or removed here and never read back: the answer says only whether one is set, its
default model, and what the last check or call showed. Other models are registered under the same key
(`/models`), for the model profiles of the projects' templates; each is checked on its own.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, sessionmaker

from .. import error_codes
from ..config import get_settings
from ..core.access import Principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import ModelCredential
from ..services import model_calls
from .guards import settings_admin, settings_write

router = APIRouter(prefix="/api/v1/model-credential", tags=["model"])


class KeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_key: str = Field(min_length=20, max_length=200, pattern=r"^[A-Za-z0-9_\-]+$")
    model: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9.\-]*$")


class ModelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9.\-]*$")


class CheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: None: the default model.
    model: str | None = Field(None, min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9.\-]*$")


def provider_for() -> model_calls.ProviderFor:
    return model_calls.gemini_for(get_settings())


def _state(found: ModelCredential) -> dict:
    return {"id": found.id, "provider": found.provider, "model": found.model, "is_default": found.is_default,
            "state": found.state, "last_error": found.last_error,
            "checked_at": found.checked_at.isoformat() if found.checked_at else None,
            "last_success_at": found.last_success_at.isoformat() if found.last_success_at else None}


def _body(db: Session, tenant_id: int) -> dict:
    """The default model's state, and every registered model (the default first)."""
    registered = model_calls.credentials(db, tenant_id)
    if not registered:
        return {"configured": False, "provider": "gemini", "model": get_settings().gemini_default_model, "models": []}
    default = next((found for found in registered if found.is_default), registered[0])
    return {"configured": True, **_state(default), "models": [_state(found) for found in registered]}


def _refused(refused: model_calls.ModelRefused):
    code = status.HTTP_409_CONFLICT if refused.code == error_codes.CONFLICT else status.HTTP_400_BAD_REQUEST
    return api_error(code, refused.code, str(refused))


@router.get("")
def read_credential(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    return {"data": _body(db, principal.tenant_id)}


@router.put("")
def set_credential(body: KeyIn, principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> dict:
    """Store the tenant's key, with `model` as its default model; every model is `unchecked` until a check or a
    call."""
    model_calls.set_key(db, principal.tenant_id, principal.user_id, body.api_key, body.model)
    db.commit()
    principal.bind(db)
    return {"data": _body(db, principal.tenant_id)}


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def remove_credential(principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> Response:
    if not model_calls.remove_key(db, principal.tenant_id, principal.user_id):
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "No model key is set.")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/models", status_code=status.HTTP_201_CREATED)
def add_model(body: ModelIn, principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> dict:
    """Register another model under the tenant's key; it is `unchecked` until a check or a call."""
    try:
        model_calls.add_model(db, principal.tenant_id, principal.user_id, body.model)
    except model_calls.ModelRefused as refused:
        raise _refused(refused) from None
    db.commit()
    principal.bind(db)
    return {"data": _body(db, principal.tenant_id)}


@router.delete("/models/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_model(credential_id: int, principal: Principal = Depends(settings_write),
                 db: Session = Depends(get_db)) -> Response:
    """Remove a model that is neither the default nor used by a project's model profile."""
    try:
        removed = model_calls.remove_model(db, principal.tenant_id, principal.user_id, credential_id)
    except model_calls.ModelRefused as refused:
        raise _refused(refused) from None
    if not removed:
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "No such model.")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/checks")
def check_credential(body: CheckIn | None = None, principal: Principal = Depends(settings_write),
                     db: Session = Depends(get_db), provider: model_calls.ProviderFor = Depends(provider_for)) -> dict:
    """Ask the provider whether the key may use a model (the default one when none is named), without spending
    tokens."""
    db.commit()  # the check opens its own short transactions: none stays open during the call
    outcome = model_calls.check(sessionmaker(bind=db.get_bind()), principal.tenant_id, provider,
                                body.model if body else None)
    principal.bind(db)
    return {"data": {"outcome": outcome, **_body(db, principal.tenant_id)}}
