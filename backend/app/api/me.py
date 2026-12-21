"""The signed-in person's own settings (`/api/v1/me`): their pixel avatar (roadmap FC6b step 8).

The avatar belongs to the person, not to a tenant: it is the same in every office they belong to. The change is
recorded in the trail of the tenant they are working in.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal, get_principal
from ..core.database import get_db
from ..error_responses import api_error
from ..models import User
from ..services import avatars
from .guards import member_write

router = APIRouter(prefix="/api/v1/me", tags=["me"])


class AvatarIn(BaseModel):
    """The seven choices; each is checked against `avatars.OPTIONS`."""

    model_config = ConfigDict(extra="forbid")
    body: str
    skin: str
    hair: str
    hair_color: str
    shirt: str
    pants: str
    shoes: str


@router.get("/avatar")
def my_avatar(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """The person's avatar, whether they chose it, and the lists each choice comes from."""
    user = db.get(User, principal.user_id)
    return {"data": {"avatar": avatars.avatar_of(user), "chosen": user.avatar is not None,
                     "options": {part: list(values) for part, values in avatars.OPTIONS.items()}}}


@router.put("/avatar")
def choose_avatar(body: AvatarIn, principal: Principal = Depends(member_write), db: Session = Depends(get_db)) -> dict:
    """Store the person's choices. A value outside the lists gets 400; the change goes to the trail."""
    user = db.get(User, principal.user_id)
    try:
        avatar = avatars.choose(db, user, body.model_dump(), tenant_id=principal.tenant_id)
    except avatars.InvalidAvatar as refusal:
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.VALIDATION_FAILED, str(refusal)) from None
    db.commit()
    return {"data": {"avatar": avatar, "chosen": True}}
