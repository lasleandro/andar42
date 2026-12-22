"""Review of the declared objects a task binds (roadmap ON3 step 4): a person sees each value beside its evidence,
then confirms or corrects them; the server validates again and writes a `confirmed` revision derived from the one
they saw.

A bound value is an object when the flow types it `ref<type>` with a declared type: an input of the flow, or an
output of a capability or a function. The caller checks that the person may decide the task.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import error_codes
from ..core.access import Principal
from ..flows.catalog import Catalog
from ..flows.definition import ConnectorCall, FlowDefinition, NativeStep, ref_type
from ..flows.registry import PRODUCT_CATALOG
from ..models import DeclaredObject, FlowRun, FlowTask, FlowVersion, ObjectRevision, Project
from . import objects
from .event_vocabulary import attribute_label, state_label, term_label, type_term
from .object_view import evidence_of, visible_types
from .office_events import member
from .templates import template_ontology


def _value_type(definition: FlowDefinition, catalog: Catalog, ref: str) -> str | None:
    """The type the flow gives a bound value (`inputs.key` or `node.output`), or None when it cannot say."""
    source, _, key = ref.partition(".")
    if source == "inputs":
        return definition.inputs.get(key)
    node = definition.nodes.get(source)
    if isinstance(node, ConnectorCall):
        try:
            return catalog.signature(node.capability, node.params).outputs.get(key)
        except (KeyError, ValueError):
            return None
    if isinstance(node, NativeStep) and node.function in catalog.functions:
        return catalog.functions[node.function].outputs.get(key)
    return None


def task_objects(db: Session, task: FlowTask) -> list[DeclaredObject]:
    """The objects of declared types the task binds, in the order the task binds them."""
    run = db.get(FlowRun, task.run_id)
    ontology = template_ontology(db.get(Project, run.project_id).template_key)
    definition = FlowDefinition.model_validate(db.get(FlowVersion, run.flow_version_id).definition)
    catalog = Catalog(capabilities=PRODUCT_CATALOG.capabilities, functions=PRODUCT_CATALOG.functions, ontology=ontology)
    found = []
    for ref, value in (task.bound or {}).items():
        type_key = ref_type(_value_type(definition, catalog, ref) or "")
        if type_key not in ontology.types or not str(value).isdigit():
            continue
        obj = db.get(DeclaredObject, int(value))
        if obj is not None and obj.project_id == run.project_id and obj.type_key == type_key:
            found.append(obj)
    return found


def bound_objects(db: Session, principal: Principal, task: FlowTask) -> list[DeclaredObject]:
    """The objects the task binds that the person may see."""
    shown = visible_types(db, principal, db.get(Project, db.get(FlowRun, task.run_id).project_id))
    return [obj for obj in task_objects(db, task) if obj.type_key in shown]


def _attributes(template_key: str, obj: DeclaredObject, revision: ObjectRevision, locale: str) -> list[dict]:
    spec = template_ontology(template_key).types[obj.type_key]
    evidence = revision.evidence or {}
    return [{"name": name, "label": attribute_label(template_key, obj.type_key, name, locale),
             "range": attribute.range, "required": attribute.required, "choices": attribute.values,
             "value": revision.attributes.get(name), "evidence_id": evidence.get(name),
             "doubt": evidence.get(name) is None}
            for name, attribute in spec.attributes.items()]


def for_task(db: Session, principal: Principal, task: FlowTask, locale: str) -> list[dict]:
    """Each bound object with its current revision: every declared attribute, its value (absent when the proposal
    lacks it), its evidence, and `doubt` when no evidence backs it."""
    template_key = db.get(Project, db.get(FlowRun, task.run_id).project_id).template_key
    reviewed = []
    for obj in bound_objects(db, principal, task):
        revision = objects.current(db, obj)
        attributes = _attributes(template_key, obj, revision, locale)
        excerpts = evidence_of(db, [a["evidence_id"] for a in attributes if a["evidence_id"]])
        for attribute in attributes:
            attribute["evidence"] = excerpts.get(attribute.pop("evidence_id"))
        reviewed.append({
            "id": obj.id, "type": obj.type_key, "label": term_label(template_key, type_term(template_key, obj.type_key), locale),
            "identifier": obj.identifier, "state": obj.state,
            "state_label": state_label(template_key, obj.type_key, obj.state, locale) if obj.state else None,
            "revision": revision.number, "basis": revision.basis, "attributes": attributes})
    return reviewed


def confirm(db: Session, principal: Principal, task: FlowTask, object_id: int, seen_revision: int,
            values: dict[str, Any]) -> ObjectRevision | None:
    """Write the person's values as a `confirmed` revision derived from the revision they saw; an attribute left out
    is removed. None when the task does not bind the object; `ObjectRefused` when the task is closed, the object
    changed since (`OBJECT_CONFLICT`) or a value does not fit (`OBJECT_INVALID`). Unchanged values keep their
    evidence. The caller commits."""
    if task.status != "open":
        raise objects.ObjectRefused(error_codes.TASK_NOT_OPEN)
    if object_id not in {obj.id for obj in bound_objects(db, principal, task)}:
        return None
    obj = db.scalars(select(DeclaredObject).where(DeclaredObject.id == object_id).with_for_update()).one()
    if obj.current_revision != seen_revision:
        raise objects.ObjectRefused(error_codes.OBJECT_CONFLICT)
    previous = objects.current(db, obj).attributes
    changes = {name: values.get(name) for name in previous.keys() | values.keys() if values.get(name) != previous.get(name)}
    return objects.revise(db, obj, changes, actor=member(principal.user_id), basis="confirmed", run_id=task.run_id,
                          node=task.node)
