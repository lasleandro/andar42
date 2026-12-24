"""Templates as data (roadmap WB0): the platform's templates and their versions, for its operators.

- **Seed.** Each folder of `templates/` is published as its version when that version is not stored yet (`seed`);
  a stored version whose files differ from its folder is reported, never overwritten (D-WB7).
- **Check.** A version is checked as a whole before it is published (`problems`): `template.yaml` and the sections
  its steps read (`template_sections`), the declared types, policies and plan, each flow through the publication rules
  against the version's own catalog, the words of the flows and types, and the office's desks. A version with any
  problem stays a draft.
- **Write.** Creating a template, starting a draft from a version, publishing it and setting who may install it, each
  recorded in the platform's events. Every function binds its transaction to the platform operator
  (`set_platform_context`), the only role row-level security lets write these tables; the caller commits.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import yaml
from sqlalchemy import text as sql
from sqlalchemy.orm import Session

from ..core.crypto.tokens import content_digest
from ..core.database import set_platform_context
from ..flows.catalog import Catalog, Capability
from ..flows.definition import DefinitionError, FlowDefinition, Subflow, parse_definition
from ..flows.validator import validate
from ..models import StoredTemplate, Tenant, TemplateVersion
from ..models.templates import VISIBILITIES
from ..ontology.declaration import OntologyError, parse_ontology
from ..ontology.plan import parse_plan
from ..ontology.policies import parse_policies
from . import platform_console
from .event_vocabulary import ontology_problems, problems as vocabulary_problems, screen_word_problems
from .template_sections import problems as section_problems
from .templates import (LIBRARIES, TEMPLATES, Template, from_files, library_flows, library_path, register,
                        template_kind)

KEY = re.compile(r"^[a-z][a-z0-9_]{1,62}$")
_VERSION_LINE = re.compile(r"^version:.*$", re.MULTILINE)


class TemplateRefused(Exception):
    """A request about templates that cannot be done: `invalid` input, a `conflict` with what is stored, a `stale`
    draft revision, a version with `problems`, or `not_found`."""

    def __init__(self, reason: str, problems: list[dict[str, Any]] | None = None):
        super().__init__(reason)
        self.reason = reason
        self.problems = problems or []


def digest(files: dict[str, str]) -> str:
    """SHA-256 of a version's files."""
    return content_digest({"files": files})


def _problem(rule: str, detail: str, node: str | None = None, file: str | None = None) -> dict[str, Any]:
    return {"rule": rule, "node": node, "detail": detail, "file": file}


def all_connections(capabilities: dict[str, Capability]) -> set[str]:
    """Every kind of connection the catalog's capabilities use: a template is checked as if the project had them all;
    installing it checks the project's own (roadmap WB4 step 4)."""
    return {capability.connection for capability in capabilities.values()}


def version_catalog(template: Template) -> tuple[Catalog, dict[str, FlowDefinition], list[dict[str, Any]]]:
    """The catalog a version's flows are checked against (the product's capabilities and functions, the version's
    types, policies, flows and seated roles), the flows that parse by id, and the problems of those that do not."""
    from ..flows.registry import PRODUCT_CATALOG  # the registry reads the templates: imported when first needed
    from .templates import library_flows, template_office, template_ontology, template_policies

    flows: dict[str, FlowDefinition] = {}
    found: list[dict[str, Any]] = []
    for name, text in sorted(template.files.items()):
        if not name.startswith("flows/"):
            continue
        try:
            definition = parse_definition(text)
        except DefinitionError as refused:
            found += [_problem("schema", detail, file=name) for detail in refused.problems]
            continue
        if f"flows/{definition.id}.yaml" != name:
            found.append(_problem("schema", f"the flow {definition.id} is in {name}", file=name))
        flows[definition.id] = definition
    seated = {role for station in (template_office(template).get("stations") or []) for role in station["roles"]}
    catalog = Catalog(capabilities=PRODUCT_CATALOG.capabilities, functions=PRODUCT_CATALOG.functions,
                      flows={(d.id, d.version): d for d in flows.values()} | library_flows(template),
                      ontology=template_ontology(template),
                      policies=template_policies(template), seated=frozenset(seated) or None)
    return catalog, flows, found


