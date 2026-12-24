"""Seed the platform's templates from the repository's folders (roadmap WB0 step 2, decision D-WB7).

Each folder of `templates/` is published as its version when that version is not stored yet; a stored version whose
files differ from its folder is reported and left as it is. `templates/digests.json` records the files of each
version the repository has published, so a change to a folder without a new version fails `--check` (run by the
tests) before it reaches a database.

    conda activate andar42
    python scripts/seed_templates.py            # seed the database in `.env`
    python scripts/seed_templates.py --check    # every folder matches its recorded version; no database
    python scripts/seed_templates.py --record   # record the digest of a new version
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.services.templates import TEMPLATES, TEMPLATES_DIR  # noqa: E402

DIGESTS = TEMPLATES_DIR / "digests.json"


def folder_digests() -> dict[str, dict[str, str]]:
    """The digest of each repository template's files, by key and version."""
    from backend.app.services.template_store import digest

    return {key: {template.version: digest(dict(template.files))} for key, template in sorted(TEMPLATES.items())}


def _recorded(path: Path) -> dict[str, dict[str, str]]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def check(path: Path = DIGESTS) -> list[str]:
    """What keeps the folders from matching their recorded versions: a changed folder needs a new version."""
    recorded = _recorded(path)
    found = []
    for key, versions in folder_digests().items():
        for version, value in versions.items():
            known = recorded.get(key, {}).get(version)
            if known is None:
                found.append(f"{key} {version} is not recorded: run scripts/seed_templates.py --record")
            elif known != value:
                found.append(f"{key} {version} changed after it was recorded: give the folder a new version")
    return found


def record(path: Path = DIGESTS) -> list[str]:
    """Record the versions not recorded yet; a recorded one is never overwritten."""
    recorded = _recorded(path)
    added = []
    for key, versions in folder_digests().items():
        for version, value in versions.items():
            if version not in recorded.setdefault(key, {}):
                recorded[key][version] = value
                added.append(f"{key} {version}")
    path.write_text(json.dumps(recorded, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return added


def seed() -> int:
    from backend.app.core.database import get_session_factory
    from backend.app.services.template_store import TemplateRefused, seed as seed_database

    with get_session_factory()() as db:
        try:
            results = seed_database(db)
        except TemplateRefused as refused:
            for problem in refused.problems:
                print(f"refused: {problem['file']}: {problem['detail']}", file=sys.stderr)
            return 2
        db.commit()
    for result in results:
        print(f"{result['key']} {result['version']}: {result['outcome']}")
    return 1 if any(r["outcome"] == "differs" for r in results) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true", help="compare the folders with their recorded versions")
    action.add_argument("--record", action="store_true", help="record the digest of each new version")
    args = parser.parse_args(argv)
    if args.check:
        found = check()
        for line in found:
            print(line, file=sys.stderr)
        return 1 if found else 0
    if args.record:
        for line in record():
            print(f"recorded {line}")
        return 0
    return seed()


if __name__ == "__main__":
    sys.exit(main())
