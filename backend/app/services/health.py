"""A project's health (roadmap FC6 step 5): what stops its work, why, and who acts on it.

Per connection: its state, the last successful call, the earliest expiry of its notification channels, the last
notification and the oldest one still pending. Then the tenant's model key, the runs stopped on a step, the alerts
that could not be delivered, the sends whose outcome is unknown, and the office's summaries by e-mail of the last
week that no try delivered (roadmap MR6; the office's, like the model key, so on every project). Each problem carries a `cause` (a code the
screen translates) and `acts`, the role that can resolve it. Nothing here holds case content.

Pausing: a paused connection or a paused project makes its capabilities unusable (`connections.usable`), so runs
that need them are suspended, and the intake worker skips it. Both are reversible and in the trail.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import (Alert, Case, Connection, FlowEffect, FlowRun, FlowTask, FlowWakeup, ModelCredential,
                      NotificationChannel, Project, ReportSummary, WorkspaceNotification)
from .audit import record_event

#: A channel expiring within this time is shown as a problem: its renewal has not happened.
CHANNEL_WARNING = timedelta(hours=24)
#: A notification pending longer than this is a backlog: the intake worker is not keeping up, or is stopped.
BACKLOG_AFTER = timedelta(minutes=15)
LIST_LIMIT = 50
PROJECT_STATUSES = ("active", "paused")
#: A summary not delivered stays on the page this long: the next one may go out.
SUMMARY_WINDOW = timedelta(days=7)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _connection_causes(connection: Connection, expires_at: datetime | None, oldest_pending: datetime | None,
                       now: datetime) -> list[str]:
    causes = [] if connection.state == "ok" else [f"connection_{connection.state}"]
    if connection.paused:
        causes.append("connection_paused")
    if expires_at is not None and expires_at - now < CHANNEL_WARNING:
        causes.append("channel_expiring")
    if oldest_pending is not None and now - oldest_pending > BACKLOG_AFTER:
        causes.append("notification_backlog")
    return causes


def _connections(db: Session, project_id: int, now: datetime) -> list[dict[str, Any]]:
    rows = db.execute(
        select(Connection, func.min(NotificationChannel.expires_at), func.max(NotificationChannel.last_notification_at))
        .outerjoin(NotificationChannel, (NotificationChannel.connection_id == Connection.id)
                   & (NotificationChannel.status == "active"))
        .where(Connection.project_id == project_id).group_by(Connection.id).order_by(Connection.id)).all()
    pending = dict(db.execute(
        select(NotificationChannel.connection_id, func.min(WorkspaceNotification.received_at))
        .join(WorkspaceNotification, WorkspaceNotification.channel_id == NotificationChannel.id)
        .where(WorkspaceNotification.status == "pending").group_by(NotificationChannel.connection_id)).tuples().all())
    body = []
    for connection, expires_at, last_notification in rows:
        oldest = pending.get(connection.id)
        body.append({"id": connection.id, "kind": connection.kind, "state": connection.state, "paused": connection.paused,
                     "checked_at": _iso(connection.checked_at), "last_success_at": _iso(connection.last_success_at),
                     "channel_expires_at": _iso(expires_at), "last_notification_at": _iso(last_notification),
                     "oldest_pending_at": _iso(oldest),
                     "causes": _connection_causes(connection, expires_at, oldest, now), "acts": "tenant_admin"})
    return body


def _model(db: Session) -> dict[str, Any]:
    credential = db.scalars(select(ModelCredential).where(ModelCredential.is_default)).first()  # the key's default model
    if credential is None:
        return {"state": "missing", "causes": ["model_missing"], "acts": "tenant_admin"}
    causes = [] if credential.state == "ok" else [f"model_{credential.state}"]
    return {"state": credential.state, "model": credential.model, "last_error": credential.last_error,
            "last_success_at": _iso(credential.last_success_at), "causes": causes, "acts": "tenant_admin"}


def _open_task_roles(db: Session, run_ids: list[int]) -> dict[int, str]:
    if not run_ids:
        return {}
    return dict(db.execute(select(FlowTask.run_id, func.min(FlowTask.role))
                           .where(FlowTask.run_id.in_(run_ids), FlowTask.status == "open")
                           .group_by(FlowTask.run_id)).tuples().all())


def _stalled_runs(db: Session, project_id: int) -> list[dict[str, Any]]:
    runs = list(db.scalars(select(FlowRun).where(FlowRun.project_id == project_id,
                                                FlowRun.status.in_(("failed", "suspended")))
                           .order_by(FlowRun.id).limit(LIST_LIMIT)))
    if not runs:
        return []
    errors = dict(db.execute(select(FlowWakeup.run_id, FlowWakeup.last_error)
                             .where(FlowWakeup.run_id.in_([r.id for r in runs]), FlowWakeup.last_error.is_not(None))
                             .order_by(FlowWakeup.id)).tuples().all())
    return [{"run_id": r.id, "status": r.status, "simulation": r.simulation, "error": errors.get(r.id),
             "causes": ["connection_unusable" if r.status == "suspended" else "run_failed"],
             "acts": "tenant_admin" if r.status == "suspended" else "project_admin"} for r in runs]


def _failed_alerts(db: Session, project_id: int) -> list[dict[str, Any]]:
    rows = db.execute(select(Alert, Case.code).join(Case, Case.id == Alert.case_id)
                      .where(Case.project_id == project_id, Alert.status == "failed")
                      .order_by(Alert.id.desc()).limit(LIST_LIMIT)).all()
    return [{"id": alert.id, "case_code": code, "kind": alert.kind, "channel": alert.channel, "attempts": alert.attempts,
             "causes": ["alert_undelivered"], "acts": "tenant_admin"} for alert, code in rows]


def _failed_summaries(db: Session, now: datetime) -> list[dict[str, Any]]:
    rows = db.scalars(select(ReportSummary).where(ReportSummary.status == "failed",
                                                  ReportSummary.created_at >= now - SUMMARY_WINDOW)
                      .order_by(ReportSummary.id.desc()).limit(LIST_LIMIT))
    return [{"id": row.id, "period": row.period_key, "attempts": row.attempts, "causes": ["summary_undelivered"],
             "acts": "tenant_admin"} for row in rows]


def _unknown_effects(db: Session, project_id: int) -> list[dict[str, Any]]:
    rows = db.execute(select(FlowEffect).join(FlowRun, FlowRun.id == FlowEffect.run_id)
                      .where(FlowRun.project_id == project_id, FlowEffect.status == "unknown",
                             FlowRun.status.in_(("running", "suspended")))
                      .order_by(FlowEffect.id).limit(LIST_LIMIT)).scalars().all()
    roles = _open_task_roles(db, [e.run_id for e in rows])
    return [{"id": e.id, "run_id": e.run_id, "node": e.node, "capability": e.capability, "created_at": _iso(e.created_at),
             "causes": ["effect_unknown"], "acts": roles.get(e.run_id, "project_admin")} for e in rows]


def project_health(db: Session, project: Project, now: datetime, *, case_content: bool = True) -> dict[str, Any]:
    """Everything that stops the project's work, each with its cause and who acts. Without `case_content` (for the
    gestor de configuração) the failed alerts carry no case code and the stopped runs no error text."""
    body = {"project": {"id": project.id, "name": project.name, "status": project.status},
            "connections": _connections(db, project.id, now), "model": _model(db),
            "runs": _stalled_runs(db, project.id), "alerts": _failed_alerts(db, project.id),
            "effects": _unknown_effects(db, project.id), "summaries": _failed_summaries(db, now)}
    if not case_content:
        body["runs"] = [run | {"error": None} for run in body["runs"]]
        body["alerts"] = [alert | {"case_code": None} for alert in body["alerts"]]
    problems = sum(1 for c in body["connections"] if c["causes"]) + bool(body["model"]["causes"])
    body["problems"] = problems + len(body["runs"]) + len(body["alerts"]) + len(body["effects"]) \
        + len(body["summaries"]) \
        + (project.status == "paused")
    return body


def set_connection_paused(db: Session, connection: Connection, paused: bool, actor_user_id: int) -> None:
    """Pause or resume a connection. Its capabilities stop being usable at once; the intake worker skips it."""
    if connection.paused == paused:
        return
    connection.paused = paused
    record_event(db, tenant_id=connection.tenant_id, actor_user_id=actor_user_id,
                 action="connection.paused" if paused else "connection.resumed", resource_type="connection",
                 resource_id=connection.id, details={"project_id": connection.project_id})


def set_project_status(db: Session, project: Project, status: str, actor_user_id: int) -> None:
    """Pause or resume a whole project: none of its connections is usable while it is paused."""
    if project.status == status:
        return
    project.status = status
    record_event(db, tenant_id=project.tenant_id, actor_user_id=actor_user_id,
                 action="project.paused" if status == "paused" else "project.resumed", resource_type="project",
                 resource_id=project.id, details={})
