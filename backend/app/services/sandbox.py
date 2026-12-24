"""Simulating a template draft in the platform's sandbox tenant (roadmap WB4 step 1, decision D-WB8).

The sandbox is a tenant like any other under row-level security, flagged `sandbox`: no customer's, left out of the
console's tenant list, with no connection. A simulation freezes the draft's files at their revision (a snapshot,
`<version>.r<revision>`), installs the snapshot in the sandbox's project for that draft, seats the operator in every
role its flows give tasks to, and starts a simulated run: recording connectors only, so nothing is called and the
effects list what would have been done. The operator decides the run's tasks there; nothing reaches a customer's
tenant. The caller commits.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..core.database import set_platform_context, set_tenant_context
from ..flows.definition import HumanTask, parse_definition, ref_type
from ..models import ACCESS_ROLES, AccessGrant, Entry, FlowRun, FlowTask, FlowVersion, Project, TemplateVersion, Tenant, TenantMembership
from . import flow_runs, flow_tasks, installation, platform_console
from .template_drafts import draft
from .template_store import TemplateRefused, digest, problems
from .templates import as_version, from_files, register, template_flows

SANDBOX_KEY = "andar42-sandbox"
#: The flow inputs a simulation can give: an entry it creates from a sample's fields, or a plain value.
SIMPLE_INPUTS = ("text", "number", "flag", "date", "money")


def sandbox_tenant(db: Session) -> Tenant:
    """The platform's sandbox, made the first time it is needed."""
    tenant = db.scalars(select(Tenant).where(Tenant.tenant_key == SANDBOX_KEY)).one_or_none()
    if tenant is None:
        tenant = Tenant(tenant_key=SANDBOX_KEY, display_name="Andar 42 · sandbox", status="active", configuration={},
                        sandbox=True)
        db.add(tenant)
        db.flush()
    return tenant


def _snapshot(db: Session, key: str, version: str) -> TemplateVersion:
    """The draft's files frozen at its revision; the same revision is frozen once."""
    found = draft(db, key, version)
    files = dict(found.bundle["files"])
    wrong = problems(files, key, version)
    if wrong:
        raise TemplateRefused("problems", wrong)
    number = f"{version}.r{found.revision}"
    snapshot = db.scalars(select(TemplateVersion).where(TemplateVersion.template_key == key,
                                                        TemplateVersion.version == number)).one_or_none()
    if snapshot is None:
        snapshot = TemplateVersion(template_key=key, version=number, status="snapshot", bundle={"files": files},
                                   layout={}, revision=found.revision, digest=digest(files), based_on=version)
        db.add(snapshot)
        db.flush()
    return snapshot


def _sandbox_project(db: Session, tenant: Tenant, key: str, version: str, snapshot: TemplateVersion,
                     operator_id: int) -> Project:
    """The sandbox's project for this draft, on the snapshot's files: their flows published when they changed."""
    project_key = f"sim-{key.replace('_', '-')}-{version}"[:64]
    project = db.scalars(select(Project).where(Project.tenant_id == tenant.id,
                                               Project.project_key == project_key)).one_or_none()
    if project is None:
        project = Project(tenant_id=tenant.id, project_key=project_key, name=f"{key} {version}", template_key=key,
                          template_version=snapshot.version, settings={}, status="active")
        db.add(project)
        db.flush()
    elif project.template_version == snapshot.version:
        return project
    template = as_version(dict(snapshot.bundle["files"]), key, snapshot.version)
    register(template)
    project.template_version = snapshot.version
    installation.publish_flows(db, project, template, operator_id)
    return project


def _seat(db: Session, tenant: Tenant, project: Project, operator_id: int, roles: set[str]) -> TenantMembership:
    """The operator's membership in the sandbox, holding every role the project's tasks are given to."""
    membership = db.scalars(select(TenantMembership).where(TenantMembership.tenant_id == tenant.id,
                                                           TenantMembership.user_id == operator_id)).one_or_none()
    if membership is None:
        membership = TenantMembership(tenant_id=tenant.id, user_id=operator_id, status="active")
        db.add(membership)
        db.flush()
    held = set(db.execute(select(AccessGrant.role, AccessGrant.function_key).where(
        AccessGrant.membership_id == membership.id, AccessGrant.project_id == project.id)).tuples().all())
    for role in sorted(roles):
        grant = (role, None) if role in ACCESS_ROLES else ("operator", role)
        if grant not in held:
            db.add(AccessGrant(tenant_id=tenant.id, membership_id=membership.id, role=grant[0], function_key=grant[1],
                               project_id=project.id))
    db.flush()
    return membership


