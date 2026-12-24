"""The connectors of the generic capabilities on declared objects (roadmap ON3 step 2; `flows/object_capabilities.py`).

Each call works in one transaction of the run's tenant, as the node's agent. The case an object belongs to is the
run's (its entry's case): a capability never takes it from a value of the flow, so a flow cannot write into a case it
is not about. A refusal of the object service (an attribute that does not fit, a link of the wrong kind, a move the
type does not allow) is a `denied` call, with nothing written.

Not recorded by key: an internal action repeated after a crash finds what was done (an identifier, an existing link,
the state already reached); a creation without an identifier may be repeated, which the receipt of the first call
prevents in every case but a crash between the call and its receipt.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .. import error_codes
from ..connectors.workspace import GoogleWorkspace, Workspace
from ..core.crypto.tokens import content_digest
from ..core.database import tenant_transaction
from ..flows.compiler import MODEL, PARAMS
from ..flows.effects import CallResult
from ..models import (Connection, DeclaredObject, Entry, Evidence, FlowEffect, FlowRun, FlowVersion, Project,
                      SheetBinding)
from ..ontology.kernel import KERNEL_TYPES
from . import objects
from .connections import service_account_key
from .classification import classify_entry
from .extraction import extract_case, extract_entry, fields_of_type
from .model_calls import ProviderFor, Step
from .objects import ObjectRefused
from .office_events import Actor, node_actor, run_scope
from .intake_actions import SHEET_LOCK_CLASS
from .sheets import write_register
from .templates import template_ontology, template_ref, template_settings


@dataclass(frozen=True)
class Call:
    """One call of a generic capability: its run's tenant, project and case, the node and its agent, the
    parameters and the inputs."""

    tenant_id: int
    project_id: int
    case_id: int | None
    run_id: int
    node: str
    actor: Actor
    params: dict[str, Any]
    inputs: dict[str, Any]
    #: The flow the node is in, and the model profile it names (roadmap MS5): the step a model call is recorded on.
    flow_key: str = ""
    profile: str | None = None

    @property
    def step(self) -> Step:
        return Step(self.project_id, self.flow_key, self.node, self.profile)


def _call(db: Session, tenant_id: int, key: str, inputs: dict[str, Any]) -> Call | None:
    effect = db.scalars(select(FlowEffect).where(FlowEffect.idempotency_key == key)).one_or_none()
    run = db.get(FlowRun, effect.run_id) if effect else None
    if run is None:
        return None
    scope = run_scope(db, run)
    values = {k: v for k, v in inputs.items() if k not in (PARAMS, MODEL)}
    version = db.get(FlowVersion, run.flow_version_id)
    return Call(tenant_id, run.project_id, scope.case_id, run.id, effect.node, node_actor(scope.template_key, effect.node),
                dict(inputs.get(PARAMS, {})), values, version.flow_key if version else "",
                inputs.get(MODEL))


def _object(db: Session, call: Call, value: Any, type_key: str) -> DeclaredObject:
    found = db.get(DeclaredObject, int(value)) if str(value).isdigit() else None
    if found is None or found.project_id != call.project_id or found.type_key != type_key:
        raise ObjectRefused("NOT_FOUND")
    return found


def _ok(obj: DeclaredObject | None, outputs: dict[str, Any] | None = None) -> CallResult:
    return CallResult("ok", outputs or {}, reference=f"object:{obj.id}" if obj else None)


def _create(db: Session, call: Call) -> CallResult:
    spec = objects.declaration(db, call.project_id).type(call.params["type"])
    obj = objects.create(db, tenant_id=call.tenant_id, project_id=call.project_id, type_key=call.params["type"],
                         attributes=call.inputs, actor=call.actor, case_id=call.case_id if spec.container == "case" else None,
                         run_id=call.run_id, node=call.node)
    return _ok(obj, {"object": str(obj.id)})


def _find(db: Session, call: Call) -> CallResult:
    obj = objects.find(db, call.project_id, call.params["type"], str(call.inputs["identifier"]))
    return _ok(obj, {"found": obj is not None, "object": str(obj.id) if obj else ""})


def _revise(db: Session, call: Call) -> CallResult:
    obj = _object(db, call, call.inputs["object"], call.params["type"])
    changes = {k: v for k, v in call.inputs.items() if k != "object"}
    objects.revise(db, obj, changes, actor=call.actor, run_id=call.run_id, node=call.node)
    return _ok(obj)


def _transition(db: Session, call: Call) -> CallResult:
    obj = _object(db, call, call.inputs["object"], call.params["type"])
    objects.transition(db, obj, call.params["state"], actor=call.actor, run_id=call.run_id)
    return _ok(obj)


def _link(db: Session, call: Call) -> CallResult:
    link = objects.declaration(db, call.project_id).ontology.links[call.params["link"]]
    obj = _object(db, call, call.inputs["object"], link.from_type)
    to_kind = link.to_type if link.to_type in KERNEL_TYPES else "object"
    objects.link(db, obj, call.params["link"], to_kind, int(call.inputs["target"]), actor=call.actor, run_id=call.run_id)
    return _ok(obj)


def _read(db: Session, call: Call) -> CallResult:
    obj = _object(db, call, call.inputs["object"], call.params["type"])
    spec = objects.declaration(db, call.project_id).type(obj.type_key)
    attributes = objects.current(db, obj).attributes
    required = [name for name, attribute in spec.attributes.items() if attribute.required]
    if any(attributes.get(name) is None for name in required):
        raise ObjectRefused(error_codes.OBJECT_INVALID, ["a required value is missing"])
    return _ok(obj, {name: attributes[name] for name in required})


@dataclass
class ObjectAction:
    """A generic capability on declared objects, in one transaction of the run's tenant."""

    sessions: Callable[[], Session]
    act: Callable[[Session, Call], CallResult]

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        with tenant_transaction(self.sessions, tenant_id) as db:
            call = _call(db, tenant_id, key, inputs)
            if call is None:
                return CallResult("denied")
            try:
                return self.act(db, call)
            except (ObjectRefused, ValueError):
                db.rollback()
                return CallResult("denied")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None


