"""Objects of a template's declared types (roadmap ON1 step 2): create, revise, link, unlink and move between states.

Every operation works in the caller's tenant transaction (the caller commits) and writes its audit event. The
attributes of a revision are validated against the type's model (`ontology/schemas.py`) before insert; a reference
must point to something of its type in the same project. A refusal says which attributes or rule, never a value.
Office events are written by whoever acts (the flow runtime for a capability, a task's decision for a person), as for
the platform's other records (`services/office_events.py`, `AUDIT_COVERAGE`).

Cardinality of a link is checked under a lock: the source object's row, and on PostgreSQL a transaction lock on the
target for the kinds that allow one link per target.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import error_codes
from ..models import (Alert, Case, DeclaredObject, Deadline, DocumentReference, Entry, FlowRun, FlowTask, ObjectLink,
                      ObjectRevision, Project)
from ..ontology.declaration import ObjectType, Ontology, ref_target
from ..ontology.kernel import KERNEL_TYPES
from ..ontology.schemas import python_type, type_model
from .audit import record_event
from .office_events import Actor
from .templates import template_ontology, template_ref

#: The table of each kernel type a reference or a link may point to (a sent message has none: it is not checked).
_KERNEL_MODELS = {"entry": Entry, "case": Case, "document": DocumentReference, "task": FlowTask,
                  "deadline": Deadline, "alert": Alert, "run": FlowRun}
LINK_LOCK_CLASS = 4249


class ObjectRefused(Exception):
    """An object operation that cannot be done. `code` is one of `error_codes`; `problems` says why, without values."""

    def __init__(self, code: str, problems: list[str] | None = None):
        super().__init__(code)
        self.code = code
        self.problems = problems or []


@dataclass(frozen=True)
class Declaration:
    """A project's template, its version and its declared types."""

    template_key: str
    template_version: str
    ontology: Ontology

    def type(self, type_key: str) -> ObjectType:
        spec = self.ontology.types.get(type_key)
        if spec is None:
            raise ObjectRefused(error_codes.OBJECT_INVALID, [f"{type_key!r} is not a declared type"])
        return spec


def declaration(db: Session, project_id: int) -> Declaration:
    project = db.get(Project, project_id)
    if project is None:
        raise ObjectRefused(error_codes.NOT_FOUND)
    return Declaration(project.template_key, project.template_version, template_ontology(template_ref(project)))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _actor_fields(prefix: str, actor: Actor) -> dict[str, Any]:
    return {f"{prefix}_kind": actor.kind, f"{prefix}_user_id": actor.user_id, f"{prefix}_ref": actor.ref}


def _exists(db: Session, project_id: int, kind: str, target_id: int) -> bool:
    """Whether `kind` (a kernel type or a declared type) has a record `target_id` in the project's tenant."""
    if kind in KERNEL_TYPES:
        model = _KERNEL_MODELS.get(kind)
        return model is None or db.get(model, target_id) is not None
    found = db.get(DeclaredObject, target_id)
    return found is not None and found.project_id == project_id and found.type_key == kind


def fitting(spec: ObjectType, values: dict[str, Any]) -> dict[str, Any]:
    """A proposal's attributes: each value that fits its attribute, as stored (money as a decimal string, a date in ISO
    form), the others left out (they stay doubts)."""
    kept: dict[str, Any] = {}
    for name, value in values.items():
        attribute = spec.attributes.get(name)
        if attribute is None or value is None:
            continue
        adapter = TypeAdapter(python_type(attribute))
        try:
            kept[name] = adapter.dump_python(adapter.validate_python(value), mode="json")
        except ValidationError:
            continue
    return kept


def _valid_attributes(db: Session, project_id: int, type_key: str, spec: ObjectType, values: dict[str, Any],
                      partial: bool = False) -> dict:
    """The attributes as stored (JSON), or `ObjectRefused` naming the attributes that do not fit. A `partial` set (a
    model's proposal) keeps what fits and may lack required attributes: a person completes it."""
    if partial:
        attributes = fitting(spec, values)
    else:
        try:
            attributes = type_model(type_key, spec).model_validate(values).model_dump(mode="json", exclude_none=True)
        except ValidationError as exc:
            names = sorted({str(error["loc"][0]) if error["loc"] else type_key for error in exc.errors()})
            raise ObjectRefused(error_codes.OBJECT_INVALID, [f"{name} is not valid" for name in names]) from None
    missing = [name for name, value in attributes.items()
               if (target := ref_target(spec.attributes[name].range)) is not None
               and not _exists(db, project_id, target, int(value))]
    if missing:
        raise ObjectRefused(error_codes.OBJECT_INVALID, [f"{name} points to nothing of its type" for name in missing])
    return attributes


def _identifier(spec: ObjectType, attributes: dict[str, Any]) -> str | None:
    if spec.identifier is None or spec.identifier not in attributes:
        return None
    return str(attributes[spec.identifier])[:255]


