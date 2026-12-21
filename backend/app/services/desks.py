"""A project's desks: the template's layout, with the names the office gave them (roadmap FC6b step 5).

Only the name shown changes. The desk's key stays, because grants (`function_key`) and the flow's nodes point at it.
The names live in the project's settings under `desk_names`, over the template's titles.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models import Project
from .audit import record_event
from .templates import TEMPLATES, template_office

DESK_NAMES = "desk_names"
MAX_NAME = 40


class UnknownDesk(LookupError):
    """The project's template has no desk with this key."""


def layout(project: Project) -> dict[str, Any]:
    """The template's office with each desk's current name in `title` and the template's in `template_title`."""
    base = template_office(project.template_key) if project.template_key in TEMPLATES else {"columns": 1, "desks": []}
    names = (project.settings or {}).get(DESK_NAMES, {})
    desks = [desk | {"title": names.get(desk["key"], desk["title"]), "template_title": desk["title"]} for desk in base["desks"]]
    return {"columns": base["columns"], "desks": desks}


def rename(db: Session, project: Project, desk_key: str, name: str, actor_user_id: int) -> dict[str, Any]:
    """Give a desk a new name (the template's again when `name` equals it). Recorded with the old and new names."""
    desk = next((d for d in layout(project)["desks"] if d["key"] == desk_key), None)
    if desk is None:
        raise UnknownDesk(desk_key)
    names = dict((project.settings or {}).get(DESK_NAMES, {}))
    if name == desk["template_title"]:
        names.pop(desk_key, None)
    else:
        names[desk_key] = name
    project.settings = {**(project.settings or {}), DESK_NAMES: names}
    record_event(db, tenant_id=project.tenant_id, actor_user_id=actor_user_id, action="project.desk_renamed",
                 resource_type="project", resource_id=project.id, details={"desk": desk_key, "from": desk["title"], "to": name})
    return desk | {"title": name}
