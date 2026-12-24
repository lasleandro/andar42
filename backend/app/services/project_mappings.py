"""Where a project's flow reads and writes in the office's Workspace (FC6b step 6): the Drive folder the case folders
go under, the answer template, and the intake and register spreadsheets.

Until now the installation set them (`scripts/demo_office.py`); the settings screen sets them here. The values are
file ids and column headers, not secrets. A change goes to the trail with the names of what changed, not the values.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from .. import error_codes
from ..models import Connection, Project, SheetBinding
from .audit import record_event
from .templates import template_ref, template_settings

DRIVE_ROOT = "drive_root_folder_id"
SHEET_FIELDS = ("spreadsheet_id", "tab", "key_column", "columns", "release_column", "release_value")


class MappingsRefused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _template_setting(project: Project) -> str:
    """The project setting that names the answer template: the template says which (`drafting.template_setting`)."""
    return template_settings(template_ref(project))["drafting"]["template_setting"]


def _sheet(binding: SheetBinding | None) -> dict[str, Any] | None:
    return {field: getattr(binding, field) for field in SHEET_FIELDS} if binding else None


def mappings_of(db: Session, project: Project) -> dict[str, Any]:
    """The project's current mappings; None where nothing is set yet."""
    settings = project.settings or {}
    bindings = {b.purpose: b for b in db.query(SheetBinding).filter(SheetBinding.project_id == project.id)}
    return {"drive_root_folder_id": settings.get(DRIVE_ROOT), "answer_template_id": settings.get(_template_setting(project)),
            "intake_sheet": _sheet(bindings.get("intake")), "register_sheet": _sheet(bindings.get("register"))}


def _set_sheet(db: Session, project: Project, purpose: str, values: dict[str, Any]) -> bool:
    binding = db.query(SheetBinding).filter(SheetBinding.project_id == project.id, SheetBinding.purpose == purpose).one_or_none()
    if binding and all(getattr(binding, field) == values.get(field) for field in SHEET_FIELDS):
        return False
    if binding is None:
        connection = db.query(Connection.id).filter(Connection.project_id == project.id,
                                                    Connection.kind == "google_workspace").scalar()
        if connection is None:
            raise MappingsRefused(error_codes.CONFLICT)
        binding = SheetBinding(tenant_id=project.tenant_id, project_id=project.id, connection_id=connection, purpose=purpose)
        db.add(binding)
    elif binding.spreadsheet_id != values["spreadsheet_id"] or binding.tab != values["tab"]:
        binding.read_at = None  # another sheet: read it from the start
    for field in SHEET_FIELDS:
        setattr(binding, field, values.get(field))
    return True


def set_mappings(db: Session, project: Project, values: dict[str, Any], actor_user_id: int) -> dict[str, Any]:
    """Set the mappings given (a key left out stays as it is); the caller commits. A sheet needs the project's
    Workspace connection first (`MappingsRefused(CONFLICT)`)."""
    changed: list[str] = []
    settings = dict(project.settings or {})
    for name, setting in (("drive_root_folder_id", DRIVE_ROOT), ("answer_template_id", _template_setting(project))):
        if name in values and settings.get(setting) != values[name]:
            settings[setting] = values[name]
            changed.append(name)
    if settings != (project.settings or {}):
        project.settings = settings
    for name, purpose in (("intake_sheet", "intake"), ("register_sheet", "register")):
        if values.get(name) is not None and _set_sheet(db, project, purpose, values[name]):
            changed.append(name)
    if changed:
        record_event(db, tenant_id=project.tenant_id, actor_user_id=actor_user_id, action="project.mappings_changed",
                     resource_type="project", resource_id=project.id, details={"changed": changed})
    return mappings_of(db, project)
