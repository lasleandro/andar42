"""Editing a template draft (roadmap WB1): its files one at a time, its layout apart, and its problems.

- **Files with optimistic locking.** A save names the revision it was made from; a save from an older one is refused
  (`stale`, with the current revision), so two operators never overwrite each other. A file is saved as YAML text
  (the editor's text view) or as content (the canvas and the forms), which is written back as YAML: comments are kept
  only by the text view (decision D-WB4). A flow must parse as a flow definition to be saved; the publication rules
  are the draft's problems, not a reason to refuse a save, so a draft can be wrong while it is built.
- **Layout apart.** The positions of a flow's nodes change neither the revision nor the problems.
- **Problems.** The whole draft checked as a publication checks it (`template_store.problems`), with, for each flow,
  the values each node may read (the validator's own reach analysis), for the editor's reference picker.

Every save is recorded in the platform's events; a layout change is not (it changes no process). The caller commits.
"""

from __future__ import annotations

import re
from typing import Any

import yaml

from ..flows.definition import DefinitionError, FlowDefinition, parse_definition
from ..flows.validator import reach
from ..models import TemplateVersion
from . import platform_console
from .template_store import TemplateRefused, problems, stored_version, version_catalog, with_libraries
from .templates import from_files

#: The files a draft may hold.
PATH = re.compile(r"^(?:(?:template|ontology|policies|plan|office|vocabulary)\.yaml|(?:flows|samples)/[a-z][a-z0-9_]{0,62}\.yaml)$")
#: Files a draft may remove; the others it always has, or has empty.
REMOVABLE = ("flows/", "samples/")
MAX_TEXT = 200_000
MAX_FILES = 60
MAX_NODES = 500
#: How far from the origin a position may be, in canvas units.
MAX_COORDINATE = 1_000_000


def draft(db, key: str, version: str) -> TemplateVersion:
    """A draft of the template; `conflict` for a published version."""
    found = stored_version(db, key, version)
    if found.status != "draft":
        raise TemplateRefused("conflict")
    return found


def _content(text: str) -> Any:
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError:
        return None


def draft_body(version: TemplateVersion) -> dict[str, Any]:
    """The draft's files, each as text and as content, its layout and its revision."""
    files = version.bundle["files"]
    return {"template_key": version.template_key, "version": version.version, "status": version.status,
            "revision": version.revision, "based_on": version.based_on, "layout": version.layout or {},
            "files": {name: {"text": text, "content": _content(text)} for name, text in sorted(files.items())}}


def _refuse(rule: str, detail: str, path: str) -> TemplateRefused:
    return TemplateRefused("problems", [{"rule": rule, "node": None, "detail": detail, "file": path}])


def flow_text(definition: FlowDefinition) -> str:
    """A flow definition as the YAML the canvas writes: its fields without their defaults, in the model's order."""
    return yaml.safe_dump(definition.model_dump(mode="json", exclude_defaults=True), allow_unicode=True, sort_keys=False)


def _text(path: str, text: str | None, content: Any) -> str:
    """The text to store for a file sent as text or as content; refused when it is not what the file must hold."""
    if (text is None) == (content is None):
        raise _refuse("schema", "send the file as text or as content", path)
    if path.startswith("flows/"):
        try:
            definition = parse_definition(text if text is not None else yaml.safe_dump(content, allow_unicode=True))
        except DefinitionError as refused:
            raise TemplateRefused("problems", [{"rule": "schema", "node": None, "detail": d, "file": path}
                                               for d in refused.problems]) from None
        if path != f"flows/{definition.id}.yaml":
            raise _refuse("schema", f"the flow {definition.id} belongs in flows/{definition.id}.yaml", path)
        return text if text is not None else flow_text(definition)
    if text is None:
        text = yaml.safe_dump(content, allow_unicode=True, sort_keys=False)
    parsed = _content(text)
    if text.strip() and not isinstance(parsed, dict):
        raise _refuse("schema", "the file holds a mapping", path)
    return text


