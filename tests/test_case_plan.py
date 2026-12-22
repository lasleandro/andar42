"""Case plans (roadmap ON5): the plan's checks, triggers that fire once per case (or per event), runs on a case,
milestones computed when read, and the case closing on its milestone."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.app.flows.definition import FlowDefinition
from backend.app.models import Case, FlowEffect, FlowRun, FlowVersion, TriggerFiring
from backend.app.ontology.declaration import OntologyError
from backend.app.ontology.plan import parse_plan
from backend.app.services import case_plan, objects
from backend.app.services.office_events import SYSTEM, record_office_event
from backend.app.services.panel import case_run_ids
from test_objects import ONTOLOGY, Office, ontology  # noqa: F401 - the fixture

FLOWS = {
    "pay": {"inputs": {"case": "ref<case>", "object": "ref<invoice>"}},
    "watch": {"inputs": {"case": "ref<case>"}},
}
PLAN = """
triggers:
  - id: pay_when_approved
    on: {type: invoice, state: approved}
    start: pay
  - id: watch_each_invoice
    on: {verb: created, object: object, type: invoice}
    start: watch
    repeat: true
  - id: watch_once
    on: {verb: created, object: object, type: invoice}
    start: watch
milestones:
  paid: {type: invoice, state: paid}
closes_when: paid
"""


def _definition(key: str) -> FlowDefinition:
    return FlowDefinition.model_validate({"id": key, "version": 1, "title": key, "inputs": FLOWS[key]["inputs"],
                                          "start": "end", "nodes": {"end": {"type": "conclusion", "outcome": "done"}}})


DEFINITIONS = {key: _definition(key) for key in FLOWS}


def test_parse_plan_intake_shorthand_becomes_the_intake_trigger():
    plan = parse_plan("", {"intake": FlowDefinition.model_validate({
        "id": "intake", "version": 1, "title": "i", "inputs": {"entry": "ref<entry>"}, "start": "end",
        "nodes": {"end": {"type": "conclusion", "outcome": "done"}}})}, ONTOLOGY, intake_flow="intake")

    assert plan.intake.start == "intake" and plan.intake.gives() == {"entry": "ref<entry>"}


@pytest.mark.parametrize("text, problem", [
    (PLAN.replace("start: pay", "start: refund"), "starts 'refund', which the template does not publish"),
    (PLAN.replace("{type: invoice, state: approved}", "{verb: created, object: case}"),
     "pay takes object (ref<invoice>), which the trigger does not give"),
    (PLAN.replace("state: approved}", "state: lost}"), "invoice has no state 'lost'"),
    (PLAN.replace("closes_when: paid", "closes_when: archived"), "closes_when names 'archived', which is not a milestone"),
    (PLAN.replace("start: pay", "start: pay\n    when: always"), "Extra inputs are not permitted"),
])
def test_parse_plan_naming_what_the_template_lacks_refused(text, problem):
    with pytest.raises(OntologyError) as refused:
        parse_plan(text, DEFINITIONS, ONTOLOGY)
    assert any(problem in line for line in refused.value.problems), refused.value.problems


@pytest.fixture
def planning(pg_engine, make_member, ontology, monkeypatch):
    """`planning(flows)`: an office whose template's plan is `PLAN`, with `flows` published."""
    plan = parse_plan(PLAN, DEFINITIONS, ONTOLOGY)
    monkeypatch.setattr(case_plan, "template_plan", lambda key: plan)

    def office_with(flows=tuple(FLOWS)) -> Office:
        office = Office(pg_engine, make_member)
        with office.db() as db:
            for key in flows:
                db.add(FlowVersion(tenant_id=office.tenant, project_id=office.project, flow_key=key, version=1,
                                   title=key, definition=DEFINITIONS[key].model_dump(mode="json"), digest="0" * 64))
            db.commit()
        return office
    return office_with


@pytest.fixture
def planned(planning):
    return planning()


