"""What each role does, for the settings' roles page (roadmap FC6b step 9). It explains; it changes nothing.

Two kinds of role:

- The access roles (`ACCESS_ROLES`). What each one sees and does is `ACCESS_ACTIONS`, a catalogue kept here because
  many routes are open to any member and filter by grants inside, so their guard alone does not say who uses them.
  `tests/test_role_catalog.py` compares the catalogue with the route guards: a route missing from it, or an entry
  whose roles differ from its route's `require_access`, fails.
- The functions of a project: the `role` of each human task of the project's installed flows (its template's
  before it publishes one). A function's page
  shows the tasks it decides, at which desk, and what the flow then does to which tool, read from the flow itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..flows.catalog import INTERNAL
from ..flows.registry import PRODUCT_CATALOG
from ..models import ACCESS_ROLES, AccessGrant, FlowVersion, Project, TenantMembership, User
from . import avatars, desks
from .team import display_name, people_for_role
from .templates import TEMPLATES, template_flows

Kind = Literal["view", "change", "decide"]


@dataclass(frozen=True)
class Action:
    """Something a role does: shown under `area` as `key`, made of the API `routes` it uses."""

    key: str
    area: str
    kind: Kind
    roles: frozenset[str]
    routes: tuple[tuple[str, str], ...]


SETTINGS = frozenset({"tenant_admin", "settings_admin"})
ADMIN = frozenset({"tenant_admin"})
#: Who administers a project's health: the office's administrators, or the project's.
PROJECT_ADMINS = SETTINGS | {"project_admin"}
#: Who sees a project's cases and office: every role with a grant on it (the office's administrator sees them all).
WORK = frozenset({"tenant_admin", "project_admin", "operator", "external_approver", "auditor"})
#: Who decides tasks: the role a task names, an `operator` function or an access role such as the external approver.
DECIDERS = frozenset({"operator", "external_approver"})

_P = "/api/v1"
ACCESS_ACTIONS: tuple[Action, ...] = (
    Action("members.view", "people", "view", SETTINGS, (("GET", f"{_P}/members"),)),
    Action("members.manage", "people", "change", SETTINGS, (
        ("PATCH", f"{_P}/members/{{membership_id}}"), ("POST", f"{_P}/members/{{membership_id}}/grants"),
        ("DELETE", f"{_P}/access-grants/{{grant_id}}"))),
    Action("invitations.manage", "people", "change", SETTINGS, (
        ("GET", f"{_P}/invitations"), ("POST", f"{_P}/invitations"), ("DELETE", f"{_P}/invitations/{{invitation_id}}"))),
    Action("roles.view", "people", "view", SETTINGS, (("GET", f"{_P}/roles"),)),
    Action("projects.view", "projects", "view", SETTINGS, (
        ("GET", f"{_P}/projects"), ("GET", f"{_P}/projects/templates"), ("GET", f"{_P}/projects/{{project_id}}/desks"))),
    Action("projects.create", "projects", "change", SETTINGS, (
        ("POST", f"{_P}/projects"), ("POST", f"{_P}/projects/{{project_id}}/carteiras"))),
    Action("desks.rename", "projects", "change", SETTINGS, (("PUT", f"{_P}/projects/{{project_id}}/desks/{{desk_key}}"),)),
    Action("flows.publish", "projects", "change", ADMIN, (
        ("GET", f"{_P}/projects/{{project_id}}/flows"), ("POST", f"{_P}/projects/{{project_id}}/flows"),
        ("GET", f"{_P}/flow-versions/{{version_id}}/graph"))),
    Action("runs.start", "projects", "change", ADMIN, (
        ("POST", f"{_P}/projects/{{project_id}}/runs"), ("GET", f"{_P}/runs/{{run_id}}"))),
    Action("workspace.view", "connections", "view", SETTINGS, (
        ("GET", f"{_P}/projects/{{project_id}}/connections"), ("GET", f"{_P}/projects/{{project_id}}/mappings"))),
    Action("workspace.manage", "connections", "change", SETTINGS, (
        ("POST", f"{_P}/projects/{{project_id}}/connections"), ("POST", f"{_P}/connections/{{connection_id}}/checks"),
        ("PUT", f"{_P}/connections/{{connection_id}}/key"), ("PUT", f"{_P}/projects/{{project_id}}/mappings"))),
    Action("model.manage", "connections", "change", SETTINGS, (
        ("GET", f"{_P}/model-credential"), ("PUT", f"{_P}/model-credential"), ("DELETE", f"{_P}/model-credential"),
        ("POST", f"{_P}/model-credential/checks"))),
    Action("assistants.manage", "connections", "change", SETTINGS, (
        ("GET", f"{_P}/ai-clients"), ("PUT", f"{_P}/ai-clients/{{client_id}}"))),
    Action("health.view", "oversight", "view", PROJECT_ADMINS, (("GET", f"{_P}/projects/{{project_id}}/health"),)),
    Action("health.pause", "oversight", "change", PROJECT_ADMINS, (
        ("PUT", f"{_P}/projects/{{project_id}}/status"), ("PUT", f"{_P}/connections/{{connection_id}}/paused"))),
    Action("trail.view", "oversight", "view", SETTINGS, (("GET", f"{_P}/audit/events"),)),
    Action("cases.view", "work", "view", WORK, (("GET", f"{_P}/cases"), ("GET", f"{_P}/cases/{{case_id}}"))),
    Action("office.view", "work", "view", WORK, (
        ("GET", f"{_P}/office"), ("GET", f"{_P}/office/{{project_id}}"), ("GET", f"{_P}/office/{{project_id}}/network"),
        ("GET", f"{_P}/office/{{project_id}}/team"))),
    Action("tasks.decide", "work", "decide", DECIDERS, (
        ("GET", f"{_P}/tasks"), ("GET", f"{_P}/tasks/queue"), ("GET", f"{_P}/tasks/{{task_id}}"),
        ("POST", f"{_P}/tasks/{{task_id}}/decisions"), ("POST", f"{_P}/tasks/{{task_id}}/case"),
        ("PUT", f"{_P}/tasks/{{task_id}}/deadlines"), ("PUT", f"{_P}/tasks/{{task_id}}/draft"))),
)

#: Routes every signed-in member uses whatever their roles (their session, avatar, alerts, an assistant's request).
EVERY_MEMBER: frozenset[tuple[str, str]] = frozenset({
    ("POST", f"{_P}/auth/logout"), ("GET", f"{_P}/auth/session"), ("POST", f"{_P}/auth/tenant"), ("GET", f"{_P}/auth/tenants"),
    ("GET", f"{_P}/me/avatar"), ("PUT", f"{_P}/me/avatar"),
    ("GET", f"{_P}/alerts"), ("POST", f"{_P}/alerts/{{alert_id}}/acknowledgements"),
    ("GET", f"{_P}/oauth/requests/{{request_id}}"), ("POST", f"{_P}/oauth/requests/{{request_id}}/decision"),
})
#: The platform console's routes: for Kognita's operators, a flag on the person and not a role of the office.
PLATFORM_PREFIX = f"{_P}/platform/"

#: The tool each capability on a Workspace connection uses; a capability of the platform itself uses Andar 42.
TOOL_OF_CAPABILITY = {
    "drive.file_case": "drive", "sheet.register_case": "sheets", "case.extract": "model",
    "draft.write": "docs", "draft.check": "docs", "mail.send_approved": "gmail", "mail.confirm_sent": "gmail",
}
MAX_PROJECTS = 50


def tool_of(capability: str) -> str:
    spec = PRODUCT_CATALOG.capabilities[capability]
    return "andar42" if spec.connection == INTERNAL else TOOL_OF_CAPABILITY[capability]


def _holders(db: Session, tenant_id: int) -> dict[str, list[dict[str, Any]]]:
    """The active people holding each access role, with the project and function of each grant."""
    rows = db.execute(
        select(User.id, User.email, User.avatar, AccessGrant.role, AccessGrant.function_key, Project.name)
        .join(TenantMembership, TenantMembership.user_id == User.id)
        .join(AccessGrant, AccessGrant.membership_id == TenantMembership.id)
        .outerjoin(Project, Project.id == AccessGrant.project_id)
        .where(AccessGrant.tenant_id == tenant_id, TenantMembership.status == "active", User.is_active.is_(True))
        .order_by(User.email)).all()
    holders: dict[str, list[dict[str, Any]]] = {role: [] for role in ACCESS_ROLES}
    for user_id, email, avatar, role, function_key, project in rows:
        holders[role].append({"user_id": user_id, "name": display_name(email, user_id), "email": email,
                              "avatar": dict(avatar) if avatar else avatars.derived(user_id),
                              "project": project, "function": function_key})
    return holders


def access_roles(db: Session, tenant_id: int) -> list[dict[str, Any]]:
    """Each access role with its actions, grouped by area in the catalogue's order, and who holds it."""
    holders = _holders(db, tenant_id)
    shown = []
    for role in ACCESS_ROLES:
        areas: dict[str, list[dict[str, str]]] = {}
        for action in ACCESS_ACTIONS:
            if role in action.roles:
                areas.setdefault(action.area, []).append({"key": action.key, "kind": action.kind})
        shown.append({"key": role, "areas": [{"key": area, "actions": actions} for area, actions in areas.items()],
                      "people": holders[role]})
    return shown