def _audit(db: Session, obj: DeclaredObject, actor: Actor, *, action: str, details: dict[str, Any],
           run_id: int | None) -> None:
    record_event(db, tenant_id=obj.tenant_id, actor_user_id=actor.user_id, action=action, resource_type="object",
                 resource_id=obj.id, case_id=obj.case_id, cause=f"run:{run_id}" if run_id else None,
                 details={"type": obj.type_key} | details)


def _flush_unique(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError:
        raise ObjectRefused(error_codes.OBJECT_CONFLICT, ["an object of the type already has this identifier"]) from None


def create(db: Session, *, tenant_id: int, project_id: int, type_key: str, attributes: dict[str, Any], actor: Actor,
           case_id: int | None = None, basis: str = "declared", derived_from: tuple[str, int] | None = None,
           evidence: dict[str, int] | None = None, run_id: int | None = None, node: str | None = None) -> DeclaredObject:
    """A new object of the type, with its first revision."""
    found = declaration(db, project_id)
    spec = found.type(type_key)
    if (spec.container == "case") != (case_id is not None):
        raise ObjectRefused(error_codes.OBJECT_INVALID, [f"a {type_key} lives in {'a case' if spec.container == 'case' else 'the project'}"])
    if case_id is not None and (db.get(Case, case_id) is None or db.get(Case, case_id).project_id != project_id):
        raise ObjectRefused(error_codes.NOT_FOUND)
    stored = _valid_attributes(db, project_id, type_key, spec, attributes, partial=basis == "proposed")
    obj = DeclaredObject(tenant_id=tenant_id, project_id=project_id, case_id=case_id, type_key=type_key,
                         identifier=_identifier(spec, stored), state=spec.initial, current_revision=1, run_id=run_id,
                         **_actor_fields("created_by", actor))
    db.add(obj)
    _flush_unique(db)
    _add_revision(db, obj, found, stored, actor, basis, derived_from, evidence, run_id, node)
    _audit(db, obj, actor, action="object.created", details={"revision": 1, "basis": basis}, run_id=run_id)
    _entered_state(db, obj)
    return obj


def _add_revision(db: Session, obj: DeclaredObject, found: Declaration, attributes: dict[str, Any], actor: Actor,
                  basis: str, derived_from: tuple[str, int] | None, evidence: dict[str, int] | None,
                  run_id: int | None, node: str | None) -> ObjectRevision:
    revision = ObjectRevision(tenant_id=obj.tenant_id, object_id=obj.id, number=obj.current_revision,
                              attributes=attributes, basis=basis,
                              derived_from_kind=derived_from[0] if derived_from else None,
                              derived_from_id=derived_from[1] if derived_from else None,
                              evidence={k: v for k, v in (evidence or {}).items() if k in attributes},
                              template_version=found.template_version, run_id=run_id, node=node,
                              **_actor_fields("actor", actor))
    db.add(revision)
    db.flush()
    return revision


def current(db: Session, obj: DeclaredObject) -> ObjectRevision:
    return db.scalars(select(ObjectRevision).where(ObjectRevision.object_id == obj.id,
                                                   ObjectRevision.number == obj.current_revision)).one()


def revise(db: Session, obj: DeclaredObject, changes: dict[str, Any], *, actor: Actor, basis: str = "declared",
           derived_from: tuple[str, int] | None = None, evidence: dict[str, int] | None = None,
           run_id: int | None = None, node: str | None = None) -> ObjectRevision:
    """A new revision: the current attributes with `changes` (an attribute set to None is removed). A revision
    derived from another one defaults to it; the previous revision is kept as it was."""
    found = declaration(db, obj.project_id)
    spec = found.type(obj.type_key)
    previous = current(db, obj)
    merged = {k: v for k, v in (previous.attributes | changes).items() if v is not None}
    stored = _valid_attributes(db, obj.project_id, obj.type_key, spec, merged, partial=basis == "proposed")
    obj.current_revision += 1
    obj.identifier = _identifier(spec, stored)
    obj.updated_at = _now()
    _flush_unique(db)
    kept_evidence = {k: v for k, v in (previous.evidence or {}).items() if k not in changes} | (evidence or {})
    revision = _add_revision(db, obj, found, stored, actor, basis, derived_from or ("revision", previous.id),
                             kept_evidence, run_id, node)
    _audit(db, obj, actor, action="object.revised",
           details={"revision": revision.number, "basis": basis, "attributes": sorted(changes)}, run_id=run_id)
    return revision


def transition(db: Session, obj: DeclaredObject, to_state: str, *, actor: Actor, run_id: int | None = None) -> None:
    """Move the object to a state its type allows from the current one."""
    spec = declaration(db, obj.project_id).type(obj.type_key)
    if obj.state == to_state:
        return
    if not spec.allows(obj.state, to_state):
        raise ObjectRefused(error_codes.OBJECT_INVALID, [f"a {obj.type_key} cannot move from {obj.state} to {to_state}"])
    previous, obj.state, obj.updated_at = obj.state, to_state, _now()
    _audit(db, obj, actor, action="object.transitioned", details={"from": previous, "to": to_state}, run_id=run_id)
    _entered_state(db, obj)


def _entered_state(db: Session, obj: DeclaredObject) -> None:
    """The case plan reacts to an object entering a state (roadmap ON5): its triggers, and the closing milestone."""
    from . import case_plan  # the plan starts flows, whose services import this module

    case_plan.on_state(db, obj)
    case_plan.close_if_reached(db, obj.case_id)


def _lock(db: Session, obj: DeclaredObject, link_key: str, to_kind: str, to_id: int) -> None:
    if db.bind.dialect.name != "postgresql":
        return
    db.execute(select(DeclaredObject.id).where(DeclaredObject.id == obj.id).with_for_update())
    target = int.from_bytes(hashlib.sha256(f"{link_key}:{to_kind}:{to_id}".encode()).digest()[:4], "big", signed=True)
    db.execute(text("SELECT pg_advisory_xact_lock(:k, :id)"), {"k": LINK_LOCK_CLASS, "id": target})


def _active(db: Session, *conditions) -> list[ObjectLink]:
    return list(db.scalars(select(ObjectLink).where(ObjectLink.removed_at.is_(None), *conditions)))


def link(db: Session, obj: DeclaredObject, link_key: str, to_kind: str, to_id: int, *, actor: Actor,
         run_id: int | None = None) -> ObjectLink:
    """Link the object to a record of the link's target type (`to_kind`: the kernel type, or `object`). Linking
    twice to the same record returns the existing link."""
    found = declaration(db, obj.project_id)
    spec = found.ontology.links.get(link_key)
    if spec is None or spec.from_type != obj.type_key:
        raise ObjectRefused(error_codes.OBJECT_INVALID, [f"{link_key!r} is not a link of a {obj.type_key}"])
    target_kind = spec.to_type if spec.to_type in KERNEL_TYPES else "object"
    if to_kind != target_kind or not _exists(db, obj.project_id, spec.to_type, to_id):
        raise ObjectRefused(error_codes.OBJECT_INVALID, [f"{link_key} goes to a {spec.to_type}"])
    _lock(db, obj, link_key, to_kind, to_id)
    same = _active(db, ObjectLink.from_object_id == obj.id, ObjectLink.link_key == link_key,
                   ObjectLink.to_kind == to_kind, ObjectLink.to_id == to_id)
    if same:
        return same[0]
    one_target = spec.cardinality in ("many_to_one", "one_to_one")
    one_source = spec.cardinality in ("one_to_many", "one_to_one")
    if one_target and _active(db, ObjectLink.from_object_id == obj.id, ObjectLink.link_key == link_key):
        raise ObjectRefused(error_codes.OBJECT_CONFLICT, [f"a {obj.type_key} has one {link_key}"])
    if one_source and _active(db, ObjectLink.to_kind == to_kind, ObjectLink.to_id == to_id,
                              ObjectLink.link_key == link_key):
        raise ObjectRefused(error_codes.OBJECT_CONFLICT, [f"a {spec.to_type} has one {link_key}"])
    row = ObjectLink(tenant_id=obj.tenant_id, project_id=obj.project_id, link_key=link_key, from_object_id=obj.id,
                     to_kind=to_kind, to_id=to_id, run_id=run_id, **_actor_fields("created_by", actor))
    db.add(row)
    db.flush()
    _audit(db, obj, actor, action="object.linked", details={"link": link_key, "to_kind": to_kind, "to_id": to_id},
           run_id=run_id)
    return row


def unlink(db: Session, row: ObjectLink, *, actor: Actor) -> None:
    """Remove a link; its row stays, with when and by whom."""
    if row.removed_at is not None:
        return
    row.removed_at, row.removed_by_user_id = _now(), actor.user_id
    _audit(db, db.get(DeclaredObject, row.from_object_id), actor, action="object.unlinked",
           details={"link": row.link_key, "to_kind": row.to_kind, "to_id": row.to_id}, run_id=None)


def find(db: Session, project_id: int, type_key: str, identifier: str) -> DeclaredObject | None:
    """The object of the type with this identifier in the project."""
    return db.scalars(select(DeclaredObject).where(DeclaredObject.project_id == project_id,
                                                   DeclaredObject.type_key == type_key,
                                                   DeclaredObject.identifier == identifier)).one_or_none()


def of_case(db: Session, case_id: int) -> list[DeclaredObject]:
    return list(db.scalars(select(DeclaredObject).where(DeclaredObject.case_id == case_id)
                           .order_by(DeclaredObject.type_key, DeclaredObject.id)))


def links_of(db: Session, object_ids: list[int]) -> list[ObjectLink]:
    if not object_ids:
        return []
    return _active(db, ObjectLink.from_object_id.in_(object_ids))
