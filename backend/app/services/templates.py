"""Project templates the platform offers. A project records the template and version it installed.

A template version is a set of files: `template.yaml` (case codes, Drive folders, how entries are linked, the fields of
its spreadsheets), `flows/*.yaml` (its flow definitions, published into a project on installation), `office.yaml`
(the desks of its virtual office), `vocabulary.yaml` (its words), `ontology.yaml` (its declared types, roadmap ON0),
`policies.yaml` (its declared policies, ON4), `plan.yaml` (its case plan, ON5) and `samples/*.yaml`.

Versions live in the platform's tables (roadmap WB0, `services/template_store.py`). The repository's folders under
`templates/` are the seed and the reference: every directory with a `template.yaml` is one, keyed by the `key` it
declares (ON7), and is read from disk, as its seeded version holds the same files (D-WB7). Any other version (one built
in the editor) is read once from the database through `template_bundle(key, version)` and kept: a published version
never changes.

Every reader takes a reference: `(key, version)`, as a project holds them (`template_ref(project)`), or a bare key for the
version on disk (scripts and tests).
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any, Union

import yaml
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import PROJECT_ROOT
from ..ontology.declaration import EMPTY, Ontology, parse_ontology
from ..ontology.plan import Plan, parse_plan
from ..ontology.policies import NONE, Policies, parse_policies

TEMPLATES_DIR = PROJECT_ROOT / "templates"


@dataclass(frozen=True, eq=False)
class Template:
    """One version of a template: its files by relative path. `directory` names its folder when the repository holds
    it."""

    key: str
    version: str
    name: str
    files: Mapping[str, str]
    directory: str | None = None
    #: What the readers made of this version in hand (a draft being checked), kept as long as it is.
    memo: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def path(self) -> Path:
        if self.directory is None:
            raise ValueError(f"template {self.key} {self.version} has no folder")
        return TEMPLATES_DIR / self.directory

    def text(self, name: str) -> str | None:
        """A file's text, or None when the version has no such file."""
        return self.files.get(name)


#: `(key, version)`, a bare key for the version on disk, a version in hand (a draft being checked), or None for no
#: template.
TemplateRef = Union[str, tuple[str, str], Template, None]


def by_reference(read: Callable[[TemplateRef], Any]) -> Callable[[TemplateRef], Any]:
    """Cache what `read` makes of a published version, by its reference. A version in hand (a draft being checked)
    keeps it in its own `memo`, so it goes with the version."""
    cached = cache(read)
    name = f"{read.__module__}.{read.__name__}"

    def reader(reference: TemplateRef) -> Any:
        if not isinstance(reference, Template):
            return cached(reference)
        if name not in reference.memo:
            reference.memo[name] = read(reference)
        return reference.memo[name]

    reader.__doc__, reader.__name__, reader.cache_clear = read.__doc__, read.__name__, cached.cache_clear
    return reader


def folder_files(path: Path) -> dict[str, str]:
    """The files of a template folder, by path relative to it: its YAML files, its flows and its samples. The JSON
    Schema export (`ontology.schema.json`) is derived from `ontology.yaml`, so it is not one of them."""
    found = {p.name: p.read_text(encoding="utf-8") for p in sorted(path.glob("*.yaml"))}
    for sub in ("flows", "samples"):
        found |= {f"{sub}/{p.name}": p.read_text(encoding="utf-8") for p in sorted((path / sub).glob("*.yaml"))}
    return found


def from_files(files: Mapping[str, str], directory: str | None = None) -> Template:
    """A template version from its files; `template.yaml` names its key, version and name."""
    settings = yaml.safe_load(files["template.yaml"]) or {}
    return Template(key=settings["key"], version=str(settings["version"]), name=settings["name"], files=dict(files),
                    directory=directory)


def _discover() -> dict[str, Template]:
    """Every template folder, by its key."""
    found: dict[str, Template] = {}
    for path in sorted(TEMPLATES_DIR.glob("*/template.yaml")):
        template = from_files(folder_files(path.parent), path.parent.name)
        if template.key in found:
            raise ValueError(f"two template folders declare the key {template.key!r}")
        found[template.key] = template
    return found


#: The templates the repository holds, by key: the seed of the platform's tables.
TEMPLATES: dict[str, Template] = _discover()
_VERSIONS: dict[tuple[str, str], Template] = {(t.key, t.version): t for t in TEMPLATES.values()}
_LOCK = threading.Lock()
_sessions: Callable[[], Session] | None = None


def configure(sessions: Callable[[], Session] | None) -> None:
    """Where versions outside the repository are read from: the API and the workers name their sessions at start.
    Without it, only the repository's templates are known."""
    global _sessions
    _sessions = sessions


def register(template: Template) -> None:
    """Keep a published version this process read or published."""
    with _LOCK:
        _VERSIONS[(template.key, template.version)] = template


def as_version(files: Mapping[str, str], key: str, version: str) -> Template:
    """The files as version `version` of `key`. A snapshot (`<version>.r<revision>`, a draft frozen for a simulation)
    holds the files of its draft's version."""
    template = from_files(files)
    if (template.key, template.version) != (key, version.split(".r", 1)[0]):
        raise ValueError(f"template version {key} {version} holds the files of {template.key} {template.version}")
    return Template(key=key, version=version, name=template.name, files=template.files)


