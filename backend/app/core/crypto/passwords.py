"""Password and recovery-code hashing (bcrypt; decision of 2026-12-14: bcrypt stays, Argon2id was not adopted).

bcrypt reads at most 72 bytes of its input; a caller that accepts longer secrets must say so to its user.
"""

from __future__ import annotations

import bcrypt


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str | None) -> bool:
    """False for a wrong secret and for a hash that cannot be read at all; it never raises."""
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except (ValueError, TypeError, UnicodeError, AttributeError):
        return False
