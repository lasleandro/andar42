"""From a validated flow definition to a LangGraph graph: one generic compiler, one graph per published version.

The design is the one proof PR1 passed (`scripts/proofs/pr1_durable_flow/RESULT.md`):

- The product's tables are the truth for tasks, timers and effects; the checkpoint is only the run's position. A
  node that waits first asks the runtime for its row (task decided, timer fired) and calls `interrupt()` only while
  it must wait. A decision that arrives before the run reaches its wait is therefore never lost, and LangGraph
  running a node again on resume is harmless.
- Nodes reach tasks, timers and connectors through a `Runtime`. The product's runtime writes rows; the tests' runtime
  keeps them in memory.
- A run's state holds references and short values only, never document content.
- Subflows are inlined before compiling: the subflow's nodes are renamed `<node>__<child node>` and its conclusions
  become jumps to the routes of the parent's node.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from .automation import reads as automation_reads
from .catalog import Catalog
from .comparisons import holds
from .definition import (
    Automation,
    Condition,
    Conclusion,
    ConnectorCall,
    Decision,
    FlowDefinition,
    HumanTask,
    NativeStep,
    Subflow,
    WaitTimer,
)


class RunState(TypedDict, total=False):
    run_id: int
    #: reference (`inputs.x`, `node.output`) to value
    values: dict[str, Any]
    #: node to the number of times the run has entered it
    visits: dict[str, int]
    outcome: str


class Runtime(Protocol):
    """What the nodes of a run do outside the graph. Every method may be called again for the same visit after a
    crash or a resume, and must give the same answer."""

    def entered(self, run_id: int, node: str, visit: int) -> None:
        """Record that the run entered `node` for the `visit`-th time."""

    def task(self, run_id: int, node: str, visit: int, spec: HumanTask, bound: dict[str, Any],
             guards: dict[str, tuple[str, dict[str, Any]]], facts: dict[str, Any]) -> str | None:
        """Open the task once; its decision, or None while it is open. `guards` names the protected effects this task
        approves, as effect node to (capability, inputs): their content is fingerprinted when the task opens. `facts`
        are the values its automation reads (roadmap MS4): a rule may decide it when it opens."""

    def timer(self, run_id: int, node: str, visit: int, spec: WaitTimer, until: Any = None) -> bool:
        """Set the timer once (at `until` less the margin, for a wait until a date); True once it has fired."""

    def call(self, run_id: int, node: str, visit: int, spec: ConnectorCall, inputs: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """Run the connector call at most once; its outcome (`ok`, `unknown`, `denied`) and, when ok, its outputs."""


@dataclass(frozen=True)
class Jump:
    """An inlined subflow's entry (with the subflow node's visit limit) or one of its conclusions (setting the
    subflow node's outcome)."""

    next: str
    sets: tuple[tuple[str, Any], ...] = ()
    max_visits: int | None = None
    on_limit: str | None = None


def graph_name(definition: FlowDefinition) -> str:
    """The name of a version's graph. A run keeps its version; the worker resumes it on that version's graph."""
    return f"{definition.id}_v{definition.version}"


def compile_flow(definition: FlowDefinition, catalog: Catalog, runtime: Runtime, checkpointer):
    """The LangGraph graph of a definition that passed `flows.validator.validate`."""
    nodes = flatten(definition, catalog)
    guards = _guards(nodes)
    graph = StateGraph(RunState)
    for name, spec in nodes.items():
        graph.add_node(name, _step(name, spec, catalog, runtime, guards.get(name, {})))
    graph.add_edge(START, definition.start)
    return graph.compile(checkpointer=checkpointer, name=graph_name(definition))


def _guards(nodes: dict[str, Any]) -> dict[str, dict[str, ConnectorCall]]:
    """Approval task to the connector calls it approves."""
    guards: dict[str, dict[str, ConnectorCall]] = {}
    for name, spec in nodes.items():
        if isinstance(spec, ConnectorCall) and spec.approval:
            guards.setdefault(spec.approval, {})[name] = spec
    return guards


# ── Subflows ────────────────────────────────────────────────────────────────

def flatten(definition: FlowDefinition, catalog: Catalog) -> dict[str, Any]:
    """The definition's nodes with every subflow inlined."""
    nodes: dict[str, Any] = {}
    for name, node in definition.nodes.items():
        if not isinstance(node, Subflow):
            nodes[name] = node
            continue
        child = catalog.flow(node.called, node.version)
        nodes[name] = Jump(next=f"{name}__{child.start}", max_visits=node.max_visits, on_limit=node.on_limit)
        for child_name, child_node in flatten(child, catalog).items():
            nodes[f"{name}__{child_name}"] = _Rehome(name, node).node(child_node)
    return nodes


class _Rehome:
    """Renames a subflow's node into its parent: targets and references get the parent node's prefix, the
    subflow's inputs become the parent's values, and conclusions jump to the parent's routes."""

    def __init__(self, parent_node: str, subflow: Subflow):
        self.prefix = parent_node
        self.subflow = subflow

    def target(self, name: str | None) -> str | None:
        return None if name is None else f"{self.prefix}__{name}"

    def ref(self, ref: str) -> str:
        head, tail = ref.split(".", 1)
        return self.subflow.inputs[tail] if head == "inputs" else f"{self.prefix}__{head}.{tail}"

    def condition(self, condition: Condition) -> Condition:
        renamed = {"then": self.target(condition.then)}
        if condition.all is not None:
            renamed["all"] = [test.model_copy(update={"ref": self.ref(test.ref)}) for test in condition.all]
        else:
            renamed["ref"] = self.ref(condition.ref)
        return condition.model_copy(update=renamed)

    def automation(self, automation: Automation | None) -> Automation | None:
        if automation is None:
            return None
        return automation.model_copy(update={
            "after": self.target(automation.after),
            "when": [test.model_copy(update={"ref": self.ref(test.ref)}) for test in automation.when]})

    def node(self, node):
        if isinstance(node, Conclusion):
            return Jump(next=self.subflow.routes[node.outcome], sets=((f"{self.prefix}.outcome", node.outcome),))
        if isinstance(node, Jump):
            return Jump(next=self.target(node.next), sets=tuple((self.ref(k), v) for k, v in node.sets),
                        max_visits=node.max_visits, on_limit=self.target(node.on_limit))
        update: dict[str, Any] = {"on_limit": self.target(node.on_limit)}
        match node:
            case HumanTask():
                update |= {"routes": {k: self.target(v) for k, v in node.routes.items()}, "bind": [self.ref(r) for r in node.bind],
                           "separate_from": [self.target(other) for other in node.separate_from],
                           "automation": self.automation(node.automation)}
            case Decision():
                update |= {"when": [self.condition(c) for c in node.when],
                           "otherwise": self.target(node.otherwise)}
            case WaitTimer():
                update |= {"next": self.target(node.next), "until": self.ref(node.until) if node.until else None}
            case ConnectorCall():
                routes = node.routes
                update |= {"inputs": {k: self.ref(v) for k, v in node.inputs.items()}, "approval": self.target(node.approval),
                           "routes": routes.model_copy(update={"ok": self.target(routes.ok), "unknown": self.target(routes.unknown),
                                                               "denied": self.target(routes.denied)})}
            case NativeStep():
                update |= {"inputs": {k: self.ref(v) for k, v in node.inputs.items()}, "next": self.target(node.next)}
        return node.model_copy(update=update)


# ── Nodes ───────────────────────────────────────────────────────────────────

def _step(name: str, spec, catalog: Catalog, runtime: Runtime, guards: dict[str, ConnectorCall]):
    def step(state: RunState) -> Command:
        run_id, values, visits = state["run_id"], state.get("values", {}), state.get("visits", {})
        visit = visits.get(name, 0) + 1
        limit = getattr(spec, "max_visits", None)
        if limit is not None and visit > limit:
            return Command(goto=spec.on_limit)
        if not isinstance(spec, Jump):
            runtime.entered(run_id, name, visit)
        goto, produced, update = _run(name, spec, catalog, runtime, run_id, visit, values, guards)
        update |= {"values": values | produced, "visits": visits | {name: visit}}
        return Command(goto=goto, update=update)

    return step


#: The key under which a connector receives a parametrized call's parameters (roadmap ON3). A flow's input names are
#: lower snake case and cannot start with an underscore, so it never meets one.
PARAMS = "_params"
#: The key under which a model step receives the model profile it names (roadmap MS5).
MODEL = "_model"


def _inputs(spec, values: dict[str, Any]) -> dict[str, Any]:
    return {key: values[ref] for key, ref in spec.inputs.items()}


def _call_inputs(spec: ConnectorCall, values: dict[str, Any]) -> dict[str, Any]:
    """What a connector receives: the call's inputs, its parameters when it has any, and its model profile when it
    names one."""
    return (_inputs(spec, values) | ({PARAMS: dict(spec.params)} if spec.params else {})
            | ({MODEL: spec.model} if spec.model else {}))


def _run(name, spec, catalog, runtime, run_id, visit, values, guards) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """What a node does: where the run goes next, the values it sets, and any other update of the state."""
    match spec:
        case Jump():
            return spec.next, dict(spec.sets), {}
        case HumanTask():
            bound = {ref: values[ref] for ref in spec.bind}
            effects = {effect: (call.capability, _call_inputs(call, values)) for effect, call in guards.items()}
            facts = {ref: values.get(ref) for ref in automation_reads(spec.automation)} if spec.automation else {}
            decision = runtime.task(run_id, name, visit, spec, bound, effects, facts)
            while decision is None:
                interrupt({"wait": "task", "node": name})
                decision = runtime.task(run_id, name, visit, spec, bound, effects, facts)
            return spec.routes[decision], {f"{name}.decision": decision}, {}
        case Decision():
            matched = next((c.then for c in spec.when if all(holds(t, values) for t in c.tests)), spec.otherwise)
            return matched, {}, {}
        case WaitTimer():
            until = values.get(spec.until) if spec.until else None
            while not runtime.timer(run_id, name, visit, spec, until):
                interrupt({"wait": "timer", "node": name})
            return spec.next, {}, {}
        case ConnectorCall():
            outcome, outputs = runtime.call(run_id, name, visit, spec, _call_inputs(spec, values))
            produced = {f"{name}.{key}": value for key, value in outputs.items()} if outcome == "ok" else {}
            return getattr(spec.routes, outcome), produced, {}
        case NativeStep():
            outputs = catalog.functions[spec.function].run(_inputs(spec, values))
            return spec.next, {f"{name}.{key}": value for key, value in outputs.items()}, {}
        case Conclusion():
            return END, {}, {"outcome": spec.outcome}
    raise TypeError(f"no step for {type(spec).__name__}")
