"""Keyed digests and constant-time comparison for internal integrity checks (HMAC-SHA-256)."""

from __future__ import annotations

import hashlib
import hmac


def hmac_sha256(key: bytes, message: bytes) -> bytes:
    return hmac.new(key, message, hashlib.sha256).digest()


def hmac_sha256_hex(key: bytes, message: bytes) -> str:
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def equal(left: str | bytes, right: str | bytes) -> bool:
    """Constant-time comparison; two values of different kinds are never equal."""
    if type(left) is not type(right):
        return False
    if isinstance(left, str):  # compare_digest refuses non-ASCII text; a header is attacker-controlled
        left, right = left.encode("utf-8"), right.encode("utf-8")
    return hmac.compare_digest(left, right)


def derive_key(label: str, secret: str) -> bytes:
    """A 32-byte key for one purpose from a configured secret: SHA-256 of ``label:secret``.

    The shape the internal HMAC users have always had; changing it would invalidate what they signed.
    """
    return hashlib.sha256(f"{label}:{secret}".encode()).digest()
