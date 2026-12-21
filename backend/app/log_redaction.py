"""One rule for what must never leave the process in a URL: the uvicorn access log and the OpenTelemetry spans
both use it, so they cannot drift apart (ported from Kirya Core).

Three kinds of values are credentials: the whole query of a sign-in callback (authorization code and state), the
invitation token that travels in a path, and any `token` query parameter.
"""

from __future__ import annotations

import re
from urllib.parse import unquote_plus

#: Callbacks whose whole query (authorization code and state) is redacted. The sign-in port adds its callback here.
SENSITIVE_QUERY_PATHS: frozenset[str] = frozenset()

_INVITATION_PATH = re.compile(r"^(/api/invitations/)[^/?#]+")


def redact_path(path: str) -> str:
    """The path without the invitation token that travels in it."""
    return _INVITATION_PATH.sub(r"\1[redacted]", path)


def redact_query(path: str, query: str) -> str:
    """The query string of `path` without credentials; empty stays empty."""
    if not query:
        return query
    if path in SENSITIVE_QUERY_PATHS:
        return "[redacted]"
    query, fragment_separator, fragment = query.partition("#")
    parameters = query.split("&")
    for index, parameter in enumerate(parameters):
        key, equals, _ = parameter.partition("=")
        if equals and unquote_plus(key).lower() == "token":
            parameters[index] = f"{key}=[redacted]"
    return f"{'&'.join(parameters)}{fragment_separator}{fragment}"


def redact_target(target: str) -> str:
    """A request target (`/path?query`) without credentials, for the access log."""
    path, separator, query = target.partition("?")
    if not separator:
        return redact_path(path)
    return f"{redact_path(path)}?{redact_query(path, query)}"
