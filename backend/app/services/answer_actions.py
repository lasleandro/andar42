"""The actions of the answer part of the ofícios flow, as connectors (roadmap FC5 steps 5 to 7): prepare the draft,
write it in Google Docs, read it, send it once approved, confirm an uncertain send, record a send made by hand, and
create the providências.

`mail.send_approved` is the one protected capability: its fingerprint is the digest of what would be sent now (the
document's text as Google holds it, the recipients and the subject), so the runtime sends only while that digest is
the one the approval bound. The message carries a Message-ID made from the effect's key: after a timeout the flow
finds it in the mailbox instead of sending again (H07).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..connectors.workspace import GoogleWorkspace, OutgoingMail, Workspace
from ..core.crypto.tokens import content_digest
from ..core.database import tenant_transaction
from ..flows.effects import CallResult, Connector
from ..models import Case, Connection, Draft, Entry, FlowEffect, FlowRun, FlowTask, Project
from . import drafts
from .case_folders import SLOT_PROPERTY
from .connections import service_account_key
from .intake_actions import InternalAction, Refused, _run_of
from .templates import template_ref, template_settings

DRAFT_PROPERTY = "andar42_draft"
SEND_CAPABILITY = "mail.send_approved"


def message_id_of(key: str) -> str:
    """The Message-ID of the send done with this effect key."""
    return f"<{key}@andar42>"


def _settings_of(db: Session, project_id: int) -> dict[str, Any]:
    return template_settings(template_ref(db.get(Project, project_id)))


# ── Internal ─────────────────────────────────────────────────────────────────


def _prepare(db: Session, entry: Entry, key: str) -> dict:
    if entry.case_id is None:
        raise Refused()
    run = db.get(FlowRun, _run_of(db, key))
    draft = drafts.prepare(db, entry, _settings_of(db, entry.project_id), run.id, run.simulation)
    return {"draft": str(draft.id), "status": "prepared"} if draft else {"draft": "", "status": "skipped"}


@dataclass
class DraftAction:
    """A platform action on one draft, in one transaction of its tenant."""

    sessions: Callable[[], Session]
    act: Callable[[Session, Draft], dict]

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        with tenant_transaction(self.sessions, tenant_id) as db:
            draft = db.get(Draft, int(inputs["draft"])) if str(inputs.get("draft", "")).isdigit() else None
            if draft is None:
                return CallResult("denied")
            try:
                outputs = self.act(db, draft)
            except Refused:
                db.rollback()
                return CallResult("denied")
            return CallResult("ok", outputs, reference=f"draft:{draft.id}")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None  # not recorded by key: doing it again is harmless


def _record_manual(db: Session, draft: Draft) -> dict:
    """The send was made by hand, as the person who reconciled it decided."""
    actor = db.scalar(select(FlowTask.decided_by).where(FlowTask.run_id == draft.run_id, FlowTask.status == "decided")
                      .order_by(FlowTask.decided_at.desc()).limit(1))
    drafts.mark_sent(db, draft, "manual", None, datetime.now(timezone.utc), actor)
    return {}


def _follow_up(db: Session, draft: Draft) -> dict:
    if draft.status != "sent" and not draft.simulated:
        raise Refused()  # no providência for a send not confirmed
    return {"count": drafts.create_follow_ups(db, draft, _settings_of(db, db.get(Case, draft.case_id).project_id),
                                              datetime.now(timezone.utc))}


# ── Workspace ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class _Draft:
    id: int
    case_id: int
    code: str
    folder: str | None
    document_id: str | None
    simulated: bool
    fields: dict
    recipients: tuple[str, ...]
    subject: str
    thread_key: str | None
    mailbox: str
    template_document: str | None
    settings: dict
    key: str
    operator: str


@dataclass
class DraftWorkspaceAction:
    """An action on the project's Workspace for one draft."""

    engine: Engine
    act: Callable[["DraftWorkspaceAction", int, str, _Draft, Workspace], CallResult]
    workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace
    fingerprint_with: Callable[["DraftWorkspaceAction", int, _Draft, Workspace], str] | None = None
    lookup_with: Callable[["DraftWorkspaceAction", int, str, _Draft, Workspace], CallResult | None] | None = None

    @property
    def sessions(self) -> Callable[[], Session]:
        return sessionmaker(bind=self.engine)

    def draft(self, tenant_id: int, draft_id: int) -> _Draft | None:
        with tenant_transaction(self.sessions, tenant_id) as db:
            draft = db.get(Draft, draft_id)
            if draft is None:
                return None
            case, entry = db.get(Case, draft.case_id), db.get(Entry, draft.entry_id)
            project = db.get(Project, case.project_id)
            settings = template_settings(template_ref(project))
            connection = db.scalars(select(Connection).where(Connection.project_id == case.project_id,
                                                             Connection.kind == "google_workspace")).one()
            return _Draft(draft.id, case.id, case.code, case.drive_folder_id, draft.document_id, draft.simulated,
                          dict(draft.fields), tuple(draft.recipients), draft.subject, draft.thread_key,
                          entry.source_key.split(":", 1)[0],
                          (project.settings or {}).get(settings["drafting"]["template_setting"]), settings,
                          service_account_key(db, connection), connection.operator_subject)

    def _with_draft(self, tenant_id: int, inputs: dict[str, Any]) -> tuple[_Draft, Workspace] | None:
        value = str(inputs.get("draft", ""))
        draft = self.draft(tenant_id, int(value)) if value.isdigit() else None
        return (draft, self.workspace_for(draft.key, draft.operator)) if draft else None

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        found = self._with_draft(tenant_id, inputs) if self.fingerprint_with else None
        return self.fingerprint_with(self, tenant_id, *found) if found else content_digest(inputs)

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        found = self._with_draft(tenant_id, inputs)
        return self.act(self, tenant_id, key, *found) if found else CallResult("denied")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        if self.lookup_with is None:
            return None  # doing it again finds what was done
        with tenant_transaction(self.sessions, tenant_id) as db:
            run_id = _run_of(db, key)
            draft_id = db.scalar(select(Draft.id).where(Draft.run_id == run_id))
        found = self._with_draft(tenant_id, {"draft": str(draft_id)}) if draft_id else None
        return self.lookup_with(self, tenant_id, key, *found) if found else None


