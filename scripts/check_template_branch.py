"""The rule of the template proof: a branch that adds a template changes no platform code.

A template is the lego test of the ontology (ON7 of docs/FINISHED_ROADMAPS/ROADMAP_ONTOLOGY_LEGO_PIECES_2026-12-22.md):
if a new company's work needs a change under ``backend/app`` or ``frontend/src``, the gap belongs in the platform, in
its own branch, before the template. Run once per pull request by the ``Tests`` workflow:

    python scripts/check_template_branch.py origin/main

Exit status 1 names the platform files the branch changed beside the new template.
"""
from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterable

PLATFORM_CODE = ("backend/app/", "frontend/src/")


def added_templates(changes: Iterable[tuple[str, str]]) -> list[str]:
    """Keys of the templates whose ``template.yaml`` the branch adds."""
    return sorted(
        path.split("/")[1]
        for status, path in changes
        if status == "A" and path.startswith("templates/") and path.count("/") == 2
        and path.endswith("/template.yaml"))


def platform_changes(changes: Iterable[tuple[str, str]]) -> list[str]:
    """Platform code paths the branch adds, changes, renames or deletes."""
    return sorted(path for _status, path in changes if path.startswith(PLATFORM_CODE))


def branch_changes(base: str) -> list[tuple[str, str]]:
    """``(status, path)`` of every file changed since the merge base with ``base``; a rename counts both paths."""
    out = subprocess.run(
        ["git", "diff", "--name-status", f"{base}...HEAD"], check=True, capture_output=True, text=True).stdout
    changes = []
    for line in out.splitlines():
        status, *paths = line.split("\t")
        changes.extend((status[0], path) for path in paths)
    return changes


def main(argv: list[str] | None = None) -> int:
    """Check the current branch against ``argv[0]``, the base it will merge into."""
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: check_template_branch.py <base ref>", file=sys.stderr)
        return 2
    changes = branch_changes(args[0])
    templates = added_templates(changes)
    platform = platform_changes(changes)
    if not templates or not platform:
        print(f"template proof: {', '.join(templates) or 'no new template'}; no platform change to refuse")
        return 0
    print(f"The branch adds the template(s) {', '.join(templates)} and changes platform code:", file=sys.stderr)
    for path in platform:
        print(f"  {path}", file=sys.stderr)
    print("Move the platform change to its own branch, merged before the template.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