def _check_settings(version: TemplateVersion, path: str, text: str) -> None:
    if path != "template.yaml":
        return
    settings = _content(text) or {}
    if (settings.get("key") != version.template_key or str(settings.get("version")) != version.version
            or not settings.get("name")):
        raise _refuse("template", f"template.yaml keeps the key {version.template_key} and the version "
                                  f"{version.version}, and names the template", path)


def _check_revision(version: TemplateVersion, revision: int) -> None:
    if revision != version.revision:
        raise TemplateRefused("stale")


def save_file(db, key: str, version: str, path: str, revision: int, *, text: str | None = None, content: Any = None,
              actor_user_id: int) -> TemplateVersion:
    """Replace or add one file of a draft made from `revision`; the draft's revision goes up by one."""
    found = draft(db, key, version)
    _check_revision(found, revision)
    if not PATH.fullmatch(path):
        raise _refuse("schema", "not a file a template holds", path)
    stored = _text(path, text, content)
    if len(stored) > MAX_TEXT:
        raise _refuse("schema", f"a file holds at most {MAX_TEXT} characters", path)
    _check_settings(found, path, stored)
    files = dict(found.bundle["files"])
    if path not in files and len(files) >= MAX_FILES:
        raise _refuse("schema", f"a template holds at most {MAX_FILES} files", path)
    files[path] = stored
    found.bundle = {"files": with_libraries(db, files) if path.startswith("flows/") else files}
    found.revision += 1
    db.flush()
    platform_console.record(db, "template.draft_saved", actor_user_id, None,
                            {"template": key, "version": version, "file": path, "revision": found.revision})
    return found


def remove_file(db, key: str, version: str, path: str, revision: int, actor_user_id: int) -> TemplateVersion:
    """Remove a flow or a sample from a draft made from `revision`, with the flow's layout."""
    found = draft(db, key, version)
    _check_revision(found, revision)
    files = dict(found.bundle["files"])
    if not path.startswith(REMOVABLE) or path not in files:
        raise TemplateRefused("not_found")
    del files[path]
    found.bundle = {"files": with_libraries(db, files) if path.startswith("flows/") else files}
    if path.startswith("flows/"):
        found.layout = {flow: nodes for flow, nodes in (found.layout or {}).items() if f"flows/{flow}.yaml" != path}
    found.revision += 1
    db.flush()
    platform_console.record(db, "template.draft_saved", actor_user_id, None,
                            {"template": key, "version": version, "file": path, "removed": True,
                             "revision": found.revision})
    return found


def set_layout(db, key: str, version: str, flow: str, positions: dict[str, dict[str, float]]) -> TemplateVersion:
    """Store where a flow's nodes are drawn; the files, the revision and the problems do not change."""
    found = draft(db, key, version)
    if f"flows/{flow}.yaml" not in found.bundle["files"]:
        raise TemplateRefused("not_found")
    if len(positions) > MAX_NODES or any(
            set(point) != {"x", "y"} or not all(abs(float(value)) <= MAX_COORDINATE for value in point.values())
            for point in positions.values()):
        raise TemplateRefused("invalid")
    found.layout = (found.layout or {}) | {flow: {node: {"x": float(p["x"]), "y": float(p["y"])}
                                                  for node, p in positions.items()}}
    db.flush()
    return found


def check(version: TemplateVersion) -> dict[str, Any]:
    """The draft's problems as a publication would find them, and the values each node of each flow may read."""
    files = dict(version.bundle["files"])
    found = problems(files, version.template_key, version.version)
    readable: dict[str, dict[str, dict[str, str]]] = {}
    if not any(p["rule"] in ("template", "ontology", "policies") for p in found):
        catalog, flows, _ = version_catalog(from_files(files))
        readable = {flow_id: reach(definition, catalog) for flow_id, definition in flows.items()}
    return {"revision": version.revision, "problems": found, "reach": readable}
