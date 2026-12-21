"""The ofícios template's intake, end to end (roadmap FC4 step 6 and milestone A; H01, H02, H03).

The office is `oficios_office.Office`. Entries arrive as messages and spreadsheet rows from the template's labelled
samples (`templates/juridico_oficios/samples/intake_samples.yaml`); the intake worker reads them and starts the flow,
the flow worker moves the runs, and a person decides the tasks."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from backend.app.models import Case, Entry, FlowEffect, FlowTask
from backend.app.services.linking import name_key, propose_link
from oficios_office import SAMPLES, TEMPLATE, Office

pytestmark = pytest.mark.postgres


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def test_scenario_h01_message_and_row_together_open_one_case(office):
    """About 1.5 s: two runs go through the whole graph with the Postgres checkpointer, which is the behaviour."""
    expect = SAMPLES["scenarios"]["H01"]["expect"]
    office.message("oficio_1234")
    office.release("oficio_1234")
    office.settle()

    assert office.decide_all("conflict", "cleared") == 2  # one task per entry, decided as they come

    assert office.count(Case, Case.status == "open") == expect["cases_opened"]
    assert len(office.register_rows()) == expect["register_rows"]
    assert len(office.case_folders()) == expect["case_folders"]
    assert office.count(Entry, Entry.status == "linked") == expect["entries_linked"]
    assert office.filed() == ["oficio_1234.pdf"]
    [row] = office.register_rows()
    assert row[1] == SAMPLES["sheet_rows"]["oficio_1234"]["reference"] and row[3].endswith(office.case_folders()[0])


def test_scenario_h02_homonym_waits_for_a_person_and_nothing_is_filed(office):
    expect = SAMPLES["scenarios"]["H02"]["expect"]
    for case in SAMPLES["scenarios"]["H02"]["existing"]:
        office.existing_case(case)
    office.release("homonym")
    office.settle()

    assert [t.node for t in office.open_tasks(expect["open_task"])] == ["triage"]
    assert office.count(Entry, Entry.case_id.is_not(None)) == expect["entries_linked"]
    assert len(office.filed()) == expect["files_filed"] and office.case_folders() == []
    assert office.count(FlowEffect, FlowEffect.capability.in_(["drive.file_case", "sheet.register_case"])) == 0
    with office.db() as db:
        assert db.scalar(select(FlowEffect.receipt).where(FlowEffect.capability == "entry.propose_link")) \
            ["outputs"]["link"] == expect["link"]


def test_scenario_h03_blocked_conflict_writes_nothing_outside(office):
    expect = SAMPLES["scenarios"]["H03"]["expect"]
    office.release("new_matter")
    office.settle()

    office.decide_all("conflict", SAMPLES["scenarios"]["H03"]["decide"]["conflict"])

    assert office.count(Case) == expect["cases"]
    assert office.count(FlowEffect, FlowEffect.capability.in_(["drive.file_case", "sheet.register_case"])) == \
        expect["external_effects"]
    assert office.workspace.drive == {} and office.register_rows() == []
    with office.db() as db:
        assert db.scalars(select(Entry.status)).all() == [expect["entry_status"]]


def test_milestone_a_simulation_opens_the_case_and_only_records_the_writes(pg_engine, make_member, memory_secrets,
                                                                           service_account_key, flow_checkpointer):
    office = Office(pg_engine, make_member, service_account_key, flow_checkpointer, mode="simulation")
    office.message("oficio_1234")
    office.settle()
    office.decide_all("conflict", "cleared")

    with office.db() as db:
        case = db.scalars(select(Case)).one()
        effects = {e.capability: e.receipt for e in db.scalars(select(FlowEffect))}
    assert (case.status, case.simulated) == ("open", True)
    assert effects["drive.file_case"]["simulated"] and effects["sheet.register_case"]["simulated"]
    assert office.workspace.drive == {} and office.register_rows() == []


def test_intake_message_about_a_known_case_is_filed_without_a_task(office):
    office.existing_case("maria_civel")
    reference = SAMPLES["cases"]["maria_civel"]["reference"]
    office.workspace.deliver(office.installed.mailboxes[1], subject=f"Ofício 7/2026 - Processo {reference}",
                             attachments=("oficio_7.pdf",))
    office.settle()

    assert [t.node for t in office.open_tasks("confirm_deadlines")] == ["confirm_deadlines"]  # FC5: the deadlines
    assert office.count(FlowTask) == 1
    assert office.count(Entry, Entry.status == "linked", Entry.case_id.is_not(None)) == 1
    assert office.filed() == ["oficio_7.pdf"] and len(office.register_rows()) == 1


def test_propose_link_two_cases_with_the_reference_is_doubtful(office):
    office.existing_case("maria_civel")
    reference = SAMPLES["cases"]["maria_civel"]["reference"]
    with office.db() as db:
        db.add(Case(tenant_id=office.tenant, project_id=office.project, code="OF-2025-dup", reference=reference,
                    title="dup", status="open"))
        entry = Entry(tenant_id=office.tenant, project_id=office.project, source="sheet", source_key="k",
                      subject="L1", fields={"reference": reference}, received_at=datetime.now(timezone.utc))
        db.add(entry)
        db.flush()
        link = propose_link(db, entry, TEMPLATE["link"]["reference_pattern"])
    assert (link.outcome, link.case_id, link.reference) == ("doubtful", None, reference)


def test_name_key_ignores_case_accents_and_spaces():
    assert name_key("  JOÃO   da Conceição ") == "joao da conceicao"
