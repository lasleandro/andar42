"""A case's declared objects as the case page shows them (roadmap ON1 step 4): each object's current revision, its
links, and the evidence of each value, with the template's words in the reader's language.

Read under the case's visibility (the caller checks it). A type with `restricted_to` is shown only to the office's
administrators and to members whose grant on the project names one of those roles or functions (D-ON7).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..core.access import Principal
from ..models import AccessGrant, Case, DeclaredObject, Evidence, Project
from . import objects
from .event_vocabulary import attribute_label, link_label, state_label, term_label, type_term
from .templates import template_ontology


def visible_types(db: Session, principal: Principal, project: Project) -> set[str]:
    """The declared types whose objects the person may see in the project."""
    ontology = template_ontology(project.template_key)
    if "tenant_admin" in principal.roles:
        return set(ontology.types)
    grants = db.execute(select(AccessGrant.role, AccessGrant.function_key).where(
        AccessGrant.membership_id == principal.membership_id,
        or_(AccessGrant.project_id == project.id, AccessGrant.project_id.is_(None)))).all()
    held = {role for role, _ in grants} | {function for _, function in grants if function}
    return {key for key, spec in ontology.types.items() if not spec.restricted_to or held & set(spec.restricted_to)}


def evidence_of(db: Session, ids: list[int]) -> dict[int, dict[str, Any]]:
    if not ids:
        return {}
    rows = db.scalars(select(Evidence).where(Evidence.id.in_(ids)))
    return {row.id: {"excerpt": row.excerpt, "page": row.page, "document_id": row.document_id} for row in rows}


def case_objects(db: Session, principal: Principal, case: Case, locale: str, offset: int, limit: int) -> dict:
    """One page of the case's objects, oldest first by type; `next` is the next offset, or None."""
    project = db.get(Project, case.project_id)
    key = project.template_key
    shown = visible_types(db, principal, project)
    query = (select(DeclaredObject).where(DeclaredObject.case_id == case.id, DeclaredObject.type_key.in_(shown))
             .order_by(DeclaredObject.type_key, DeclaredObject.id))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    page = list(db.scalars(query.offset(offset).limit(limit)))
    revisions = {obj.id: objects.current(db, obj) for obj in page}
    evidence = evidence_of(db, [i for r in revisions.values() for i in (r.evidence or {}).values()])
    links: dict[int, list] = {}
    for row in objects.links_of(db, [obj.id for obj in page]):
        links.setdefault(row.from_object_id, []).append(
            {"key": row.link_key, "label": link_label(key, row.link_key, locale), "to_kind": row.to_kind,
             "to_id": row.to_id})
    data = []
    for obj in page:
        revision = revisions[obj.id]
        data.append({
            "id": obj.id, "type": obj.type_key, "label": term_label(key, type_term(key, obj.type_key), locale),
            "identifier": obj.identifier, "state": obj.state,
            "state_label": state_label(key, obj.type_key, obj.state, locale) if obj.state else None,
            "revision": revision.number, "basis": revision.basis,
            "attributes": [{"name": name, "label": attribute_label(key, obj.type_key, name, locale), "value": value,
                            "evidence": evidence.get((revision.evidence or {}).get(name))}
                           for name, value in revision.attributes.items()],
            "links": links.get(obj.id, []),
        })
    return {"data": data, "next": offset + limit if offset + limit < total else None}
