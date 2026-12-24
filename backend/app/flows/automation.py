"""When a rule decides a person's task (roadmap MS4): pure functions over a task's `automation`, the run's values and
the project's parameters. The runtime (`services/flow_runtime.py`) asks them before it opens a task.

The rule decides only what the author allowed, at the level the tenant chose among the author's: `always` leaves the
task to a person; `on_doubt` lets the rule take `decision` when it can and leaves the rest to a person; `never` lets it
take `doubt_decision` too. A doubt is the model step's outcome being anything but a clean result; a condition on a
value not set, or on a parameter not set, does not hold. Either way the task falls to the safer side.
"""

from __future__ import annotations

from typing import Any

from .comparisons import holds
from .definition import Automation, Comparison, OPERATORS

#: The outcomes of a model step that leave no doubt: every required field found with its excerpt, a class found.
CLEAN = frozenset({"complete", "classified"})
PARAM = "param."


def reads(automation: Automation) -> list[str]:
    """The run's values the rule reads: the model step's outcome, and each condition's value."""
    return ([f"{automation.after}.outcome"] if automation.after else []) + [test.ref for test in automation.when]


def parameter_names(automation: Automation) -> list[str]:
    """The parameters of the template's policies the rule's conditions compare with."""
    return [operand[len(PARAM):] for test in automation.when for operand in _operands(test)
            if isinstance(operand, str) and operand.startswith(PARAM)]


def _operands(test: Comparison) -> list[Any]:
    operand = test.operand
    return list(operand) if isinstance(operand, list) else [operand]


def _resolved(test: Comparison, parameters: dict[str, Any]) -> Comparison | None:
    """The comparison with its `param.<name>` operand replaced by the project's value; None when it has none."""
    operand = test.operand
    if not (isinstance(operand, str) and operand.startswith(PARAM)):
        return test
    value = parameters.get(operand[len(PARAM):])
    if value is None:
        return None
    field = next(op for op in OPERATORS if test.operand_of(op) is not None)
    return test.model_copy(update={"in_" if field == "in" else field: value})


def rule_holds(automation: Automation, values: dict[str, Any], parameters: dict[str, Any]) -> bool:
    """Whether the rule may take its decision: no doubt in the model step, and every condition holding."""
    if automation.after and values.get(f"{automation.after}.outcome") not in CLEAN:
        return False
    for test in automation.when:
        resolved = _resolved(test, parameters)
        if resolved is None or not holds(resolved, values):
            return False
    return True


def level_of(automation: Automation, chosen: str | None) -> str:
    """The level the task runs at: the tenant's choice when the author allows it, else the author's."""
    return chosen if chosen in automation.allowed else automation.level


def rule_decision(automation: Automation, level: str, values: dict[str, Any], parameters: dict[str, Any]) -> str | None:
    """The decision the rule takes at `level`, or None when a person decides."""
    if level == "always":
        return None
    if rule_holds(automation, values, parameters):
        return automation.decision
    return automation.doubt_decision if level == "never" else None
