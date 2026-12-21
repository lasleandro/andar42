"""Write the published JSON Schema of a flow definition, from the models in `backend/app/flows/definition.py`.

Run it after changing those models; `tests/test_flow_definition.py` fails while the file is out of step.

    conda activate andar42
    python scripts/export_flow_schema.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.flows.definition import definition_json_schema  # noqa: E402

SCHEMA_FILE = Path(__file__).resolve().parents[1] / "backend" / "app" / "flows" / "flow_definition.schema.json"


def schema_text() -> str:
    """The schema file's content."""
    return json.dumps(definition_json_schema(), indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    SCHEMA_FILE.write_text(schema_text(), encoding="utf-8")
    print(f"wrote {SCHEMA_FILE.relative_to(SCHEMA_FILE.parents[3])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
