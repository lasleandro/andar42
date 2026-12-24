"""A project's health (roadmap FC6 step 5): each failure of FC4 and FC5 appears with its cause and who acts, and
pausing a connection or the project stops its capabilities."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update

from backend.app.models import (Alert, AuditEvent, Connection, FlowEffect, FlowRun, ModelCredential, NotificationChannel,
                                WorkspaceNotification)
from backend.app.services.connections import usable
from oficios_office import Office

NOW = datetime.now(timezone.utc)


@pytest.fixture
def office(pg_engine, make_member, memory_secrets, service_account_key, flow_checkpointer):
    return Office(pg_engine, make_member, service_account_key, flow_checkpointer)


def _admin(office: Office, make_member) -> dict:
    _, _, headers = make_member(("tenant_admin",), tenant_id=office.tenant)
    return headers


def _causes(rows: list[dict]) -> list[tuple[list[str], str]]:
    return [(row["causes"], row["acts"]) for row in rows]


@pytest.mark.postgres
def test_health_shows_each_injected_failure_with_its_cause_and_who_acts(office, api_client, make_member):
    """One of each: a failing connection with an expiring channel and a backlog, a failing model key, a suspended
    and a failed run, an undelivered alert, a send of unknown outcome. About 1 s: the runs go through the graph."""
    case_id = office.existing_case("maria_civel")
    office.release("new_matter")
    office.release("oficio_1234")
    office.settle()
    with office.db() as db:
        suspended, failed = db.scalars(select(FlowRun.id).order_by(FlowRun.id)).all()
        db.execute(update(FlowRun).where(FlowRun.id == suspended).values(status="suspended"))
        db.execute(update(FlowRun).where(FlowRun.id == failed).values(status="failed"))
        db.execute(update(Connection).values(state="failing"))
        channel = NotificationChannel(tenant_id=office.tenant, connection_id=office.installed.connection, kind="gmail",
                                      channel_key=uuid.uuid4().hex, resource="inbox", expires_at=NOW + timedelta(hours=2))
        db.add(channel)
        db.flush()
        db.add_all([
            WorkspaceNotification(tenant_id=office.tenant, channel_id=channel.id, payload={},
                                  received_at=NOW - timedelta(hours=1)),
            ModelCredential(tenant_id=office.tenant, model="gemini-test", is_default=True, state="failing",
                            last_error="invalid_key"),
            # a model registered later for a profile (roadmap MS5): health reads the default, not the newest
            ModelCredential(tenant_id=office.tenant, model="gemini-other", state="ok"),
            Alert(tenant_id=office.tenant, case_id=case_id, kind="urgent", subject_key="at_limit", due_at=NOW,
                  recipient_user_id=office.user, send_at=NOW, status="failed", attempts=3),
            FlowEffect(tenant_id=office.tenant, run_id=suspended, node="send", visit=1, capability="mail.send_approved",
                       idempotency_key=uuid.uuid4().hex, status="unknown")])
        db.commit()

    body = api_client.get(f"/api/v1/projects/{office.project}/health", headers=_admin(office, make_member)).json()["data"]

    [connection] = body["connections"]
    assert _causes([connection]) == [(["connection_failing", "channel_expiring", "notification_backlog"], "tenant_admin")]
    assert connection["oldest_pending_at"] is not None and connection["channel_expires_at"] is not None
    assert (body["model"]["causes"], body["model"]["last_error"]) == (["model_failing"], "invalid_key")
    assert _causes(body["runs"]) == [(["connection_unusable"], "tenant_admin"), (["run_failed"], "project_admin")]
    assert _causes(body["alerts"]) == [(["alert_undelivered"], "tenant_admin")]
    # The run's open task says who settles the send: here the role of the task it waits on.
    [effect] = body["effects"]
    assert effect["causes"] == ["effect_unknown"] and effect["acts"] != "project_admin"
    assert body["problems"] == 6


@pytest.mark.postgres
def test_health_pausing_the_project_or_a_connection_stops_its_capabilities_and_is_in_the_trail(office, api_client,
                                                                                               make_member):
    admin = _admin(office, make_member)
    paused = api_client.put(f"/api/v1/projects/{office.project}/status", json={"status": "paused"}, headers=admin)
    assert paused.status_code == 200 and paused.json()["data"]["project"]["status"] == "paused"
    with office.db() as db:
        assert not usable(db, office.project, "google_workspace")
    api_client.put(f"/api/v1/projects/{office.project}/status", json={"status": "active"}, headers=admin)
    with office.db() as db:
        assert usable(db, office.project, "google_workspace")

    connection = office.installed.connection
    body = api_client.put(f"/api/v1/connections/{connection}/paused", json={"paused": True}, headers=admin).json()["data"]
    assert body["connections"][0]["causes"] == ["connection_paused"]
    with office.db() as db:
        assert not usable(db, office.project, "google_workspace")
        actions = db.scalars(select(AuditEvent.action).where(AuditEvent.action.in_(
            ("project.paused", "project.resumed", "connection.paused"))).order_by(AuditEvent.id)).all()
    assert actions == ["project.paused", "project.resumed", "connection.paused"]


@pytest.mark.postgres
def test_health_answers_404_to_a_member_who_does_not_administer_the_project(office, api_client):
    assert api_client.get(f"/api/v1/projects/{office.project}/health", headers=office.headers).status_code == 404
    refused = api_client.put(f"/api/v1/projects/{office.project}/status", json={"status": "paused"}, headers=office.headers)
    assert refused.status_code == 404
    with office.db() as db:
        assert usable(db, office.project, "google_workspace")
