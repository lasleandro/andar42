"""Idempotency keys on creation: a retried request (same `Idempotency-Key`, same person, same tenant) gets the first
answer again instead of creating twice.

The key row is written before the work, in the same transaction. A concurrent retry blocks on the unique index until
the first request ends: if it committed, the retry replays its answer; if it failed, nothing was kept and the key is
free again. The same key sent with another request (method, path or body) is refused. Old keys are removed by a
cleanup job when workers arrive (FC3).
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Callable

from fastapi import Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..error_responses import api_error
from ..models import IdempotencyKey

HEADER = "Idempotency-Key"
KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
REPLAYED_HEADER = "Idempotent-Replayed"


def _digest(request: Request, payload: Any) -> str:
    canonical = json.dumps([request.method, request.url.path, payload], sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _find(db: Session, principal: Principal, key: str) -> IdempotencyKey | None:
    return db.query(IdempotencyKey).filter(IdempotencyKey.tenant_id == principal.tenant_id,
                                           IdempotencyKey.user_id == principal.user_id,
                                           IdempotencyKey.key == key).one_or_none()


def _replay(row: IdempotencyKey, digest: str) -> JSONResponse:
    if row.request_digest != digest or row.response_status is None:
        raise api_error(status.HTTP_409_CONFLICT, error_codes.IDEMPOTENCY_KEY_REUSED,
                        "This idempotency key was used for another request.")
    return JSONResponse(row.response_body, status_code=row.response_status, headers={REPLAYED_HEADER: "true"})


def run_once(db: Session, principal: Principal, request: Request, payload: Any,
             create: Callable[[], tuple[int, dict]]) -> JSONResponse:
    """Run `create` once per idempotency key and commit. `create` returns `(status_code, body)` and leaves the commit
    to this function; an exception from it rolls everything back, the key included."""
    key = request.headers.get(HEADER, "")
    if not KEY_PATTERN.fullmatch(key):
        raise api_error(status.HTTP_400_BAD_REQUEST, error_codes.IDEMPOTENCY_KEY_REQUIRED,
                        f"Send an {HEADER} header of 8 to 128 letters, digits, '-' or '_'.")
    digest = _digest(request, payload)
    existing = _find(db, principal, key)
    if existing is not None:
        return _replay(existing, digest)
    row = IdempotencyKey(tenant_id=principal.tenant_id, user_id=principal.user_id, key=key, request_digest=digest)
    db.add(row)
    try:
        db.flush()
    except IntegrityError:  # a concurrent request with this key committed first
        db.rollback()
        principal.bind(db)
        return _replay(_find(db, principal, key), digest)
    status_code, body = create()
    row.response_status, row.response_body = status_code, body
    db.commit()
    return JSONResponse(body, status_code=status_code)
