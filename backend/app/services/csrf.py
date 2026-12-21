"""Double-submit-cookie CSRF protection for cookie-authenticated mutations.

Bearer-only API clients are not subject to ambient-cookie CSRF. The auth
middleware records which credential it actually selected before dispatch.
"""

from __future__ import annotations
from secrets import compare_digest

from fastapi import Request, status

from .. import error_codes
from ..error_responses import api_error

CSRF_COOKIE_NAME = "csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"


def csrf_values_match(cookie_value: str | None, submitted: str | None) -> bool:
    """Whether the double-submit pair is present and equal. Non-ASCII text never matches (``compare_digest`` rejects it with a
    TypeError, which must not become a 500)."""
    return bool(cookie_value and submitted and cookie_value.isascii() and submitted.isascii() and compare_digest(cookie_value, submitted))


def require_csrf_header(request: Request) -> None:
    """Reject cookie-authenticated writes lacking the matching CSRF header."""
    if getattr(request.state, "auth_source", None) == "bearer":
        return
    cookie_value = request.cookies.get(CSRF_COOKIE_NAME)
    header_value = request.headers.get(CSRF_HEADER_NAME)
    if not csrf_values_match(cookie_value, header_value):
        raise api_error(status.HTTP_403_FORBIDDEN, error_codes.CSRF_TOKEN_INVALID, "Missing or invalid CSRF token")
