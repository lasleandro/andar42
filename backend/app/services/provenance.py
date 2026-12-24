"""A case's provenance as W3C PROV in JSON-LD (roadmap ON6).

- **Entities**: the documents of the case's entries (with their digests), the extractions, the revisions of the
  case's declared objects, and what each effect produced (its receipt's reference).
- **Activities**: the node activations of the case's runs, the decided tasks and the effects.
- **Agents**: the members who decided or wrote, the desks' agents, and the tenant's model.
- **Relations**: `used`, `wasGeneratedBy`, `wasDerivedFrom`, `wasAssociatedWith`, `wasAttributedTo`,
  `wasInformedBy`.

Ids and digests only, unless `include_values`: then each revision carries its attributes (the caller audits it).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..flows.registry import PRODUCT_CATALOG
from ..models import (Case, DeclaredObject, DocumentReference, Entry, Evidence, Extraction, FlowEffect, FlowRun, FlowTask,
                      FlowVersion, NodeActivation, ObjectRevision, Project)
from .office_events import node_actor
from .panel import case_run_ids
from .templates import TemplateRef, template_ref

CONTEXT = {"prov": "http://www.w3.org/ns/prov#", "a42": "https://andar42.app/ns/provenance#",
           "xsd": "http://www.w3.org/2001/XMLSchema#"}
MODEL = "a42:model"


def _ref(kind: str, key: Any) -> dict[str, str]:
    return {"@id": f"a42:{kind}/{key}"}


def _time(value) -> dict[str, str] | None:
    return {"@value": value.isoformat(), "@type": "xsd:dateTime"} if value else None


def _actor(kind: str, user_id: int | None, ref: str | None) -> dict[str, str] | None:
    if kind == "member" and user_id:
        return _ref("member", user_id)
    if kind == "agent" and ref:
        return _ref("agent", ref)
    return None


class _Graph:
    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}

    def add(self, node_id: str, kind: str, **facts: Any) -> dict[str, Any]:
        node = self.nodes.setdefault(node_id, {"@id": node_id, "@type": kind})
        node.update({key: value for key, value in facts.items() if value is not None})
        return node

    def agent(self, ref: dict[str, str] | None) -> dict[str, str] | None:
        if ref is not None:
            kind = "prov:Person" if ref["@id"].startswith("a42:member/") else "prov:SoftwareAgent"
            self.add(ref["@id"], kind)
        return ref


def _documents(db: Session, graph: _Graph, entry_ids: list[int]) -> None:
    for document in db.scalars(select(DocumentReference).where(DocumentReference.entry_id.in_(entry_ids))):
        graph.add(f"a42:document/{document.id}", "prov:Entity", **{"a42:sha256": document.sha256,
                                                                   "a42:mimeType": document.mime_type})


def _extractions(db: Session, graph: _Graph, case_id: int) -> None:
    for extraction in db.scalars(select(Extraction).where(Extraction.case_id == case_id)):
        used = sorted(set(db.scalars(select(Evidence.document_id).where(
            Evidence.extraction_id == extraction.id, Evidence.document_id.is_not(None)))))
        graph.add(f"a42:extraction/{extraction.id}", "prov:Entity", **{
            "a42:outcome": extraction.outcome, "prov:wasDerivedFrom": [_ref("document", d) for d in used] or None,
            "prov:wasAttributedTo": graph.agent({"@id": MODEL})})


def _revisions(db: Session, graph: _Graph, case_id: int, include_values: bool) -> None:
    objects = {obj.id: obj for obj in db.scalars(select(DeclaredObject).where(DeclaredObject.case_id == case_id))}
    if not objects:
        return
    for revision in db.scalars(select(ObjectRevision).where(ObjectRevision.object_id.in_(objects))
                               .order_by(ObjectRevision.object_id, ObjectRevision.number)):
        obj = objects[revision.object_id]
        derived = _ref(revision.derived_from_kind, revision.derived_from_id) if revision.derived_from_kind else None
        graph.add(f"a42:revision/{revision.id}", "prov:Entity", **{
            "a42:object": _ref("object", obj.id), "a42:type": obj.type_key, "a42:number": revision.number,
            "a42:basis": revision.basis, "prov:wasDerivedFrom": derived,
            "prov:wasAttributedTo": graph.agent(_actor(revision.actor_kind, revision.actor_user_id, revision.actor_ref)),
            "prov:generatedAtTime": _time(revision.created_at),
            "a42:attributes": revision.attributes if include_values else None})


def _uses_model(capability: str) -> bool:
    found = PRODUCT_CATALOG.capabilities.get(capability)
    return found is not None and any(touch.system == "model" for touch in found.touches)


def _runs(db: Session, graph: _Graph, template_key: TemplateRef, run_ids: list[int]) -> None:
    for activation in db.scalars(select(NodeActivation).where(NodeActivation.run_id.in_(run_ids))
                                 .order_by(NodeActivation.run_id, NodeActivation.id)):
        actor = node_actor(template_key, activation.node)
        graph.add(f"a42:activation/{activation.id}", "prov:Activity", **{
            "a42:run": _ref("run", activation.run_id), "a42:node": activation.node, "a42:visit": activation.visit,
            "prov:startedAtTime": _time(activation.entered_at),
            "prov:wasAssociatedWith": graph.agent(_actor(actor.kind, actor.user_id, actor.ref))})
    for task in db.scalars(select(FlowTask).where(FlowTask.run_id.in_(run_ids), FlowTask.decided_by.is_not(None))):
        graph.add(f"a42:task/{task.id}", "prov:Activity", **{
            "a42:run": _ref("run", task.run_id), "a42:node": task.node, "a42:decision": task.decision,
            "prov:endedAtTime": _time(task.decided_at), "prov:wasAssociatedWith": graph.agent(_ref("member", task.decided_by))})
    for effect in db.scalars(select(FlowEffect).where(FlowEffect.run_id.in_(run_ids)).order_by(FlowEffect.id)):
        actor = node_actor(template_key, effect.node)
        agents = [a for a in (graph.agent(_actor(actor.kind, actor.user_id, actor.ref)),
                              graph.agent({"@id": MODEL}) if _uses_model(effect.capability) else None) if a]
        graph.add(f"a42:effect/{effect.id}", "prov:Activity", **{
            "a42:run": _ref("run", effect.run_id), "a42:node": effect.node, "a42:capability": effect.capability,
            "a42:status": effect.status, "prov:endedAtTime": _time(effect.completed_at),
            "prov:wasAssociatedWith": agents or None,
            "prov:wasInformedBy": _ref("task", effect.approval_task_id) if effect.approval_task_id else None})
        reference = (effect.receipt or {}).get("reference")
        if effect.status == "done" and reference:
            graph.add(f"a42:result/{effect.id}", "prov:Entity", **{
                "a42:reference": reference, "prov:wasGeneratedBy": _ref("effect", effect.id)})


def _extraction_runs(graph: _Graph, db: Session, case_id: int) -> None:
    """An extraction was generated by the reading effect of its run."""
    for extraction in db.scalars(select(Extraction).where(Extraction.case_id == case_id, Extraction.run_id.is_not(None))):
        effect = db.scalars(select(FlowEffect.id).where(
            FlowEffect.run_id == extraction.run_id,
            FlowEffect.capability.in_([c for c in PRODUCT_CATALOG.capabilities if c.endswith(".extract")]))
            .order_by(FlowEffect.id.desc()).limit(1)).first()
        reading = graph.nodes.get(f"a42:effect/{effect}")
        if reading is None:
            continue
        found = graph.nodes[f"a42:extraction/{extraction.id}"]
        found["prov:wasGeneratedBy"] = _ref("effect", effect)
        if found.get("prov:wasDerivedFrom"):
            reading["prov:used"] = found["prov:wasDerivedFrom"]


def case_provenance(db: Session, case: Case, include_values: bool) -> dict[str, Any]:
    """The case's provenance graph, ids and digests only unless `include_values`."""
    template_key = template_ref(db.get(Project, case.project_id))
    entry_ids = list(db.scalars(select(Entry.id).where(Entry.case_id == case.id)))
    run_ids = case_run_ids(db, case.project_id, entry_ids, case.id)
    graph = _Graph()
    graph.add(f"a42:case/{case.id}", "prov:Entity", **{"a42:code": case.code})
    for run in db.scalars(select(FlowRun).where(FlowRun.id.in_(run_ids))):
        version = db.get(FlowVersion, run.flow_version_id)
        graph.add(f"a42:run/{run.id}", "prov:Activity", **{"a42:flow": version.flow_key, "a42:version": version.version,
                                                           "prov:startedAtTime": _time(run.created_at)})
    _documents(db, graph, entry_ids)
    _extractions(db, graph, case.id)
    _revisions(db, graph, case.id, include_values)
    _runs(db, graph, template_key, run_ids)
    _extraction_runs(graph, db, case.id)
    return {"@context": CONTEXT, "@graph": list(graph.nodes.values())}
