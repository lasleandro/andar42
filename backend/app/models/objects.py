"""Objects of the types a template declares (roadmap ON1): an invoice, a supplier, a contract.

A declared type never adds a table (D-ON2): its objects are rows here, their attributes kept in append-only
revisions validated against the type's schema (`ontology/schemas.py`) before insert. The object row says where the
object is now (its state, its current revision); a revision is never changed or removed, so a confirmed value still
shows what it was derived from and the evidence the reviewer saw. Links are typed by the template's `links`; a removed
link keeps its row, with when and by whom it was removed. All three tables are under row-level security, by tenant.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String
from sqlalchemy import UniqueConstraint

from .base import Base

#: `declared`: given by a person or an action as a fact. `proposed`: suggested (by the model), waiting for a person.
#: `confirmed`: a person confirmed or corrected a proposal (Kirya labels facts the same way).
#: `accepted`: a rule took the proposed values without a person (roadmap MS4).
REVISION_BASES = ("declared", "proposed", "confirmed", "accepted")
#: What a revision was derived from.
DERIVATIONS = ("extraction", "revision", "entry")
ACTOR_KINDS = ("member", "agent", "external", "system")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class DeclaredObject(Base):
    """One object of a declared type, in a case (`case_id`) or across the project's cases (no case)."""

    __tablename__ = "objects"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_objects_tenant_id"),
        UniqueConstraint("tenant_id", "project_id", "type_key", "identifier", name="uq_objects_identifier"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_objects_project"),
        ForeignKeyConstraint(["tenant_id", "case_id"], ["cases.tenant_id", "cases.id"], name="fk_objects_case"),
        CheckConstraint(_in("created_by_kind", ACTOR_KINDS), name="ck_objects_actor_kind"),
        Index("ix_objects_case", "tenant_id", "case_id", "type_key"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False)
    case_id = Column(Integer, nullable=True)
    type_key = Column(String(63), nullable=False)
    #: The value of the type's identifier attribute; None for a type identified by its objects' ids.
    identifier = Column(String(255), nullable=True)
    state = Column(String(63), nullable=True)
    current_revision = Column(Integer, nullable=False, default=1)
    created_by_kind = Column(String(16), nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_ref = Column(String(128), nullable=True)
    run_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class ObjectRevision(Base):
    """One version of an object's attributes. Append-only: the application role may not update or delete a row
    (`backend/migrations/env.py`). `evidence` maps an attribute to the `evidence` row that holds its value."""

    __tablename__ = "object_revisions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "object_id", "number", name="uq_object_revisions_number"),
        ForeignKeyConstraint(["tenant_id", "object_id"], ["objects.tenant_id", "objects.id"],
                             name="fk_object_revisions_object"),
        CheckConstraint(_in("basis", REVISION_BASES), name="ck_object_revisions_basis"),
        CheckConstraint(f"derived_from_kind IS NULL OR {_in('derived_from_kind', DERIVATIONS)}",
                        name="ck_object_revisions_derivation"),
        CheckConstraint(_in("actor_kind", ACTOR_KINDS), name="ck_object_revisions_actor_kind"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    object_id = Column(Integer, nullable=False, index=True)
    number = Column(Integer, nullable=False)
    attributes = Column(JSON, nullable=False)
    basis = Column(String(16), nullable=False)
    derived_from_kind = Column(String(16), nullable=True)
    derived_from_id = Column(Integer, nullable=True)
    evidence = Column(JSON, nullable=False, default=dict)
    #: The template version the attributes were validated against.
    template_version = Column(String(32), nullable=False)
    actor_kind = Column(String(16), nullable=False)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_ref = Column(String(128), nullable=True)
    run_id = Column(Integer, nullable=True)
    node = Column(String(200), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class ObjectLink(Base):
    """A link of a declared kind from an object to another object or a kernel record (`to_kind` is `object` or a
    kernel type). Cardinality is checked when a link is added (`services/objects.py`)."""

    __tablename__ = "object_links"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "from_object_id"], ["objects.tenant_id", "objects.id"],
                             name="fk_object_links_from"),
        CheckConstraint(_in("created_by_kind", ACTOR_KINDS), name="ck_object_links_actor_kind"),
        Index("ix_object_links_from", "tenant_id", "from_object_id", "link_key"),
        Index("ix_object_links_to", "tenant_id", "to_kind", "to_id", "link_key"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False)
    link_key = Column(String(63), nullable=False)
    from_object_id = Column(Integer, nullable=False)
    to_kind = Column(String(63), nullable=False)
    to_id = Column(Integer, nullable=False)
    created_by_kind = Column(String(16), nullable=False)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_ref = Column(String(128), nullable=True)
    run_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    removed_at = Column(DateTime(timezone=True), nullable=True)
    removed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