def _next_nodes(node: dict[str, Any]) -> list[str]:
    """Where the flow goes from a node that is not a person's task: a call's success, every branch of a decision."""
    if node["type"] == "connector.call":
        return [node["routes"]["ok"]]
    if node["type"] == "decision":
        return [branch["then"] for branch in node.get("when", [])] + [node["otherwise"]]
    if node.get("next"):
        return [node["next"]]
    return list((node.get("routes") or {}).values())


def effects_after(nodes: dict[str, dict[str, Any]], start: str) -> list[dict[str, Any]]:
    """The calls the flow makes from `start` until the next person's task or the end, in the order it reaches them."""
    found: list[dict[str, Any]] = []
    queue, seen = [start], set()
    while queue:
        key = queue.pop(0)
        node = nodes.get(key)
        if key in seen or node is None or node["type"] in ("human.task", "conclusion"):
            continue
        seen.add(key)
        if node["type"] == "connector.call":
            capability = node["capability"]
            found.append({"node": key, "title": node.get("title") or key, "capability": capability,
                          "tool": tool_of(capability), "protected": PRODUCT_CATALOG.capabilities[capability].protected})
        queue.extend(_next_nodes(node))
    return found


def _installed_flows(db: Session, project: Project) -> list[dict[str, Any]]:
    """The definitions of the project's latest version of each flow; its template's, before any is published."""
    latest = (select(FlowVersion.flow_key, func.max(FlowVersion.version).label("version"))
              .where(FlowVersion.tenant_id == project.tenant_id, FlowVersion.project_id == project.id)
              .group_by(FlowVersion.flow_key).subquery())
    versions = db.scalars(select(FlowVersion).join(latest, (latest.c.flow_key == FlowVersion.flow_key)
                                                   & (latest.c.version == FlowVersion.version))
                          .where(FlowVersion.tenant_id == project.tenant_id, FlowVersion.project_id == project.id)
                          .order_by(FlowVersion.flow_key))
    published = [dict(version.definition) for version in versions]
    if published or project.template_key not in TEMPLATES:
        return published
    return [yaml.safe_load(text) for text in template_flows(project.template_key).values()]


