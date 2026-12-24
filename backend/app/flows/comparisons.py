"""Comparisons of a run's values (roadmap MS1): what a decision's conditions and a task's automation test."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from .definition import Comparison


def _present(value: Any) -> bool:
    return value is not None and value != "" and value != []


def _ordered(value: Any) -> Any:
    """A number, or money as a decimal string, as a Decimal; a date (ISO text) as itself, which orders as text."""
    if isinstance(value, bool):
        return str(value)
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return str(value)


def holds(test: Comparison, values: dict[str, Any]) -> bool:
    """Whether one test of a decision holds for the run's values (roadmap MS1). A value not set is only `present:
    false`; `above` and `below` do not hold for it. `equals` compares as it always did."""
    value = values.get(test.ref)
    if test.operator == "present":
        return _present(value) == test.present
    if test.operator == "equals":
        return value == test.equals
    if test.operator == "in":
        return value in test.in_
    if not _present(value):
        return False
    left, right = _ordered(value), _ordered(test.operand)
    if type(left) is not type(right):
        return False
    return left > right if test.operator == "above" else left < right