def _inputs(db: Session, tenant: Tenant, project: Project, declared: dict[str, str], given: dict[str, Any],
            entry: dict[str, Any]) -> dict[str, Any]:
    """The run's inputs: an entry made from the sample's fields for a `ref<entry>`, the given value otherwise."""
    inputs: dict[str, Any] = {}
    for name, kind in declared.items():
        if ref_type(kind) == "entry":
            made = Entry(tenant_id=tenant.id, project_id=project.id, source="sheet", source_key=uuid.uuid4().hex,
                         subject=str(entry.get("summary") or entry.get("subject") or "")[:998] or None,
                         fields={k: str(v)[:500] for k, v in entry.items()}, received_at=datetime.now(timezone.utc),
                         status="started")
            db.add(made)
            db.flush()
            inputs[name] = str(made.id)
        elif kind in SIMPLE_INPUTS and name in given:
            inputs[name] = given[name]
        else:
            raise TemplateRefused("invalid", [{"rule": "inputs", "node": None, "file": None,
                                               "detail": f"a simulation cannot give the input {name} ({kind})"}])
    return inputs


def simulate(db: Session, operator_id: int, key: str, version: str, flow_key: str, inputs: dict[str, Any],
             entry: dict[str, Any]) -> FlowRun:
    """A simulated run of one of the draft's flows, in the sandbox."""
    set_platform_context(db)
    snapshot = _snapshot(db, key, version)
    flows = {d.id: d for d in map(parse_definition, template_flows(from_files(dict(snapshot.bundle["files"]))).values())}
    if flow_key not in flows:
        raise TemplateRefused("not_found")
    tenant = sandbox_tenant(db)
    set_tenant_context(db, tenant.id)
    project = _sandbox_project(db, tenant, key, version, snapshot, operator_id)
    _seat(db, tenant, project, operator_id, {node.role for d in flows.values() for node in d.nodes.values()
                                            if isinstance(node, HumanTask)})
    published = db.scalars(select(FlowVersion).where(FlowVersion.project_id == project.id, FlowVersion.flow_key == flow_key)
                           .order_by(FlowVersion.version.desc())).first()
    run = flow_runs.open_run(db, tenant.id, operator_id, published, None,
                             _inputs(db, tenant, project, dict(flows[flow_key].inputs), inputs, entry),
                             simulation=True, cause=f"simulation:{key}")
    platform_console.record(db, "template.simulated", operator_id, None,
                            {"template": key, "version": version, "snapshot": snapshot.version, "run_id": run.id})
    return run


def _bound(db: Session) -> Tenant:
    set_platform_context(db)
    tenant = sandbox_tenant(db)
    set_tenant_context(db, tenant.id)
    return tenant


def run_view(db: Session, run_id: int) -> dict[str, Any]:
    """A sandbox run: its path, its tasks (with what deciding one needs) and its intended effects."""
    tenant = _bound(db)
    run = db.scalars(select(FlowRun).where(FlowRun.tenant_id == tenant.id, FlowRun.id == run_id)).one_or_none()
    if run is None:
        raise TemplateRefused("not_found")
    body = flow_runs.run_body(db, run)
    tasks = {t.id: t for t in db.scalars(select(FlowTask).where(FlowTask.run_id == run.id))}
    body["tasks"] = [task | {"decisions": list(tasks[task["id"]].decisions), "digest": tasks[task["id"]].bound_digest}
                     for task in body["tasks"]]
    return body


def decide(db: Session, operator_id: int, task_id: int, decision: str, seen_digest: str) -> FlowTask:
    """Decide a sandbox run's task as the operator seated there."""
    tenant = _bound(db)
    membership = db.scalars(select(TenantMembership).where(TenantMembership.tenant_id == tenant.id,
                                                           TenantMembership.user_id == operator_id)).one_or_none()
    if membership is None:
        raise TemplateRefused("not_found")
    principal = Principal(user_id=operator_id, tenant_id=tenant.id, membership_id=membership.id, session_version=0,
                          roles=frozenset())
    try:
        task = flow_tasks.decide(db, principal, task_id, decision, seen_digest)
    except flow_tasks.TaskRefused as refused:
        raise TemplateRefused("conflict", [{"rule": "task", "node": None, "file": None, "detail": refused.code}]) from None
    if task is None:
        raise TemplateRefused("not_found")
    return task

