"""The tenant's models: their credentials and every call made with them (roadmap FC5 step 1, MS5).

The key itself is in the secret store; `ModelCredential` keeps which model it is for and what the last check or call
showed, which is what the health data reads. `ModelCall` records each call's tokens, per case when there is one.
"""

from datetime import datetime, timezone

from sqlalchemy import (Boolean, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String,
                        Text, UniqueConstraint, false, text)

from .base import Base

MODEL_PROVIDERS = ("gemini",)
#: `ok`: the last check or call worked. `failing`: it failed for a reason a person must fix (the key, the quota).
#: `unchecked`: never used.
CREDENTIAL_STATES = ("unchecked", "ok", "failing")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class ModelCredential(Base):
    __tablename__ = "model_credentials"
    __table_args__ = (
        UniqueConstraint("tenant_id", "provider", "model", name="uq_model_credentials_model"),
        Index("uq_model_credentials_default", "tenant_id", unique=True, postgresql_where=text("is_default"),
              sqlite_where=text("is_default")),
        CheckConstraint(_in("provider", MODEL_PROVIDERS), name="ck_model_credentials_provider"),
        CheckConstraint(_in("state", CREDENTIAL_STATES), name="ck_model_credentials_state"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    provider = Column(String(32), nullable=False, default="gemini")
    model = Column(String(100), nullable=False)
    #: The model a step uses when its profile is not mapped, or it names none (roadmap MS5): one per tenant.
    is_default = Column(Boolean, nullable=False, default=False, server_default=false())
    state = Column(String(16), nullable=False, default="unchecked")
    #: The category of the last failure (`connectors/model.py`), kept until a call works again.
    last_error = Column(String(40), nullable=True)
    checked_at = Column(DateTime(timezone=True), nullable=True)
    last_success_at = Column(DateTime(timezone=True), nullable=True)
    set_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class ModelCall(Base):
    """One call to the tenant's model: what for, which model, how it ended, its tokens and its time."""

    __tablename__ = "model_calls"
    __table_args__ = (Index("ix_model_calls_case", "tenant_id", "case_id"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    purpose = Column(String(63), nullable=False)
    model = Column(String(100), nullable=False)
    #: `ok`, or the failure's category.
    outcome = Column(String(40), nullable=False)
    input_tokens = Column(Integer, nullable=False, default=0)
    output_tokens = Column(Integer, nullable=False, default=0)
    latency_ms = Column(Integer, nullable=False, default=0)
    case_id = Column(Integer, nullable=True)
    run_id = Column(Integer, nullable=True)
    #: The step that made the call, and the model profile it names (roadmap MS5); none for a check or a call made
    #: outside a flow.
    flow_key = Column(String(63), nullable=True)
    node = Column(String(63), nullable=True)
    profile = Column(String(63), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now, index=True)


#: `complete`: every required field has a value found in the original. `incomplete`: some field is missing, in doubt
#: or not found in the original. `unreadable`: no released document had text to read. `unavailable`: the model
#: could not be used (no key, key refused, quota, provider down).
EXTRACTION_OUTCOMES = ("complete", "incomplete", "unreadable", "unavailable")


class Extraction(Base):
    """One extraction of fields by the tenant's model: from a case's released material, or from one entry's message
    and attachments before any case exists (`entry.extract`, roadmap MS2)."""

    __tablename__ = "extractions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_extractions_tenant_id"),
        CheckConstraint(_in("outcome", EXTRACTION_OUTCOMES), name="ck_extractions_outcome"),
        CheckConstraint("case_id IS NOT NULL OR entry_id IS NOT NULL", name="ck_extractions_owner"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_extractions_case"),
        ForeignKeyConstraint(["tenant_id", "entry_id"], ["entries.tenant_id", "entries.id"],
                             name="fk_extractions_entry"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    case_id = Column(Integer, nullable=True, index=True)
    entry_id = Column(Integer, nullable=True, index=True)
    run_id = Column(Integer, nullable=True)
    outcome = Column(String(16), nullable=False)
    #: The model failure's category, when `unavailable`.
    failure = Column(String(40), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class Evidence(Base):
    """A field the model read, with where it read it: the document (or the entry's message text), the page and the
    excerpt. `located` says the excerpt was found in the original; only then is the excerpt shown as evidence."""

    __tablename__ = "evidence"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "extraction_id"], ["extractions.tenant_id", "extractions.id"],
                             name="fk_evidence_extraction", ondelete="CASCADE"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    extraction_id = Column(Integer, nullable=False, index=True)
    field = Column(String(63), nullable=False)
    value = Column(Text, nullable=True)
    document_id = Column(Integer, nullable=True)
    entry_id = Column(Integer, nullable=True)
    page = Column(Integer, nullable=True)
    excerpt = Column(Text, nullable=True)
    located = Column(Boolean, nullable=False, default=False)
    doubt = Column(Text, nullable=True)
