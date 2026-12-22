"""Project templates the platform offers. A project records the template and version it was created from.

A template lives in `templates/<directory>/`: `template.yaml` (case codes, Drive folders, how entries are linked, the
fields of its spreadsheets), `flows/*.yaml` (its flow definitions, published into a project on installation) and
`office.yaml` (the desks of its virtual office), `vocabulary.yaml` (its words), `ontology.yaml` (its declared types,
roadmap ON0), `policies.yaml` (its declared policies, ON4) and `plan.yaml` (its case plan, ON5). A template is found by its folder: every directory of `templates/` with a `template.yaml` is one, keyed
by the `key` that file declares, so a new template needs no change in the platform's code (roadmap ON7).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from ..config import PROJECT_ROOT
from ..ontology.declaration import EMPTY, Ontology, parse_ontology
from ..ontology.plan import Plan, parse_plan
from ..ontology.policies import NONE, Policies, parse_policies

TEMPLATES_DIR = PROJECT_ROOT / "templates"


@dataclass(frozen=True)
class Template:
    key: str
    version: str
    name: str
    directory: str

    @property
    def path(self) -> Path:
        return TEMPLATES_DIR / self.directory


def _discover() -> dict[str, Template]:
    """Every template folder, by its key."""
    found: dict[str, Template] = {}
    for path in sorted(TEMPLATES_DIR.glob("*/template.yaml")):
        settings = yaml.safe_load(path.read_text(encoding="utf-8"))
        template = Template(key=settings["key"], version=str(settings["version"]), name=settings["name"],
                            directory=path.parent.name)
        if template.key in found:
            raise ValueError(f"two template folders declare the key {template.key!r}")
        found[template.key] = template
    return found


TEMPLATES: dict[str, Template] = _discover()


@cache
def template_settings(key: str) -> dict[str, Any]:
    """The template's `template.yaml`."""
    return yaml.safe_load((TEMPLATES[key].path / "template.yaml").read_text(encoding="utf-8"))


def template_flows(key: str) -> dict[str, str]:
    """The template's flow definitions, as YAML text, by file name."""
    return {path.stem: path.read_text(encoding="utf-8") for path in sorted((TEMPLATES[key].path / "flows").glob("*.yaml"))}


@cache
def template_office(key: str) -> dict[str, Any]:
    """The template's `office.yaml`: its desks and the flow nodes each holds; empty when it has no office."""
    path = TEMPLATES[key].path / "office.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {"columns": 1, "desks": []}


@cache
def template_ontology(key: str | None) -> Ontology:
    """The template's declared types (`ontology.yaml`); empty for a template without the file, or no template."""
    if key not in TEMPLATES:
        return EMPTY
    path = TEMPLATES[key].path / "ontology.yaml"
    return parse_ontology(path.read_text(encoding="utf-8")) if path.exists() else EMPTY


@cache
def template_policies(key: str | None) -> Policies:
    """The template's declared policies (`policies.yaml`), checked against its types and the product catalog; none
    for a template without the file, or no template."""
    from ..flows.registry import PRODUCT_CATALOG  # the catalog reads the templates: imported when first needed

    if key not in TEMPLATES:
        return NONE
    path = TEMPLATES[key].path / "policies.yaml"
    if not path.exists():
        return NONE
    return parse_policies(path.read_text(encoding="utf-8"), template_ontology(key), PRODUCT_CATALOG.capabilities)


@cache
def template_plan(key: str | None) -> Plan:
    """The template's case plan (`plan.yaml`), with `intake_flow` of `template.yaml` as its intake trigger when the
    plan names none; checked against the template's flows and types. Empty for no template."""
    from ..flows.definition import parse_definition

    if key not in TEMPLATES:
        return Plan()
    flows = {definition.id: definition for definition in map(parse_definition, template_flows(key).values())}
    path = TEMPLATES[key].path / "plan.yaml"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    return parse_plan(text, flows, template_ontology(key), template_settings(key).get("intake_flow"))


def intake_flow(key: str) -> str | None:
    """The flow the project starts for each new entry: the plan's intake trigger."""
    intake = template_plan(key).intake
    return intake.start if intake else None