def project_functions(db: Session, project: Project) -> list[dict[str, Any]]:
    """Each role the project's flows give tasks to, with the tasks, their desks and what follows each decision."""
    layout = desks.layout(project)["desks"]
    desk_of = {node: desk for desk in layout for node in desk["nodes"]}
    functions: dict[str, list[dict[str, Any]]] = {}
    for definition in _installed_flows(db, project):
        nodes = definition.get("nodes") or {}
        for key, node in nodes.items():
            if node["type"] != "human.task":
                continue
            desk = desk_of.get(key)
            functions.setdefault(node["role"], []).append({
                "node": key, "title": node.get("title") or key,
                "desk": desk and {"key": desk["key"], "title": desk["title"], "agent": desk.get("agent")},
                "decisions": [{"key": decision, "effects": effects_after(nodes, node["routes"][decision])}
                              for decision in node["decisions"]]})
    return [{"key": role, "access_role": role in ACCESS_ROLES, "tasks": tasks, "people": people_for_role(db, project, role)}
            for role, tasks in functions.items()]


def catalogue(db: Session, tenant_id: int) -> dict[str, Any]:
    """The roles page: the access roles, and the functions of each of the tenant's projects."""
    projects = db.scalars(select(Project).where(Project.tenant_id == tenant_id).order_by(Project.name).limit(MAX_PROJECTS))
    return {"access_roles": access_roles(db, tenant_id),
            "projects": [{"id": p.id, "name": p.name, "functions": project_functions(db, p)} for p in projects]}
