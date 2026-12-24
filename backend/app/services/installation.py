"""Installing a template in a tenant, upgrading it and undoing an upgrade (roadmap WB4 steps 4 to 6, decision D-WB1).

The Andar 42 team installs and upgrades: the platform's customers are not technical. A platform operator acts as
itself, never as a member of the tenant: the transaction is bound to the tenant named in the path (row-level security)
and to the operator (`set_platform_context`), and it writes the project, its flow versions and its history, nothing
else; no function here reads the tenant's work. A private template installs only in the tenant it was built for.

- **Install** publishes the version's flows into a new project. **Upgrade** publishes the newer version's flows as
  each flow's next version: runs in progress finish on theirs, new runs follow the new ones (H14). **Undo** publishes
  the previous version's flows again, as the newest. **Withdraw** archives an installation no run has used.
- A version that needs a connection the project lacks is installed **awaiting its connection** (rule
  `missing_connection`), with the missing kinds listed; the project becomes active when the connection is made.
- Each step is written in the tenant's trail (by the operator, marked `by: platform`), in the platform's events and in
  the project's history, and each of the tenant's administrators gets a message in the product.

The caller commits.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.crypto.tokens import content_digest
from ..core.database import set_platform_context, set_tenant_context
from ..flows.definition import ConnectorCall, FlowDefinition, Subflow, parse_definition
from ..flows.registry import PRODUCT_CATALOG, project_connections
from ..models import (AccessGrant, FlowRun, FlowVersion, OfficeMessage, Project, StoredTemplate, TemplateVersion, Tenant,
                      TenantMembership)
from ..models.messages import MAX_BODY
from . import platform_console
from .audit import record_event
from .template_store import TemplateRefused
from .templates import Template, from_files, get, register, template_flows, template_kind

ACTIVE = "active"
AWAITING = "awaiting_connection"
ARCHIVED = "archived"
#: Who is told of an installation in the tenant: its administrators and its gestores de configuração.
TOLD_ROLES = ("tenant_admin", "settings_admin")
_WORDS = {"installed": "instalou", "upgraded": "atualizou", "undone": "desfez a atualização de", "withdrawn": "retirou"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def bind(db: Session, tenant_id: int) -> Tenant:
    """The tenant an operator acts in, with the transaction bound to it and to the operator; a sandbox or a retired
    tenant is not one."""
    set_platform_context(db)
    tenant = db.get(Tenant, tenant_id)
    if tenant is None or tenant.sandbox:
        raise TemplateRefused("not_found")
    if tenant.status != "active":
        raise TemplateRefused("conflict")
    set_tenant_context(db, tenant.id)
    return tenant


def published(db: Session, tenant: Tenant, key: str, version: str) -> Template:
    """A published version the tenant may install; a private template of another tenant is not found."""
    stored = db.get(StoredTemplate, key)
    if stored is None or (stored.visibility == "private" and stored.for_tenant_id != tenant.id):
        raise TemplateRefused("not_found")
    row = db.scalars(select(TemplateVersion).where(TemplateVersion.template_key == key,
                                                   TemplateVersion.version == version)).one_or_none()
    if row is None or row.status != "published":
        raise TemplateRefused("not_found")
    found = get((key, version))
    if found is None:
        found = from_files(dict(row.bundle["files"]))
        register(found)
    if template_kind(found) == "library":  # copied into templates, never installed on its own (roadmap MS6)
        raise TemplateRefused("not_found")
    return found


def _renumbered(definition: FlowDefinition, numbers: dict[str, int]) -> FlowDefinition:
    """The definition as the project's next version of it, its subflows pointing at the versions published with it."""
    nodes = {name: node.model_copy(update={"version": numbers[node.flow]})
             if isinstance(node, Subflow) and node.library is None and node.flow in numbers else node
             for name, node in definition.nodes.items()}
    return definition.model_copy(update={"version": numbers[definition.id], "nodes": nodes})