def _declaration_problems(template: Template) -> list[dict[str, Any]]:
    """The declared types, policies and plan: each parses and agrees with the others."""
    from ..flows.registry import PRODUCT_CATALOG

    found: list[dict[str, Any]] = []
    try:
        ontology = parse_ontology(template.text("ontology.yaml") or "")
    except OntologyError as refused:
        return [_problem("ontology", detail, file="ontology.yaml") for detail in refused.problems]
    try:
        parse_policies(template.text("policies.yaml") or "", ontology, PRODUCT_CATALOG.capabilities)
    except OntologyError as refused:
        found += [_problem("policies", detail, file="policies.yaml") for detail in refused.problems]
    flows: dict[str, FlowDefinition] = {}
    for name, text in template.files.items():
        if name.startswith("flows/"):
            try:
                definition = parse_definition(text)
            except DefinitionError:
                continue  # reported with the flows
            flows[definition.id] = definition
    settings = yaml.safe_load(template.text("template.yaml") or "") or {}
    try:
        parse_plan(template.text("plan.yaml") or "", flows, ontology, settings.get("intake_flow"))
    except OntologyError as refused:
        found += [_problem("plan", detail, file="plan.yaml") for detail in refused.problems]
    return found


def _settings_problems(files: dict[str, str], key: str | None, version: str | None) -> list[dict[str, Any]]:
    try:
        settings = yaml.safe_load(files.get("template.yaml") or "")
    except yaml.YAMLError:
        return [_problem("template", "template.yaml is not YAML", file="template.yaml")]
    if not isinstance(settings, dict) or not all(settings.get(name) for name in ("key", "version", "name")):
        return [_problem("template", "template.yaml names the key, the version and the name", file="template.yaml")]
    found = []
    if key is not None and settings["key"] != key:
        found.append(_problem("template", f"template.yaml names the key {settings['key']}, not {key}", file="template.yaml"))
    if version is not None and str(settings["version"]) != version:
        found.append(_problem("template", f"template.yaml names the version {settings['version']}, not {version}",
                              file="template.yaml"))
    return found


def _office_problems(template: Template, flows: dict[str, FlowDefinition]) -> list[dict[str, Any]]:
    from .templates import template_office

    nodes = {node for definition in flows.values() for node in definition.nodes}
    return [_problem("office", f"the desk {desk['key']} holds {node}, which no flow has", node=node, file="office.yaml")
            for desk in template_office(template).get("desks") or [] for node in desk.get("nodes") or []
            if node not in nodes]


def _library_problems(template: Template, catalog: Catalog, flows: dict[str, FlowDefinition],
                      connections: set[str]) -> list[dict[str, Any]]:
    """The library flows copied into the template, checked against the template's own declarations (a list, a type
    or a model profile they read must be declared here too, roadmap MS6); and, in a library, that its flows call no
    subflow: a library's flow is copied alone."""
    found = []
    for (called, version), definition in library_flows(template).items():
        name = f"{LIBRARIES}{called.split('/')[0]}/{version}/{definition.id}.yaml"
        found += [_problem(p.rule, f"the library flow {called}: {p.detail}", p.node, name)
                  for p in validate(definition, catalog, connections)]
    if template_kind(template) == "library":
        found += [_problem("schema", "a library's flow calls no subflow", node, f"flows/{definition.id}.yaml")
                  for definition in flows.values() for node, step in definition.nodes.items()
                  if isinstance(step, Subflow)]
    return found


def problems(files: dict[str, str], key: str | None = None, version: str | None = None) -> list[dict[str, Any]]:
    """Everything that keeps a version's files from being published (rule, node, detail, file); empty when they can
    be. `key` and `version` are what `template.yaml` must name."""
    found = _settings_problems(files, key, version)
    if found:
        return found
    template = from_files(files)
    found = _declaration_problems(template)
    if any(p["rule"] in ("ontology", "policies") for p in found):
        return found  # the flows are checked against the types and policies
    catalog, flows, flow_problems = version_catalog(template)
    found += flow_problems
    connections = all_connections(dict(catalog.capabilities))
    for definition in flows.values():
        name = f"flows/{definition.id}.yaml"
        found += [_problem(p.rule, p.detail, p.node, name) for p in validate(definition, catalog, connections)]
        found += [_problem("vocabulary", detail, file="vocabulary.yaml")
                  for detail in vocabulary_problems(template, definition, catalog.capabilities)]
    found += _library_problems(template, catalog, flows, connections)
    # The plan's and the screens' words are read against the flows and the plan: not while either does not parse.
    if not flow_problems and not any(p["rule"] == "plan" for p in found):
        found += [_problem("vocabulary", detail, file="vocabulary.yaml") for detail in ontology_problems(template)]
        found += [_problem("vocabulary", detail, file="vocabulary.yaml")
                  for detail in screen_word_problems(template, list(flows.values()), catalog.capabilities)]
    settings = yaml.safe_load(files["template.yaml"])
    copies = list(library_flows(template).values())
    found += [_problem("template", detail, file="template.yaml")
              for detail in section_problems(settings, list(flows.values()) + copies)]
    return found + _office_problems(template, flows)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _is_library(files: dict[str, str]) -> bool:
    settings = yaml.safe_load(files.get("template.yaml") or "")
    return isinstance(settings, dict) and settings.get("kind") == "library"


