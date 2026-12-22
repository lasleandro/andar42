"""Messages left in the office room (roadmap EN1): a short note from one member to a colleague, or to an agent's desk
for the people of its station. Not chat: nothing is live, and a message is read when its reader comes in.

The text is the person's words and personal data: it is read only by its recipients (D-EN4), never copied into the
trail, an alert or a log, and never given to an AI model. A desk's message is marked read by one of its readers, for
all of them (D-EN2).
"""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Text

from .base import Base

MAX_BODY = 1000


def _now() -> datetime:
    return datetime.now(timezone.utc)


class OfficeMessage(Base):
    __tablename__ = "office_messages"
    __table_args__ = (
        CheckConstraint("(recipient_user_id IS NULL) <> (recipient_desk IS NULL)", name="ck_office_messages_recipient"),
        CheckConstraint(f"char_length(body) BETWEEN 1 AND {MAX_BODY}", name="ck_office_messages_body"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_office_messages_project"),
        Index("ix_office_messages_person", "tenant_id", "recipient_user_id", "id"),
        Index("ix_office_messages_desk", "tenant_id", "project_id", "recipient_desk", "id"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False)
    project_id = Column(Integer, nullable=False)
    sender_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    #: A person, or an agent's desk (its key in the project's office), never both.
    recipient_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    recipient_desk = Column(String(63), nullable=True)
    body = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    #: When it was read, and by whom: the recipient, or for a desk the one of its readers who read it first.
    read_at = Column(DateTime(timezone=True), nullable=True)
    read_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
