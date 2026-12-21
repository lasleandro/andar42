"""Project templates the platform offers. A project records the template and version it was created from.

Only the founder customer's template exists. Its flow definitions arrive with the flow layer (FC3); until then a
project made from it is a named container for carteiras and access grants.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Template:
    key: str
    version: str
    name: str


TEMPLATES: dict[str, Template] = {
    "oficios": Template(key="oficios", version="1", name="Ofícios e controladoria"),
}