def publish_flows(db: Session, project: Project, template: Template, actor_user_id: int | None) -> list[FlowVersion]:
    """Each flow of the version as the next version of that flow in the project."""
    definitions = [parse_definition(text) for text in template_flows(template).values()]
    latest = dict(db.execute(select(FlowVersion.flow_key, FlowVersion.version).where(
        FlowVersion.tenant_id == project.tenant_id, FlowVersion.project_id == project.id)
        .order_by(FlowVersion.version)).tuples().all())
    numbers = {d.id: latest.get(d.id, 0) + 1 for d in definitions}
    versions = []
    for definition in definitions:
        dumped = _renumbered(definition, numbers).model_dump(mode="json")
        version = FlowVersion(tenant_id=project.tenant_id, project_id=project.id, flow_key=definition.id,
                              version=numbers[definition.id], title=definition.title, definition=dumped,
                              digest=content_digest(dumped), published_by=actor_user_id)
        db.add(version)
        db.flush()
        record_event(db, tenant_id=project.tenant_id, actor_user_id=actor_user_id, action="flow.published",
                     resource_type="flow_version", resource_id=version.id,
                     details={"project_id": project.id, "flow": definition.id, "version": version.version,
                              "digest": version.digest, "template": template.key,
                              "template_version": template.version, "by": "platform"})
        versions.append(version)
    return versions


def missing_connections(db: Session, project: Project, template: Template) -> list[str]:
    """The kinds of connection the version's flows call and the project does not have."""
    needed = {PRODUCT_CATALOG.capabilities[node.capability].connection
              for text in template_flows(template).values() for node in parse_definition(text).nodes.values()
              if isinstance(node, ConnectorCall) and node.capability in PRODUCT_CATALOG.capabilities}
    return sorted(needed - project_connections(db, project.id))


def _settle(db: Session, project: Project, template: Template) -> list[str]:
    """Wait for a missing connection, or stop waiting; a paused project stays paused."""
    missing = missing_connections(db, project, template)
    if missing and project.status == ACTIVE:
        project.status = AWAITING
    elif not missing and project.status == AWAITING:
        project.status = ACTIVE
    return missing


def history(project: Project) -> list[dict[str, Any]]:
    """The project's installations, upgrades and undos, oldest first."""
    return list((project.settings or {}).get("template_history") or [])


def _remember(project: Project, entry: dict[str, Any]) -> None:
    project.settings = {**(project.settings or {}), "template_history": [*history(project), entry]}


def _tell(db: Session, project: Project, operator_id: int, text: str) -> None:
    """A message to each of the tenant's administrators, from the operator."""
    admins = db.scalars(select(TenantMembership.user_id).join(AccessGrant, AccessGrant.membership_id == TenantMembership.id)
                        .where(TenantMembership.tenant_id == project.tenant_id, TenantMembership.status == "active",
                               AccessGrant.role.in_(TOLD_ROLES)).distinct()).all()
    for user_id in admins:
        if user_id != operator_id:
            db.add(OfficeMessage(tenant_id=project.tenant_id, project_id=project.id, sender_user_id=operator_id,
                                 recipient_user_id=user_id, body=text[:MAX_BODY]))


def _record(db: Session, project: Project, operator_id: int, step: str, template: Template | None,
            details: dict[str, Any], notes: str | None) -> None:
    entry = {"action": step, "at": _now().isoformat(), "by_user_id": operator_id, "notes": notes} | details
    _remember(project, entry)
    record_event(db, tenant_id=project.tenant_id, actor_user_id=operator_id,
                 action="project.withdrawn" if step == "withdrawn" else f"project.template_{step}",
                 resource_type="project", resource_id=project.id,
                 details={"by": "platform", "template": project.template_key, "notes": notes} | details)
    platform_console.record(db, f"template.{step}", operator_id, project.tenant_id,
                            {"project_id": project.id, "template": project.template_key} | details)
    name = template.name if template else project.template_key
    text = f"A equipe Andar 42 {_WORDS[step]} {name} no projeto {project.name}"
    text += f" (versão {details['to']})." if "to" in details else "."
    _tell(db, project, operator_id, text + (f" Notas: {notes}" if notes else ""))


def _project(db: Session, tenant: Tenant, project_id: int) -> Project:
    project = db.scalars(select(Project).where(Project.tenant_id == tenant.id, Project.id == project_id)).one_or_none()
    if project is None:
        raise TemplateRefused("not_found")
    if project.status == ARCHIVED:
        raise TemplateRefused("conflict")
    return project


