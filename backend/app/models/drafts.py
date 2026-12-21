"""Drafts of an answer, their versions, and the follow-up tasks a confirmed send creates (roadmap FC5 steps 5 to 7).

A draft is a Google Docs document in the case folder, copied from the office's template and filled from the case's
extraction, or written by a person and linked by hand. Each time the flow reads it, the text and Google's revision id
are kept as a version: the review shows the differences between versions, and the approval binds one of them.
"""

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Integer, String,
                        Text, UniqueConstraint)

from .base import Base

#: `prepared`: its fields are computed. `ready`: a document holds it. `sent`: confirmed sent, by Gmail or by hand.
DRAFT_STATUSES = ("prepared", "ready", "sent")
FOLLOW_UP_STATUSES = ("open", "done")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class Draft(Base):
    """The answer a run prepares for one entry of a case: one per run."""

    __tablename__ = "drafts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_drafts_tenant_id"),
        UniqueConstraint("run_id", name="uq_drafts_run"),
        CheckConstraint(_in("status", DRAFT_STATUSES), name="ck_drafts_status"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_drafts_case"),
        ForeignKeyConstraint(["tenant_id", "entry_id"], ["entries.tenant_id", "entries.id"], name="fk_drafts_entry"),
        ForeignKeyConstraint(["tenant_id", "run_id"], ["flow_runs.tenant_id", "flow_runs.id"], name="fk_drafts_run"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, nullable=False, index=True)
    entry_id = Column(Integer, nullable=False)
    run_id = Column(Integer, nullable=False)
    status = Column(String(16), nullable=False, default="prepared")
    #: The template's class of message, which names the follow-up rules that apply once it is sent.
    message_class = Column(String(63), nullable=False)
    #: The Google Docs document; None until it is copied or linked.
    document_id = Column(String(255), nullable=True)
    #: Linked by a person instead of copied from the template (the model or Google was not available).
    manual = Column(Boolean, nullable=False, default=False)
    simulated = Column(Boolean, nullable=False, default=False)
    #: Placeholder -> value filled in, or None when no source supports it (the document shows a marker instead).
    fields = Column(JSON, nullable=False, default=dict)
    recipients = Column(JSON, nullable=False, default=list)
    subject = Column(String(998), nullable=False)
    thread_key = Column(String(255), nullable=True)
    written_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    #: How it went out: `gmail` with Gmail's message id, or `manual` when a person says they sent it.
    sent_by = Column(String(8), nullable=True)
    sent_reference = Column(String(255), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class DraftVersion(Base):
    """The draft's text as the flow read it, once per distinct content."""

    __tablename__ = "draft_versions"
    __table_args__ = (
        UniqueConstraint("draft_id", "digest", name="uq_draft_versions_digest"),
        ForeignKeyConstraint(["tenant_id", "draft_id"], ["drafts.tenant_id", "drafts.id"], name="fk_draft_versions_draft"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    draft_id = Column(Integer, nullable=False, index=True)
    #: Google's revision id of the document when it was read.
    revision_id = Column(String(255), nullable=True)
    #: Digest of what would be sent: text, recipients and subject.
    digest = Column(String(64), nullable=False)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class FollowUp(Base):
    """A providência: the follow-up task a rule of the template creates from a confirmed send. One per send and rule."""

    __tablename__ = "follow_ups"
    __table_args__ = (
        UniqueConstraint("draft_id", "rule", name="uq_follow_ups_rule"),
        CheckConstraint(_in("status", FOLLOW_UP_STATUSES), name="ck_follow_ups_status"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_follow_ups_case"),
        ForeignKeyConstraint(["tenant_id", "draft_id"], ["drafts.tenant_id", "drafts.id"], name="fk_follow_ups_draft"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, nullable=False, index=True)
    draft_id = Column(Integer, nullable=False)
    rule = Column(String(63), nullable=False)
    title = Column(String(255), nullable=False)
    role = Column(String(64), nullable=False)
    due_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(8), nullable=False, default="open")
    #: The send it follows was made by hand, as a person recorded.
    manual = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
