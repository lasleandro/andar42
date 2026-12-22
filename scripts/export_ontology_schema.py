"""Write each template's `ontology.schema.json`: the JSON Schema of its declared types, from its `ontology.yaml`
(roadmap ON0 step 3). Run it after changing a template's ontology; `tests/test_ontology_declaration.py` fails while a
file is out of step.

    conda activate andar42
    python scripts/export_ontology_schema.py
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.ontology.schemas import ontology_schema_text  # noqa: E402
from backend.app.services.templates import TEMPLATES, template_ontology  # noqa: E402

SCHEMA_NAME = "ontology.schema.json"


def schema_files() -> dict[Path, str]:
    """The schema file of every template that declares types, with its content."""
    return {template.path / SCHEMA_NAME: ontology_schema_text(template_ontology(key))
            for key, template in TEMPLATES.items() if (template.path / "ontology.yaml").exists()}


def main() -> int:
    for path, text in schema_files().items():
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(path.parents[2])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