def _library_files(db: Session, key: str, version: str) -> dict[str, str] | None:
    """The files of a public library's published version; None when there is no such library version. A private
    template describes one tenant's work, so it is never copied into another template."""
    stored = db.get(StoredTemplate, key)
    row = _version(db, key, version)
    if stored is None or stored.visibility != "public" or row is None or row.status != "published":
        return None
    files = dict(row.bundle["files"])
    return files if _is_library(files) else None


def _called_libraries(files: dict[str, str]) -> dict[str, tuple[str, str, str]]:
    """`{copy path: (library, version, flow)}` for each library flow a subflow of the files calls."""
    wanted = {}
    for name, text in files.items():
        if not name.startswith("flows/"):
            continue
        try:
            definition = parse_definition(text)
        except DefinitionError:
            continue
        wanted |= {library_path(s.library, s.version, s.flow): (s.library, str(s.version), s.flow)
                   for s in definition.nodes.values() if isinstance(s, Subflow) and s.library}
    return wanted


def published_libraries(db: Session) -> list[dict[str, Any]]:
    """The flows of every public library's published versions, for the studio's palette: the library, its version,
    and each flow's id, title, inputs and outcomes (roadmap MS6)."""
    from ..flows.definition import Conclusion

    set_platform_context(db)
    rows = (db.query(TemplateVersion).join(StoredTemplate, StoredTemplate.key == TemplateVersion.template_key)
            .filter(TemplateVersion.status == "published", StoredTemplate.visibility == "public")
            .order_by(TemplateVersion.template_key, TemplateVersion.id))
    found = []
    for row in rows:
        files = dict(row.bundle.get("files") or {})
        if not _is_library(files):
            continue
        for name, text in sorted(files.items()):
            if name.startswith("flows/"):
                d = parse_definition(text)
                found.append({"library": row.template_key, "version": int(row.version), "id": d.id, "title": d.title,
                              "inputs": dict(d.inputs),
                              "outcomes": sorted({n.outcome for n in d.nodes.values() if isinstance(n, Conclusion)})})
    return found


def with_libraries(db: Session, files: dict[str, str]) -> dict[str, str]:
    """A draft's files with a copy of each library flow its subflows call, from the library's published version
    (roadmap MS6), and without the copies none calls any more. A library version that is not published is not
    copied: the check says the subflow's flow is not published."""
    set_platform_context(db)
    wanted = _called_libraries(files)
    kept = {name: text for name, text in files.items() if not name.startswith(LIBRARIES) or name in wanted}
    for path, (library, version, flow) in wanted.items():
        source = None if path in kept else (_library_files(db, library, version) or {}).get(f"flows/{flow}.yaml")
        if source is not None:
            kept[path] = source
    return kept


def _version(db: Session, key: str, version: str) -> TemplateVersion | None:
    return db.query(TemplateVersion).filter(TemplateVersion.template_key == key,
                                            TemplateVersion.version == version).one_or_none()


#: The advisory lock two seeders take in turn (PostgreSQL), so neither inserts a template the other is inserting.
SEED_LOCK = 4250


def seed(db: Session, actor_user_id: int | None = None) -> list[dict[str, str]]:
    """Publish each repository template's version that is not stored yet; report one stored with other files. The
    caller commits. Each result: key, version and outcome (`seeded`, `present` or `differs`)."""
    set_platform_context(db)
    db.execute(sql("SELECT pg_advisory_xact_lock(:lock)"), {"lock": SEED_LOCK})
    results = []
    for template in TEMPLATES.values():
        files = dict(template.files)
        stored = _version(db, template.key, template.version)
        if stored is not None:
            outcome = "present" if stored.digest == digest(files) else "differs"
            results.append({"key": template.key, "version": template.version, "outcome": outcome})
            continue
        found = problems(files, template.key, template.version)
        if found:
            raise TemplateRefused("problems", found)
        if db.get(StoredTemplate, template.key) is None:
            db.add(StoredTemplate(key=template.key, name=template.name, visibility="public", created_by=actor_user_id))
            db.flush()
        db.add(TemplateVersion(template_key=template.key, version=template.version, status="published",
                               bundle={"files": files}, layout={}, revision=1, digest=digest(files),
                               notes=f"templates/{template.directory}", created_by=actor_user_id,
                               published_by=actor_user_id, published_at=_now()))
        db.flush()
        platform_console.record(db, "template.seeded", actor_user_id, None,
                                {"template": template.key, "version": template.version})
        results.append({"key": template.key, "version": template.version, "outcome": "seeded"})
    return results


