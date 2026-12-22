"""An area's open work (roadmap EN3): the open tasks of a station's functions, as each reader may see them.

About 1 s each: an ofício goes through the intake graph with the Postgres checkpointer."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select, update

from backend.app.models import AccessGrant, Carteira, FlowRun, TenantMembership
from oficios_office import Office

pytestmark = pytest.mark.postgres


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _tasks(api_client, office: Office, headers: dict, station: str) -> dict:
    answer = api_client.get(f"/api/v1/office/{office.project}/stations/{station}/tasks", headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _carteira_member(office: Office, make_member) -> tuple[dict, int]:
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
    return headers, carteira_id


def test_station_tasks_list_the_area_open_work_with_counts_and_hide_triage_from_a_carteira(office, api_client, make_member):
    headers, carteira_id = _carteira_member(office, make_member)
    office.release("new_matter")
    office.settle()

    page = _tasks(api_client, office, office.headers, "conflitos")
    assert [row["node"] for row in page["data"]] == ["conflict"]
    row = page["data"][0]
    assert row["desk"] and row["case"] is None and row["assignee"] is None and row["risk"] in ("late", "soon", "on_time")
    assert page["counts"] == {"open": 1, "late": int(row["risk"] == "late"), "soon": int(row["risk"] == "soon"), "unassigned": 1}
    assert _tasks(api_client, office, office.headers, "redacao")["data"] == []  # another area's functions

    hidden = _tasks(api_client, office, headers, "conflitos")
    assert hidden["data"] == [] and hidden["counts"]["open"] == 0  # triage: a carteira grant sees neither row nor count
    with office.db() as db:
        db.execute(update(FlowRun).values(carteira_id=carteira_id))
        db.commit()
    assert [row["node"] for row in _tasks(api_client, office, headers, "conflitos")["data"]] == ["conflict"]


def test_station_tasks_unknown_station_and_another_tenant_are_not_found(office, api_client, make_member):
    _, _, stranger = make_member(("tenant_admin",))
    assert api_client.get(f"/api/v1/office/{office.project}/stations/nowhere/tasks", headers=office.headers).status_code == 404
    assert api_client.get(f"/api/v1/office/{office.project}/stations/conflitos/tasks", headers=stranger).status_code == 404