def _write(action: DraftWorkspaceAction, tenant_id: int, key: str, draft: _Draft, workspace: Workspace) -> CallResult:
    """Copy the office's template into the case's drafts folder and fill it. Found again on a retry."""
    if draft.document_id:
        return CallResult("ok", reference=f"docs:{draft.document_id}")
    if not draft.template_document or not draft.folder:
        return CallResult("denied")
    config = draft.settings["drafting"]
    parent = workspace.find_child(draft.folder, SLOT_PROPERTY, config["folder"]) or draft.folder
    document = workspace.find_child(parent, DRAFT_PROPERTY, str(draft.id))
    if document is None:
        document = workspace.copy_file(draft.template_document, config["name"].format(code=draft.code), parent,
                                       {DRAFT_PROPERTY: str(draft.id)})
        workspace.fill_document(document, drafts.filled(draft.settings, draft.fields))
    with tenant_transaction(action.sessions, tenant_id) as db:
        row = db.get(Draft, draft.id)
        row.document_id = document
        drafts._event(db, row, "written", None)
    return CallResult("ok", reference=f"docs:{document}")


def _check(action: DraftWorkspaceAction, tenant_id: int, key: str, draft: _Draft, workspace: Workspace) -> CallResult:
    """Read the draft: `ready` when a document holds it with no marker left, `missing` or `incomplete` otherwise."""
    if draft.simulated:
        status = "ready"
    elif draft.document_id is None:
        status = "missing"
    else:
        document = workspace.document_text(draft.document_id)
        status = ("missing" if document is None else
                  "incomplete" if drafts.has_markers(draft.settings, document.text) else "ready")
        if document is not None:
            with tenant_transaction(action.sessions, tenant_id) as db:
                row = db.get(Draft, draft.id)
                drafts.record_version(db, row, document.revision_id, document.text)
                if status == "ready" and row.status == "prepared":
                    row.status = "ready"
    return CallResult("ok", {"status": status}, reference=f"draft:{draft.id}")