def template_body(stored: StoredTemplate, versions: list[TemplateVersion]) -> dict[str, Any]:
    return {"key": stored.key, "name": stored.name, "visibility": stored.visibility, "for_tenant_id": stored.for_tenant_id,
            "created_at": stored.created_at.isoformat(), "versions": [version_body(v) for v in versions]}


def version_body(version: TemplateVersion) -> dict[str, Any]:
    return {"version": version.version, "status": version.status, "revision": version.revision,
            "digest": version.digest, "based_on": version.based_on, "notes": version.notes,
            "created_at": version.created_at.isoformat(),
            "published_at": version.published_at.isoformat() if version.published_at else None}


def list_templates(db: Session, limit: int, after: str | None = None) -> tuple[list[dict[str, Any]], str | None]:
    """The platform's templates by key, each with its versions, paged by key."""
    set_platform_context(db)
    query = db.query(StoredTemplate)
    if after is not None:
        query = query.filter(StoredTemplate.key > after)
    rows = query.order_by(StoredTemplate.key).limit(limit + 1).all()
    page = rows[:limit]
    versions: dict[str, list[TemplateVersion]] = {}
    for version in (db.query(TemplateVersion).filter(TemplateVersion.template_key.in_([t.key for t in page]))
                    .order_by(TemplateVersion.id)):
        versions.setdefault(version.template_key, []).append(version)
    return [template_body(t, versions.get(t.key, [])) for t in page], (page[-1].key if len(rows) > limit else None)


def stored_template(db: Session, key: str) -> StoredTemplate:
    set_platform_context(db)
    stored = db.get(StoredTemplate, key)
    if stored is None:
        raise TemplateRefused("not_found")
    return stored


def versions_of(db: Session, key: str) -> list[TemplateVersion]:
    """A template's versions, oldest first."""
    set_platform_context(db)
    return db.query(TemplateVersion).filter(TemplateVersion.template_key == key).order_by(TemplateVersion.id).all()


def stored_version(db: Session, key: str, version: str) -> TemplateVersion:
    set_platform_context(db)
    found = _version(db, key, version)
    if found is None:
        raise TemplateRefused("not_found")
    return found


def _check_audience(db: Session, visibility: str, for_tenant_id: int | None) -> None:
    if visibility not in VISIBILITIES:
        raise TemplateRefused("invalid")
    if visibility == "private" and (for_tenant_id is None or db.get(Tenant, for_tenant_id) is None):
        raise TemplateRefused("invalid", [_problem("visibility", "a private template names the tenant it is for")])


#: What a new template starts from besides its settings (roadmap WB3, the studio follow-up): one type with two states,
#: an intake flow that ends at once, and a case that closes when its item is done, with their words. Every list of the
#: part forms and the canvas then has something to offer, and the draft is publishable; the team renames and grows it.
STARTER_PARTS: dict[str, Any] = {
    "ontology.yaml": {"types": {"item": {
        "description": "What the office works on; rename it, its attributes and its states.", "container": "case",
        "attributes": {"title": {"range": "text", "required": True}},
        "states": ["received", "done"], "initial": "received", "transitions": {"received": ["done"]}}}},
    "plan.yaml": {"milestones": {"done": {"type": "item", "state": "done"}}, "closes_when": "done"},
    "vocabulary.yaml": {
        "terms": {"item": {"pt-BR": "o item", "en-US": "the item"}},
        "objects": {"types": {"item": {"term": "item", "attributes": {"title": {"pt-BR": "Título", "en-US": "Title"}},
                                       "states": {"received": {"pt-BR": "Recebido", "en-US": "Received"},
                                                  "done": {"pt-BR": "Concluído", "en-US": "Done"}}}}},
        "milestones": {"done": {"pt-BR": "Concluído", "en-US": "Done"}}},
    "flows/intake.yaml": {"id": "intake", "version": 1, "title": "Entrada", "inputs": {"entry": "ref<entry>"},
                          "start": "end", "nodes": {"end": {"type": "conclusion", "outcome": "done"}}},
}


def _yaml(content: Any) -> str:
    return yaml.safe_dump(content, allow_unicode=True, sort_keys=False)


