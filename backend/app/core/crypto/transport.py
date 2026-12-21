"""PostgreSQL link policy (post-quantum roadmap K5, decision K-D6).

A new configuration may not weaken the link: the floor is `require` (TLS, no certificate check), `verify-full` is what the
forms offer first. `disable`, `allow` and `prefer` (which falls back to plain text) are accepted only in development,
where a local container may have no TLS listener at all. Configurations saved before this policy are read as they are;
`weak_modes` tells a report which ones to list.
"""

from __future__ import annotations

ALL_MODES = frozenset({"disable", "allow", "prefer", "require", "verify-ca", "verify-full"})
SAFE_MODES = frozenset({"require", "verify-ca", "verify-full"})
STRICT_ENVIRONMENTS = frozenset({"production", "staging"})


def is_weak(mode: str) -> bool:
    return mode not in SAFE_MODES


class SslmodeRefused(ValueError):
    """A mode that was not accepted. ``reason`` is `"unsupported"` (libpq does not know it) or `"weak"` (the policy refuses it
    in this environment); a caller that answers over an API maps it to its own stable code."""

    def __init__(self, message: str, *, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


def normalize_sslmode(value: str) -> str:
    """The mode in the form libpq knows; `SslmodeRefused` (a ValueError) for a value libpq does not recognize (any environment)."""
    mode = value.strip().lower()
    if mode not in ALL_MODES:
        raise SslmodeRefused("Unsupported PostgreSQL sslmode", reason="unsupported")
    return mode


def check_new_sslmode(value: str, *, environment: str) -> str:
    """The normalized mode of a configuration being created or changed; ValueError when libpq does not know it or the
    policy refuses it in this environment (only development may use a mode that can fall back to plain text)."""
    mode = normalize_sslmode(value)
    if is_weak(mode) and environment.strip().lower() != "development":
        raise SslmodeRefused("PostgreSQL sslmode must be require, verify-ca or verify-full outside development", reason="weak")
    return mode
