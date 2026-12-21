"""The rules of an access grant, checked before writing so a client gets a clear refusal, not a constraint error.

They restate the database constraints (`models/workspace.py`): `tenant_admin` is tenant-wide; every other role names
a project of the tenant, which a carteira of that project may narrow; `operator`, and only it, names its function.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import ACCESS_ROLES, Carteira, Project

FUNCTION_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,63}$")


class GrantRefused(ValueError):
    """A grant that breaks a rule. The message is safe to show."""


def _checked(db: Session, tenant_id: int, grant: dict[str, Any]) -> dict[str, Any]:
    role, project_id, carteira_id, function_key = (grant.get(name) for name in ("role", "project_id", "carteira_id", "function_key"))
    if role not in ACCESS_ROLES:
        raise GrantRefused("Unknown role.")
    if (role == "tenant_admin") != (project_id is None):
        raise GrantRefused("Only the tenant administrator role is tenant-wide; every other role names a project.")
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
