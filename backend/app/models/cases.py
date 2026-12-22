"""Entries, the documents they bring, and cases (roadmap FC4): what arrived, and what it was linked to.

Every table carries `tenant_id` and is under row-level security; references are composite keys with the tenant.
"""

from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String,
                        Text, UniqueConstraint, text)

from .base import Base

ENTRY_SOURCES = ("gmail", "sheet")
ENTRY_STATUSES = ("new", "started", "linked", "blocked", "discarded")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class Entry(Base):
    """One arrival: a message in a watched mailbox or a row released in a watched spreadsheet. Stored once per source
    and key (a mailbox and Gmail's message id), however many times it is read."""

    __tablename__ = "entries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_entries_tenant_id"),
        UniqueConstraint("tenant_id", "project_id", "source", "source_key", name="uq_entries_source"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_entries_project"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_entries_case",
                             use_alter=True),
        CheckConstraint(_in("source", ENTRY_SOURCES), name="ck_entries_source"),
        CheckConstraint(_in("status", ENTRY_STATUSES), name="ck_entries_status"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    source = Column(String(16), nullable=False)
    #: `mailbox:message id` for a message, `sheet id:business id` for a row.
    source_key = Column(String(512), nullable=False)
    thread_key = Column(String(255), nullable=True)
    sender = Column(String(320), nullable=True)
    subject = Column(String(998), nullable=True)
    body_text = Column(Text, nullable=True)
    #: The row's cells by field (a spreadsheet entry); later, what was extracted from a message.
    fields = Column(JSON, nullable=False, default=dict)
    received_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(16), nullable=False, default="new")
    #: The case it was linked to, once linked.
    case_id = Column(Integer, nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class DocumentReference(Base):
    """A document an entry brought, by reference: where it is (a message part, later a Drive file) and its digest
    once read. The bytes stay in the tenant's Workspace."""

    __tablename__ = "document_references"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_document_references_tenant_id"),
        UniqueConstraint("entry_id", "origin_key", name="uq_document_references_origin"),
        ForeignKeyConstraint(["tenant_id", "entry_id"], ["entries.tenant_id", "entries.id"], name="fk_document_references_entry"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    entry_id = Column(Integer, nullable=False, index=True)
    #: The part id within the message (stable; Gmail's attachment id is not).
    origin_key = Column(String(64), nullable=False)
    filename = Column(String(255), nullable=False)
    mime_type = Column(String(127), nullable=False)
    size = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=True)
    #: The copy filed in the case's folder.
    drive_file_id = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


CASE_STATUSES = ("reserved", "open", "blocked", "closed")


class Case(Base):
    """A case of a project. Its code is reserved before anything is written outside, so an opening cut short is
    completed under the same code (and the same folder) instead of starting a second one."""

    __tablename__ = "cases"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_cases_tenant_id"),
        UniqueConstraint("tenant_id", "project_id", "code", name="uq_cases_code"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_cases_project"),
        ForeignKeyConstraint(["tenant_id", "carteira_id"], ["carteiras.tenant_id", "carteiras.id"], name="fk_cases_carteira"),
        CheckConstraint(_in("status", CASE_STATUSES), name="ck_cases_status"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    carteira_id = Column(Integer, nullable=True, index=True)
    code = Column(String(32), nullable=False)
    #: The business reference the office files it under (a process number), used to link later entries.
    reference = Column(String(255), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    status = Column(String(16), nullable=False, default="reserved")
    #: Restricted until validated: only the people who triage see it (H02).
    restricted = Column(Boolean, nullable=False, default=False)
    #: Opened by a simulated run: nothing was written outside for it.
    simulated = Column(Boolean, nullable=False, default=False)
    drive_folder_id = Column(String(255), nullable=True)
    opened_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class CaseCounter(Base):
    """The last case number given in a project and year."""

    __tablename__ = "case_counters"
    __table_args__ = (
        UniqueConstraint("tenant_id", "project_id", "year", name="uq_case_counters_year"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"],
                             name="fk_case_counters_project"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False)
    year = Column(Integer, nullable=False)
    last = Column(Integer, nullable=False)


class Party(Base):
    """A party of a case, as the entry that opened it named them. Two parties with the same name and different (or
    unknown) documents are homonyms: an entry naming them is not linked without a person (H02)."""

    __tablename__ = "parties"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_parties_case"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    #: The name in lower case without accents, for comparison.
    name_key = Column(String(255), nullable=False, index=True)
    document = Column(String(32), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


#: `proposed`: suggested (by the platform or a person), waiting for confirmation. `active`: confirmed and monitored.
#: `not_applicable`: confirmed as not applying, with its reason. `superseded`: replaced by a later revision, kept.
#: `discarded`: a proposal replaced before it was confirmed.
DEADLINE_STATUSES = ("proposed", "active", "not_applicable", "superseded", "discarded")


class Deadline(Base):
    """One of a case's deadlines (the template names the kinds). A revision is a new row that points to the one it
    replaces, which keeps its value as `superseded`: no deadline is ever changed in place."""

    __tablename__ = "deadlines"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_deadlines_tenant_id"),
        CheckConstraint(_in("status", DEADLINE_STATUSES), name="ck_deadlines_status"),
        CheckConstraint("status <> 'active' OR due_at IS NOT NULL", name="ck_deadlines_active_due"),
        CheckConstraint("status <> 'not_applicable' OR reason IS NOT NULL", name="ck_deadlines_not_applicable_reason"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_deadlines_case"),
        Index("uq_deadlines_proposed", "case_id", "kind", unique=True, postgresql_where=text("status = 'proposed'")),
        Index("uq_deadlines_current", "case_id", "kind", unique=True,
              postgresql_where=text("status IN ('active', 'not_applicable')")),
        Index("ix_deadlines_due", "tenant_id", "kind", "due_at"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, nullable=False, index=True)
    kind = Column(String(63), nullable=False)
    due_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(16), nullable=False, default="proposed")
    revision = Column(Integer, nullable=False, default=1)
    previous_id = Column(Integer, nullable=True)
    #: How the date was reached: the start, the term as written, the unit and whether it was assumed, the policy's
    #: margin, the evidence; or that a person set it.
    basis = Column(JSON, nullable=False, default=dict)
    #: Why the deadline does not apply (`not_applicable`), or a person's note.
    reason = Column(Text, nullable=True)
    proposed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    confirmed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    confirmed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
