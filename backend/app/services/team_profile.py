"""The team's profile (roadmap TP3 and TP4): each office's lists of professions and seniorities, and who holds which.

The profile describes a person or an agent; it never authorizes (decision D-TP1): no access check, flow rule or warning
reads it. The lists live in the tenant's `configuration` under `team_profile`, in the office's order; an office that
never changed them reads `DEFAULTS`. A person's profile is on their membership (it is per office), an agent's in its
project's settings under `agent_profiles`, by desk. Values are the lists' keys, so renaming an entry keeps its holders.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from sqlalchemy.orm import Session

from ..models import Project, Tenant, TenantMembership
from . import desks
from .audit import record_event

KEY = "team_profile"
AGENT_PROFILES = "agent_profiles"
#: Each list, and the field of a profile that holds one of its keys.
FIELDS = {"professions": "profession", "seniorities": "seniority"}
MAX_ENTRIES = 30
MAX_NAME = 40
DEFAULTS: dict[str, list[dict[str, str]]] = {
    "professions": [{"key": "advogado", "name": "Advogado"}, {"key": "estagiario", "name": "Estagiário"},
                    {"key": "paralegal", "name": "Paralegal"}, {"key": "financeiro", "name": "Financeiro"},
                    {"key": "administrativo", "name": "Administrativo"}],
    "seniorities": [{"key": "junior", "name": "Júnior"}, {"key": "pleno", "name": "Pleno"},
                    {"key": "senior", "name": "Sênior"}, {"key": "socio", "name": "Sócio"}],
}


class ProfileRefused(ValueError):
    """Lists or a profile the office cannot keep: an unknown key, an empty, long or repeated name, too many entries."""


class ProfileInUse(ProfileRefused):
    """An entry someone holds cannot be removed; `names` says which."""

    def __init__(self, names: list[str]):
        super().__init__(", ".join(names))
        self.names = names


def lists(tenant: Tenant) -> dict[str, list[dict[str, str]]]:
    """The office's lists of professions and seniorities, the default ones until it changes them."""
    kept = (tenant.configuration or {}).get(KEY) or {}
    return {kind: [dict(entry) for entry in kept.get(kind, DEFAULTS[kind])] for kind in FIELDS}


def _slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain).strip("_") or "item"


def _new_list(current: list[dict[str, str]], incoming: list[dict[str, Any]]) -> list[dict[str, str]]:
    """One list as sent: known keys keep theirs, new entries get one from the name."""
    known = {entry["key"] for entry in current}
    if len(incoming) > MAX_ENTRIES:
        raise ProfileRefused("too many entries")
    names = [str(entry.get("name") or "").strip() for entry in incoming]
    if any(not name or len(name) > MAX_NAME for name in names) or len({n.casefold() for n in names}) < len(names):
        raise ProfileRefused("names")
    given = [entry.get("key") for entry in incoming if entry.get("key")]
    taken = set(given)
    if not taken <= known or len(taken) < len(given):
        raise ProfileRefused("unknown key")
    result = []
    for entry, name in zip(incoming, names):
        key = entry.get("key")
        if not key:
            key, n = _slug(name), 2
            while key in taken:
                key, n = f"{_slug(name)}_{n}", n + 1
            taken.add(key)
        result.append({"key": key, "name": name})
    return result


def _held(db: Session, tenant_id: int, field: str) -> set[str]:
    """The keys of one field held by the office's members and agents."""
    column = getattr(TenantMembership, field)
    held = {value for (value,) in db.query(column).filter(TenantMembership.tenant_id == tenant_id, column.isnot(None))}
    for (settings,) in db.query(Project.settings).filter(Project.tenant_id == tenant_id):
        held |= {profile.get(field) for profile in ((settings or {}).get(AGENT_PROFILES) or {}).values() if profile.get(field)}
    return held


def replace(db: Session, tenant: Tenant, incoming: dict[str, list[dict[str, Any]]], actor_user_id: int) -> dict[str, list[dict[str, str]]]:
    """Keep the lists as sent. An entry someone holds cannot be left out; the caller commits."""
    current = lists(tenant)
    new = {kind: _new_list(current[kind], incoming.get(kind, [])) for kind in FIELDS}
    removed = []
    for kind, field in FIELDS.items():
        gone = {entry["key"] for entry in current[kind]} - {entry["key"] for entry in new[kind]}
        removed += [entry["name"] for entry in current[kind] if entry["key"] in gone & _held(db, tenant.id, field)]
    if removed:
        raise ProfileInUse(removed)
    tenant.configuration = {**(tenant.configuration or {}), KEY: new}
    record_event(db, tenant_id=tenant.id, actor_user_id=actor_user_id, action="tenant.team_profile_changed", resource_type="tenant",
                 resource_id=tenant.id, details={kind: [entry["name"] for entry in new[kind]] for kind in FIELDS})
    return new


def _checked(tenant: Tenant, profile: dict[str, str | None]) -> dict[str, str | None]:
    """A profile whose keys are in the office's lists (or empty)."""
    office = lists(tenant)
    for kind, field in FIELDS.items():
        if profile.get(field) is not None and profile[field] not in {entry["key"] for entry in office[kind]}:
            raise ProfileRefused(f"unknown {field}")
    return {field: profile.get(field) for field in FIELDS.values()}


def set_member(db: Session, tenant: Tenant, membership: TenantMembership, profile: dict[str, str | None],
               actor_user_id: int) -> dict[str, str | None]:
    """Give a member a profession and a seniority (either may be empty), recorded with the old and new ones."""
    new = _checked(tenant, profile)
    old = {field: getattr(membership, field) for field in FIELDS.values()}
    for field, value in new.items():
        setattr(membership, field, value)
    record_event(db, tenant_id=tenant.id, actor_user_id=actor_user_id, action="membership.profile_changed",
                 resource_type="membership", resource_id=membership.id, details={"from": old, "to": new})
    return new


def agent_profile(project: Project, desk_key: str) -> dict[str, str | None]:
    """The profile of a desk's agent: empty fields until the office sets them."""
    kept = ((project.settings or {}).get(AGENT_PROFILES) or {}).get(desk_key) or {}
    return {field: kept.get(field) for field in FIELDS.values()}


def set_agent(db: Session, tenant: Tenant, project: Project, desk_key: str, profile: dict[str, str | None],
              actor_user_id: int) -> dict[str, str | None]:
    """Give a desk's agent a profession and a seniority, as a person's; `desks.UnknownDesk` for a desk without one."""
    if not any(desk["key"] == desk_key and desk.get("agent") for desk in desks.layout(project)["desks"]):
        raise desks.UnknownDesk(desk_key)
    new = _checked(tenant, profile)
    old = agent_profile(project, desk_key)
    kept = dict((project.settings or {}).get(AGENT_PROFILES) or {})
    kept[desk_key] = new
    project.settings = {**(project.settings or {}), AGENT_PROFILES: kept}
    record_event(db, tenant_id=tenant.id, actor_user_id=actor_user_id, action="project.agent_profile_changed",
                 resource_type="project", resource_id=project.id, details={"desk": desk_key, "from": old, "to": new})
    return new


def shown(tenant: Tenant, profile: dict[str, str | None]) -> dict[str, str | None]:
    """A profile with the names the office gives its keys, for the office's pages."""
    office = lists(tenant)
    names = {field: {entry["key"]: entry["name"] for entry in office[kind]} for kind, field in FIELDS.items()}
    return {field: names[field].get(profile.get(field) or "") for field in FIELDS.values()}
