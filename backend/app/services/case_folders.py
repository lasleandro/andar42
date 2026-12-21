"""Filing a case in the tenant's Drive (roadmap FC4 step 5): its folder, the template's subfolders, and the originals.

Everything created carries an app property (the case code, the subfolder's slot, the document's id), and is looked
for by that property before it is created. An opening cut short at any point (a folder made, its id not recorded) is
completed on the next attempt with the same folder and files, never a second set. Ids are recorded as each step
ends; Google is called outside any transaction.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from sqlalchemy import select

from ..connectors.workspace import Workspace
from ..core.database import tenant_transaction
from ..models import Case, DocumentReference, Entry, Project

CASE_PROPERTY = "andar42_case"
SLOT_PROPERTY = "andar42_slot"
DOCUMENT_PROPERTY = "andar42_document"


class CaseFolderError(Exception):
    """The project has no Drive root folder configured."""


@dataclass(frozen=True)
class _Original:
    document_id: int
    mailbox: str
    message_id: str
    part_id: str
    filename: str
    mime_type: str


def _ensure_folder(workspace: Workspace, parent: str, key: str, value: str, name: str) -> str:
    return workspace.find_child(parent, key, value) or workspace.create_folder(name, parent, {key: value})


def file_case(sessions, tenant_id: int, case_id: int, workspace: Workspace, subfolders: list[str],
              originals_slot: str) -> str:
    """The case's folder, with its subfolders and every original of its entries filed in `originals_slot`."""
    with tenant_transaction(sessions, tenant_id) as db:
        case = db.get(Case, case_id)
        root = db.get(Project, case.project_id).settings.get("drive_root_folder_id")
        code, name, folder = case.code, f"{case.code} {case.title}"[:255], case.drive_folder_id
        originals = [_Original(d.id, *e.source_key.split(":", 1), d.origin_key, d.filename, d.mime_type)
                     for d, e in db.execute(select(DocumentReference, Entry).join(Entry, Entry.id == DocumentReference.entry_id)
                                            .where(Entry.case_id == case_id, Entry.source == "gmail",
                                                   DocumentReference.drive_file_id.is_(None))
                                            .order_by(DocumentReference.id)).tuples()]
    if not root:
        raise CaseFolderError("drive_root_folder_id is not set")
    if folder is None:
        folder = _ensure_folder(workspace, root, CASE_PROPERTY, code, name)
        with tenant_transaction(sessions, tenant_id) as db:
            db.get(Case, case_id).drive_folder_id = folder
    slots = {slot: _ensure_folder(workspace, folder, SLOT_PROPERTY, slot, slot) for slot in subfolders}
    target = slots.get(originals_slot, folder)
    for original in originals:
        _file(sessions, tenant_id, workspace, target, original)
    return folder


def _file(sessions, tenant_id: int, workspace: Workspace, target: str, original: _Original) -> None:
    digest = None
    file_id = workspace.find_child(target, DOCUMENT_PROPERTY, str(original.document_id))
    if file_id is None:
        content = workspace.read_attachment(original.mailbox, original.message_id, original.part_id)
        if content is None:  # the message or the part is gone; the reference stays unfiled
            return
        digest = hashlib.sha256(content).hexdigest()
        file_id = workspace.upload_file(target, original.filename, original.mime_type, content,
                                        {DOCUMENT_PROPERTY: str(original.document_id)})
    with tenant_transaction(sessions, tenant_id) as db:
        document = db.get(DocumentReference, original.document_id)
        document.drive_file_id = file_id
        document.sha256 = digest or document.sha256
