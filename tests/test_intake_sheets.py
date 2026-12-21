"""Spreadsheets by business id (roadmap FC4 step 4): a reordered sheet changes nothing, a released row is entered once,
and a row a person edited is not overwritten. Real database; Sheets is the in-memory workspace."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import update

from backend.app.config import Settings
from backend.app.intake_worker import IntakeWorker
from backend.app.models import Connection, SheetBinding
from backend.app.services import channels
from backend.app.services.sheets import SheetLayoutError, _Binding, parse_table, read_intake, write_register
from fake_workspace import FakeWorkspace
from workspace_tenant import Installed

TAB = "Controle"
HEADER = ["Processo", "Cliente", "Situação"]
COLUMNS = {"client": "Cliente", "situation": "Situação"}


def _binding(purpose="intake") -> _Binding:
    return _Binding(1, 1, purpose, "s", TAB, "Processo", COLUMNS, "Situação" if purpose == "intake" else None, "Liberado")


def test_sheet_table_business_id_on_two_rows_is_left_alone():
    table = parse_table([HEADER, ["0001", "Ana", "Liberado"], ["0002", "Bia", ""], ["0001", "Ana", "Liberado"]],
                        _binding())
    assert (sorted(table.rows), table.released, table.ambiguous) == (["0002"], set(), {"0001"})


def test_sheet_table_missing_mapped_column_is_refused():
    with pytest.raises(SheetLayoutError):
        parse_table([["Processo", "Cliente"]], _binding())


# ── On the database ──────────────────────────────────────────────────────────

pg = pytest.mark.postgres


@pytest.fixture
def installed(pg_engine, make_member, memory_secrets, service_account_key):
    return Installed(pg_engine, make_member, key=service_account_key)


def _bind(installed, purpose: str) -> int:
    with installed.db() as db:
        binding = SheetBinding(tenant_id=installed.tenant, project_id=installed.project, connection_id=installed.connection,
                               purpose=purpose, spreadsheet_id=installed.sheet, tab=TAB, key_column="Processo",
                               columns=COLUMNS, release_column="Situação" if purpose == "intake" else None,
                               release_value="Liberado" if purpose == "intake" else None)
        db.add(binding)
        db.flush()
        binding_id = binding.id
        db.commit()
        return binding_id


@pg
def test_sheet_intake_enters_each_released_row_once_and_a_reorder_changes_nothing(installed):
    binding = _bind(installed, "intake")
    workspace = FakeWorkspace()
    workspace.sheets[(installed.sheet, TAB)] = [HEADER, ["0001", "Ana", "Liberado"], ["0002", "Bia", "Pendente"]]

    assert read_intake(installed.sessions, installed.tenant, binding, workspace) == 1
    rows = workspace.sheets[(installed.sheet, TAB)]
    rows[1:] = reversed(rows[1:])
    assert read_intake(installed.sessions, installed.tenant, binding, workspace) == 0

    rows[1][2] = "Liberado"  # "0002" is released now
    assert read_intake(installed.sessions, installed.tenant, binding, workspace) == 1
    assert [(e.source, e.subject, e.fields) for e in installed.entries()] == [
        ("sheet", "0001", {"client": "Ana", "situation": "Liberado"}),
        ("sheet", "0002", {"client": "Bia", "situation": "Liberado"})]


@pg
def test_sheet_register_writes_by_business_id_even_after_a_reorder(installed):
    binding = _bind(installed, "register")
    workspace = FakeWorkspace()
    sheet = workspace.sheets[(installed.sheet, TAB)] = [HEADER, ["0009", "Caio", "Aberto"]]

    def write(values):
        return write_register(installed.sessions, installed.tenant, binding, "0001", values, workspace)

    assert write({"client": "Ana", "situation": "Aberto"}) == "appended"
    assert write({"client": "Ana", "situation": "Aberto"}) == "unchanged"
    sheet[1:] = reversed(sheet[1:])  # a person sorts the sheet: "0001" is now on row 2
    assert write({"client": "Ana", "situation": "Encerrado"}) == "written"

    assert sheet == [HEADER, ["0001", "Ana", "Encerrado"], ["0009", "Caio", "Aberto"]]


@pg
def test_sheet_register_row_edited_by_a_person_is_not_overwritten(installed):
    binding = _bind(installed, "register")
    workspace = FakeWorkspace()
    sheet = workspace.sheets[(installed.sheet, TAB)] = [HEADER]
    write_register(installed.sessions, installed.tenant, binding, "0001", {"client": "Ana", "situation": "Aberto"}, workspace)
    sheet[1][1] = "Ana Souza"  # edited by hand
    workspace.calls.clear()

    outcome = write_register(installed.sessions, installed.tenant, binding, "0001",
                             {"client": "Ana", "situation": "Encerrado"}, workspace)

    assert outcome == "divergent"
    assert sheet[1] == ["0001", "Ana Souza", "Aberto"] and [c[0] for c in workspace.calls] == ["read_sheet"]


@pg
def test_sheet_register_row_removed_by_a_person_is_not_written_again(installed):
    binding = _bind(installed, "register")
    workspace = FakeWorkspace()
    sheet = workspace.sheets[(installed.sheet, TAB)] = [HEADER]
    write_register(installed.sessions, installed.tenant, binding, "0001", {"client": "Ana", "situation": "Aberto"}, workspace)
    del sheet[1]

    assert write_register(installed.sessions, installed.tenant, binding, "0001",
                          {"client": "Ana", "situation": "Encerrado"}, workspace) == "divergent"
    assert sheet == [HEADER]


@pg
def test_intake_drive_push_on_the_intake_sheet_reads_it(pg_engine, installed):
    _bind(installed, "intake")
    with installed.db() as db:
        db.execute(update(Connection).values(checked_at=datetime.now(timezone.utc)))
        db.commit()
    workspace = FakeWorkspace()
    workspace.sheets[(installed.sheet, TAB)] = [HEADER]
    settings = Settings(_env_file=None, pg_local_user="u", pg_local_password="p", hooks_base_url="https://andar42.test")
    worker = IntakeWorker(pg_engine, settings, workspace_for=lambda key, operator: workspace, tenant_id=installed.tenant)
    worker.tick()  # opens the Drive channel on the sheet, reads it (empty)
    workspace.sheets[(installed.sheet, TAB)].append(["0001", "Ana", "Liberado"])
    assert worker.tick() is False  # read a moment ago and no push: not read again yet

    channel_key, token = next((call[2], call[3]) for call in workspace.calls if call[0] == "watch_file")
    with installed.db() as db:
        assert channels.accept(db, channels.DRIVE, channel_key, {"state": "update"}, None, token=token) is None
        db.commit()

    assert worker.tick() is True
    assert [e.subject for e in installed.entries()] == ["0001"]