def _workspace_context(sessions, tenant_id: int, key: str, inputs: dict[str, Any]):
    """A call that reads with the project's Workspace connection: the call, its template, the connection's key and
    operator; None when the run or the connection is not there."""
    with tenant_transaction(sessions, tenant_id) as db:
        call = _call(db, tenant_id, key, inputs)
        if call is None:
            return None
        project = db.get(Project, call.project_id)
        connection = db.scalars(select(Connection).where(Connection.project_id == call.project_id,
                                                         Connection.kind == "google_workspace")).one_or_none()
        if connection is None:
            return None
        return call, template_ref(project), service_account_key(db, connection), connection.operator_subject


@dataclass
class ExtractAction:
    """`object.extract`: the case's released documents read by the tenant's model, the type's attributes proposed
    as a new object with the evidence of each value (`services/extraction.py`)."""

    engine: Engine
    workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace
    provider_for: ProviderFor | None = None

    @property
    def sessions(self) -> Callable[[], Session]:
        return sessionmaker(bind=self.engine)

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        context = _workspace_context(self.sessions, tenant_id, key, inputs)
        if context is None or context[0].case_id is None:
            return CallResult("denied")
        call, template_key, secret, operator = context
        type_key = call.params["type"]
        spec = template_ontology(template_key).types[type_key]
        settings = template_settings(template_key)
        instructions = (settings.get("extraction") or {}).get("instructions") or spec.description
        outcome, extraction_id = extract_case(self.sessions, tenant_id, call.case_id, self.workspace_for(secret, operator),
                                              settings, provider_for=self.provider_for, run_id=call.run_id,
                                              fields=fields_of_type(spec), instructions=instructions,
                                              step=call.step)
        with tenant_transaction(self.sessions, tenant_id) as db:
            rows = db.scalars(select(Evidence).where(Evidence.extraction_id == extraction_id)).all()
            found = {row.field: row for row in rows if row.value and row.located}
            obj = None
            if found:
                obj = objects.create(db, tenant_id=tenant_id, project_id=call.project_id, type_key=type_key,
                                     case_id=call.case_id if spec.container == "case" else None,
                                     attributes={name: row.value for name, row in found.items()}, actor=call.actor,
                                     basis="proposed", derived_from=("extraction", extraction_id),
                                     evidence={name: row.id for name, row in found.items()}, run_id=call.run_id,
                                     node=call.node)
            outputs = {"outcome": outcome, "extraction": str(extraction_id), "object": str(obj.id) if obj else ""}
            return CallResult("ok", outputs, reference=f"object:{obj.id}" if obj else f"extraction:{extraction_id}")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None