def _runs(office, flow_key: str) -> list[FlowRun]:
    with office.db() as db:
        return list(db.scalars(select(FlowRun).join(FlowVersion, FlowVersion.id == FlowRun.flow_version_id)
                               .where(FlowVersion.flow_key == flow_key, FlowRun.project_id == office.project)))


@pytest.mark.postgres
def test_trigger_same_event_seen_twice_starts_one_run_and_once_trigger_fires_once(planned):
    with planned.db() as db:
        invoice = planned.invoice(db)
        events = [record_office_event(db, tenant_id=planned.tenant, project_id=planned.project, actor=SYSTEM,
                                      verb="created", object_type="object", object_id=invoice.id, case_id=planned.case,
                                      details={"type": "invoice"}) for _ in range(2)]
        case_plan.on_event(db, events[0])  # a second worker sees the first event again
        db.commit()

    runs = _runs(planned, "watch")
    assert len(runs) == 3  # watch_each_invoice: one per event; watch_once: one for the case
    assert {run.case_id for run in runs} == {planned.case}
    assert runs[0].inputs == {"inputs.case": str(planned.case)}


@pytest.mark.postgres
def test_trigger_object_entering_a_state_starts_a_run_on_its_case(planned):
    with planned.db() as db:
        invoice = planned.invoice(db)
        invoice_id = invoice.id
        objects.transition(db, invoice, "approved", actor=SYSTEM)
        db.commit()

    [run] = _runs(planned, "pay")
    assert (run.case_id, run.inputs) == (planned.case, {"inputs.case": str(planned.case), "inputs.object": str(invoice_id)})
    with planned.db() as db:
        entry_ids = []
        both = case_run_ids(db, planned.project, entry_ids, planned.case)
    assert both == [run.id]


@pytest.mark.postgres
def test_trigger_unpublished_flow_waits_without_a_firing(planning):
    office = planning(flows=("watch",))
    with office.db() as db:
        invoice = office.invoice(db)
        objects.transition(db, invoice, "approved", actor=SYSTEM)
        db.flush()
        assert db.scalars(select(TriggerFiring).where(TriggerFiring.trigger_key == "pay_when_approved")).all() == []


@pytest.mark.postgres
def test_case_closes_when_its_milestone_is_reached(planned):
    with planned.db() as db:
        invoice = planned.invoice(db)
        objects.transition(db, invoice, "approved", actor=SYSTEM)
        before = db.get(Case, planned.case).status
        objects.transition(db, invoice, "paid", actor=SYSTEM)
        planned.commit(db)
        case = db.get(Case, planned.case)
        reached = case_plan.milestones(db, case, "en-US")

    assert (before, case.status) == ("open", "closed")
    assert reached == [{"key": "paid", "label": None, "reached": True}]


@pytest.mark.postgres
def test_oficios_milestone_answered_after_the_confirmed_send_in_both_locales(pg_engine, make_member):
    office = Office(pg_engine, make_member)  # the real ofícios plan: `respondido` once `mail.send_approved` is done
    with office.db() as db:
        version = FlowVersion(tenant_id=office.tenant, project_id=office.project, flow_key="oficio_intake", version=1,
                              title="o", definition={}, digest="0" * 64)
        db.add(version)
        db.flush()
        run = FlowRun(tenant_id=office.tenant, project_id=office.project, flow_version_id=version.id,
                      case_id=office.case, inputs={})
        db.add(run)
        db.flush()
        case = db.get(Case, office.case)
        before = case_plan.milestones(db, case, "pt-BR")
        db.add(FlowEffect(tenant_id=office.tenant, run_id=run.id, node="send", visit=1, capability="mail.send_approved",
                          idempotency_key=f"t{office.tenant}-r{run.id}-send-v1", status="done", receipt={}))
        db.flush()
        after = [case_plan.milestones(db, case, locale)[0] for locale in ("pt-BR", "en-US")]

    assert before == [{"key": "respondido", "label": "Respondido", "reached": False}]
    assert after == [{"key": "respondido", "label": "Respondido", "reached": True},
                     {"key": "respondido", "label": "Answered", "reached": True}]
