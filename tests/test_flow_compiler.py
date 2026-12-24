"""The compiler: definitions run as LangGraph graphs, with the in-memory checkpointer and an in-memory runtime."""

from __future__ import annotations

from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from backend.app.flows.catalog import Capability, Catalog, NativeFunction
from backend.app.flows.compiler import compile_flow, graph_name, holds
from backend.app.flows.definition import FlowDefinition, Comparison, parse_definition

FLOWS = Path(__file__).parent / "flows"


def _flow(name: str) -> FlowDefinition:
    return parse_definition((FLOWS / f"{name}.yaml").read_text(encoding="utf-8"))


class MemoryRuntime:
    """Tasks, timers and connector calls kept in dictionaries, keyed like the product's rows (run, node, visit)."""

    def __init__(self, outcome: str = "ok"):
        self.path: list[str] = []
        self.tasks: dict[tuple, str | None] = {}
        self.timers: dict[tuple, bool] = {}
        self.calls: list[tuple] = []
        self.guards: dict[tuple, dict] = {}
        self.outcome = outcome

    def entered(self, run_id, node, visit):
        if (node, visit) not in self.path:
            self.path.append((node, visit))

    def task(self, run_id, node, visit, spec, bound, guards, facts):
        self.guards[(node, visit)] = guards
        return self.tasks.setdefault((run_id, node, visit), None)

    def decide(self, run_id, node, decision, visit=1):
        assert self.tasks.get((run_id, node, visit)) is None
        self.tasks[(run_id, node, visit)] = decision

    def timer(self, run_id, node, visit, spec, until=None):
        return self.timers.setdefault((run_id, node, visit), False)

    def fire(self, run_id, node, visit=1):
        self.timers[(run_id, node, visit)] = True

    def call(self, run_id, node, visit, spec, inputs):
        self.calls.append((node, inputs))
        return self.outcome, ({"message": "msg-1"} if self.outcome == "ok" else {})

    def nodes(self) -> list[str]:
        return [node for node, _ in self.path]


CATALOG = Catalog(
    capabilities={"mail.send": Capability(connection="google_workspace", inputs={"draft": "ref<draft>"}, protected=True)},
    functions={"count_pages": NativeFunction(run=lambda values: {"pages": len(values["document"])},
                                             inputs={"document": "ref<document>"}, outputs={"pages": "number"})},
)


class Run:
    """One run of a compiled graph: start it, then wake it up the way the worker does."""

    def __init__(self, definition: FlowDefinition, runtime: MemoryRuntime, catalog: Catalog = CATALOG, run_id: int = 1):
        self.graph = compile_flow(definition, catalog, runtime, InMemorySaver())
        self.config = {"configurable": {"thread_id": f"run-{run_id}"}}
        self.run_id = run_id

    def start(self, **inputs):
        values = {f"inputs.{key}": value for key, value in inputs.items()}
        return self.graph.invoke({"run_id": self.run_id, "values": values}, self.config, durability="sync")

    def wake(self):
        return self.graph.invoke(Command(resume="wake"), self.config, durability="sync")

    def waiting_on(self) -> list[dict]:
        return [item.value for item in self.graph.get_state(self.config).interrupts]


def test_compile_flow_synthetic_flow_runs_end_to_end():
    runtime = MemoryRuntime()
    run = Run(_flow("synthetic_review"), runtime)

    run.start(case_ref="doc-1")
    assert run.waiting_on() == [{"wait": "task", "node": "review"}]
    runtime.decide(1, "review", "approved")
    run.wake()
    assert run.waiting_on() == [{"wait": "timer", "node": "cool_off"}]
    runtime.fire(1, "cool_off")
    final = run.wake()

    assert final["outcome"] == "finished"
    assert final["values"] == {"inputs.case_ref": "doc-1", "review.decision": "approved"}
    assert runtime.nodes() == ["review", "cool_off", "done"]


def test_compile_flow_decision_before_the_wait_is_not_lost():
    runtime = MemoryRuntime()
    runtime.tasks[(1, "review", 1)] = "rejected"

    final = Run(_flow("synthetic_review"), runtime).start(case_ref="doc-1")

    assert final["outcome"] == "finished"
    assert runtime.nodes() == ["review", "done"]
    assert runtime.timers == {}


def test_compile_flow_loop_leaves_by_its_limit():
    runtime = MemoryRuntime()
    run = Run(_flow("send_reply"), runtime)
    run.start(case_ref="case-1", draft_ref="draft-1")
    for visit in (1, 2, 3, 4):
        runtime.decide(1, "approve", "changes", visit=visit)
        run.wake()
        if visit < 4:
            runtime.decide(1, "revise", "done", visit=visit)
            run.wake()

    assert run.graph.get_state(run.config).values["outcome"] == "escalated"
    assert runtime.nodes().count("revise") == 3
    assert runtime.calls == []


