"""The runtime of a run's nodes on the database: node activations, tasks, timers and effects (`flows/compiler.py`).

Each method uses its own short transaction, bound to the run's tenant, and commits it before returning: what a node
did is on disk before LangGraph records the step, so a node run again after a crash finds it. No external call is made
inside a transaction.

Effects follow `flows/effects.py`: for a protected capability, the approval's content fingerprint must equal the
content's fingerprint now, and whoever approved must still hold the approval's role; the intent is committed before the call; a call without an answer is `unknown` and is never
made again. A capability whose connection is not usable (`services/connections.py`) raises `ConnectionSuspended`
before anything is written or called.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime, time, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..core.database import set_tenant_context
from ..flows.automation import level_of, rule_decision
from ..flows.catalog import INTERNAL, Catalog
from ..flows.definition import ConnectorCall, HumanTask, WaitTimer
from ..flows.object_capabilities import acted_type
from ..flows.effects import (CallResult, ConnectionSuspended, Connector, EffectUncertain, LookupUnsupported,
                             RecordingConnector)
from ..models import FlowEffect, FlowRun, FlowTask, FlowTimer, FlowVersion, NodeActivation, OfficeEvent, Project
from .audit import record_event
from .event_vocabulary import node_term, type_term
from .templates import template_ontology
from .office_events import SYSTEM, node_actor, record_office_event, run_scope
from .connections import usable
from . import automation_levels
from .flow_tasks import decide_by_rule, open_task, still_holds
from .policy_check import Refusal, effect_refusal, parameters
from .case_plan import close_if_reached

#: Effect status to the outcome a connector node routes on.
_OUTCOMES = {"done": "ok", "denied": "denied", "unknown": "unknown"}
_ACTIONS = {"done": "flow.effect_executed", "denied": "flow.effect_denied", "unknown": "flow.effect_unknown"}


def effect_key(tenant_id: int, run_id: int, node: str, visit: int) -> str:
    """The idempotency key the provider receives: the same for every attempt of one visit of one node."""
    return f"t{tenant_id}-r{run_id}-{node}-v{visit}"


def _start_of(value: Any) -> datetime:
    """The start (UTC) of a date value of the run, `YYYY-MM-DD`."""
    return datetime.combine(date.fromisoformat(str(value)[:10]), time(0), tzinfo=timezone.utc)


class DatabaseRuntime:
    def __init__(self, sessions: Callable[[], Session], tenant_id: int, catalog: Catalog,
                 connectors: Mapping[str, Connector], simulation: bool = False):
        """In a `simulation`, every capability on a connection gets a recording connector (no external call) and
        timers are due at once, so the run goes through its whole path; its effect rows are the list of what it would
        have done. The platform's own actions (`INTERNAL`) and the capabilities that only read run as usual."""
        self.sessions = sessions
        self.tenant_id = tenant_id
        self.catalog = catalog
        self.simulation = simulation
        self.connectors = ({name: connectors[name] if (capability.connection == INTERNAL or capability.reads)
                            and name in connectors
                            else RecordingConnector(capability.outputs)
                            for name, capability in catalog.capabilities.items()} if simulation else connectors)

    @contextmanager
    def _tx(self) -> Iterator[Session]:
        with self.sessions() as db:
            set_tenant_context(db, self.tenant_id)
            yield db
            db.commit()

    # ── Path and tasks ──────────────────────────────────────────────────────

    def entered(self, run_id: int, node: str, visit: int) -> None:
        with self._tx() as db:
            db.execute(insert(NodeActivation).values(tenant_id=self.tenant_id, run_id=run_id, node=node, visit=visit,
                                                     entered_at=datetime.now(timezone.utc))
                       .on_conflict_do_nothing(constraint="uq_flow_node_activations_visit"))

    def task(self, run_id: int, node: str, visit: int, spec: HumanTask, bound: dict[str, Any],
             guards: dict[str, tuple[str, dict[str, Any]]], facts: dict[str, Any]) -> str | None:
        with self._tx() as db:
            row = self._task(db, run_id, node, visit)
            if row is not None:
                return row.decision
        for capability, _ in guards.values():
            self._require_connection(run_id, capability)
        content = {effect: self.connectors[capability].fingerprint(self.tenant_id, inputs)
                   for effect, (capability, inputs) in guards.items()}
        with self._tx() as db:
            run = db.get(FlowRun, run_id)
            ruled = self._by_rule(db, run, node, visit, spec, bound, content, facts) if spec.automation else None
            return (ruled or open_task(db, run, node, visit, spec, bound, content)).decision

    def _by_rule(self, db: Session, run: FlowRun, node: str, visit: int, spec: HumanTask, bound: dict[str, Any],
                 content: dict[str, str], facts: dict[str, Any]) -> FlowTask | None:
        """The task decided by its automation's rule, at the level the tenant chose (roadmap MS4); None when a person
        decides it."""
        project = db.get(Project, run.project_id)
        flow_key = db.get(FlowVersion, run.flow_version_id).flow_key
        level = level_of(spec.automation, automation_levels.chosen(project, flow_key, node))
        decision = rule_decision(spec.automation, level, facts, parameters(project))
        if decision is None:
            return None
        return decide_by_rule(db, run, node, visit, spec, bound, content, decision, level)

    def _task(self, db: Session, run_id: int, node: str, visit: int) -> FlowTask | None:
        return db.query(FlowTask).filter(FlowTask.run_id == run_id, FlowTask.node == node,
                                         FlowTask.visit == visit).one_or_none()

    def timer(self, run_id: int, node: str, visit: int, spec: WaitTimer, until: Any = None) -> bool:
        """Set the timer of this visit once (its due time does not move on a second pass); True once it fired. A wait
        until a date ends at the start of that day (UTC) less its margin; a date already past ends it now."""
        with self._tx() as db:
            now = datetime.now(timezone.utc)
            due = now + spec.duration if spec.duration else _start_of(until) - spec.before
            db.execute(insert(FlowTimer).values(tenant_id=self.tenant_id, run_id=run_id, node=node, visit=visit,
                                                due_at=now if self.simulation else max(due, now), created_at=now)
                       .on_conflict_do_nothing(constraint="uq_flow_timers_visit"))
            fired = db.scalar(select(FlowTimer.fired_at).where(FlowTimer.run_id == run_id, FlowTimer.node == node,
                                                               FlowTimer.visit == visit))
            if fired is not None:
                self._expired_event(db, run_id, node, visit)
            return fired is not None

    def _expired_event(self, db: Session, run_id: int, node: str, visit: int) -> None:
        """The wait of this visit is over (roadmap EV1 step 4): written once, however often the node runs again."""
        written = db.scalar(select(OfficeEvent.id).where(OfficeEvent.run_id == run_id, OfficeEvent.node == node,
                                                         OfficeEvent.verb == "expired",
                                                         OfficeEvent.details["visit"].as_integer() == visit))
        if written is not None:
            return
        run = db.get(FlowRun, run_id)
        scope = run_scope(db, run)
        record_office_event(db, tenant_id=self.tenant_id, **scope.fields(), actor=SYSTEM, verb="expired",
                            object_type="run", object_id=run_id, node=node,
                            term_key=node_term(scope.template_key, scope.flow_key, node),
                            details=scope.details(visit))

    # ── Effects ─────────────────────────────────────────────────────────────

    def _require_connection(self, run_id: int, capability: str) -> None:
        """Raise `ConnectionSuspended` when the capability's connection may not be used now. A simulation calls
        nothing outside, so it needs no connection."""
        if self.simulation:
            return
        kind = self.catalog.capabilities[capability].connection
        with self._tx() as db:
            if not usable(db, db.get(FlowRun, run_id).project_id, kind):
                raise ConnectionSuspended(kind)

    def call(self, run_id: int, node: str, visit: int, spec: ConnectorCall, inputs: dict[str, Any]) -> tuple[str, dict]:
        connector = self.connectors[spec.capability]
        key = effect_key(self.tenant_id, run_id, node, visit)
        with self._tx() as db:
            effect = self._effect(db, run_id, node, visit)
            if effect is not None and effect.status != "intended":
                return _OUTCOMES[effect.status], effect.receipt.get("outputs", {})
            resumed = effect is not None
        self._require_connection(run_id, spec.capability)
        if resumed:  # the worker died between the call and the receipt: ask the provider
            settled = self._settle(connector, run_id, node, visit, spec, key)
            if settled is not None:
                return settled
        receipt: dict[str, Any] = {"capability": spec.capability, "idempotency_key": key, "simulated": self.simulation}
        refusal = self._policy_refusal(run_id, spec, inputs)
        if refusal is not None:
            return self._finish(run_id, node, visit, spec, key, "denied",
                                receipt | {"refusal": "policy_unmet", "policy": refusal.policy, "facts": refusal.facts})
        if self.catalog.capabilities[spec.capability].protected:
            refusal = self._check_approval(run_id, node, spec, connector, inputs, receipt)
            if refusal is not None:
                return self._finish(run_id, node, visit, spec, key, "denied", receipt | {"refusal": refusal})
        if not resumed:
            self._intend(run_id, node, visit, spec, key, receipt.get("approval_task_id"))
        try:
            result = connector.execute(self.tenant_id, key, inputs)
        except EffectUncertain:
            return self._finish(run_id, node, visit, spec, key, "unknown", receipt)
        return self._finish_with(run_id, node, visit, spec, key, result, receipt)

    def _effect(self, db: Session, run_id: int, node: str, visit: int) -> FlowEffect | None:
        return db.query(FlowEffect).filter(FlowEffect.run_id == run_id, FlowEffect.node == node,
                                           FlowEffect.visit == visit).one_or_none()

    def _settle(self, connector: Connector, run_id, node, visit, spec, key) -> tuple[str, dict] | None:
        """The outcome of an intent without receipt, from the provider; None when the provider has no record of it."""
        receipt = {"capability": spec.capability, "idempotency_key": key, "settled_by_lookup": True}
        try:
            result = connector.lookup(self.tenant_id, key)
        except LookupUnsupported:
            return self._finish(run_id, node, visit, spec, key, "unknown", receipt)
        if result is None:
            return None
        return self._finish_with(run_id, node, visit, spec, key, result, receipt)

    def _policy_refusal(self, run_id: int, spec: ConnectorCall, inputs: dict[str, Any]) -> Refusal | None:
        """The declared policy this call does not meet (roadmap ON4), checked before any approval or intent."""
        with self._tx() as db:
            return effect_refusal(db, db.get(FlowRun, run_id), spec, inputs)

    def _check_approval(self, run_id, node, spec: ConnectorCall, connector: Connector, inputs, receipt) -> str | None:
        """None when an approval covers this exact content; otherwise why not. Fills the receipt's approval fields."""
        with self._tx() as db:
            approval = (db.query(FlowTask).filter(FlowTask.run_id == run_id, FlowTask.node == spec.approval,
                                                  FlowTask.decision == "approved")
                        .order_by(FlowTask.visit.desc()).first())
            if approval is None:
                return "no_approval"
            approved = approval.content_digests.get(node)
            receipt |= {"approval_task_id": approval.id, "approved_by": approval.decided_by, "approved_digest": approved,
                        "approved_by_rule": approval.decided_by_rule}
            # A rule's approval (roadmap MS4) has no person to still hold the role: the published flow and the
            # tenant's parameters are its authority, and its condition was checked on the values it approved.
            if not approval.decided_by_rule and not still_holds(db, approval):
                return "approver_no_longer_authorized"
        executed = connector.fingerprint(self.tenant_id, inputs)
        receipt |= {"executed_digest": executed, "matches_approval": executed == approved}
        return None if executed == approved else "changed_after_approval"

    def _intend(self, run_id, node, visit, spec: ConnectorCall, key: str, approval_task_id: int | None) -> None:
        with self._tx() as db:
            db.add(FlowEffect(tenant_id=self.tenant_id, run_id=run_id, node=node, visit=visit, capability=spec.capability,
                              idempotency_key=key, approval_task_id=approval_task_id, status="intended", receipt={}))

    def _finish_with(self, run_id, node, visit, spec, key, result: CallResult, receipt: dict) -> tuple[str, dict]:
        status = "done" if result.outcome == "ok" else "denied"
        return self._finish(run_id, node, visit, spec, key, status,
                            receipt | {"reference": result.reference, "outputs": result.outputs if status == "done" else {}})

    def _finish(self, run_id, node, visit, spec: ConnectorCall, key: str, status: str, receipt: dict) -> tuple[str, dict]:
        """Write the receipt (on the intent, or on a new row for an effect refused before any intent) and its trail
        event, in one transaction."""
        now = datetime.now(timezone.utc)
        with self._tx() as db:
            effect = self._effect(db, run_id, node, visit)
            if effect is None:
                effect = FlowEffect(tenant_id=self.tenant_id, run_id=run_id, node=node, visit=visit,
                                    capability=spec.capability, idempotency_key=key,
                                    approval_task_id=receipt.get("approval_task_id"))
                db.add(effect)
            effect.status, effect.receipt, effect.completed_at = status, receipt, now
            audit = record_event(db, tenant_id=self.tenant_id, actor_user_id=None, action=_ACTIONS[status],
                                 resource_type="flow_run", resource_id=run_id, cause=f"run:{run_id}",
                                 details={"node": node, "visit": visit, "capability": spec.capability,
                                          "refusal": receipt.get("refusal"), "reference": receipt.get("reference"),
                                          **({"policy": receipt["policy"], "facts": receipt["facts"]} if "policy" in receipt else {})})
            self._call_event(db, run_id, node, visit, spec, _OUTCOMES[status], receipt.get("reference"), audit)
            if status == "done":  # an effect done may reach the case plan's closing milestone (roadmap ON5)
                close_if_reached(db, run_scope(db, db.get(FlowRun, run_id)).case_id)
        return _OUTCOMES[status], receipt.get("outputs", {})

    def _call_event(self, db: Session, run_id: int, node: str, visit: int, spec: ConnectorCall, outcome: str,
                    reference: str | None, audit) -> None:
        """The office's event of a settled call (roadmap EV1 step 2): the node's agent did the capability's verb to
        its object, with the call's result. A capability that declares no verb writes none."""
        capability = self.catalog.capabilities[spec.capability]
        if capability.verb is None:
            return
        run = db.get(FlowRun, run_id)
        scope = run_scope(db, run)
        object_id = {"case": scope.case_id, "entry": scope.entry_id}.get(capability.object, reference)
        term, details = node_term(scope.template_key, scope.flow_key, node), scope.details(visit)
        if capability.object == "object":  # a declared object (roadmap ON3 step 3): its type, and its type's term
            type_key = acted_type(spec.capability, spec.params, template_ontology(scope.template_key))
            object_id = reference.removeprefix("object:") if reference and reference.startswith("object:") else None
            details |= {"type": type_key} if type_key else {}
            term = term or (type_term(scope.template_key, type_key) if type_key else None)
        record_office_event(db, tenant_id=self.tenant_id, **scope.fields(), actor=node_actor(scope.template_key, node),
                            verb=capability.verb, object_type=capability.object, object_id=object_id,
                            term_key=term, outcome=outcome, node=node, details=details, audit_event=audit)
