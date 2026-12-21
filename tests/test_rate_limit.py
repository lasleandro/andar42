"""The shared in-memory rate limiter (backend/app/services/rate_limit.py)."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from backend.app.services import rate_limit
from backend.app.services.rate_limit import check_rate_limit


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now[0])
    return now


def test_check_rate_limit_past_the_limit_inside_the_window_returns_429(clock):
    buckets: dict = {}
    for _ in range(3):
        check_rate_limit(buckets, "key", max_requests=3, window_seconds=60)

    with pytest.raises(HTTPException) as limited:
        check_rate_limit(buckets, "key", max_requests=3, window_seconds=60)

    assert limited.value.status_code == 429


def test_check_rate_limit_after_the_window_counts_from_zero_again(clock):
    buckets: dict = {}
    for _ in range(3):
        check_rate_limit(buckets, "key", max_requests=3, window_seconds=60)
    clock[0] += 61

    check_rate_limit(buckets, "key", max_requests=3, window_seconds=60)

    assert buckets["key"][1] == 1


def test_check_rate_limit_many_expired_buckets_are_evicted(clock):
    """One bucket per principal and tenant must not stay forever."""
    buckets: dict = {}
    for index in range(rate_limit.SWEEP_THRESHOLD + 50):
        check_rate_limit(buckets, ("user", index), max_requests=3, window_seconds=60)
    clock[0] += 61

    check_rate_limit(buckets, "fresh", max_requests=3, window_seconds=60)

    assert set(buckets) == {"fresh"}


def test_check_rate_limit_eviction_keeps_buckets_still_inside_their_window(clock):
    buckets: dict = {}
    for index in range(rate_limit.SWEEP_THRESHOLD + 50):
        check_rate_limit(buckets, ("old", index), max_requests=3, window_seconds=60)
    clock[0] += 61
    for _ in range(3):
        check_rate_limit(buckets, "active", max_requests=3, window_seconds=60)
    clock[0] += 30

    check_rate_limit(buckets, "another", max_requests=3, window_seconds=60)

    assert set(buckets) == {"active", "another"}
    with pytest.raises(HTTPException):
        check_rate_limit(buckets, "active", max_requests=3, window_seconds=60)