def _entry_of(sessions, tenant_id: int, call: Call) -> int | None:
    """The entry a call names, when it is one of the run's project's."""
    given = str(call.inputs.get("entry", ""))
    with tenant_transaction(sessions, tenant_id) as db:
        entry = db.get(Entry, int(given)) if given.isdigit() else None
        return entry.id if entry is not None and entry.project_id == call.project_id else None


@dataclass
class EntryExtractAction:
    """`entry.extract` (roadmap MS2): one entry's message and attachments read by the tenant's model before any case;
    each attribute of the type that was found with its excerpt, and fits its type, is an output of the flow (empty
    otherwise). The extraction and its evidence belong to the entry; nothing read is stored."""

    engine: Engine
    workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace
    provider_for: ProviderFor | None = None

    @property
    def sessions(self) -> Callable[[], Session]:
        return sessionmaker(bind=self.engine)

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        context = _workspace_context(self.sessions, tenant_id, key, inputs)
        if context is None:
            return CallResult("denied")
        call, template_key, secret, operator = context
        entry_id = _entry_of(self.sessions, tenant_id, call)
        if entry_id is None:
            return CallResult("denied")
        spec = template_ontology(template_key).types[call.params["type"]]
        settings = template_settings(template_key)
        instructions = (settings.get("extraction") or {}).get("instructions") or spec.description
        fields = fields_of_type(spec)
        outcome, extraction_id = extract_entry(self.sessions, tenant_id, entry_id, self.workspace_for(secret, operator),
                                               provider_for=self.provider_for, fields=fields, instructions=instructions,
                                               run_id=call.run_id, case_id=call.case_id, step=call.step)
        with tenant_transaction(self.sessions, tenant_id) as db:
            rows = db.scalars(select(Evidence).where(Evidence.extraction_id == extraction_id)).all()
            found = objects.fitting(spec, {row.field: row.value for row in rows if row.value and row.located})
        values = {field.name: found.get(field.name) for field in fields}
        return CallResult("ok", {"outcome": outcome, "extraction": str(extraction_id)} | values,
                          reference=f"extraction:{extraction_id}")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None


@dataclass
class EntryClassifyAction:
    """`entry.classify` (roadmap MS3): one entry put in a class of a declared list by the tenant's model, before any
    case (`services/classification.py`). A doubt is an `ok` call with an empty class: the flow decides where it goes."""

    engine: Engine
    workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace
    provider_for: ProviderFor | None = None

    @property
    def sessions(self) -> Callable[[], Session]:
        return sessionmaker(bind=self.engine)

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        return content_digest(inputs)

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        context = _workspace_context(self.sessions, tenant_id, key, inputs)
        if context is None:
            return CallResult("denied")
        call, template_key, secret, operator = context
        entry_id = _entry_of(self.sessions, tenant_id, call)
        if entry_id is None:
            return CallResult("denied")
        classes = template_ontology(template_key).choices[call.params["classes"]]
        result = classify_entry(self.sessions, tenant_id, entry_id, self.workspace_for(secret, operator), classes,
                                provider_for=self.provider_for, run_id=call.run_id, case_id=call.case_id,
                                step=call.step)
        return CallResult("ok", {"class": result.value, "excerpt": result.excerpt, "outcome": result.outcome,
                                 "classification": str(result.extraction_id)},
                          reference=f"extraction:{result.extraction_id}")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None


