"""The rules of an access grant, checked before writing so a client gets a clear refusal, not a constraint error.

They restate the database constraints (`models/workspace.py`): `tenant_admin` and `settings_admin` are tenant-wide;
every other role names a project of the tenant, which a carteira of that project may narrow; `operator`, and only it,
names its function.

A gestor de configuração (`settings_admin`) manages people without becoming an administrator: it cannot give the
administrator role, change its own grants or membership, or change a member who is an administrator
(`refuse_escalation`). An administrator can do all of it.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import ACCESS_ROLES, TENANT_WIDE_ROLES, AccessGrant, Carteira, Project

FUNCTION_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class GrantRefused(ValueError):
    """A grant that breaks a rule. The message is safe to show."""


def _checked(db: Session, tenant_id: int, grant: dict[str, Any]) -> dict[str, Any]:
    role, project_id, carteira_id, function_key = (grant.get(name) for name in ("role", "project_id", "carteira_id", "function_key"))
    if role not in ACCESS_ROLES:
        raise GrantRefused("Unknown role.")
    if (role in TENANT_WIDE_ROLES) != (project_id is None):
        raise GrantRefused("Only the administrator roles are tenant-wide; every other role names a project.")
    if carteira_id is not None and project_id is None:
        raise GrantRefused("A carteira is given within its project.")
    if (role == "operator") != (function_key is not None):
        raise GrantRefused("The operator role, and only it, names the function it operates.")
    if function_key is not None and not FUNCTION_PATTERN.fullmatch(function_key):
        raise GrantRefused("Invalid function.")
    if project_id is not None and db.query(Project.id).filter(Project.tenant_id == tenant_id, Project.id == project_id).first() is None:
        raise GrantRefused("Unknown project.")
    if carteira_id is not None and db.query(Carteira.id).filter(
            Carteira.tenant_id == tenant_id, Carteira.id == carteira_id, Carteira.project_id == project_id).first() is None:
        raise GrantRefused("Unknown carteira in this project.")
    return {"role": role, "project_id": project_id, "carteira_id": carteira_id, "function_key": function_key}


def checked_grants(db: Session, tenant_id: int, grants: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The grants in their stored shape, without duplicates, or `GrantRefused` for the first that breaks a rule."""
    unique: list[dict[str, Any]] = []
    for grant in grants:
        checked = _checked(db, tenant_id, grant)
        if checked not in unique:
            unique.append(checked)
    return unique


class EscalationRefused(PermissionError):
    """A gestor de configuração reaching for an administrator's power. The message is safe to show."""


def refuse_escalation(db: Session, roles: frozenset[str], actor_membership_id: int, *, target_membership_id: int | None = None,
                      granted_roles: tuple[str, ...] = ()) -> None:
    """Refuse what only an administrator may do, when the actor is not one: give `tenant_admin`, act on their own
    membership, or act on a member who holds `tenant_admin`."""
    if "tenant_admin" in roles:
        return
    if "tenant_admin" in granted_roles:
        raise EscalationRefused("Only an administrator can give the administrator role.")
    if target_membership_id is None:
        return
    if target_membership_id == actor_membership_id:
        raise EscalationRefused("You cannot change your own access.")
    if db.query(AccessGrant.id).filter(AccessGrant.membership_id == target_membership_id,
                                       AccessGrant.role == "tenant_admin").first() is not None:
        raise EscalationRefused("Only an administrator can change an administrator.")
