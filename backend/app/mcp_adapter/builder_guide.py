"""The template builder's language guide (roadmap BM2, §3): what an assistant reads to write a correct template.

The overview is hand-written (`builder_guide.md`, kept beside this module); the formats come from the models
themselves, so the guide is always the one of the running platform. Tests check that the overview describes every file
a draft can hold and lists every rule its problems can answer.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Any, Literal

from ..flows.definition import definition_json_schema
from ..ontology.declaration import Ontology
from ..services.template_sections import Settings

GUIDE_URI = "andar42://builder/guide"
Part = Literal["overview", "flow_schema", "ontology_schema", "template_schema"]


@cache
def overview() -> str:
    """The hand-written guide, as Markdown."""
    return (Path(__file__).with_name("builder_guide.md")).read_text(encoding="utf-8")


def part(name: Part) -> dict[str, Any]:
    """One part of the guide: the overview's text, or the JSON Schema of a flow, `ontology.yaml` or `template.yaml`."""
    if name == "overview":
        return {"part": name, "text": overview()}
    schema = {"flow_schema": definition_json_schema, "ontology_schema": Ontology.model_json_schema,
              "template_schema": Settings.model_json_schema}[name]()
    return {"part": name, "schema": schema}
