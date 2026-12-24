"""Publication rules of a flow definition (project document, "Validações de publicação").

A definition that parses can still be wrong as a process. `validate` lists every problem; a definition with one is
not published. Server authorization still applies at run time: these rules make a wrong flow unpublishable, they
do not replace the checks of each action.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation

from ..ontology.policies import On
from .automation import PARAM, reads as automation_reads
from .catalog import MODEL_SYSTEM, Catalog, Signature
from .definition import (
    Automation,
    Conclusion,
    ConnectorCall,
    Decision,
    FlowDefinition,
    HumanTask,
    NativeStep,
    LEGACY_REFERENCE,
    Subflow,
    ValueType,
    WaitTimer,
    ref_type,
)

MISSING_REFERENCE = "missing_reference"
INCOMPATIBLE_TYPES = "incompatible_types"
UNREACHABLE_NODE = "unreachable_node"
CONDITION_WITHOUT_ALTERNATIVE = "condition_without_alternative"
LOOP_WITHOUT_LIMIT = "loop_without_limit"
WAIT_WITHOUT_OWNER = "wait_without_owner"
EFFECT_WITHOUT_APPROVAL = "effect_without_approval"
MISSING_CONNECTION = "missing_connection"
UNKNOWN_TYPE = "unknown_type"
POLICY_UNMET = "policy_unmet"
#: A rule that would approve a protected effect with no person and no condition (roadmap MS4, decision D-2).
UNSAFE_AUTOMATION = "unsafe_automation"

#: The decision of an approval task that authorizes a protected effect.
APPROVED = "approved"


@dataclass(frozen=True)
class Problem:
    rule: str
    node: str | None
    detail: str


@dataclass(frozen=True)
class Value:
    """The type of a value a node can read. A `choice` lists its possible values."""

    type: ValueType
    choices: frozenset = field(default_factory=frozenset)


def edges(node) -> list[tuple[str, str]]:
    """`(label, target)` for every way out of a node; the label is the decision, outcome or condition taken."""
    match node:
        case HumanTask() | Subflow():
            out = list(node.routes.items())
        case Decision():
            out = [(f"when[{index}]", condition.then) for index, condition in enumerate(node.when)]
            out += [("otherwise", node.otherwise)] if node.otherwise else []
        case ConnectorCall():
            out = [("ok", node.routes.ok), ("unknown", node.routes.unknown), ("denied", node.routes.denied)]
        case WaitTimer() | NativeStep():
            out = [("next", node.next)]
        case _:
            out = []
    on_limit = getattr(node, "on_limit", None)
    return out + ([("on_limit", on_limit)] if on_limit else [])


def reads(node) -> list[str]:
    """The references a node reads."""
    match node:
        case HumanTask():
            return list(node.bind) + (automation_reads(node.automation) if node.automation else [])
        case Decision():
            return [test.ref for condition in node.when for test in condition.tests]
        case ConnectorCall() | Subflow() | NativeStep():
            return list(node.inputs.values())
        case WaitTimer() if node.until is not None:
            return [node.until]
    return []


def validate(definition: FlowDefinition, catalog: Catalog, connections: Iterable[str]) -> list[Problem]:
    """Every problem that blocks publication; empty when the definition can be published.

    `connections` are the kinds of connection the tenant has (H17: a missing one blocks publication)."""
    return _Check(definition, catalog, frozenset(connections)).run()


def reach(definition: FlowDefinition, catalog: Catalog) -> dict[str, dict[str, str]]:
    """For each reachable node, the values set on every path from the start to it, with their types: what a node
    may read (the editor's reference picker, roadmap WB2 step 4)."""
    available = _Check(definition, catalog, frozenset()).available()
    return {node: {ref: value.type for ref, value in sorted(values.items())} for node, values in available.items()}


class _Check:
    def __init__(self, definition: FlowDefinition, catalog: Catalog, connections: frozenset[str]):
        self.definition = definition
        self.nodes = definition.nodes
        self.catalog = catalog
        self.connections = connections
        self.problems: list[Problem] = []

    def run(self) -> list[Problem]:
        self._targets()
        self._catalog_entries()
        self._value_types()
        reachable = self._reachable(self.definition.start, skip=None)
        for name in self.nodes:
            if name not in reachable:
                self._problem(UNREACHABLE_NODE, name, "no path from the start reaches it")
        self._values(self.available())
        self._alternatives()
        self._loops()
        self._owners()
        self._effects()
        self._automations()
        self._policies()
        return self.problems

    def _problem(self, rule: str, node: str | None, detail: str) -> None:
        self.problems.append(Problem(rule, node, detail))

    # ── References to nodes and to the catalog ──────────────────────────────

    def _targets(self) -> None:
        for name, node in self.nodes.items():
            for label, target in edges(node):
                if target not in self.nodes:
                    self._problem(MISSING_REFERENCE, name, f"{label} goes to {target}, which is not a node")
            approval = getattr(node, "approval", None)
            if approval and approval not in self.nodes:
                self._problem(MISSING_REFERENCE, name, f"approval {approval} is not a node")
            for other in getattr(node, "separate_from", []):
                if not isinstance(self.nodes.get(other), HumanTask):
                    self._problem(MISSING_REFERENCE, name, f"separate_from names {other}, which is not a human task")

    def _signature(self, node: ConnectorCall) -> Signature | None:
        """The call's signature; None when its capability does not exist or its parameters name nothing."""
        try:
            return self.catalog.signature(node.capability, node.params)
        except ValueError:
            return None

    def _catalog_entries(self) -> None:
        for name, node in self.nodes.items():
            match node:
                case ConnectorCall() if node.capability not in self.catalog.capabilities:
                    self._problem(MISSING_REFERENCE, name, f"capability {node.capability} does not exist")
                case ConnectorCall() if self.catalog.capabilities[node.capability].connection not in self.connections:
                    connection = self.catalog.capabilities[node.capability].connection
                    self._problem(MISSING_CONNECTION, name, f"the tenant has no {connection} connection")
                case ConnectorCall():
                    self._parameters(name, node)
                    if node.model is not None and not self._is_model_step(node):
                        self._problem(MISSING_REFERENCE, name, f"model names a profile, but {node.capability} is "
                                      "not a model step")
                case NativeStep() if node.function not in self.catalog.functions:
                    self._problem(MISSING_REFERENCE, name, f"function {node.function} does not exist")
                case Subflow():
                    self._subflow(name, node)

    def _parameters(self, name: str, node: ConnectorCall) -> None:
        try:
            self.catalog.signature(node.capability, node.params)
        except ValueError as refused:
            self._problem(MISSING_REFERENCE, name, str(refused))

    def _declared_types(self) -> list[tuple[str | None, str, str]]:
        """`(node, where, type)` for every value type the flow and what it calls declare."""
        found = [(None, f"input {key}", kind) for key, kind in self.definition.inputs.items()]
        for name, node in self.nodes.items():
            entry = None
            if isinstance(node, ConnectorCall):
                entry = self._signature(node)
            elif isinstance(node, NativeStep):
                entry = self.catalog.functions.get(node.function)
            if entry is None:
                continue
            found += [(name, f"input {key}", kind) for key, kind in entry.inputs.items()]
            found += [(name, f"output {key}", kind) for key, kind in entry.outputs.items()]
        return found

    def _value_types(self) -> None:
        """Every `ref<type>` names a kernel or declared type; the untyped `reference` is no longer published."""
        for node, where, kind in self._declared_types():
            if kind == LEGACY_REFERENCE:
                self._problem(UNKNOWN_TYPE, node, f"{where} is an untyped reference: use ref<type> or external")
            elif ref_type(kind) is not None and ref_type(kind) not in self.catalog.types:
                self._problem(UNKNOWN_TYPE, node, f"{where} refers to {ref_type(kind)!r}, which is not a type")

    def _subflow(self, name: str, node: Subflow) -> None:
        child = self.catalog.flow(node.called, node.version)
        if child is None:
            self._problem(MISSING_REFERENCE, name, f"flow {node.called} version {node.version} is not published")
            return
        outcomes = {step.outcome for step in child.nodes.values() if isinstance(step, Conclusion)}
        for outcome in sorted(outcomes - set(node.routes)):
            self._problem(MISSING_REFERENCE, name, f"no route for the subflow outcome {outcome}")
        for outcome in sorted(set(node.routes) - outcomes):
            self._problem(MISSING_REFERENCE, name, f"the subflow has no outcome {outcome}")

    # ── Values: set on every path before they are read, of the right type ───

    def _produced(self, name: str, node, label: str) -> dict[str, Value]:
        """What a node sets when it leaves by the edge `label`. Leaving by its limit, it ran nothing."""
        if label == "on_limit":
            return {}
        match node:
            case HumanTask():
                return {f"{name}.decision": Value("choice", frozenset(node.decisions))}
            case Subflow():
                return {f"{name}.outcome": Value("choice", frozenset(node.routes))}
            case ConnectorCall() if label == "ok" and self._signature(node) is not None:
                signature = self._signature(node)
                return {f"{name}.{key}": Value(kind, frozenset(signature.choices.get(key, ())))
                        for key, kind in signature.outputs.items()}
            case NativeStep() if node.function in self.catalog.functions:
                outputs = self.catalog.functions[node.function].outputs
                return {f"{name}.{key}": Value(kind) for key, kind in outputs.items()}
        return {}

    def available(self) -> dict[str, dict[str, Value]]:
        """For each reachable node, the values set on every path from the start to it."""
        start = self.definition.start
        available = {start: {f"inputs.{key}": Value(kind) for key, kind in self.definition.inputs.items()}}
        pending = [start]
        while pending:
            name = pending.pop()
            node = self.nodes[name]
            for label, target in edges(node):
                if target not in self.nodes:
                    continue
                out = available[name] | self._produced(name, node, label)
                merged = out if target not in available else {k: v for k, v in available[target].items() if k in out}
                if target not in available or merged.keys() != available[target].keys():
                    available[target] = merged
                    pending.append(target)
        return available

    def _known(self) -> set[str]:
        known = {f"inputs.{key}" for key in self.definition.inputs}
        for name, node in self.nodes.items():
            for label, _ in edges(node):
                known |= set(self._produced(name, node, label))
        return known

    def _values(self, available: dict[str, dict[str, Value]]) -> None:
        known = self._known()
        for name, node in self.nodes.items():
            if name not in available:
                continue
            for ref in reads(node):
                if ref not in known:
                    self._problem(MISSING_REFERENCE, name, f"{ref} names no input or node output")
                elif ref not in available[name] and not _only_asks_presence(node, ref):
                    self._problem(MISSING_REFERENCE, name, f"{ref} is not set on every path to here")
            self._types(name, node, available[name])

    def _expected_inputs(self, node) -> dict[str, ValueType] | None:
        match node:
            case ConnectorCall() if self._signature(node) is not None:
                return dict(self._signature(node).inputs)
            case NativeStep() if node.function in self.catalog.functions:
                return dict(self.catalog.functions[node.function].inputs)
            case Subflow() if self.catalog.flow(node.called, node.version) is not None:
                return dict(self.catalog.flow(node.called, node.version).inputs)
        return None

    def _types(self, name: str, node, available: dict[str, Value]) -> None:
        if isinstance(node, WaitTimer) and node.until in available and available[node.until].type != "date":
            self._problem(INCOMPATIBLE_TYPES, name, f"until takes a date, {node.until} is {available[node.until].type}")
        if isinstance(node, HumanTask) and node.automation:
            self._rule_types(name, node.automation, available)
        if isinstance(node, Decision):
            for test in (test for condition in node.when for test in condition.tests):
                value = available.get(test.ref)
                if value is not None and not _fits(value, test):
                    self._problem(INCOMPATIBLE_TYPES, name,
                                  f"{test.ref} cannot be compared with {test.operator} {test.operand!r}")
            return
        expected = self._expected_inputs(node)
        if expected is None:
            return
        optional = self._signature(node).optional if isinstance(node, ConnectorCall) else frozenset()
        for key in sorted(set(expected) - set(node.inputs) - optional):
            self._problem(MISSING_REFERENCE, name, f"input {key} is not given")
        for key, ref in node.inputs.items():
            if key not in expected:
                self._problem(MISSING_REFERENCE, name, f"there is no input {key}")
            elif ref in available and available[ref].type != expected[key]:
                self._problem(INCOMPATIBLE_TYPES, name, f"input {key} takes {expected[key]}, {ref} is {available[ref].type}")

    # ── Paths ───────────────────────────────────────────────────────────────

    def _reachable(self, start: str, skip: tuple[str, str] | None) -> set[str]:
        """Nodes reachable from `start`, leaving out the edge `skip` (node, label)."""
        seen, pending = {start}, [start]
        while pending:
            name = pending.pop()
            for label, target in edges(self.nodes[name]):
                if (name, label) != skip and target in self.nodes and target not in seen:
                    seen.add(target)
                    pending.append(target)
        return seen

    def _alternatives(self) -> None:
        for name, node in self.nodes.items():
            if isinstance(node, Decision) and node.otherwise is None and not self._exhaustive(node):
                self._problem(CONDITION_WITHOUT_ALTERNATIVE, name, "a value no condition matches has nowhere to go")

    def _exhaustive(self, node: Decision) -> bool:
        """True when the conditions name every possible value of one choice or flag."""
        if any(condition.operator not in ("equals", "in") for condition in node.when):
            return False
        refs = {condition.ref for condition in node.when}
        if len(refs) != 1:
            return False
        possible = self._possible_values(refs.pop())
        named = {value for condition in node.when
                 for value in (condition.in_ if condition.operator == "in" else [condition.equals])}
        return possible is not None and possible <= named

    def _possible_values(self, ref: str) -> set | None:
        """Every value `ref` can take, when it is always set: a capability's choice is left out, since it may be empty
        (a classification's doubt, a field not found; roadmap MS3)."""
        for name, node in self.nodes.items():
            if isinstance(node, ConnectorCall):
                continue
            for label, _ in edges(node):
                value = self._produced(name, node, label).get(ref)
                if value is not None and value.type == "choice":
                    return set(value.choices)
                if value is not None and value.type == "flag":
                    return {True, False}
        if self.definition.inputs.get(ref.removeprefix("inputs.")) == "flag" and ref.startswith("inputs."):
            return {True, False}
        return None

    def _loops(self) -> None:
        """Every cycle passes through a node with `max_visits`: without those nodes the graph has no cycle."""
        unlimited = {name for name, node in self.nodes.items() if getattr(node, "max_visits", None) is None}
        state: dict[str, str] = {}

        def visit(name: str) -> None:
            state[name] = "open"
            for _, target in edges(self.nodes[name]):
                if target not in unlimited:
                    continue
                if state.get(target) == "open":
                    self._problem(LOOP_WITHOUT_LIMIT, target, "a loop through this node has no max_visits")
                elif target not in state:
                    visit(target)
            state[name] = "closed"

        for name in self.nodes:
            if name in unlimited and name not in state:
                visit(name)

    def _owners(self) -> None:
        for name, node in self.nodes.items():
            if isinstance(node, WaitTimer) and node.owner is None:
                self._problem(WAIT_WITHOUT_OWNER, name, "no role answers for this wait when it runs late")

    def _effects(self) -> None:
        for name, node in self.nodes.items():
            capability = self.catalog.capabilities.get(node.capability) if isinstance(node, ConnectorCall) else None
            if capability is not None and capability.protected:
                self._approval(name, node)

    def _approval(self, name: str, node: ConnectorCall) -> None:
        approval = self.nodes.get(node.approval) if node.approval else None
        if not isinstance(approval, HumanTask) or APPROVED not in approval.decisions:
            self._problem(EFFECT_WITHOUT_APPROVAL, name, f"{node.capability} needs an approval task with the decision {APPROVED}")
            return
        if name in self._reachable(self.definition.start, skip=(node.approval, APPROVED)):
            self._problem(EFFECT_WITHOUT_APPROVAL, name, f"a path reaches it without {node.approval} being {APPROVED}")
        for ref in sorted(set(node.inputs.values()) - set(approval.bind)):
            self._problem(EFFECT_WITHOUT_APPROVAL, name, f"{ref} is sent but not bound by {node.approval}")


    # ── Automation (roadmap MS4) ────────────────────────────────────────────

    def _rule_types(self, name: str, automation: Automation, available: dict[str, Value]) -> None:
        """Each condition of a task's rule fits its value; a `param.<name>` operand names a declared parameter."""
        declared = self.catalog.policies.parameters
        for test in automation.when:
            value = available.get(test.ref)
            operand = test.operand
            if isinstance(operand, str) and operand.startswith(PARAM):
                parameter = declared.get(operand[len(PARAM):])
                if parameter is None:
                    self._problem(MISSING_REFERENCE, name, f"{operand} is not a parameter of the policies")
                elif value is not None and not _parameter_fits(value.type, parameter.range):
                    self._problem(INCOMPATIBLE_TYPES, name, f"{test.ref} cannot be compared with {operand}")
            elif value is not None and not _fits(value, test):
                self._problem(INCOMPATIBLE_TYPES, name, f"{test.ref} cannot be compared with {test.operator} {operand!r}")

    def _automations(self) -> None:
        approvals = {node.approval for node in self.nodes.values() if isinstance(node, ConnectorCall)
                     and node.approval and node.capability in self.catalog.capabilities
                     and self.catalog.capabilities[node.capability].protected}
        for name, node in self.nodes.items():
            if not isinstance(node, HumanTask) or node.automation is None:
                continue
            after = self.nodes.get(node.automation.after) if node.automation.after else None
            if node.automation.after and not self._is_model_step(after):
                self._problem(MISSING_REFERENCE, name, f"after names {node.automation.after}, which is not a model step")
            if name in approvals and "never" in node.automation.allowed:
                self._problem(UNSAFE_AUTOMATION, name, "a rule never takes the refusal of an approval for a person")
            if name in approvals and not node.automation.when:
                self._problem(UNSAFE_AUTOMATION, name, "a rule approves an effect only under a condition (when)")

    def _is_model_step(self, node) -> bool:
        """A call of a capability that reads with the model and says how it went (`outcome`)."""
        if not isinstance(node, ConnectorCall) or node.capability not in self.catalog.capabilities:
            return False
        signature = self._signature(node)
        touches_model = any(touch.system == MODEL_SYSTEM for touch in self.catalog.capabilities[node.capability].touches)
        return touches_model and signature is not None and "outcome" in signature.outputs

    # ── Declared policies (roadmap ON4) ─────────────────────────────────────

    def _policies(self) -> None:
        for policy in self.catalog.policies.policies:
            if policy.requires is None:
                continue
            for name, node in self.nodes.items():
                if isinstance(node, ConnectorCall) and guards(policy.on, node):
                    fewest = self._fewest_approvals(name, policy.requires.approvals)
                    if fewest < policy.requires.approvals:
                        self._problem(POLICY_UNMET, name, f"{policy.id} needs {policy.requires.approvals} approvals "
                                                          f"by different people before it; a path has {fewest}")

    def _counts(self, name: str, approvals: frozenset[str]) -> bool:
        """Whether an approval task adds an approver: someone the room seats can decide it, and `separate_from` keeps
        whoever decided the approvals already counted from deciding it too (the run counts people, not tasks)."""
        task = self.nodes[name]
        if self.catalog.seated is not None and task.role not in self.catalog.seated:
            return False
        return all(other in task.separate_from or name in self.nodes[other].separate_from for other in approvals)

    def _fewest_approvals(self, target: str, needed: int) -> int:
        """The fewest approval tasks (left by `approved`) that count on a path from the start to `target`, counted up
        to `needed`. A condition on a runtime value may hold, so every path counts (its worst case)."""
        fewest = needed
        start = (self.definition.start, frozenset())
        seen, pending = {start}, [start]
        while pending:
            name, approvals = pending.pop()
            if name == target:
                fewest = min(fewest, len(approvals))
                continue
            node = self.nodes[name]
            for label, following in edges(node):
                counted = isinstance(node, HumanTask) and label == APPROVED and self._counts(name, approvals)
                passed = approvals | {name} if counted else approvals
                state = (following, frozenset(sorted(passed)[:needed]))
                if following in self.nodes and state not in seen:
                    seen.add(state)
                    pending.append(state)
        return fewest


def guards(on: On, node: ConnectorCall) -> bool:
    """Whether a policy's `on` names this call: its capability, and the type and target state it acts on."""
    return (on.action == node.capability and (on.type is None or node.params.get("type") == on.type)
            and (on.to_state is None or node.params.get("state") == on.to_state))


def _only_asks_presence(node, ref: str) -> bool:
    """A decision (or a task's rule) that only asks whether `ref` is present may read it where it is not set on every
    path."""
    if isinstance(node, Decision):
        tests = [test for condition in node.when for test in condition.tests]
    elif isinstance(node, HumanTask) and node.automation:
        tests = list(node.automation.when)
    else:
        return False
    read = [test for test in tests if test.ref == ref]
    return bool(read) and all(test.operator == "present" for test in read)


def _parameter_fits(kind: str, parameter_range: str) -> bool:
    """Whether a value of `kind` may be compared with a parameter of `parameter_range` (money with money or a
    number, a number with a number, a text with a text)."""
    if kind in ("money", "number"):
        return parameter_range in ("money", "number")
    return kind == parameter_range


#: The value types `above` and `below` order.
ORDERED = ("number", "money", "date")


def _fits(value: Value, test) -> bool:
    """Whether a decision's test may compare the value with its operand (roadmap MS1)."""
    match test.operator:
        case "present":
            return True
        case "equals":
            return _comparable(value, test.equals)
        case "in":
            return all(_comparable(value, literal) for literal in test.in_)
    return value.type in ORDERED and _orderable(value.type, test.operand)


def _orderable(kind: str, literal) -> bool:
    """Whether `above` or `below` may order a value of `kind` against the literal: a number for a number, a number or
    a decimal string for money, an ISO date (YYYY-MM-DD) for a date."""
    if isinstance(literal, bool):
        return False
    if kind == "date":
        return isinstance(literal, str) and _is_date(literal)
    if isinstance(literal, (int, float)):
        return True
    return kind == "money" and isinstance(literal, str) and _is_decimal(literal)


def _is_date(text: str) -> bool:
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return len(text) == 10


def _is_decimal(text: str) -> bool:
    try:
        return Decimal(text).is_finite()
    except InvalidOperation:
        return False


def _comparable(value: Value, literal) -> bool:
    """Whether a decision may compare the value with the literal. A reference is never compared with a literal."""
    if value.type in ("external", LEGACY_REFERENCE) or ref_type(value.type) is not None:
        return False
    match value.type:
        case "choice":
            return literal in value.choices
        case "flag":
            return isinstance(literal, bool)
        case "number":
            return isinstance(literal, int) and not isinstance(literal, bool)
    return isinstance(literal, str)
