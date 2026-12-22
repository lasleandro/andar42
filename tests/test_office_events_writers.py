"""Who writes the office's events (roadmap EV1): the flow runtime for calls, tasks and timers, the flow worker for runs,
the intake for arrivals, the alerts for escalations; and the coverage that keeps them in step with the audit trail."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from functools import cache
from pathlib import Path

import pytest
from sqlalchemy import select

from backend.app.flows.catalog import Capability, Touch
from backend.app.flows.registry import PRODUCT_CATALOG
from backend.app.models import Draft, OfficeEvent
from backend.app.models.events import OBJECT_TYPES, VERBS
from backend.app.services import flow_runtime
from backend.app.services.office_events import AUDIT_COVERAGE, WORK_FAMILIES
from oficios_office import arrive, oficio_pdf, reading_office

BACKEND = Path(__file__).resolve().parent.parent / "backend" / "app"
_ACTION = re.compile(r'action=(f?"[^"]+"(?:\s+if\s+[^,\n]+?\s+else\s+f?"[^"]+")?)')
_LITERAL = re.compile(r'(f?)"([^"]+)"')


@pytest.mark.parametrize("name", sorted(PRODUCT_CATALOG.capabilities))
def test_product_catalog_capability_declares_a_generic_verb_and_object(name):
    capability = PRODUCT_CATALOG.capabilities[name]
    assert capability.verb in VERBS and capability.object in OBJECT_TYPES


@pytest.mark.parametrize("name", sorted(PRODUCT_CATALOG.capabilities))
def test_product_catalog_capability_declares_where_it_acts(name):
    """Roadmap RA0: the actor network draws each step in the systems it touches."""
    assert PRODUCT_CATALOG.capabilities[name].touches


@pytest.mark.parametrize("connection, touches, reads", [
    ("andar42", (Touch("drive"),), False),                 # a system of another connection
    ("google_workspace", (Touch("erp"),), False),          # a system no connector declares
    ("google_workspace", (Touch("drive", "delete"),), False),
    ("google_workspace", (Touch("drive"),), True),         # a write from a capability that only reads
])
def test_capability_touch_outside_its_connection_is_refused(connection, touches, reads):
    with pytest.raises(ValueError):
        Capability(connection, touches=touches, reads=reads)


def test_capability_touch_of_the_model_is_allowed_beside_its_connection():
    capability = Capability("google_workspace", reads=True, touches=(Touch("drive", "read"), Touch("model", "read")))
    assert [t.system for t in capability.touches] == ["drive", "model"]


@cache
def _work_actions() -> frozenset[str]:
    """Every audit action of the work families the code writes; an f-string action as `family.*`. Parsed once."""
    found: set[str] = set(flow_runtime._ACTIONS.values())
    for path in BACKEND.rglob("*.py"):
        for expression in _ACTION.findall(path.read_text(encoding="utf-8")):
            for prefix, literal in _LITERAL.findall(expression):
                found.add(f"{literal.split('.', 1)[0]}.*" if prefix and "{" in literal else literal)
    return frozenset(action for action in found if action.split(".", 1)[0] in WORK_FAMILIES)


def test_audit_coverage_every_work_action_has_a_decision():
    missing = sorted(_work_actions() - set(AUDIT_COVERAGE))
    assert missing == [], f"add these to AUDIT_COVERAGE (office_events.py): {missing}"


def test_audit_coverage_lists_no_action_the_code_no_longer_writes():
    stale = sorted(set(AUDIT_COVERAGE) - _work_actions())
    assert stale == [], f"remove these from AUDIT_COVERAGE (office_events.py): {stale}"


def _events(office) -> list[tuple]:
    with office.db() as db:
        return [(e.actor_kind, e.actor_ref, e.verb, e.node, e.outcome)
                for e in db.scalars(select(OfficeEvent).order_by(OfficeEvent.id))]


@pytest.mark.postgres
def test_oficio_journey_writes_each_step_with_its_actor_verb_and_words(pg_engine, make_member, memory_secrets,
                                                                      service_account_key, flow_checkpointer):
    """One ofício from arrival to its answer sent. About 2 s: the run goes through the whole graph."""
    office = reading_office(pg_engine, make_member, service_account_key, flow_checkpointer)
    writer, approver = office.member("redacao"), office.member("external_approver")
    arrive(office, oficio_pdf("10 dias úteis"), datetime.now(timezone.utc) - timedelta(hours=1))
    office.decide_all("conflict", "cleared")
    office.decide_all("confirm_deadlines", "confirmed")
    with office.db() as db:
        draft = db.scalars(select(Draft)).one()
    text = office.workspace.documents[draft.document_id][0]
    office.workspace.write_document(draft.document_id, text.replace("[PREENCHER: numero_oficio]", "77/2026"))
    office.decide_all("write_draft", "ready", writer[2])
    office.decide_all("review_send", "approved", approver[2])

    events = _events(office)
    steps = [(kind, verb, node) for kind, _, verb, node, _ in events]
    expected = [("external", "received", None), ("agent", "proposed", "propose"), ("agent", "routed", "conflict"),
                ("member", "decided", "conflict"), ("agent", "created", "reserve"), ("agent", "stored", "file"),
                ("agent", "recorded", "register"), ("agent", "opened", "open"), ("agent", "extracted", "extract"),
                ("agent", "proposed", "suggest"), ("agent", "routed", "confirm_deadlines"),
                ("member", "decided", "confirm_deadlines"), ("agent", "updated", "activate"),
                ("agent", "created", "prepare_draft"), ("agent", "produced", "write_document"),
                ("agent", "routed", "write_draft"), ("member", "decided", "write_draft"),
                ("agent", "validated", "check_draft"), ("agent", "routed", "review_send"),
                ("member", "decided", "review_send"), ("agent", "sent", "send"), ("agent", "created", "follow_up"),
                ("system", "completed", None)]
    assert [s for s in steps if s[1] not in ("assigned", "taken")] == expected
    desks = {node: ref for kind, ref, _, node, _ in events if kind == "agent"}
    assert (desks["propose"], desks["file"], desks["send"]) == ("recepcao", "arquivo", "secretaria")  # the nodes' desks
    with office.db() as db:
        received, decided = (db.scalars(select(OfficeEvent).where(OfficeEvent.verb == verb).order_by(OfficeEvent.id)).first()
                             for verb in ("received", "decided"))
        assert (received.term_key, received.entry_id, received.actor_ref) == ("email", received.entry_id, f"entry:{received.entry_id}")
        assert (decided.actor_user_id, decided.outcome, decided.to_role) == (office.user, "cleared", "conflitos")
        assert decided.case_id is None and decided.audit_event_id is not None  # before the case: reached by its entry
        dated = db.scalars(select(OfficeEvent).where(OfficeEvent.verb == "decided",
                                                     OfficeEvent.node == "confirm_deadlines")).one()
        assert dated.case_id is not None and dated.entry_id == received.entry_id
        stored = db.scalars(select(OfficeEvent).where(OfficeEvent.verb == "stored")).one()
        assert (stored.term_key, stored.details["flow"]) == ("oficio", "oficio_intake")