@pytest.mark.parametrize("outcome,expected", [("ok", "sent"), ("unknown", "unknown"), ("denied", "escalated")])
def test_compile_flow_connector_outcome_picks_its_route(outcome, expected):
    runtime = MemoryRuntime(outcome=outcome)
    runtime.tasks[(1, "approve", 1)] = "approved"

    final = Run(_flow("send_reply"), runtime).start(case_ref="case-1", draft_ref="draft-1")

    assert final["outcome"] == expected
    assert runtime.calls == [("send", {"draft": "draft-1"})]
    assert runtime.guards[("approve", 1)] == {"send": ("mail.send", {"draft": "draft-1"})}
    assert ("send.message" in final["values"]) is (outcome == "ok")


def test_compile_flow_native_step_sets_its_outputs():
    data = _flow("synthetic_review").model_dump(mode="json")
    data["nodes"]["cool_off"] = {"type": "native.step", "function": "count_pages",
                                 "inputs": {"document": "inputs.case_ref"}, "next": "done"}
    runtime = MemoryRuntime()
    runtime.tasks[(1, "review", 1)] = "approved"

    final = Run(FlowDefinition.model_validate(data), runtime).start(case_ref="doc-12")

    assert final["values"]["cool_off.pages"] == 6


def test_compile_flow_subflow_runs_inline_and_returns_its_outcome():
    catalog = Catalog(capabilities=CATALOG.capabilities, flows={("send_reply", 1): _flow("send_reply")})
    data = _flow("synthetic_review").model_dump(mode="json")
    data["nodes"]["cool_off"] = {"type": "subflow", "flow": "send_reply", "version": 1,
                                 "inputs": {"case_ref": "inputs.case_ref", "draft_ref": "inputs.case_ref"},
                                 "routes": {"sent": "done", "unknown": "done", "escalated": "done"}}
    runtime = MemoryRuntime()
    runtime.tasks[(1, "review", 1)] = "approved"
    runtime.tasks[(1, "cool_off__approve", 1)] = "approved"

    final = Run(FlowDefinition.model_validate(data), runtime, catalog).start(case_ref="doc-1")

    assert runtime.nodes() == ["review", "cool_off__approve", "cool_off__send", "done"]
    assert runtime.calls == [("cool_off__send", {"draft": "doc-1"})]
    assert final["values"]["cool_off.outcome"] == "sent"
    assert final["outcome"] == "finished"


def test_graph_name_carries_the_version():
    assert graph_name(_flow("synthetic_review")) == "synthetic_review_v1"


@pytest.mark.parametrize("test, value, expected", [
    ({"equals": "a"}, "a", True),
    ({"in": ["a", "b"]}, "c", False),
    ({"above": 1000}, "1500.00", True),  # money is a decimal string
    ({"below": "1000.00"}, "1500.00", False),
    ({"above": "2026-12-01"}, "2026-12-24", True),  # an ISO date orders as text
    ({"above": 3}, None, False),  # a value not set is never above anything
    ({"above": 3}, "2026-12-24", False),  # a date never orders against a number
    ({"present": True}, "", False),
    ({"present": False}, None, True),
    ({"present": True}, 0, True),
], ids=["equals", "not in", "money above", "money not below", "date above", "unset not above", "date vs number",
        "empty text absent", "unset absent", "zero present"])
def test_holds_compares_one_value(test, value, expected):
    assert holds(Comparison.model_validate({"ref": "x.v", **test}), {"x.v": value}) is expected


def test_compile_flow_decision_with_all_takes_its_branch_only_when_every_test_holds():
    definition = FlowDefinition.model_validate({
        "id": "decide", "version": 1, "title": "Decide", "inputs": {"amount": "money", "tax_id": "text"},
        "start": "check", "nodes": {
            "check": {"type": "decision", "otherwise": "manual", "when": [{"all": [
                {"ref": "inputs.tax_id", "present": True}, {"ref": "inputs.amount", "below": "500.00"}],
                "then": "auto"}]},
            "auto": {"type": "conclusion", "outcome": "automatic"},
            "manual": {"type": "conclusion", "outcome": "manual"}}})

    assert Run(definition, MemoryRuntime(), run_id=1).start(amount="120.00", tax_id="12")["outcome"] == "automatic"
    assert Run(definition, MemoryRuntime(), run_id=2).start(amount="120.00", tax_id=None)["outcome"] == "manual"
    assert Run(definition, MemoryRuntime(), run_id=3).start(amount="900.00", tax_id="12")["outcome"] == "manual"
