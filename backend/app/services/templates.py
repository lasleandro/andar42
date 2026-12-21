"""Project templates the platform offers. A project records the template and version it was created from.

A template lives in `templates/<directory>/`: `template.yaml` (case codes, Drive folders, how entries are linked, the
fields of its spreadsheets), `flows/*.yaml` (its flow definitions, published into a project on installation) and
`office.yaml` (the desks of its virtual office).
Only the founder customer's template exists.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from ..config import PROJECT_ROOT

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


TEMPLATES: dict[str, Template] = {
    "oficios": Template(key="oficios", version="1", name="Ofícios e controladoria", directory="juridico_oficios"),
}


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
