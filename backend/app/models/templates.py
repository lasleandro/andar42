"""Templates as data (roadmap WB0): the platform's templates and their versions, built by its operators.

Platform tables, not tenant rows. Row-level security (migration a3c5e7f9b1d2): a platform operator's
transaction (`set_platform_context`) reads and writes them; a tenant's transaction reads only the versions its own
projects installed; the runtime reads a published version's files through `template_bundle(key, version)`. A
published version (or a snapshot) is frozen by the database: an update or a delete of one is refused.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from .base import Base

VISIBILITIES = ("public", "private")
#: A snapshot is a draft's files frozen at one revision, for a simulation in the sandbox tenant (roadmap WB4).
VERSION_STATUSES = ("draft", "published", "snapshot")


def _now() -> datetime:
    return datetime.now(timezone.utc)


class StoredTemplate(Base):
    """A template: its key, its name, and who may install it. A private template was built for one tenant and installs
    only there (decision D-WB3)."""

    __tablename__ = "templates"
    __table_args__ = (
        CheckConstraint("visibility IN ('public', 'private')", name="ck_templates_visibility"),
        CheckConstraint("visibility = 'public' OR for_tenant_id IS NOT NULL", name="ck_templates_private_tenant"),
    )

    key = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False)
    visibility = Column(String(8), nullable=False, default="private")
    for_tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=True, index=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class TemplateVersion(Base):
    """One version of a template: its files (`bundle`), the positions of its flows' nodes (`layout`, kept apart so
    moving a node never changes the process) and its status. A draft is edited with optimistic locking on `revision`;
    publishing freezes it."""

    __tablename__ = "template_versions"
    __table_args__ = (
        UniqueConstraint("template_key", "version", name="uq_template_versions_number"),
        CheckConstraint("status IN ('draft', 'published', 'snapshot')", name="ck_template_versions_status"),
    )

    id = Column(Integer, primary_key=True)
    template_key = Column(String(64), ForeignKey("templates.key"), nullable=False, index=True)
    version = Column(String(32), nullable=False)
    status = Column(String(16), nullable=False, default="draft")
    #: `{"files": {path: text}}`: `template.yaml`, `ontology.yaml`, `flows/<id>.yaml`, `samples/<name>.yaml`, ...
    bundle = Column(JSON, nullable=False)
    #: `{flow_key: {node: {"x": number, "y": number}}}`.
    layout = Column(JSON, nullable=False, default=dict)
    #: Raised by every save of the draft's files; a save from an older revision is refused (WB1 step 1).
    revision = Column(Integer, nullable=False, default=1)
    #: SHA-256 of the files, set when published.
    digest = Column(String(64), nullable=True)
    #: The version a draft was started from.
    based_on = Column(String(32), nullable=True)
    #: What changed, written by the operator who publishes.
    notes = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)
    published_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
