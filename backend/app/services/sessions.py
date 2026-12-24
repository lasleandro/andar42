"""Session tokens and their cookies (ported from Kirya Core's `auth_service.py`, without local passwords).

An access token and a refresh token, both HS256 through `core.crypto` (a 256-bit secret keeps HS256 quantum-safe).
Each names the person (`sub`), the tenant they are working in (`tid`) and their `session_version`: signing out bumps
the version, which ends every token issued before. `auth_time` is when the person last signed in (roadmap CA2): set at
sign-in and copied unchanged on every refresh and tenant switch, unlike `iat`, so a sensitive change can ask for a
recent sign-in. A token without it counts as signed in long ago. A token names its key by `kid`, so the secret can be rotated:
while `JWT_PREVIOUS_SECRET_KEY` is set, tokens signed with it are still accepted.

The tenant of a request is always the `tid` of its token, never a value from the request.
"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any

from fastapi import Response

from ..config import get_settings
from ..core import crypto
from .csrf import CSRF_COOKIE_NAME

ALGORITHM = "HS256"
ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"
#: The refresh cookie is sent only to the refresh endpoint.
REFRESH_COOKIE_PATH = "/api/v1/auth/refresh"


@lru_cache
def _secrets() -> tuple[str, ...]:
    """The current secret, then the one being rotated out. Development without a secret gets one per process."""
    settings = get_settings()
    current = settings.jwt_secret_key or secrets.token_urlsafe(48)
    return (current, settings.jwt_previous_secret_key) if settings.jwt_previous_secret_key else (current,)


def _sign(user_id: int, tenant_id: int, session_version: int, token_type: str, lifetime: timedelta,
          auth_time: int) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "tid": tenant_id, "session_version": session_version, "type": token_type,
              "iat": int(now.timestamp()), "exp": now + lifetime, "auth_time": auth_time}
    secret = _secrets()[0]
    return crypto.jwk.sign(claims, secret, algorithm=ALGORITHM, headers={"kid": crypto.jwk.secret_kid(secret)})


def create_access_token(user_id: int, tenant_id: int, session_version: int, auth_time: int = 0) -> str:
    return _sign(user_id, tenant_id, session_version, "access", timedelta(minutes=get_settings().access_token_minutes),
                 auth_time)


def create_refresh_token(user_id: int, tenant_id: int, session_version: int, auth_time: int = 0) -> str:
    return _sign(user_id, tenant_id, session_version, "refresh", timedelta(hours=get_settings().refresh_token_hours),
                 auth_time)


def signed_in_at(claims: dict[str, Any]) -> int:
    """When the person of a verified token last signed in; 0 for a token issued before `auth_time` was kept."""
    value = claims.get("auth_time")
    return value if _is_count(value) else 0


def now_timestamp() -> int:
    """The time a sign-in happens, as `auth_time` records it."""
    return int(datetime.now(timezone.utc).timestamp())


def _verify_with_rotation(token: str) -> dict[str, Any]:
    kid = crypto.jwk.unverified_header(token).get("kid")
    candidates = [secret for secret in _secrets() if crypto.jwk.secret_kid(secret) == kid]
    if not candidates:
        raise crypto.TokenError("token key is not one this server knows", reason="kid_unknown")
    return crypto.jwk.verify(token, candidates[0], algorithms=[ALGORITHM], require=["exp", "sub", "tid"])


def _is_count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def verify_token(token: str, token_type: str) -> dict[str, Any] | None:
    """The claims of a valid token of `token_type`, or None. Never raises for a bad token."""
    try:
        claims = _verify_with_rotation(token)
    except (crypto.TokenError, ValueError):
        return None
    if claims.get("type") != token_type or not _is_count(claims.get("session_version")) or not _is_count(claims.get("tid")):
        return None
    if not str(claims.get("sub", "")).isdigit():
        return None
    return claims


def set_session_cookies(response: Response, user_id: int, tenant_id: int, session_version: int, auth_time: int) -> None:
    """Issue a fresh access, refresh and CSRF cookie. The CSRF cookie is readable by the page (double submit).
    `auth_time`: the sign-in's time, `now_timestamp()` at a sign-in, the session's own otherwise."""
    settings = get_settings()
    secure = settings.cookie_secure
    response.set_cookie(ACCESS_COOKIE, create_access_token(user_id, tenant_id, session_version, auth_time), httponly=True,
                        secure=secure, samesite="lax", path="/", max_age=settings.access_token_minutes * 60)
    response.set_cookie(REFRESH_COOKIE, create_refresh_token(user_id, tenant_id, session_version, auth_time), httponly=True,
                        secure=secure, samesite="lax", path=REFRESH_COOKIE_PATH, max_age=settings.refresh_token_hours * 3600)
    response.set_cookie(CSRF_COOKIE_NAME, secrets.token_urlsafe(32), httponly=False, secure=secure, samesite="lax",
                        path="/", max_age=settings.refresh_token_hours * 3600)


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_COOKIE_PATH)
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