def install(db: Session, operator_id: int, tenant_id: int, *, key: str, version: str, project_key: str, name: str,
            notes: str | None) -> tuple[Project, list[str]]:
    """A new project of the tenant from a published version, with the connections it still needs."""
    tenant = bind(db, tenant_id)
    template = published(db, tenant, key, version)
    if db.scalars(select(Project.id).where(Project.tenant_id == tenant.id, Project.project_key == project_key)).first():
        raise TemplateRefused("conflict")
    project = Project(tenant_id=tenant.id, project_key=project_key, name=name.strip(), template_key=key,
                      template_version=version, settings={}, status=ACTIVE)
    db.add(project)
    db.flush()
    publish_flows(db, project, template, operator_id)
    missing = _settle(db, project, template)
    _record(db, project, operator_id, "installed", template, {"to": version, "missing": missing}, notes)
    db.flush()
    return project, missing


def upgrade(db: Session, operator_id: int, tenant_id: int, project_id: int, *, version: str,
            notes: str | None) -> tuple[Project, list[str]]:
    """Move a project to a newer published version of its template."""
    tenant = bind(db, tenant_id)
    project = _project(db, tenant, project_id)
    if not version.isdigit() or not project.template_version.isdigit() or int(version) <= int(project.template_version):
        raise TemplateRefused("conflict")
    template = published(db, tenant, project.template_key, version)
    previous = project.template_version
    publish_flows(db, project, template, operator_id)
    project.template_version = version
    missing = _settle(db, project, template)
    _record(db, project, operator_id, "upgraded", template, {"from": previous, "to": version, "missing": missing}, notes)
    db.flush()
    return project, missing


def undo(db: Session, operator_id: int, tenant_id: int, project_id: int, *, notes: str | None) -> tuple[Project, list[str]]:
    """Return a project to the version before its last upgrade: that version's flows become the newest."""
    tenant = bind(db, tenant_id)
    project = _project(db, tenant, project_id)
    last = (history(project) or [{}])[-1]
    if last.get("action") != "upgraded" or last.get("to") != project.template_version:
        raise TemplateRefused("conflict")
    template = published(db, tenant, project.template_key, last["from"])
    publish_flows(db, project, template, operator_id)
    project.template_version = last["from"]
    missing = _settle(db, project, template)
    _record(db, project, operator_id, "undone", template, {"from": last["to"], "to": last["from"], "missing": missing},
            notes)
    db.flush()
    return project, missing


def withdraw(db: Session, operator_id: int, tenant_id: int, project_id: int, *, notes: str | None) -> Project:
    """Archive an installation no run has used; it is never deleted."""
    tenant = bind(db, tenant_id)
    project = _project(db, tenant, project_id)
    if db.scalars(select(FlowRun.id).where(FlowRun.tenant_id == tenant.id, FlowRun.project_id == project.id)).first():
        raise TemplateRefused("conflict")
    project.status = ARCHIVED
    _record(db, project, operator_id, "withdrawn", get((project.template_key, project.template_version)), {}, notes)
    db.flush()
    return project


def activate_when_ready(db: Session, project: Project, actor_user_id: int) -> None:
    """After a connection is made: a project awaiting it becomes active when nothing is missing any more."""
    template = get((project.template_key, project.template_version))
    if project.status != AWAITING or template is None or missing_connections(db, project, template):
        return
    project.status = ACTIVE
    record_event(db, tenant_id=project.tenant_id, actor_user_id=actor_user_id, action="project.activated",
                 resource_type="project", resource_id=project.id, details={})


def installation_body(db: Session, project: Project) -> dict[str, Any]:
    """What an installation is, for the operator and the tenant: never its work."""
    template = get((project.template_key, project.template_version))
    return {"id": project.id, "project_key": project.project_key, "name": project.name,
            "template_key": project.template_key, "template_version": project.template_version,
            "template_name": template.name if template else None, "status": project.status,
            "missing": missing_connections(db, project, template) if template else [],
            "history": history(project)}