def _starter_files(key: str, name: str) -> dict[str, str]:
    """The files of a new template's first draft: its settings (the starter flow as its intake), an office without
    desks, and the starter parts."""
    return {"template.yaml": _yaml({"key": key, "version": "1", "name": name, "case_prefix": "CS", "intake_flow": "intake",
                                   "link": {"reference_pattern": r"\bREF-\d{3,10}\b"}}),
            "office.yaml": _yaml({"columns": 1, "desks": []}),
            **{path: _yaml(content) for path, content in STARTER_PARTS.items()}}


def create_template(db: Session, *, key: str, name: str, visibility: str, for_tenant_id: int | None,
                    actor_user_id: int) -> tuple[StoredTemplate, TemplateVersion]:
    """A new template with its first draft, version 1, made of the starter parts. A private one names its tenant
    (D-WB3)."""
    set_platform_context(db)
    name = name.strip()
    if not KEY.fullmatch(key) or not name:
        raise TemplateRefused("invalid")
    _check_audience(db, visibility, for_tenant_id)
    if db.get(StoredTemplate, key) is not None or key in TEMPLATES:
        raise TemplateRefused("conflict")
    stored = StoredTemplate(key=key, name=name, visibility=visibility,
                            for_tenant_id=for_tenant_id if visibility == "private" else None, created_by=actor_user_id)
    db.add(stored)
    db.flush()
    draft = TemplateVersion(template_key=key, version="1", status="draft", bundle={"files": _starter_files(key, name)},
                            layout={}, revision=1, created_by=actor_user_id)
    db.add(draft)
    db.flush()
    platform_console.record(db, "template.created", actor_user_id, stored.for_tenant_id,
                            {"template": key, "visibility": visibility})
    return stored, draft


def _next_version(db: Session, key: str) -> str:
    numbers = [int(v) for (v,) in db.query(TemplateVersion.version).filter(TemplateVersion.template_key == key)
               if v.isdigit()]
    return str(max(numbers, default=0) + 1)


def start_draft(db: Session, key: str, from_version: str, actor_user_id: int) -> TemplateVersion:
    """A draft of the next version, with the files and layout of `from_version`. A template has one draft at a
    time."""
    stored_template(db, key)
    source = stored_version(db, key, from_version)
    if db.query(TemplateVersion.id).filter(TemplateVersion.template_key == key,
                                           TemplateVersion.status == "draft").first() is not None:
        raise TemplateRefused("conflict")
    number = _next_version(db, key)
    files = dict(source.bundle["files"])
    files["template.yaml"] = _VERSION_LINE.sub(f'version: "{number}"', files["template.yaml"], count=1)
    draft = TemplateVersion(template_key=key, version=number, status="draft", bundle={"files": files},
                            layout=dict(source.layout or {}), revision=1, based_on=source.version,
                            created_by=actor_user_id)
    db.add(draft)
    db.flush()
    platform_console.record(db, "template.draft_started", actor_user_id, None,
                            {"template": key, "version": number, "from": source.version})
    return draft


def publish(db: Session, key: str, version: str, notes: str, actor_user_id: int) -> TemplateVersion:
    """Freeze a draft as a published version, with the library flows its subflows call copied in (roadmap MS6),
    after checking it as a whole; `problems` refuses it with what is wrong, and it stays a draft."""
    draft = stored_version(db, key, version)
    if draft.status != "draft":
        raise TemplateRefused("conflict")
    files = with_libraries(db, dict(draft.bundle["files"]))
    draft.bundle = {"files": files}
    found = problems(files, key, version)
    if found:
        raise TemplateRefused("problems", found)
    draft.status, draft.digest, draft.notes = "published", digest(files), notes.strip() or None
    draft.published_by, draft.published_at = actor_user_id, _now()
    db.flush()
    register(from_files(files))
    platform_console.record(db, "template.published", actor_user_id, None,
                            {"template": key, "version": version, "digest": draft.digest})
    return draft


def set_audience(db: Session, key: str, visibility: str, for_tenant_id: int | None, actor_user_id: int) -> StoredTemplate:
    """Make a template public, or private to one tenant; making it public is the operator's explicit act (D-WB3)."""
    stored = stored_template(db, key)
    _check_audience(db, visibility, for_tenant_id)
    before = (stored.visibility, stored.for_tenant_id)
    stored.visibility = visibility
    stored.for_tenant_id = for_tenant_id if visibility == "private" else None
    if before != (stored.visibility, stored.for_tenant_id):
        platform_console.record(db, "template.audience_set", actor_user_id, stored.for_tenant_id,
                                {"template": key, "visibility": visibility, "before": before[0]})
    db.flush()
    return stored

