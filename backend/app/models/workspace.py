"""Tenant workspace: projects, carteiras, access grants, secret references, and the Google identity of a person.

Every tenant-owned table carries `tenant_id` and is under row-level security. A reference from one tenant-owned row
to another is a composite foreign key `(tenant_id, x_id)`, so a row can never point at a row of another tenant:
PostgreSQL checks foreign keys without row-level security, and the tenant column makes that check the guard.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, Column, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, String, UniqueConstraint

from .base import Base

#: Roles a membership can be granted (project document, "Papéis"). Scope: the tenant, a project or a carteira.
ACCESS_ROLES = ("tenant_admin", "settings_admin", "project_admin", "operator", "external_approver", "auditor")
#: The roles over the whole tenant. `settings_admin` (the gestor de configuração) sets the office up without seeing
#: its work: no grant of it names a project, so no visibility filter admits it (roadmap FC6b step 0).
TENANT_WIDE_ROLES = ("tenant_admin", "settings_admin")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class GoogleIdentity(Base):
    """A person's Google account. The subject (`sub`) is stable; the e-mail can change."""

    __tablename__ = "google_identities"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    subject = Column(String(255), nullable=False, unique=True)
    email = Column(String(255), nullable=False)
    hosted_domain = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    last_sign_in_at = Column(DateTime(timezone=True), nullable=True)


class Project(Base):
    """An installed template inside a tenant (the first: "Ofícios e controladoria")."""

    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_projects_tenant_id"),
        UniqueConstraint("tenant_id", "project_key", name="uq_projects_tenant_key"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_key = Column(String(64), nullable=False)
    name = Column(String(255), nullable=False)
    template_key = Column(String(64), nullable=False)
    template_version = Column(String(32), nullable=False)
    #: What the installation points at in the tenant's Workspace (for example `drive_root_folder_id`).
    settings = Column(JSON, nullable=False, default=dict)
    status = Column(String(20), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class Carteira(Base):
    """A portfolio of cases inside a project. The narrowest scope of access."""

    __tablename__ = "carteiras"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_carteiras_tenant_id"),
        UniqueConstraint("tenant_id", "project_id", "name", name="uq_carteiras_project_name"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_carteiras_project"),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    project_id = Column(Integer, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    # What may not be sent to the model for this carteira (D-10); read before every model call in FC5.
    model_restrictions = Column(JSON, nullable=False, default=dict)
    status = Column(String(20), nullable=False, default="active")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class AccessGrant(Base):
    """A role given to a membership, over the whole tenant, one project or one carteira.

    `tenant_admin` and `settings_admin` are tenant-wide (no project, no carteira). Every other role names a project; a
    carteira narrows it.
    `operator` names the function it operates (for example `controladoria`).
    """

    __tablename__ = "access_grants"
    __table_args__ = (
        CheckConstraint(_in("role", ACCESS_ROLES), name="ck_access_grants_role"),
        CheckConstraint(f"({_in('role', TENANT_WIDE_ROLES)}) = (project_id IS NULL)", name="ck_access_grants_scope"),
        CheckConstraint("carteira_id IS NULL OR project_id IS NOT NULL", name="ck_access_grants_carteira_in_project"),
        CheckConstraint("(role = 'operator') = (function_key IS NOT NULL)", name="ck_access_grants_function"),
        ForeignKeyConstraint(["tenant_id", "membership_id"], ["tenant_memberships.tenant_id", "tenant_memberships.id"],
                             name="fk_access_grants_membership", ondelete="CASCADE"),
        ForeignKeyConstraint(["tenant_id", "project_id"], ["projects.tenant_id", "projects.id"], name="fk_access_grants_project"),
        ForeignKeyConstraint(["tenant_id", "carteira_id"], ["carteiras.tenant_id", "carteiras.id"], name="fk_access_grants_carteira"),
        Index("uq_access_grants_scope", "membership_id", "role", "project_id", "carteira_id", "function_key", unique=True,
              postgresql_nulls_not_distinct=True),
    )

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    membership_id = Column(Integer, nullable=False, index=True)
    role = Column(String(32), nullable=False)
    project_id = Column(Integer, nullable=True)
    carteira_id = Column(Integer, nullable=True)
    function_key = Column(String(64), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)


class SecretReference(Base):
    """Where a tenant's secret is kept (Key Vault or the local encrypted store). The value never enters the database."""

    __tablename__ = "secret_references"
    __table_args__ = (UniqueConstraint("tenant_id", "purpose", "label", name="uq_secret_references_purpose_label"),)

    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
    purpose = Column(String(64), nullable=False)
    label = Column(String(128), nullable=False)
    provider = Column(String(32), nullable=False)
    binding_id = Column(String(255), nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_now)
    rotated_at = Column(DateTime(timezone=True), nullable=True)