@dataclass
class SheetWriteAction:
    """`sheet.write_object`: the object's current values as its row of the project's register sheet, keyed by its
    identifier, each attribute in the column the binding maps it to (`services/sheets.write_register`). Its
    fingerprint covers those values, so a change after the approval refuses the write."""

    engine: Engine
    workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace

    @property
    def sessions(self) -> Callable[[], Session]:
        return sessionmaker(bind=self.engine)

    def _row(self, db: Session, project_id: int, inputs: dict[str, Any]) -> tuple[DeclaredObject, dict[str, Any]] | None:
        given = str(inputs.get("object", ""))
        obj = db.get(DeclaredObject, int(given)) if given.isdigit() else None
        if obj is None or obj.project_id != project_id or obj.type_key != inputs.get(PARAMS, {}).get("type"):
            return None
        return obj, objects.current(db, obj).attributes

    def fingerprint(self, tenant_id: int, inputs: dict[str, Any]) -> str:
        with tenant_transaction(self.sessions, tenant_id) as db:
            given = str(inputs.get("object", ""))
            obj = db.get(DeclaredObject, int(given)) if given.isdigit() else None
            attributes = objects.current(db, obj).attributes if obj is not None else None
        return content_digest({"inputs": inputs, "attributes": attributes})

    def execute(self, tenant_id: int, key: str, inputs: dict[str, Any]) -> CallResult:
        with tenant_transaction(self.sessions, tenant_id) as db:
            call = _call(db, tenant_id, key, inputs)
            found = self._row(db, call.project_id, inputs) if call else None
            binding = db.scalars(select(SheetBinding).where(SheetBinding.project_id == call.project_id,
                                                            SheetBinding.purpose == "register")).one_or_none() if call else None
            connection = db.scalars(select(Connection).where(Connection.project_id == call.project_id,
                                                             Connection.kind == "google_workspace")).one_or_none() if call else None
            if found is None or binding is None or connection is None or found[0].identifier is None:
                return CallResult("denied")
            obj, attributes = found
            values = {name: "" if attributes.get(name) is None else str(attributes[name]) for name in binding.columns}
            binding_id, identifier, object_id = binding.id, obj.identifier, obj.id
            workspace = self.workspace_for(service_account_key(db, connection), connection.operator_subject)
        with self.engine.connect() as lock:
            lock.execute(text("SELECT pg_advisory_lock(:k, :id)"), {"k": SHEET_LOCK_CLASS, "id": binding_id})
            try:
                outcome = write_register(self.sessions, tenant_id, binding_id, identifier, values, workspace)
            finally:
                lock.execute(text("SELECT pg_advisory_unlock(:k, :id)"), {"k": SHEET_LOCK_CLASS, "id": binding_id})
                lock.commit()
        return CallResult("denied" if outcome == "divergent" else "ok", reference=f"object:{object_id}")

    def lookup(self, tenant_id: int, key: str) -> CallResult | None:
        return None  # not recorded by key: writing the row again finds it by its identifier


def object_connectors(engine: Engine, workspace_for: Callable[[str, str], Workspace] = GoogleWorkspace,
                      provider_for: ProviderFor | None = None) -> dict[str, Any]:
    """The connector of every generic capability on declared objects."""
    sessions = sessionmaker(bind=engine)
    return {
        "object.create": ObjectAction(sessions, _create),
        "object.find": ObjectAction(sessions, _find),
        "object.revise": ObjectAction(sessions, _revise),
        "object.transition": ObjectAction(sessions, _transition),
        "object.link": ObjectAction(sessions, _link),
        "object.read": ObjectAction(sessions, _read),
        "object.extract": ExtractAction(engine, workspace_for, provider_for),
        "entry.extract": EntryExtractAction(engine, workspace_for, provider_for),
        "entry.classify": EntryClassifyAction(engine, workspace_for, provider_for),
        "sheet.write_object": SheetWriteAction(engine, workspace_for),
    }
