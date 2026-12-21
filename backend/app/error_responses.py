"""The one shape of an API error: `{"detail": {"code": ..., "message": ...}}` (as in Kirya Core)."""

from __future__ import annotations

from fastapi import HTTPException


def error_body(code: str, message: str) -> dict:
    """The JSON body of an error answered outside FastAPI's exception handling."""
    return {"detail": {"code": code, "message": message}}


def api_error(status_code: int, code: str, message: str) -> HTTPException:
    """The exception an endpoint raises. ``message`` never carries internal detail."""
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})
