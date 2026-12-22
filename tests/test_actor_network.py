"""The office's actor network (roadmap RA1 and RA4): people, agents, touchpoints and arrivals, counted from the
office's events under the reader's visibility, and one case followed.

About 1 s each: an ofício goes through the intake graph with the Postgres checkpointer."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.app.models import Case, FlowRun
from backend.app.services.office_events import SYSTEM, record_office_event, run_scope
from oficios_office import Office

pytestmark = pytest.mark.postgres


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _network(api_client, office: Office, headers: dict | None = None, **params) -> dict:
    response = api_client.get(f"/api/v1/office/{office.project}/network", params={"days": 7, **params},
                              headers=headers or office.headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _touch(net: dict, desk: str, system: str) -> dict:
    return next(t for t in net["touchpoints"] if (t["desk"], t["system"]) == (desk, system))


def test_actor_network_counts_people_agents_places_and_arrivals_of_an_oficio(office, api_client):
    office.message("oficio_1234")
    office.settle()
    office.decide_all("conflict", "cleared")

    net = _network(api_client, office)

    assert [a["agent"]["name"] for a in net["agents"]][:3] == ["Triador", "Cadastrador", "Arquivista"]
    assert net["arrivals"] == [{"desk": "recepcao", "system": "gmail", "source": "gmail", "count": 1}]
    filed = _touch(net, "arquivo", "drive")
    assert (filed["access"], filed["place"], filed["done"], filed["failed"]) == ("write", "pasta do caso", 1, 0)
    assert _touch(net, "arquivo", "sheets")["place"] == "planilha de casos"
    [line] = [t for t in net["tasks"] if t["desk"] == "cadastro"]
    assert (line["user_id"], line["decided"], line["titles"]) == (office.user, 1, ["Verificação de conflito"])
    assert [(o["outcome"], o["phrase"]) for o in line["outcomes"]] == [("cleared", "aprovou a continuidade")]
    me = next(p for p in net["people"] if p["user_id"] == office.user)
    assert me["avatar"] and me["you"] and set(me["functions"]) == {"Controladoria", "Conflitos"}
    assert "cadastro" in me["desks"] and me["decided"] == 1
    assert {s["key"] for s in net["systems"]} >= {"gmail", "drive", "sheets", "andar42"}
    assert net["actions"] > 0 and net["edges"]  # the hand-offs stay beside the actors
    english = _network(api_client, office, locale="en-US")
    assert _touch(english, "arquivo", "drive")["place"] == "case folder"


def test_actor_network_failure_counts_against_its_step_and_a_stranger_gets_404(
        office, api_client, make_member):
    office.message("oficio_1234")
    office.settle()
    with office.db() as db:
        run = db.scalars(select(FlowRun)).first()
        scope = run_scope(db, run)
        record_office_event(db, tenant_id=office.tenant, **scope.fields(), actor=SYSTEM, verb="failed",
                            object_type="run", object_id=run.id, node="extract")
        record_office_event(db, tenant_id=office.tenant, **scope.fields(), actor=SYSTEM, verb="paused",
                            object_type="run", object_id=run.id, node="file", outcome="google_workspace")
        db.commit()

    net = _network(api_client, office)

    assert _touch(net, "controladoria", "drive")["failed"] == 1   # a failure: the step's first system
    assert _touch(net, "controladoria", "model")["failed"] == 0
    assert _touch(net, "arquivo", "drive")["failed"] == 1         # a pause: its connection's system
    _, _, outsider = make_member(("tenant_admin",))
    assert api_client.get(f"/api/v1/office/{office.project}/network", headers=outsider).status_code == 404


def test_actor_network_follows_one_case_and_refuses_a_case_out_of_sight(office, api_client):
    office.message("oficio_1234")
    office.settle()
    office.decide_all("conflict", "cleared")
    with office.db() as db:
        case_id = db.scalar(select(Case.id))

    followed = _network(api_client, office, case_id=case_id)

    assert followed["case_id"] == case_id and followed["total"] == sum(e["count"] for e in followed["edges"]) > 0
    assert _touch(followed, "arquivo", "drive")["done"] == 1
    missing = api_client.get(f"/api/v1/office/{office.project}/network", params={"case_id": case_id + 999},
                             headers=office.headers)
    assert missing.status_code == 404
