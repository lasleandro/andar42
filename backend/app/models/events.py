"""The office's operational events (roadmap EV0): what happened in the work, told to the people who do it.

Beside the audit trail, not instead of it: the trail is the compliance evidence of every state change; an event is the
operation as the office reads it, including what no person changed (an arrival, an agent's verdict). The vocabulary
is closed (`services/office_events.py`); words and names are resolved when read, never stored.

Append-only: the application role may not update or delete a row (`backend/migrations/env.py`). The ids it points at
(case, entry, run, task, people) carry no foreign key on purpose: an event keeps saying what it recorded after the row
it points at is gone, and the reader shows a missing row as removed.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String
from sqlalchemy.orm import relationship

from ..ontology.kernel import KERNEL_TYPES
from .base import Base

ACTOR_KINDS = ("member", "agent", "external", "system")
VERBS = (
    # Arrival and routing
    "received", "proposed", "routed", "assigned", "taken", "reassigned",
    # People
    "decided", "updated",
    # The work item
    "created", "opened", "linked", "closed", "reopened", "cancelled",
    # The agents' work
    "extracted", "produced", "validated", "stored", "recorded",
    # Outside
    "requested", "sent", "confirmed", "executed", "scheduled",
    # Time and attention
    "expired", "escalated",
    # Runs
    "paused", "resumed", "completed", "failed",
)
#: The kernel types of the ontology (`ontology/kernel.py`), in the order of the table's check constraint, and `object`
#: for an object of a type the template declares (its type key is in the event's `details`, roadmap ON3 step 3).
OBJECT_TYPES = tuple(KERNEL_TYPES) + ("object",)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class OfficeEvent(Base):
    """One thing that happened in a project's work: who (`actor_*`) did what (`verb`) to what (`object_*`), where it
    went (`to_*`), in which case, entry, run and node."""

    __tablename__ = "office_events"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_office_events_project"),
        CheckConstraint(_in("actor_kind", ACTOR_KINDS), name="ck_office_events_actor_kind"),
        CheckConstraint(_in("verb", VERBS), name="ck_office_events_verb"),
        CheckConstraint(_in("object_type", OBJECT_TYPES), name="ck_office_events_object_type"),
        CheckConstraint("(actor_kind = 'member') = (actor_user_id IS NOT NULL)", name="ck_office_events_member"),
        CheckConstraint("(actor_kind IN ('agent', 'external')) = (actor_ref IS NOT NULL)", name="ck_office_events_ref"),
        Index("ix_office_events_feed", "tenant_id", "project_id", "id"),
        Index("ix_office_events_case", "tenant_id", "case_id", "id"),
        Index("ix_office_events_entry", "tenant_id", "entry_id"),
        Index("ix_office_events_continuity", "tenant_id", "case_id", "to_role"),
        Index("ix_office_events_occurred", "tenant_id", "occurred_at"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    project_id = Column(Integer, nullable=False)
    carteira_id = Column(Integer, nullable=True)
    case_id = Column(Integer, nullable=True)
    entry_id = Column(Integer, nullable=True)
    run_id = Column(Integer, nullable=True)
    task_id = Column(Integer, nullable=True)
    node = Column(String(200), nullable=True)
    actor_kind = Column(String(16), nullable=False)
    actor_user_id = Column(Integer, nullable=True)
    #: The agent's desk key, or what an external actor came from (`entry:7`, whose sender is read when shown).
    actor_ref = Column(String(128), nullable=True)
    verb = Column(String(32), nullable=False)
    object_type = Column(String(16), nullable=False)
    object_id = Column(String(128), nullable=True)
    #: A term of the project's template vocabulary (`vocabulary.yaml`), resolved in the reader's language.
    term_key = Column(String(64), nullable=True)
    #: A decision key, a call's result (`ok`, `unknown`, `denied`), a run's outcome or an assignment's reason.
    outcome = Column(String(63), nullable=True)
    #: The function (department) the event is about: where a task was routed or assigned, or whose task was decided.
    to_role = Column(String(63), nullable=True)
    to_user_id = Column(Integer, nullable=True)
    details = Column(JSON, nullable=False, default=dict)
    cause = Column(String(128), nullable=True)
    #: The audit row of the same change, when there is one.
    audit_event_id = Column(Integer, ForeignKey("audit_events.id"), nullable=True)
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=_now)

    audit_event = relationship("AuditEvent")
