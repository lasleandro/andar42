"""Publication rules of a flow definition: one test per rule, and H17 (a missing connection blocks publication)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from backend.app.flows import validator as rules
from backend.app.flows.catalog import Capability, Catalog, NativeFunction
from backend.app.flows.definition import FlowDefinition, parse_definition
from backend.app.ontology.declaration import parse_ontology

FLOWS = Path(__file__).parent / "flows"
CATALOG = Catalog(
    capabilities={
        "mail.send": Capability(connection="google_workspace", inputs={"draft": "ref<draft>"}, protected=True),
        "mail.read": Capability(connection="google_workspace", outputs={"message": "ref<message>"}),
    },
    functions={"count_pages": NativeFunction(run=lambda values: {"pages": 1}, inputs={"document": "ref<document>"},
                                             outputs={"pages": "number"})},
)
CONNECTIONS = {"google_workspace"}


def _data(name: str) -> dict:
    return yaml.safe_load((FLOWS / f"{name}.yaml").read_text(encoding="utf-8"))


def _problems(data: dict, catalog: Catalog = CATALOG, connections=CONNECTIONS) -> set[tuple[str, str | None]]:
    definition = FlowDefinition.model_validate(data)
    return {(problem.rule, problem.node) for problem in rules.validate(definition, catalog, connections)}


@pytest.mark.parametrize("name", ["synthetic_review", "send_reply"])
def test_validate_sound_flow_has_no_problem(name):
    definition = parse_definition((FLOWS / f"{name}.yaml").read_text(encoding="utf-8"))

    assert rules.validate(definition, CATALOG, CONNECTIONS) == []


def _route_to_nowhere(d):
    d["nodes"]["review"]["routes"]["rejected"] = "archive"


def _unknown_input(d):
    d["nodes"]["review"]["bind"] = ["inputs.party_ref"]


def _unknown_function(d):
    d["nodes"]["cool_off"] = {"type": "native.step", "function": "stamp", "next": "done"}


def _value_not_set_on_every_path(d):
    # cool_off is reached only by approval, but done is also reached by rejection: review.decision is set on both;
    # a mail read on one branch is not.
    d["nodes"]["review"]["routes"]["approved"] = "read"
    d["nodes"]["read"] = {"type": "connector.call", "capability": "mail.read",
                          "routes": {"ok": "cool_off", "unknown": "cool_off", "denied": "done"}}
    d["nodes"]["cool_off"] = {"type": "native.step", "function": "count_pages", "inputs": {"document": "read.message"},
                              "next": "done"}


def _separate_from_no_task(d):
    d["nodes"]["review"]["separate_from"] = ["done"]


def _input_not_given(d):
    d["nodes"]["cool_off"] = {"type": "native.step", "function": "count_pages", "next": "done"}


@pytest.mark.parametrize("change,node", [
    (_route_to_nowhere, "review"),
    (_unknown_input, "review"),
    (_unknown_function, "cool_off"),
    (_value_not_set_on_every_path, "cool_off"),
    (_input_not_given, "cool_off"),
    (_separate_from_no_task, "review"),
], ids=["route to no node", "unknown input", "unknown function", "value not set on every path", "input not given",
        "separate_from names no task"])
def test_validate_missing_reference_is_reported(change, node):
    data = _data("synthetic_review")
    change(data)

    assert (rules.MISSING_REFERENCE, node) in _problems(data)


def test_validate_input_of_another_type_is_incompatible():
    data = _data("synthetic_review")
    data["inputs"]["page_count"] = "number"
    data["nodes"]["cool_off"] = {"type": "native.step", "function": "count_pages",
                                 "inputs": {"document": "inputs.page_count"}, "next": "done"}

    assert _problems(data) == {(rules.INCOMPATIBLE_TYPES, "cool_off")}


def test_validate_condition_value_a_choice_never_takes_is_incompatible():
    data = _data("synthetic_review")
    data["nodes"]["review"]["routes"]["approved"] = "check"
    data["nodes"]["check"] = {"type": "decision", "when": [{"ref": "review.decision", "equals": "maybe", "then": "done"}],
                              "otherwise": "cool_off"}

    assert _problems(data) == {(rules.INCOMPATIBLE_TYPES, "check")}


def test_validate_node_no_path_reaches_is_unreachable():
    data = _data("synthetic_review")
    data["nodes"]["review"]["routes"]["approved"] = "done"

    assert _problems(data) == {(rules.UNREACHABLE_NODE, "cool_off")}


@pytest.mark.parametrize("equals,otherwise,problem", [
    (["approved"], None, True),
    (["approved", "rejected"], None, False),
    (["approved"], "done", False),
], ids=["a value uncovered", "every choice covered", "with otherwise"])
def test_validate_condition_without_alternative_is_reported_when_a_value_has_no_way(equals, otherwise, problem):
    data = _data("synthetic_review")
    data["nodes"]["cool_off"]["next"] = "check"
    check = {"type": "decision", "when": [{"ref": "review.decision", "equals": value, "then": "done"} for value in equals]}
    data["nodes"]["check"] = check | ({"otherwise": otherwise} if otherwise else {})

    assert ((rules.CONDITION_WITHOUT_ALTERNATIVE, "check") in _problems(data)) is problem


def test_validate_loop_without_max_visits_is_reported():
    data = _data("send_reply")
    del data["nodes"]["revise"]["max_visits"], data["nodes"]["revise"]["on_limit"]

    assert {rule for rule, _ in _problems(data)} == {rules.LOOP_WITHOUT_LIMIT}


def test_validate_wait_without_owner_is_reported():
    data = _data("synthetic_review")
    del data["nodes"]["cool_off"]["owner"]

    assert _problems(data) == {(rules.WAIT_WITHOUT_OWNER, "cool_off")}


def _no_approval(d):
    del d["nodes"]["send"]["approval"]


def _approval_is_not_a_task(d):
    d["nodes"]["send"]["approval"] = "sent"


def _bypass(d):
    d["nodes"]["revise"]["routes"]["done"] = "send"


def _unbound_content(d):
    d["nodes"]["approve"]["bind"] = ["inputs.case_ref"]


@pytest.mark.parametrize("change", [_no_approval, _approval_is_not_a_task, _bypass, _unbound_content],
                         ids=["no approval", "approval is not a task", "a path skips the approval", "content not bound"])
def test_validate_protected_effect_without_the_right_approval_is_reported(change):
    data = _data("send_reply")
    change(data)

    assert (rules.EFFECT_WITHOUT_APPROVAL, "send") in _problems(data)


def test_validate_missing_connection_blocks_publication():
    """H17: the tenant has no Google Workspace connection, so a flow that sends mail cannot be published."""
    assert _problems(_data("send_reply"), connections=set()) == {(rules.MISSING_CONNECTION, "send")}


def test_validate_subflow_outcome_without_route_is_reported():
    child = parse_definition((FLOWS / "send_reply.yaml").read_text(encoding="utf-8"))
    catalog = Catalog(capabilities=CATALOG.capabilities, flows={("send_reply", 1): child})
    data = _data("synthetic_review")
    data["nodes"]["cool_off"] = {"type": "subflow", "flow": "send_reply", "version": 1,
                                 "inputs": {"case_ref": "inputs.case_ref", "draft_ref": "inputs.case_ref"},
                                 "routes": {"sent": "done", "unknown": "done"}}

    problems = rules.validate(FlowDefinition.model_validate(data), catalog, CONNECTIONS)

    assert [(p.rule, p.node, p.detail) for p in problems] == [
        (rules.MISSING_REFERENCE, "cool_off", "no route for the subflow outcome escalated"),
        # typed references (roadmap ON2): the case given as the draft is caught too
        (rules.INCOMPATIBLE_TYPES, "cool_off", "input draft_ref takes ref<draft>, inputs.case_ref is ref<case>")]


def _typed(given: str, expected: str) -> list[tuple[str, str | None]]:
    """A flow that feeds its input of type `given` to a capability input of type `expected` (roadmap ON2)."""
    catalog = Catalog(capabilities={"object.take": Capability(connection="andar42", inputs={"value": expected})},
                      ontology=parse_ontology("types: {invoice: {attributes: {number: {range: text}}}}"))
    data = {"id": "typed", "version": 1, "title": "Typed", "inputs": {"value": given}, "start": "take", "nodes": {
        "take": {"type": "connector.call", "capability": "object.take", "inputs": {"value": "inputs.value"},
                 "routes": {"ok": "done", "unknown": "done", "denied": "done"}},
        "done": {"type": "conclusion", "outcome": "done"}}}
    return [(p.rule, p.detail) for p in rules.validate(FlowDefinition.model_validate(data), catalog, {"andar42"})]


@pytest.mark.parametrize("given, expected, rule", [
    ("ref<case>", "ref<case>", None),
    ("ref<case>", "ref<draft>", rules.INCOMPATIBLE_TYPES),  # another kernel type
    ("ref<case>", "ref<invoice>", rules.INCOMPATIBLE_TYPES),  # kernel to declared
    ("ref<invoice>", "ref<case>", rules.INCOMPATIBLE_TYPES),  # declared to kernel
    ("ref<nothing>", "ref<nothing>", rules.UNKNOWN_TYPE),
    ("external", "ref<case>", rules.INCOMPATIBLE_TYPES),
    ("reference", "reference", rules.UNKNOWN_TYPE),  # the untyped reference of earlier versions
])
def test_validate_typed_references(given, expected, rule):
    problems = _typed(given, expected)

    assert {found for found, _ in problems} == ({rule} if rule else set())


def test_validate_decision_comparing_a_reference_with_a_literal_is_incompatible():
    data = {"id": "typed", "version": 1, "title": "Typed", "inputs": {"case": "ref<case>"}, "start": "check", "nodes": {
        "check": {"type": "decision", "when": [{"ref": "inputs.case", "equals": "12", "then": "done"}],
                  "otherwise": "done"},
        "done": {"type": "conclusion", "outcome": "done"}}}

    problems = rules.validate(FlowDefinition.model_validate(data), Catalog(), set())

    assert [(p.rule, p.node) for p in problems] == [(rules.INCOMPATIBLE_TYPES, "check")]


def test_parse_definition_malformed_reference_type_refused():
    from backend.app.flows.definition import DefinitionError

    data = _data("synthetic_review") | {"inputs": {"case_ref": "ref<Case>"}}
    with pytest.raises(DefinitionError):
        parse_definition(yaml.safe_dump(data))


def _decision(inputs: dict[str, str], when: list[dict], otherwise: str | None = "done") -> list[tuple[str, str | None]]:
    """The problems of a flow that decides on its inputs (roadmap MS1)."""
    check = {"type": "decision", "when": when} | ({"otherwise": otherwise} if otherwise else {})
    data = {"id": "decide", "version": 1, "title": "Decide", "inputs": inputs, "start": "check",
            "nodes": {"check": check, "done": {"type": "conclusion", "outcome": "done"}}}
    return [(p.rule, p.node) for p in rules.validate(FlowDefinition.model_validate(data), Catalog(), set())]


@pytest.mark.parametrize("kind, test, fits", [
    ("number", {"above": 3}, True),
    ("money", {"below": "1500.00"}, True),
    ("money", {"above": "lots"}, False),
    ("date", {"above": "2026-12-01"}, True),
    ("date", {"below": "next week"}, False),
    ("text", {"above": 3}, False),  # only numbers, money and dates are ordered
    ("text", {"in": ["a", "b"]}, True),
    ("number", {"in": ["a"]}, False),
    ("ref<case>", {"present": True}, True),  # any value may be asked whether it is there
], ids=["number above", "money below", "money above a word", "date above", "date below a word", "text above",
        "text in", "number in texts", "reference present"])
def test_validate_decision_operator_fits_the_value_type(kind, test, fits):
    problems = _decision({"value": kind}, [{"ref": "inputs.value", **test, "then": "done"}])

    assert (problems == []) is fits
    assert all(problem == (rules.INCOMPATIBLE_TYPES, "check") for problem in problems)


def test_validate_decision_all_checks_each_test():
    when = [{"all": [{"ref": "inputs.amount", "above": 10}, {"ref": "inputs.name", "below": 3}], "then": "done"}]

    assert _decision({"amount": "money", "name": "text"}, when) == [(rules.INCOMPATIBLE_TYPES, "check")]


def test_validate_present_may_read_a_value_not_set_on_every_path():
    data = _data("synthetic_review")
    data["nodes"]["review"]["routes"]["approved"] = "read"
    data["nodes"]["read"] = {"type": "connector.call", "capability": "mail.read",
                             "routes": {"ok": "check", "unknown": "check", "denied": "check"}}
    data["nodes"]["check"] = {"type": "decision", "when": [{"ref": "read.message", "present": True, "then": "cool_off"}],
                              "otherwise": "done"}

    assert _problems(data) == set()
    data["nodes"]["check"]["when"][0] = {"ref": "read.message", "equals": "x", "then": "cool_off"}
    assert (rules.MISSING_REFERENCE, "check") in _problems(data)


def test_validate_condition_in_covering_every_choice_needs_no_alternative():
    data = _data("synthetic_review")
    data["nodes"]["cool_off"]["next"] = "check"
    data["nodes"]["check"] = {"type": "decision", "when": [
        {"ref": "review.decision", "in": ["approved", "rejected"], "then": "done"}]}

    assert (rules.CONDITION_WITHOUT_ALTERNATIVE, "check") not in _problems(data)
