"""The flow definition schema: the shape of one definition, and its published JSON Schema."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import jsonschema
import pytest
import yaml

from backend.app.flows.definition import DefinitionError, HumanTask, parse_definition
from scripts.export_flow_schema import SCHEMA_FILE, schema_text

SYNTHETIC = (Path(__file__).parent / "flows" / "synthetic_review.yaml").read_text(encoding="utf-8")


def _with(change) -> str:
    """The synthetic flow's YAML after `change` edits its parsed form."""
    data = yaml.safe_load(SYNTHETIC)
    change(data)
    return yaml.safe_dump(data)


def test_parse_definition_synthetic_flow_reads_every_node():
    definition = parse_definition(SYNTHETIC)

    assert definition.start == "review"
    assert list(definition.nodes) == ["review", "cool_off", "done"]
    review = definition.nodes["review"]
    assert isinstance(review, HumanTask)
    assert review.due == timedelta(days=2)
    assert definition.inputs == {"case_ref": "ref<case>"}


BAD_DEFINITIONS = [
    ("not YAML", None, "id: [unclosed", "not YAML"),
    ("not a mapping", None, "- a\n- b\n", "definition"),
    ("unknown node type", lambda d: d["nodes"]["done"].update(type="email.send"), None, "nodes.done"),
    ("unknown field", lambda d: d["nodes"]["review"].update(assignee="ana"), None, "assignee"),
    ("start names no node", lambda d: d.update(start="intake"), None, "start must name a node"),
    ("no nodes", lambda d: d.update(nodes={}), None, "nodes"),
    ("version zero", lambda d: d.update(version=0), None, "version"),
    ("bad node name", lambda d: d["nodes"].update({"Done": d["nodes"].pop("done")}), None, "Done"),
    ("double underscore in a name", lambda d: d["nodes"].update({"a__b": d["nodes"].pop("done")}), None, "a__b"),
    ("route missing for a decision", lambda d: d["nodes"]["review"]["routes"].pop("rejected"), None, "routes must name each decision"),
    ("decision repeated", lambda d: d["nodes"]["review"].update(decisions=["approved", "approved"]), None, "decisions repeat"),
    ("negative due", lambda d: d["nodes"]["review"].update(due="-P1D"), None, "due must be positive"),
    ("zero wait", lambda d: d["nodes"]["cool_off"].update(duration="PT0S"), None, "duration must be positive"),
    ("limit without a way out", lambda d: d["nodes"]["review"].update(max_visits=3), None, "max_visits and on_limit"),
    ("bad reference", lambda d: d["nodes"]["review"].update(bind=["case_ref"]), None, "bind"),
    ("unknown input type", lambda d: d.update(inputs={"case_ref": "pdf"}), None, "inputs"),
    ("connector without all routes", lambda d: d["nodes"].update(
        send={"type": "connector.call", "capability": "mail.send", "routes": {"ok": "done"}}), None, "routes"),
]


@pytest.mark.parametrize("change,text,expected", [case[1:] for case in BAD_DEFINITIONS], ids=[case[0] for case in BAD_DEFINITIONS])
def test_parse_definition_invalid_example_is_rejected(change, text, expected):
    with pytest.raises(DefinitionError) as refused:
        parse_definition(text if text is not None else _with(change))

    assert expected in str(refused.value)


def test_published_schema_file_matches_the_models():
    assert SCHEMA_FILE.read_text(encoding="utf-8") == schema_text(), "run scripts/export_flow_schema.py"


def test_published_schema_accepts_the_synthetic_flow():
    schema = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))

    jsonschema.validate(json.loads(json.dumps(yaml.safe_load(SYNTHETIC))), schema)
