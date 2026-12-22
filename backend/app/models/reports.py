"""The office's numbers by e-mail (roadmap MR6): who asked for a summary, and each summary sent.

A member with `reports.view` chooses a summary in their office (`ReportSubscription`). Each summary of a period is one
row (`ReportSummary`), unique per member and period, so a restarted worker never sends one twice.
"""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Integer, String, UniqueConstraint

from .base import Base

FREQUENCIES = ("daily", "weekly")
#: `pending`: claimed or waiting for a retry after `retry_at`. `sent`. `failed`: no try could deliver it.
SUMMARY_STATUSES = ("pending", "sent", "failed")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class ReportSubscription(Base):
    """A member's choice: a daily summary at 08:00 in the office's time zone, or a weekly one on Monday at 08:00."""

    __tablename__ = "report_subscriptions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "membership_id", name="uq_report_subscriptions_member"),
        CheckConstraint(_in("frequency", FREQUENCIES), name="ck_report_subscriptions_frequency"),
        ForeignKeyConstraint(["tenant_id", "membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"],
                             name="fk_report_subscriptions_membership", ondelete="CASCADE"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    membership_id = Column(Integer, nullable=False)
    frequency = Column(String(8), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class ReportSummary(Base):
    """One summary for one member and period (`period_key`, such as `daily:2026-12-22`)."""

    __tablename__ = "report_summaries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "membership_id", "period_key", name="uq_report_summaries_period"),
        CheckConstraint(_in("status", SUMMARY_STATUSES), name="ck_report_summaries_status"),
        ForeignKeyConstraint(["tenant_id", "membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"],
                             name="fk_report_summaries_membership", ondelete="CASCADE"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    membership_id = Column(Integer, nullable=False)
    period_key = Column(String(32), nullable=False)
    status = Column(String(16), nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    retry_at = Column(DateTime(timezone=True), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
