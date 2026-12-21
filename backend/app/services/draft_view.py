"""What the panel shows of drafts and sends (roadmap FC5 steps 5, 6 and 8).

**In a task.** The run's draft: its document, the fields filled and those without a source, the recipients and the
subject. For an approval, the version it binds (the one whose digest is the task's content digest) with its
differences from the version before: the approver sees exactly what they approve.

**In a case (H16).** Each send of the case reconstructed from its records: the rule (flow, version, node and
capability, and the providência rules of its class), the author of the draft, the version sent, the approval and the
receipt. The message body is not part of it.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..models import Draft, DraftVersion, FlowEffect, FlowRun, FlowTask, FlowVersion, FollowUp, User
from . import drafts
from .answer_actions import SEND_CAPABILITY

TEXT_LIMIT = 50_000


class DraftRefused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _email(db: Session, user_id: int | None) -> str | None:
    return db.scalar(select(User.email).where(User.id == user_id)) if user_id else None


def _version(version: DraftVersion) -> dict[str, Any]:
    return {"id": version.id, "revision_id": version.revision_id, "digest": version.digest,
            "created_at": version.created_at.isoformat()}


def draft_body(db: Session, draft: Draft) -> dict[str, Any]:
    versions = list(db.scalars(select(DraftVersion).where(DraftVersion.draft_id == draft.id).order_by(DraftVersion.id)))
    return {"id": draft.id, "status": draft.status, "manual": draft.manual, "simulated": draft.simulated,
            "document_url": f"{drafts.DOCS_URL}{draft.document_id}/edit" if draft.document_id else None,
            "fields": [{"name": name, "value": value} for name, value in draft.fields.items()],
            "recipients": list(draft.recipients), "subject": draft.subject, "sent_by": draft.sent_by,
            "sent_at": draft.sent_at.isoformat() if draft.sent_at else None, "versions": [_version(v) for v in versions]}


def for_task(db: Session, task: FlowTask) -> dict[str, Any] | None:
    """The run's draft as the task's person sees it; for an approval, the version it binds and what changed."""
    draft = db.scalar(select(Draft).where(Draft.run_id == task.run_id))
    if draft is None:
        return None
    body = draft_body(db, draft)
    digests = set((task.content_digests or {}).values())
    if not digests:
        return body
    versions = list(db.scalars(select(DraftVersion).where(DraftVersion.draft_id == draft.id).order_by(DraftVersion.id)))
    bound = next((v for v in versions if v.digest in digests), None)
    if bound is not None:
        before = next((v for v in reversed(versions) if v.id < bound.id), None)
        body["review"] = _version(bound) | {"text": bound.text[:TEXT_LIMIT],
                                            "differences": drafts.differences(before.text if before else "", bound.text)}
    return body


def update(db: Session, principal: Principal, task: FlowTask, document_link: str | None,
           recipients: list[str] | None) -> Draft | None:
    """A person working the open task links a document they wrote, or sets the recipients. None when the run has no
    draft; the caller commits. A change after an approval makes its digest stale: the send is refused and reviewed
    again."""
    draft = db.scalar(select(Draft).where(Draft.run_id == task.run_id).with_for_update())
    if draft is None:
        return None
    if task.status != "open":
        raise DraftRefused(error_codes.TASK_NOT_OPEN)
    if draft.status == "sent":
        raise DraftRefused(error_codes.CONFLICT)
    if document_link is not None:
        document = drafts.document_id_of(document_link)
        if document is None:
            raise DraftRefused(error_codes.VALIDATION_FAILED)
        drafts.link_document(db, draft, principal.user_id, document)
    if recipients is not None:
        drafts.set_recipients(db, draft, principal.user_id, recipients)
    return draft


def _send_record(db: Session, draft: Draft, effect: FlowEffect, run: FlowRun, flow: FlowVersion,
                 settings: dict) -> dict[str, Any]:
    receipt = effect.receipt or {}
    approval = db.get(FlowTask, effect.approval_task_id) if effect.approval_task_id else None
    writer = draft.written_by or db.scalar(
        select(FlowTask.decided_by).where(FlowTask.run_id == run.id, FlowTask.status == "decided",
                                          FlowTask.role == settings["drafting"]["writer_role"])
        .order_by(FlowTask.decided_at.desc()).limit(1))
    version = db.scalar(select(DraftVersion).where(DraftVersion.draft_id == draft.id,
                                                   DraftVersion.digest == receipt.get("executed_digest")))
    return {
        "draft_id": draft.id, "effect_id": effect.id, "simulated": bool(receipt.get("simulated")),
        "rule": {"flow": flow.flow_key, "flow_version": flow.version, "node": effect.node, "visit": effect.visit,
                 "capability": effect.capability, "message_class": draft.message_class,
                 "follow_up_rules": [r["rule"] for r in settings.get("follow_ups", [])
                                     if r["message_class"] == draft.message_class]},
        "author": {"email": _email(db, writer), "manual_document": draft.manual},
        "version": {"id": version.id if version else None, "revision_id": version.revision_id if version else None,
                    "digest": receipt.get("executed_digest")},
        "approval": None if approval is None else {
            "task_id": approval.id, "approved_by": _email(db, approval.decided_by),
            "decided_at": approval.decided_at.isoformat() if approval.decided_at else None,
            "digest": receipt.get("approved_digest"), "matches": receipt.get("matches_approval")},
        "receipt": {"status": effect.status, "refusal": receipt.get("refusal"), "reference": receipt.get("reference"),
                    "settled_by_lookup": bool(receipt.get("settled_by_lookup")),
                    "completed_at": effect.completed_at.isoformat() if effect.completed_at else None},
        "follow_ups": [{"rule": f.rule, "due_at": f.due_at.isoformat(), "status": f.status, "manual": f.manual}
                       for f in db.scalars(select(FollowUp).where(FollowUp.draft_id == draft.id))],
    }


def sends_of_case(db: Session, case_id: int, settings: dict) -> list[dict[str, Any]]:
    """Every attempt to send an answer of the case, oldest first, and the sends recorded as made by hand."""
    records = []
    for draft in db.scalars(select(Draft).where(Draft.case_id == case_id).order_by(Draft.id)):
        run = db.get(FlowRun, draft.run_id)
        flow = db.get(FlowVersion, run.flow_version_id)
        effects = db.scalars(select(FlowEffect).where(FlowEffect.run_id == run.id, FlowEffect.capability == SEND_CAPABILITY)
                             .order_by(FlowEffect.id))
        records += [_send_record(db, draft, effect, run, flow, settings) for effect in effects]
        if draft.sent_by == "manual":
            records.append({"draft_id": draft.id, "manual_send": True, "sent_at": draft.sent_at.isoformat()})
    return records
