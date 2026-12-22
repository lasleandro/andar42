"""Spreadsheets by business id (roadmap FC4 step 4).

A tab is read whole; its header row names the columns, and each row is known by its business id (the binding's key
column), never by its position, so a reordered sheet changes nothing. A business id found on two rows is ambiguous:
neither row is entered or written. Per business id the platform keeps what the row held when last read (`seen`) and
what it last wrote there (`written`).

- An `intake` tab, read after a Drive push and on the interval, turns each released row into an entry, once.
- A `register` tab is written by business id and column map, as raw text. A row a person edited (or deleted) after
  the platform last wrote it is not overwritten: the write answers `divergent`, and the flow opens a review.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from ..connectors.workspace import Workspace
from ..core.database import tenant_transaction
from ..models import Entry, SheetBinding, SheetRow
from .office_events import received_event

WriteOutcome = Literal["appended", "written", "unchanged", "divergent"]


class SheetLayoutError(Exception):
    """A column the binding names is not in the tab's header."""


@dataclass
class Table:
    header: dict[str, int]
    rows: dict[str, dict[str, str]] = field(default_factory=dict)
    numbers: dict[str, int] = field(default_factory=dict)
    released: set[str] = field(default_factory=set)
    ambiguous: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class _Binding:
    id: int
    project_id: int
    purpose: str
    spreadsheet_id: str
    tab: str
    key_column: str
    columns: dict[str, str]
    release_column: str | None
    release_value: str | None


def _snapshot(binding: SheetBinding) -> _Binding:
    return _Binding(binding.id, binding.project_id, binding.purpose, binding.spreadsheet_id, binding.tab,
                    binding.key_column, dict(binding.columns), binding.release_column, binding.release_value)


def _cell(row: list[str], index: int) -> str:
    return row[index].strip() if index < len(row) else ""


def parse_table(values: list[list[str]], binding: _Binding) -> Table:
    header = {name.strip(): index for index, name in enumerate(values[0] if values else [])}
    needed = [binding.key_column, *binding.columns.values(), *([binding.release_column] if binding.release_column else [])]
    missing = [name for name in needed if name not in header]
    if missing:
        raise SheetLayoutError(f"{len(missing)} mapped column(s) missing from the header")
    table = Table(header)
    for number, row in enumerate(values[1:], start=2):
        key = _cell(row, header[binding.key_column])
        if not key:
            continue
        if key in table.rows:
            table.ambiguous.add(key)
        table.rows[key] = {name: _cell(row, header[column]) for name, column in binding.columns.items()}
        table.numbers[key] = number
        if binding.release_column and _cell(row, header[binding.release_column]) == binding.release_value:
            table.released.add(key)
    for key in table.ambiguous:
        del table.rows[key], table.numbers[key]
        table.released.discard(key)
    return table


def _binding(sessions, tenant_id: int, binding_id: int) -> _Binding:
    with tenant_transaction(sessions, tenant_id) as db:
        return _snapshot(db.get(SheetBinding, binding_id))


# ── Intake ───────────────────────────────────────────────────────────────────


def read_intake(sessions, tenant_id: int, binding_id: int, workspace: Workspace) -> int:
    """Read an intake tab: keep what each row holds, and enter each released row once. Returns the new entries."""
    binding = _binding(sessions, tenant_id, binding_id)
    table = parse_table(workspace.read_sheet(binding.spreadsheet_id, binding.tab), binding)
    now = datetime.now(timezone.utc)
    with tenant_transaction(sessions, tenant_id) as db:
        known = {row.business_id: row for row in db.scalars(select(SheetRow).where(SheetRow.binding_id == binding.id))}
        for key, cells in table.rows.items():
            if key not in known:
                db.add(SheetRow(tenant_id=tenant_id, binding_id=binding.id, business_id=key, seen=cells, seen_at=now))
            elif known[key].seen != cells:
                known[key].seen, known[key].seen_at = cells, now
        entered = 0
        for key in sorted(table.released):
            entry_id = db.scalar(insert(Entry).values(
                tenant_id=tenant_id, project_id=binding.project_id, source="sheet",
                source_key=f"{binding.spreadsheet_id}:{key}"[:512], subject=key[:998], fields=table.rows[key],
                received_at=now, status="new", created_at=now)
                .on_conflict_do_nothing(constraint="uq_entries_source").returning(Entry.id))
            if entry_id is not None:
                received_event(db, tenant_id, binding.project_id, entry_id, "sheet")
                entered += 1
        db.get(SheetBinding, binding.id).read_at = now
        return entered


# ── Register ─────────────────────────────────────────────────────────────────


def _row_of(table: Table, binding: _Binding, business_id: str, values: dict[str, str]) -> list[str]:
    row = [""] * len(table.header)
    row[table.header[binding.key_column]] = business_id
    for name, value in values.items():
        row[table.header[binding.columns[name]]] = value
    return row


def write_register(sessions, tenant_id: int, binding_id: int, business_id: str, values: dict[str, str],
                   workspace: Workspace) -> WriteOutcome:
    """Write the row of `business_id` with `values` (field to text), unless a person changed it since the platform
    last wrote it. The tab is read just before the write, to find the row by its business id."""
    binding = _binding(sessions, tenant_id, binding_id)
    if set(values) - set(binding.columns):
        raise SheetLayoutError("a value names a field the binding does not map")
    with tenant_transaction(sessions, tenant_id) as db:
        last = db.scalar(select(SheetRow.written).where(SheetRow.binding_id == binding.id,
                                                        SheetRow.business_id == business_id))
    table = parse_table(workspace.read_sheet(binding.spreadsheet_id, binding.tab), binding)
    current = table.rows.get(business_id)
    if business_id in table.ambiguous:
        return "divergent"
    if current is None:
        if last is not None:  # the platform wrote this row and a person removed it
            return "divergent"
        workspace.append_row(binding.spreadsheet_id, binding.tab, _row_of(table, binding, business_id, values))
        outcome: WriteOutcome = "appended"
    elif all(current.get(name, "") == value for name, value in values.items()):
        outcome = "unchanged"
    elif last is None or any(current.get(name, "") != value for name, value in last.items()):
        return "divergent"
    else:
        cells = {table.header[binding.columns[name]]: value for name, value in values.items() if current[name] != value}
        workspace.write_cells(binding.spreadsheet_id, binding.tab, table.numbers[business_id], cells)
        outcome = "written"
    now = datetime.now(timezone.utc)
    with tenant_transaction(sessions, tenant_id) as db:
        db.execute(insert(SheetRow).values(tenant_id=tenant_id, binding_id=binding.id, business_id=business_id,
                                           written=values, written_at=now)
                   .on_conflict_do_update(constraint="uq_sheet_rows_business_id",
                                          set_={"written": values, "written_at": now}))
    return outcome
