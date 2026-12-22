"""Every tool the assistants can call (roadmap MR4 step 1): the families, one line each.

The list is explicit, not discovered, so what Andar 42 exposes to an assistant reads in this file. Adding a tool is a
handler and a spec in its family; adding a family is a module and a line here.
"""

from __future__ import annotations

from .tool_spec import ToolSpec
from .tools import cases, events, indicators, my_work, team, work

FAMILIES = (
    work,        # the flows, where a run is
    my_work,     # the member's queue, cases, history and alerts (MR5)
    indicators,  # the office's numbers
    team,        # the people and agents a manager follows
    cases,       # the cases and the open work
    events,      # what happened
)

SPECS: dict[str, ToolSpec] = {}
for _family in FAMILIES:
    for _spec in _family.TOOLS:
        if _spec.name in SPECS:
            raise RuntimeError(f"two tools are named {_spec.name!r}")
        if not _spec.read_only:
            raise RuntimeError(f"{_spec.name!r} writes: a write tool needs the write branch of the pipeline (roadmap §5)")
        SPECS[_spec.name] = _spec

#: The server's instructions: a short base, then each family's own lines.
INSTRUCTIONS = " ".join((
    "Andar 42 runs the office's workflows. These tools read what the signed-in person can see in the web, and nothing "
    "more: a case missing from an answer may exist and be outside their reach. Nothing can be decided or approved here.",
    *(family.INSTRUCTIONS for family in FAMILIES),
))
