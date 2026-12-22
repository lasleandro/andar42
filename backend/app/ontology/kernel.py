"""The kernel types: what every company's work has and the runtime needs (roadmap ON0 step 1).

The list is closed, like the event verbs: a template never adds a kernel type, it declares its own types in
`ontology.yaml` (`ontology/declaration.py`) and links them to these. Each kernel type keeps its own table; the
relations listed here are the ones the platform keeps in those tables' columns. The event object types
(`models/events.py`) are these keys, plus `object` for a declared type.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class KernelType:
    """A type the platform owns. `table` is where it lives; None for something that lives at a provider and is known
    by the receipts that point to it (a sent message)."""

    description: str
    table: str | None
    identifier: str


@dataclass(frozen=True)
class KernelLink:
    """A relation the platform keeps in a column: `from_type.column` points to a `to_type`."""

    from_type: str
    to_type: str
    column: str


KERNEL_TYPES: Mapping[str, KernelType] = {
    "entry": KernelType("Something that arrived: a message or a released spreadsheet row.", "entries", "id"),
    "case": KernelType("The container of the work about one matter.", "cases", "code"),
    "task": KernelType("A decision asked of a person in a run.", "flow_tasks", "id"),
    "document": KernelType("A file kept for a case, with its digest.", "document_references", "id"),
    "message": KernelType("A message sent outside, known by its receipt.", None, "reference"),
    "deadline": KernelType("A date a case must meet, confirmed by a person.", "deadlines", "id"),
    "alert": KernelType("A notice that a deadline or a case needs attention.", "alerts", "id"),
    "run": KernelType("One run of a published flow version.", "flow_runs", "id"),
    "draft": KernelType("A message or document being prepared, approved before it leaves.", "drafts", "id"),
}

KERNEL_LINKS: tuple[KernelLink, ...] = (
    KernelLink("entry", "case", "case_id"),
    KernelLink("document", "entry", "entry_id"),
    KernelLink("task", "run", "run_id"),
    KernelLink("deadline", "case", "case_id"),
    KernelLink("alert", "case", "case_id"),
    KernelLink("alert", "deadline", "deadline_id"),
    KernelLink("draft", "case", "case_id"),
)


def is_kernel(type_key: str) -> bool:
    return type_key in KERNEL_TYPES
