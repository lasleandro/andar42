"""The office's operational events: the contract and the one function that writes an event (roadmap EV0).

The vocabulary is closed and generic: a verb names the kind of operation, never the tool (`stored`, not "filed in
Drive"), so every business uses the same verbs and filters, and a later export reads them. A template brings its own
words (`event_vocabulary.py`); a template cannot add a verb, and a new verb is a code-review decision, as a new audit
family is.

An event is added to the caller's session, so it commits or rolls back with the change it describes. It stores ids
and keys, never a name, an address or a document's content: words are resolved when read.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from ..models import AuditEvent, Entry, FlowRun, FlowVersion, OfficeEvent, Project
from ..models.events import ACTOR_KINDS, OBJECT_TYPES, VERBS
from .audit import forbidden_detail_keys
from .event_vocabulary import declares_term, source_term
from .templates import TEMPLATES, template_office


class OfficeEventConventionError(ValueError):
    """An event that breaks the contract. A programming error: never shown to a client."""


@dataclass(frozen=True)
class Actor:
    """Who did it: a member (`user_id`), an agent (`ref` is its desk key), something outside (`ref` points to what it
    came from, such as `entry:7`), or the platform itself."""

    kind: str
    user_id: int | None = None
    ref: str | None = None


def member(user_id: int) -> Actor:
    return Actor("member", user_id=user_id)


def agent(desk_key: str) -> Actor:
    return Actor("agent", ref=desk_key)


def external(ref: str) -> Actor:
    return Actor("external", ref=ref)


SYSTEM = Actor("system")


def _validate(actor: Actor, verb: str, object_type: str, template_key: str | None, term_key: str | None,
              details: dict | None) -> None:
    if verb not in VERBS:
        raise OfficeEventConventionError(f"unknown verb {verb!r}")
    if object_type not in OBJECT_TYPES:
        raise OfficeEventConventionError(f"unknown object type {object_type!r}")
    if actor.kind not in ACTOR_KINDS:
        raise OfficeEventConventionError(f"unknown actor kind {actor.kind!r}")
    if (actor.kind == "member") != (actor.user_id is not None) or (actor.kind in ("agent", "external")) != bool(actor.ref):
        raise OfficeEventConventionError(f"inconsistent actor {actor!r}")
    if term_key is not None and not declares_term(template_key, term_key):
        raise OfficeEventConventionError(f"term {term_key!r} is not in the template's vocabulary")
    leaked = forbidden_detail_keys(details)
    if leaked:
        raise OfficeEventConventionError(f"details may not contain {sorted(leaked)!r}")


def record_office_event(db: Session, *, tenant_id: int, project_id: int, actor: Actor, verb: str, object_type: str,
                        object_id: str | int | None = None, term_key: str | None = None, outcome: str | None = None,
                        carteira_id: int | None = None, case_id: int | None = None, entry_id: int | None = None,
                        run_id: int | None = None, task_id: int | None = None, node: str | None = None,
                        to_role: str | None = None, to_user_id: int | None = None, details: dict | None = None,
                        cause: str | None = None, audit_event: AuditEvent | None = None) -> OfficeEvent:
    """Add one event to the session; the caller's commit writes it together with the change it describes, and the
    runs the case plan's triggers start on it (roadmap ON5)."""
    project = db.get(Project, project_id)
    _validate(actor, verb, object_type, project.template_key if project else None, term_key, details)
    event = OfficeEvent(tenant_id=tenant_id, project_id=project_id, carteira_id=carteira_id, case_id=case_id,
                        entry_id=entry_id, run_id=run_id, task_id=task_id, node=node, actor_kind=actor.kind,
                        actor_user_id=actor.user_id, actor_ref=actor.ref, verb=verb, object_type=object_type,
                        object_id=None if object_id is None else str(object_id), term_key=term_key, outcome=outcome,
                        to_role=to_role, to_user_id=to_user_id, details=details or {}, cause=cause,
                        audit_event=audit_event)
    db.add(event)
    from .case_plan import on_event  # the plan starts flows: imported here, as the flow services import this module

    on_event(db, event)
    return event


# ── Where a run's events belong ─────────────────────────────────────────────


def _entry_id(run: FlowRun) -> int | None:
    """The run's entry (its `inputs.entry`), as `panel.entry_id_of` reads it; kept here to avoid importing the panel."""
    value = str((run.inputs or {}).get("inputs.entry", ""))
    return int(value) if value.isdigit() else None


@dataclass(frozen=True)
class RunScope:
    """What every event of a run carries: its project, carteira, entry, case, flow and template."""

    project_id: int
    carteira_id: int | None
    entry_id: int | None
    case_id: int | None
    run_id: int
    flow_key: str
    template_key: str | None
    simulation: bool

    def fields(self) -> dict[str, Any]:
        return {"project_id": self.project_id, "carteira_id": self.carteira_id, "entry_id": self.entry_id,
                "case_id": self.case_id, "run_id": self.run_id, "cause": f"run:{self.run_id}"}

    def details(self, visit: int | None = None) -> dict[str, Any]:
        """What a run's event keeps beside its columns: the flow (whose words it reads with), the visit, and whether
        the run is a simulation."""
        return ({"flow": self.flow_key} | ({"visit": visit} if visit is not None else {})
                | ({"simulation": True} if self.simulation else {}))


