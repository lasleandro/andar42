"""A project's desks: the template's layout, with the names the office gave them (roadmap FC6b step 5).

Only the name shown changes. The desk's key stays, because grants (`function_key`) and the flow's nodes point at it.
The names are the tenant's labels (`desk.<key>`, roadmap WB6, `services/labels.py`), over the template's titles.
"""

from __future__ import annotations

from typing import Any

from ..models import Project
from .labels import desk_title
from .templates import known, template_office, template_ref


class UnknownDesk(LookupError):
    """The project's template has no desk with this key."""


def layout(project: Project) -> dict[str, Any]:
    """The template's office with each desk's current name in `title` and the template's in `template_title`."""
    base = template_office(template_ref(project)) if known(template_ref(project)) else {"columns": 1, "desks": []}
    desks = [desk | {"title": desk_title(project, desk["key"], desk["title"]), "template_title": desk["title"]}
             for desk in base["desks"]]
    return {"columns": base["columns"], "desks": desks}
