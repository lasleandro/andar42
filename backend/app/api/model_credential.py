"""The tenant's model key, for its administrators (`/api/v1/model-credential`, roadmap FC5 step 1).

The key is written, replaced or removed here and never read back: the answer says only whether one is set, for
which model, and what the last check or call showed.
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


def provider_for() -> model_calls.ProviderFor:
    return model_calls.gemini_for(get_settings())


def _body(found: ModelCredential | None) -> dict:
    if found is None:
        return {"configured": False, "provider": "gemini", "model": get_settings().gemini_default_model}
    return {"configured": True, "provider": found.provider, "model": found.model, "state": found.state,
            "last_error": found.last_error, "checked_at": found.checked_at.isoformat() if found.checked_at else None,
            "last_success_at": found.last_success_at.isoformat() if found.last_success_at else None}


@router.get("")
def read_credential(principal: Principal = Depends(settings_admin), db: Session = Depends(get_db)) -> dict:
    return {"data": _body(model_calls.credential(db, principal.tenant_id))}


@router.put("")
def set_credential(body: KeyIn, principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> dict:
    """Store the tenant's key for a model; it is `unchecked` until a check or a call."""
    found = model_calls.set_key(db, principal.tenant_id, principal.user_id, body.api_key, body.model)
    db.commit()
    principal.bind(db)
    return {"data": _body(db.get(ModelCredential, found.id))}


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def remove_credential(principal: Principal = Depends(settings_write), db: Session = Depends(get_db)) -> Response:
    if not model_calls.remove_key(db, principal.tenant_id, principal.user_id):
        raise api_error(status.HTTP_404_NOT_FOUND, error_codes.NOT_FOUND, "No model key is set.")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/checks")
def check_credential(principal: Principal = Depends(settings_write), db: Session = Depends(get_db),
                     provider: model_calls.ProviderFor = Depends(provider_for)) -> dict:
    """Ask the provider whether the key may use the model, without spending tokens."""
    db.commit()  # the check opens its own short transactions: none stays open during the call
    outcome = model_calls.check(sessionmaker(bind=db.get_bind()), principal.tenant_id, provider)
    principal.bind(db)
    return {"data": {"outcome": outcome, **_body(model_calls.credential(db, principal.tenant_id))}}
