"""Pixel avatars (roadmap FC6b step 8): a person is drawn from seven choices over a curated set of LPC sprites.

Only names from `OPTIONS` are stored, never an image. The browser composes the sprite from them. A person who has not
chosen yet gets a character derived from their id, the same on every page and every visit.
"""

from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy.orm import Session

from ..models import User
from .audit import record_event

OPTIONS: dict[str, tuple[str, ...]] = {
    "body": ("female", "male"),
    "skin": ("light", "amber", "olive", "taupe", "bronze", "brown", "black"),
    "hair": ("bob", "long_straight", "bangs_bun", "pixie", "curly_short", "afro", "dreadlocks_short", "parted", "buzzcut"),
    "hair_color": ("black", "raven", "dark_brown", "chestnut", "light_brown", "blonde", "platinum", "gray", "white",
                   "ginger", "redhead", "rose", "violet", "navy"),
    "shirt": ("teal", "green", "forest", "sky", "blue", "navy", "lavender", "purple", "rose", "red", "maroon", "orange",
              "yellow", "tan", "white", "gray", "charcoal"),
    "pants": ("navy", "charcoal", "black", "slate", "bluegray", "brown", "walnut", "tan", "gray"),
    "shoes": ("brown", "leather", "black", "charcoal", "white", "tan"),
}


class InvalidAvatar(ValueError):
    """A choice that is not in `OPTIONS`, or a missing or extra one."""


def derived(user_id: int) -> dict[str, str]:
    """The character of a person who has not chosen: each choice picked by a digest of the id."""
    digest = hashlib.sha256(f"andar42-avatar:{user_id}".encode()).digest()
    return {part: values[digest[i] % len(values)] for i, (part, values) in enumerate(OPTIONS.items())}


def avatar_of(user: User) -> dict[str, str]:
    """The person's avatar: their choices, or the derived one."""
    return dict(user.avatar) if user.avatar else derived(user.id)


def validate(choices: dict[str, Any]) -> dict[str, str]:
    """The seven choices, each from its list; anything else raises `InvalidAvatar`."""
    if set(choices) != set(OPTIONS):
        raise InvalidAvatar("An avatar has exactly these parts: " + ", ".join(OPTIONS) + ".")
    for part, value in choices.items():
        if value not in OPTIONS[part]:
            raise InvalidAvatar(f"Unknown choice for {part}.")
    return {part: choices[part] for part in OPTIONS}


def choose(db: Session, user: User, choices: dict[str, Any], *, tenant_id: int) -> dict[str, str]:
    """Stores the person's choices and records the change in the trail of the tenant they are working in."""
    avatar = validate(choices)
    before = avatar_of(user)
    user.avatar = avatar
    record_event(db, tenant_id=tenant_id, actor_user_id=user.id, action="user.avatar_changed", resource_type="user",
                 resource_id=user.id, details={"changed": sorted(part for part in OPTIONS if before[part] != avatar[part])})
    return avatar
