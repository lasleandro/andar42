"""The worker process's health rule and its heartbeat log (roadmap FC3 step 6)."""

import logging

import pytest

from backend.app import flow_worker
from backend.app.worker_app import alive


@pytest.mark.parametrize("seconds_since_heartbeat,expected", [(0, True), (90, True), (91, False)])
def test_alive_within_three_poll_intervals_of_the_last_heartbeat(seconds_since_heartbeat, expected):
    assert alive(last_heartbeat=1000.0, poll_seconds=30, now=1000.0 + seconds_since_heartbeat) is expected


def test_alive_before_any_heartbeat_is_false():
    assert alive(last_heartbeat=float("-inf"), poll_seconds=30, now=5.0) is False


def test_heartbeat_logger_beats_every_pass_and_logs_at_most_once_a_minute(monkeypatch, caplog):
    clock = iter([100.0, 130.0, 161.0])
    monkeypatch.setattr(flow_worker.time, "monotonic", lambda: next(clock))
    state: dict = {}
    beat = flow_worker.heartbeat_logger(state)

    with caplog.at_level(logging.INFO, logger="andar42.flow_worker"):
        for _ in range(3):
            beat(12.0, 0.0)

    assert state["heartbeat"] == 161.0
    assert [r.getMessage() for r in caplog.records] == [
        "flow_worker.heartbeat timer_lag_seconds=12 wakeup_lag_seconds=0"] * 2