def run_scope(db: Session, run: FlowRun) -> RunScope:
    """The scope of a run's events. The case is the run's (roadmap ON5), or else the entry's as it stands now: an event
    written before the entry was linked still reaches the case through the entry when read."""
    entry_id = _entry_id(run)
    entry = db.get(Entry, entry_id) if entry_id is not None else None
    project = db.get(Project, run.project_id)
    return RunScope(project_id=run.project_id, carteira_id=run.carteira_id, entry_id=entry_id,
                    case_id=run.case_id or (entry.case_id if entry else None), run_id=run.id,
                    flow_key=db.get(FlowVersion, run.flow_version_id).flow_key,
                    template_key=project.template_key if project else None, simulation=bool(run.simulation))


def desk_of(template_key: str | None, node: str) -> str | None:
    """The desk of the template's office that holds `node`, whose agent did what the node did."""
    if template_key not in TEMPLATES:
        return None
    return next((desk["key"] for desk in template_office(template_key)["desks"] if node in desk.get("nodes", [])), None)


def node_actor(template_key: str | None, node: str) -> Actor:
    """The agent of the node's desk; the platform itself for a node no desk holds."""
    desk = desk_of(template_key, node)
    return agent(desk) if desk else SYSTEM


# ── Writers outside a run ───────────────────────────────────────────────────


def received_event(db: Session, tenant_id: int, project_id: int, entry_id: int, source: str) -> OfficeEvent:
    """An entry arrived (roadmap EV1 step 5), written with the entry. The actor is outside, pointing to the entry:
    its sender is read when the event is shown, never copied here."""
    project = db.get(Project, project_id)
    return record_office_event(db, tenant_id=tenant_id, project_id=project_id, actor=external(f"entry:{entry_id}"),
                               verb="received", object_type="entry", object_id=entry_id, entry_id=entry_id,
                               term_key=source_term(project.template_key if project else None, source),
                               cause=f"entry:{entry_id}")


# ── Coverage: the audit trail and the events do not drift apart ─────────────

_BY_CAPABILITY = "event: the capability's verb, written by the flow runtime when the call settles"
_IN_A_TASK = "no event: a step inside a person's task; the task's `decided` event reports it"

#: Every audit action of the work families, with how the office's events cover it: the event it writes, or why it
#: writes none. A family written with an f-string is listed as `family.*`. `tests/test_office_events_writers.py`
#: reads the actions from the code and fails when one is missing here, or listed here and no longer written.
AUDIT_COVERAGE: dict[str, str] = {
    "flow.published": "no event: setting up the office, not its operation",
    "flow.run_started": "no event: the run's first step writes its own; an arrival writes `received`",
    "flow.run_suspended": "event: paused",
    "flow.run_resumed": "event: resumed",
    "flow.run_failed": "event: failed",
    "flow.run_finished": "event: completed",
    "flow.effect_executed": _BY_CAPABILITY,
    "flow.effect_denied": _BY_CAPABILITY,
    "flow.effect_unknown": _BY_CAPABILITY,
    "task.decided": "event: decided",
    "task.assigned": "event: assigned, taken or reassigned",
    "case.reserved": _BY_CAPABILITY,
    "case.opened": _BY_CAPABILITY,
    "case.closed": "no event: the plan's closing milestone (roadmap ON5) is already the office's event",
    "case.provenance_exported": "no event: reading the case; the trail keeps the export of its values (roadmap ON6)",
    "entry.linked": _BY_CAPABILITY,
    "entry.*": _BY_CAPABILITY + " (entry.blocked, entry.discarded)",
    "entry.case_chosen": _IN_A_TASK,
    "deadline.proposed": _BY_CAPABILITY,
    "deadline.activated": _BY_CAPABILITY,
    "deadline.proposal_set": _IN_A_TASK,
    "alert.scheduled": "no event: the alerts' plumbing; activating the deadlines is the event",
    "alert.raised": _BY_CAPABILITY + " (alert.urgent)",
    "alert.escalated": "event: escalated",
    "alert.acknowledged": "no event: a person's notice of their own alert",
    "alert.*": "no event: delivery mechanics (alert.delivered, alert.failed)",
    "draft.*": (_BY_CAPABILITY + " (draft.prepared, draft.sent, draft.sent_by_hand, draft.follow_ups_created); "
                + _IN_A_TASK + " (draft.linked, draft.recipients_set)"),
    "object.created": _BY_CAPABILITY + "; " + _IN_A_TASK + " (a person's correction)",
    "object.revised": _BY_CAPABILITY + "; " + _IN_A_TASK + " (a person's correction)",
    "object.transitioned": _BY_CAPABILITY,
    "object.linked": _BY_CAPABILITY,
    "object.unlinked": "no event: a person's correction of a link, in the trail",
}
#: The families whose actions are the office's work.
WORK_FAMILIES = frozenset({"flow", "task", "case", "entry", "deadline", "alert", "draft", "object"})