def _sent_now(action: DraftWorkspaceAction, tenant_id: int, draft: _Draft, workspace: Workspace) -> str:
    """The digest of what would be sent now, kept as a version so the review can show what it approves."""
    document = workspace.document_text(draft.document_id) if draft.document_id else None
    if document is None:
        return content_digest({"draft": draft.id, "document": None})
    with tenant_transaction(action.sessions, tenant_id) as db:
        return drafts.record_version(db, db.get(Draft, draft.id), document.revision_id, document.text).digest


def _send(action: DraftWorkspaceAction, tenant_id: int, key: str, draft: _Draft, workspace: Workspace) -> CallResult:
    """Send the approved draft as a PDF, from the mailbox it came to. The runtime checked the digest just before; the
    revision is read again around the export so an edit in between refuses the send."""
    before = workspace.document_text(draft.document_id) if draft.document_id else None
    pdf = workspace.export_pdf(draft.document_id) if before else None
    after = workspace.document_text(draft.document_id) if pdf else None
    if after is None or after.revision_id != before.revision_id or not draft.recipients:
        return CallResult("denied")
    config = draft.settings["drafting"]
    mail = OutgoingMail(to=draft.recipients, subject=draft.subject, text=config["cover"],
                        attachments=((config["attachment_name"].format(code=draft.code), "application/pdf", pdf),),
                        thread_id=draft.thread_key, message_id=message_id_of(key))
    reference = workspace.send_mail(draft.mailbox, mail)  # EffectUncertain propagates: the runtime records `unknown`
    _mark_sent(action, tenant_id, draft.id, reference)
    return CallResult("ok", {"message": reference}, reference=reference)


def _mark_sent(action: DraftWorkspaceAction, tenant_id: int, draft_id: int, reference: str) -> None:
    with tenant_transaction(action.sessions, tenant_id) as db:
        drafts.mark_sent(db, db.get(Draft, draft_id), "gmail", reference, datetime.now(timezone.utc))


def _find_sent(action: DraftWorkspaceAction, tenant_id: int, key: str, draft: _Draft, workspace: Workspace) -> CallResult | None:
    reference = workspace.find_sent(draft.mailbox, message_id_of(key))
    if reference is None:
        return None
    _mark_sent(action, tenant_id, draft.id, reference)
    return CallResult("ok", {"message": reference}, reference=reference)


def _confirm(action: DraftWorkspaceAction, tenant_id: int, key: str, draft: _Draft, workspace: Workspace) -> CallResult:
    """After a send without an answer: look for the message in the mailbox by the send's key. Never sends."""
    with tenant_transaction(action.sessions, tenant_id) as db:
        run_id = db.scalar(select(Draft.run_id).where(Draft.id == draft.id))
        keys = list(db.scalars(select(FlowEffect.idempotency_key).where(
            FlowEffect.run_id == run_id, FlowEffect.capability == SEND_CAPABILITY, FlowEffect.status == "unknown")))
    for send_key in keys:
        if _find_sent(action, tenant_id, send_key, draft, workspace) is not None:
            return CallResult("ok", {"status": "sent"}, reference=f"draft:{draft.id}")
    return CallResult("ok", {"status": "not_found"}, reference=f"draft:{draft.id}")


def answer_connectors(engine: Engine, workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace) -> dict[str, Connector]:
    sessions = sessionmaker(bind=engine)
    return {
        "draft.prepare": InternalAction(sessions, _prepare),
        "draft.write": DraftWorkspaceAction(engine, _write, workspace_for),
        "draft.check": DraftWorkspaceAction(engine, _check, workspace_for),
        SEND_CAPABILITY: DraftWorkspaceAction(engine, _send, workspace_for, fingerprint_with=_sent_now,
                                              lookup_with=_find_sent),
        "mail.confirm_sent": DraftWorkspaceAction(engine, _confirm, workspace_for),
        "mail.record_manual": DraftAction(sessions, _record_manual),
        "followup.create": DraftAction(sessions, _follow_up),
    }
