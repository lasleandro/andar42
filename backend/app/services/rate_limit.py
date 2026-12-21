"""In-memory fixed-window rate limiter for sign-in and write endpoints (ported from Kirya Core).

One process only: with more than one API instance each keeps its own count. Enough for the pilot."""

from __future__ import annotations

import time

from fastapi import status

from .. import error_codes
from ..error_responses import api_error

#: A bucket map this large is swept of expired buckets before the next one is added, so a map keyed by
#: principal and tenant does not keep one entry per caller forever.
SWEEP_THRESHOLD = 1024


def check_rate_limit(buckets: dict, key, *, max_requests: int, window_seconds: int) -> None:
    now = time.monotonic()
    if len(buckets) >= SWEEP_THRESHOLD:
        # An expired bucket counts from zero on its next request anyway, so dropping it changes no decision.
        for stale, (started, _count) in list(buckets.items()):
            if now - started > window_seconds:
                buckets.pop(stale, None)
    window_start, count = buckets.get(key, (now, 0))
    if now - window_start > window_seconds:
        window_start, count = now, 0
    if count >= max_requests:
        raise api_error(status.HTTP_429_TOO_MANY_REQUESTS, error_codes.RATE_LIMITED, "Rate limit exceeded. Try again shortly.")
    buckets[key] = (window_start, count + 1)
