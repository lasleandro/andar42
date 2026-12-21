"""Alerts to people about a case (roadmap FC5 step 4): one row per recipient.

Creation, delivery and acknowledgement are recorded apart (`created_at`, `delivered_at`, `acknowledged_at`): a
message sent does not prove it was read. An alert not acknowledged in time is escalated once, to new rows for the
substitutes that point back to it.
"""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String

from .base import Base

ALERT_KINDS = ("milestone", "urgent")
#: `scheduled`: waits for `send_at`. `delivered`: sent by `channel`, waiting for acknowledgement. `acknowledged`.
#: `escalated`: not acknowledged in time; its substitutes were alerted. `failed`: no channel could deliver it.
#: `cancelled`: its deadline was revised before it was sent.
ALERT_STATUSES = ("scheduled", "delivered", "acknowledged", "escalated", "failed", "cancelled")
ALERT_CHANNELS = ("chat", "email")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(_in("kind", ALERT_KINDS), name="ck_alerts_kind"),
        CheckConstraint(_in("status", ALERT_STATUSES), name="ck_alerts_status"),
        CheckConstraint(f"channel IS NULL OR {_in('channel', ALERT_CHANNELS)}", name="ck_alerts_channel"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_alerts_case"),
        Index("ix_alerts_due", "tenant_id", "status", "send_at"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, nullable=False, index=True)
    deadline_id = Column(Integer, nullable=True, index=True)
    kind = Column(String(16), nullable=False)
    #: What the alert is about, as the template names it (a deadline kind, or `at_limit`).
    subject_key = Column(String(63), nullable=False)
    #: The date the alert is about (the deadline's), shown on the card.
    due_at = Column(DateTime(timezone=True), nullable=True)
    recipient_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    send_at = Column(DateTime(timezone=True), nullable=False)
    #: How long after delivery the recipient has to acknowledge before the alert escalates; None: never escalates.
    ack_within_minutes = Column(Integer, nullable=True)
    status = Column(String(16), nullable=False, default="scheduled")
    channel = Column(String(8), nullable=True)
    attempts = Column(Integer, nullable=False, default=0)
    escalation_of = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    escalated_at = Column(DateTime(timezone=True), nullable=True)
