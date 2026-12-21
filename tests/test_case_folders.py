"""Reserving a case code and filing the case in Drive (roadmap FC4 step 5). Real database; Drive and Gmail are the
in-memory workspace."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import pytest
from sqlalchemy import select, update

from backend.app.models import Case, DocumentReference, Entry, Project
from backend.app.services.case_folders import CASE_PROPERTY, CaseFolderError, file_case
from backend.app.services.cases import reserve_case
from backend.app.services.mailbox_sync import sync_mailbox
from fake_workspace import FakeWorkspace
from workspace_tenant import Installed

pytestmark = pytest.mark.postgres
SLOTS = ["Originais", "Minutas"]


@pytest.fixture
def installed(pg_engine, make_member):
    installed = Installed(pg_engine, make_member)
    with installed.db() as db:
        db.execute(update(Project).values(settings={"drive_root_folder_id": "root"}))
        db.commit()
    return installed


def _reserve(installed) -> tuple[str, str]:
    with installed.db() as db:
        case = reserve_case(db, tenant_id=installed.tenant, project_id=installed.project, title="Ofício 77/2026",
                            prefix="OF")
        reserved = case.code, case.status
        db.commit()
        return reserved


def _case_with_an_original(pg_engine, installed, workspace) -> int:
    workspace.deliver(installed.mailboxes[0], attachments=("oficio.pdf",))
    sync_mailbox(pg_engine, installed.tenant, installed.project, installed.connection, installed.mailboxes[0], workspace)
    with installed.db() as db:
        case = reserve_case(db, tenant_id=installed.tenant, project_id=installed.project, title="Ofício 77/2026",
                            prefix="OF")
        db.execute(update(Entry).values(case_id=case.id, status="linked"))
        case_id = case.id
        db.commit()
    return case_id


def _code(installed, case_id: int) -> str:
    with installed.db() as db:
        return db.get(Case, case_id).code


def test_cases_codes_follow_the_projects_counter_for_the_year(installed):
    year = datetime.now(timezone.utc).year
    assert [_reserve(installed), _reserve(installed)] == [(f"OF-{year}-0001", "reserved"), (f"OF-{year}-0002", "reserved")]


def test_case_folder_is_made_once_with_its_subfolders_and_originals(pg_engine, installed):
    workspace = FakeWorkspace()
    case_id = _case_with_an_original(pg_engine, installed, workspace)

    folder = file_case(installed.sessions, installed.tenant, case_id, workspace, SLOTS, "Originais")
    again = file_case(installed.sessions, installed.tenant, case_id, workspace, SLOTS, "Originais")

    assert folder == again
    tree = {item["name"]: item for item in workspace.drive.values()}
    assert sorted(tree) == sorted(["Originais", "Minutas", "oficio.pdf", tree[f"{_code(installed, case_id)} Ofício 77/2026"]["name"]])
    original = tree["oficio.pdf"]
    assert workspace.drive[original["parent"]]["name"] == "Originais"
    with installed.db() as db:
        document = db.scalars(select(DocumentReference)).one()
        assert db.get(Case, case_id).drive_folder_id == folder
    assert document.sha256 == hashlib.sha256(original["content"]).hexdigest()


def test_case_folder_retry_after_the_link_write_failed_completes_the_same_folder(pg_engine, installed):
    """The roadmap's check: the folder exists at Google, its id was never recorded; the retry finds it by its tag."""
    workspace = FakeWorkspace()
    case_id = _case_with_an_original(pg_engine, installed, workspace)
    create = workspace.create_folder

    def create_then_fail(name, parent_id, properties):
        create(name, parent_id, properties)
        if CASE_PROPERTY in properties:
            workspace.create_folder = create
            raise ConnectionError("cut before the id came back")

    workspace.create_folder = create_then_fail
    with pytest.raises(ConnectionError):
        file_case(installed.sessions, installed.tenant, case_id, workspace, SLOTS, "Originais")

    folder = file_case(installed.sessions, installed.tenant, case_id, workspace, SLOTS, "Originais")

    case_folders = [i for i, item in workspace.drive.items() if CASE_PROPERTY in item["properties"]]
    assert case_folders == [folder]


def test_case_folder_without_a_root_is_refused(pg_engine, installed):
    with installed.db() as db:
        db.execute(update(Project).values(settings={}))
        db.commit()
    workspace = FakeWorkspace()
    case_id = _case_with_an_original(pg_engine, installed, workspace)
    with pytest.raises(CaseFolderError):
        file_case(installed.sessions, installed.tenant, case_id, workspace, SLOTS, "Originais")
    assert workspace.drive == {}
