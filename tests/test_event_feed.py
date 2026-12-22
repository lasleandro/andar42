"""Reading the office's events (roadmap EV3 and EV5): who sees which, the words of each row, paging and filters.

About 1 s each: an ofício goes through the intake graph with the Postgres checkpointer."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select, update

from backend.app.models import AccessGrant, Carteira, Case, TenantMembership, User
from backend.app.services.office_events import member, record_office_event
from oficios_office import Office

pytestmark = pytest.mark.postgres


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _feed(api_client, office: Office, headers: dict, **params) -> dict:
    response = api_client.get(f"/api/v1/office/{office.project}/events", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _verbs(page: dict) -> list[str]:
    return [row["verb"] for row in page["data"]]


def _carteira_member(office: Office, make_member) -> tuple[int, dict, int]:
    """A member of Conflitos whose grant covers one new carteira only."""
    with office.db() as db:
        carteira = Carteira(tenant_id=office.tenant, project_id=office.project, name=f"c-{uuid.uuid4().hex[:6]}")
        db.add(carteira)
        db.flush()
        carteira_id = carteira.id
        db.commit()
    _, user, headers = make_member((), tenant_id=office.tenant)
    with office.db() as db:
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == user))
        db.add(AccessGrant(tenant_id=office.tenant, membership_id=membership, role="operator", project_id=office.project,
                           carteira_id=carteira_id, function_key="conflitos"))
        db.commit()
    return user, headers, carteira_id


def test_event_feed_rows_carry_the_office_words_in_the_reader_language(office, api_client):
    office.message("oficio_1234")
    office.settle()
    office.decide_all("conflict", "cleared")
    page = _feed(api_client, office, office.headers)

    rows = {row["verb"] + ":" + (row["desk"] or {}).get("key", "-"): row for row in page["data"]}
    received = next(row for row in page["data"] if row["verb"] == "received")
    assert received["actor"] == {"kind": "external", "name": "vara@tribunal.test"}  # read from the entry, not stored
    assert received["term"] == "um e-mail" and received["case"] is not None  # reached through its entry once linked
    decided = next(row for row in page["data"] if row["verb"] == "decided")
    assert decided["phrase"] == "aprovou a continuidade" and decided["actor"]["kind"] == "member"
    assert decided["actor"]["user_id"] == office.user and decided["to"]["label"] == "Conflitos"
    stored = rows["stored:arquivo"]
    assert (stored["actor"]["name"], stored["actor"]["agent_kind"]) == ("Arquivista", "rules")
    assert stored["phrase"] == "arquivou o ofício na pasta do caso" and stored["desk"]["title"]
    routed = next(row for row in page["data"] if row["verb"] == "routed" and row["to"]["role"] == "conflitos")
    assert routed["task_title"] == "Verificação de conflito" and routed["actor"]["name"] == "Triador"
    english = _feed(api_client, office, office.headers, locale="en-US")
    assert next(row for row in english["data"] if row["verb"] == "stored")["phrase"] == "filed the letter in the case folder"


def test_event_feed_case_and_carteira_visibility_with_triage_events_reached_once_linked(office, api_client, make_member):
    _, _, outsider = make_member(("tenant_admin",))
    user, headers, carteira_id = _carteira_member(office, make_member)
    office.release("new_matter")
    office.settle()
    assert _verbs(_feed(api_client, office, office.headers))[-1] == "received"  # a project-wide grant sees triage
    assert _feed(api_client, office, headers)["data"] == []                      # a carteira grant does not, yet
    assert api_client.get(f"/api/v1/office/{office.project}/events", headers=outsider).status_code == 404

    office.decide_all("conflict", "cleared")
    assert _feed(api_client, office, headers)["data"] == []  # the case is in no carteira of theirs
    with office.db() as db:
        db.execute(update(Case).values(carteira_id=carteira_id))
        db.commit()
    seen = _verbs(_feed(api_client, office, headers))
    assert seen[-1] == "received" and "decided" in seen  # the entry's earlier events reach the case

    with office.db() as db:
        case_id = db.scalar(select(Case.id))
    history = api_client.get(f"/api/v1/cases/{case_id}/events", headers=headers).json()
    assert _verbs(history)[-1] == "received" and len(history["data"]) == len(seen)


def test_event_feed_pages_stay_stable_while_events_are_written(office, api_client):
    office.release("new_matter")
    office.settle()
    first = _feed(api_client, office, office.headers, limit=2)
    assert len(first["data"]) == 2 and first["next_cursor"]
    office.decide_all("conflict", "blocked")  # new events while the person reads
    second = _feed(api_client, office, office.headers, limit=100, before=first["next_cursor"])
    ids = [row["id"] for row in first["data"] + second["data"]]
    assert ids == sorted(ids, reverse=True) and len(ids) == len(set(ids))
    newer = _feed(api_client, office, office.headers, after=first["data"][0]["id"])
    assert newer["data"] and min(row["id"] for row in newer["data"]) > first["data"][0]["id"]


def test_event_feed_names_are_read_now_and_a_missing_member_reads_as_removed(office, api_client):
    with office.db() as db:
        record_office_event(db, tenant_id=office.tenant, project_id=office.project, actor=member(office.user),
                            verb="decided", object_type="task", object_id=1)
        record_office_event(db, tenant_id=office.tenant, project_id=office.project, actor=member(987654321),
                            verb="decided", object_type="task", object_id=2)
        db.commit()
    with office.db() as db:
        db.execute(update(User).where(User.id == office.user).values(email=f"ana.julia.{uuid.uuid4().hex[:4]}@a.test"))
        db.commit()
    rows = _feed(api_client, office, office.headers)["data"]
    assert rows[0]["actor"] == {"kind": "member", "user_id": 987654321, "name": None, "removed": True}
    assert rows[1]["actor"]["name"].startswith("Ana Julia")


@pytest.mark.parametrize("params, status_code", [
    ({"verb": "filed"}, 400), ({"desk": "cozinha"}, 400), ({"agent": "cozinha"}, 400), ({"limit": 101}, 422),
])
def test_event_feed_refuses_an_unknown_filter_value(office, api_client, params, status_code):
    response = api_client.get(f"/api/v1/office/{office.project}/events", params=params, headers=office.headers)
    assert response.status_code == status_code


def test_event_feed_filters_by_desk_agent_verb_and_mine(office, api_client):
    office.release("new_matter")
    office.settle()
    office.decide_all("conflict", "blocked")
    assert set(_verbs(_feed(api_client, office, office.headers, desk="cadastro"))) <= {"routed", "decided", "taken", "cancelled"}
    assert _verbs(_feed(api_client, office, office.headers, agent="recepcao")) == ["routed", "proposed"]
    assert _verbs(_feed(api_client, office, office.headers, verb="received")) == ["received"]
    assert set(_verbs(_feed(api_client, office, office.headers, mine="true"))) == {"taken", "decided"}