def _load(key: str, version: str) -> Template | None:
    if _sessions is None:
        return None
    with _sessions() as db:
        found = db.execute(text("SELECT template_bundle(:key, :version)"), {"key": key, "version": version}).scalar()
    if not found:
        return None
    template = as_version(found["files"], key, version)
    register(template)
    return template


def template_ref(project: Any) -> tuple[str, str] | None:
    """The reference a project holds: its template key and the version it installed."""
    if project is None or project.template_key is None:
        return None
    return (project.template_key, project.template_version)


def get(reference: TemplateRef) -> Template | None:
    """The template version a reference names, or None when the platform does not know it."""
    if reference is None or isinstance(reference, Template):
        return reference
    if isinstance(reference, str):
        return TEMPLATES.get(reference)
    found = _VERSIONS.get(reference)
    return found if found is not None else _load(*reference)


def known(reference: TemplateRef) -> bool:
    return get(reference) is not None


def _required(reference: TemplateRef) -> Template:
    template = get(reference)
    if template is None:
        raise KeyError(reference)
    return template


def _yaml(template: Template, name: str) -> Any:
    found = template.text(name)
    return None if found is None else yaml.safe_load(found)


@by_reference
def template_settings(reference: TemplateRef) -> dict[str, Any]:
    """The template's `template.yaml`."""
    return _yaml(_required(reference), "template.yaml")


@by_reference
def template_model_profiles(reference: TemplateRef) -> dict[str, str]:
    """The model profiles the template's steps ask for (roadmap MS5), each with what it is for; none for no template.
    A draft's section of the wrong shape gives what can be read of it: its problems are told by the check."""
    template = get(reference)
    profiles = (_yaml(template, "template.yaml") or {}).get("model_profiles") if template is not None else None
    if not isinstance(profiles, dict):
        return {}
    return {str(key): str(profile.get("description", "")) if isinstance(profile, dict) else ""
            for key, profile in profiles.items()}


def template_flows(reference: TemplateRef) -> dict[str, str]:
    """The template's flow definitions, as YAML text, by file name."""
    return {name[len("flows/"):-len(".yaml")]: body for name, body in sorted(_required(reference).files.items())
            if name.startswith("flows/")}


#: Where a template holds the library flows its subflows call (roadmap MS6): `libraries/<library>/<version>/<flow>.yaml`,
#: copied from the library's published version when the draft's flow is saved, and frozen with the template.
LIBRARIES = "libraries/"


def library_path(library: str, version: int | str, flow: str) -> str:
    return f"{LIBRARIES}{library}/{version}/{flow}.yaml"


def template_kind(reference: TemplateRef) -> str:
    """`project`, a template a tenant installs, or `library`, flows other templates copy (roadmap MS6)."""
    template = get(reference)
    settings = _yaml(template, "template.yaml") if template is not None else None
    return str((settings or {}).get("kind") or "project") if isinstance(settings, dict) else "project"


@by_reference
def library_flows(reference: TemplateRef) -> dict[tuple[str, int], Any]:
    """The library flows copied into the template, by the id its subflows call them under (`<library>/<flow>`) and
    the library's version; none for no template."""
    from ..flows.definition import parse_definition

    template = get(reference)
    found = {}
    for name, text in sorted(template.files.items()) if template is not None else []:
        if name.startswith(LIBRARIES):
            library, version, _ = name[len(LIBRARIES):].split("/")
            definition = parse_definition(text)
            found[(f"{library}/{definition.id}", int(version))] = definition
    return found


@by_reference
def template_office(reference: TemplateRef) -> dict[str, Any]:
    """The template's `office.yaml`: its desks and the flow nodes each holds; empty when it has no office."""
    return _yaml(_required(reference), "office.yaml") or {"columns": 1, "desks": []}


def template_vocabulary(reference: TemplateRef) -> dict[str, Any] | None:
    """The template's `vocabulary.yaml`; None for no template or a template without the file."""
    template = get(reference)
    return None if template is None else _yaml(template, "vocabulary.yaml")


@by_reference
def template_ontology(reference: TemplateRef) -> Ontology:
    """The template's declared types (`ontology.yaml`); empty for a template without the file, or no template."""
    template = get(reference)
    if template is None or template.text("ontology.yaml") is None:
        return EMPTY
    return parse_ontology(template.text("ontology.yaml"))


@by_reference
def template_policies(reference: TemplateRef) -> Policies:
    """The template's declared policies (`policies.yaml`), checked against its types and the product catalog; none
    for a template without the file, or no template."""
    from ..flows.registry import PRODUCT_CATALOG  # the catalog reads the templates: imported when first needed

    template = get(reference)
    if template is None or template.text("policies.yaml") is None:
        return NONE
    return parse_policies(template.text("policies.yaml"), template_ontology(reference), PRODUCT_CATALOG.capabilities)


@by_reference
def template_plan(reference: TemplateRef) -> Plan:
    """The template's case plan (`plan.yaml`), with `intake_flow` of `template.yaml` as its intake trigger when the
    plan names none; checked against the template's flows and types. Empty for no template."""
    from ..flows.definition import parse_definition

    template = get(reference)
    if template is None:
        return Plan()
    flows = {definition.id: definition for definition in map(parse_definition, template_flows(reference).values())}
    return parse_plan(template.text("plan.yaml") or "", flows, template_ontology(reference),
                      template_settings(reference).get("intake_flow"))


def intake_flow(reference: TemplateRef) -> str | None:
    """The flow the project starts for each new entry: the plan's intake trigger."""
    intake = template_plan(reference).intake
    return intake.start if intake else None
