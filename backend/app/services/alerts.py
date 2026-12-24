"""Alerts about a case's deadlines (roadmap FC5 step 4): who is told, when, by which channel, and who took notice.

**Who.** The template names a holder role and a substitute role (`alerts.holder_role`, `alerts.substitute_role`):
an operator function (`controladoria`) or an access role (`project_admin`). The people with that role on the case's
project, the whole project or the case's carteira, with an active membership and account.

**When.** When deadlines become current, each gets one alert per milestone (`milestones_hours_before`) to the holders;
milestones already past are folded into one alert now. Alerts still scheduled for a deadline that is no longer current
are cancelled in the same transaction. A filing date closer than the urgent window raises an urgent alert at once.

**Channel.** Google Chat first, e-mail from the project mailbox when the app cannot write to the person. An alert
carries the case code, the kind of deadline, the date and a link, from the template's texts: never a party, a
subject or anything read from the documents.

**Notice.** Delivery is not notice: the person acknowledges in Andar 42. An alert delivered and not acknowledged
within its window (`ack_within_minutes`) escalates once to the substitutes, unless someone else acknowledged the same
alert meanwhile. Escalation alerts never escalate.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, exists, or_, select, update
from sqlalchemy.orm import Session, aliased

from ..connectors.chat import Card
from ..connectors.workspace import OutgoingMail
from ..models import AccessGrant, Alert, Case, Connection, Deadline, GoogleIdentity, Project, TenantMembership, User
from .audit import record_event
from .office_events import SYSTEM, record_office_event
from .connections import ConnectionRefused, service_account_key
from .templates import template_ref, template_settings

#: How long a claimed alert is left to its sender before another pass may take it again.
DELIVERY_LEASE = timedelta(minutes=10)
MAX_ATTEMPTS = 3
BATCH = 50
URGENT_SUBJECT = "at_limit"


def recipients(db: Session, case: Case, role: str) -> list[int]:
    """The users with `role` (an operator function or an access role) on the case's project or carteira."""
    query = (select(TenantMembership.user_id).distinct()
             .join(AccessGrant, AccessGrant.membership_id == TenantMembership.id)
             .join(User, User.id == TenantMembership.user_id)
             .where(TenantMembership.status == "active", User.is_active.is_(True), User.status == "active",
                    AccessGrant.project_id == case.project_id,
                    or_(AccessGrant.carteira_id.is_(None), AccessGrant.carteira_id == case.carteira_id),
                    or_(AccessGrant.function_key == role, and_(AccessGrant.role == role, AccessGrant.role != "operator")))
             .order_by(TenantMembership.user_id))
    return list(db.scalars(query))


def _milestones(due: datetime, hours: list[int], now: datetime) -> list[datetime]:
    times = sorted(due - timedelta(hours=h) for h in hours)
    future = [t for t in times if t > now]
    return ([now] if len(future) < len(times) else []) + future


def schedule(db: Session, case: Case, settings: dict[str, Any], now: datetime) -> int:
    """Cancel the scheduled alerts of deadlines no longer current; schedule the milestones of the current ones that
    have none yet. The number of alerts scheduled. The caller commits."""
    config = settings["alerts"]
    active = list(db.scalars(select(Deadline).where(Deadline.case_id == case.id, Deadline.status == "active")))
    db.execute(update(Alert).where(Alert.case_id == case.id, Alert.kind == "milestone", Alert.status == "scheduled",
                                   Alert.deadline_id.not_in([d.id for d in active]))
               .values(status="cancelled"))
    covered = set(db.scalars(select(Alert.deadline_id).where(Alert.case_id == case.id, Alert.kind == "milestone")))
    holders = recipients(db, case, config["holder_role"])
    count = 0
    for deadline in active:
        if deadline.id in covered or deadline.due_at <= now:
            continue
        for send_at in _milestones(deadline.due_at, config["milestones_hours_before"], now):
            for user_id in holders:
                db.add(Alert(tenant_id=case.tenant_id, case_id=case.id, deadline_id=deadline.id, kind="milestone",
                             subject_key=deadline.kind, due_at=deadline.due_at, recipient_user_id=user_id,
                             send_at=send_at, ack_within_minutes=config["ack_within_minutes"]["milestone"]))
                count += 1
    db.flush()
    record_event(db, tenant_id=case.tenant_id, actor_user_id=None, action="alert.scheduled", resource_type="case",
                 resource_id=case.id, case_id=case.id, details={"alerts": count, "recipients": len(holders)})
    return count


def raise_urgent(db: Session, case: Case, settings: dict[str, Any], now: datetime) -> int:
    """Tell the holders now that the case's filing date is within the urgent window. The caller commits."""
    config = settings["alerts"]
    due = db.scalar(select(Deadline.due_at).where(Deadline.case_id == case.id, Deadline.status == "proposed",
                                                  Deadline.due_at.is_not(None)).order_by(Deadline.due_at).limit(1))
    holders = recipients(db, case, config["holder_role"])
    for user_id in holders:
        db.add(Alert(tenant_id=case.tenant_id, case_id=case.id, kind="urgent", subject_key=URGENT_SUBJECT, due_at=due,
                     recipient_user_id=user_id, send_at=now, ack_within_minutes=config["ack_within_minutes"]["urgent"]))
    db.flush()
    record_event(db, tenant_id=case.tenant_id, actor_user_id=None, action="alert.raised", resource_type="case",
                 resource_id=case.id, case_id=case.id, details={"recipients": len(holders)})
    return len(holders)


def _same_alert(other: Any, alert: Any) -> Any:
    """`other` is about the same thing as `alert` (case, kind, subject and deadline)."""
    return and_(other.case_id == alert.case_id, other.kind == alert.kind, other.subject_key == alert.subject_key,
                other.deadline_id.is_not_distinct_from(alert.deadline_id))


def escalate_due(db: Session, now: datetime) -> int:
    """Escalate the delivered alerts whose window has passed with no notice from anyone. The number escalated."""
    sibling = aliased(Alert)
    late = list(db.scalars(select(Alert).where(
        Alert.status == "delivered", Alert.escalation_of.is_(None), Alert.ack_within_minutes.is_not(None),
        ~exists().where(_same_alert(sibling, Alert), sibling.acknowledged_at >= Alert.delivered_at))
        .order_by(Alert.id).with_for_update(skip_locked=True)))
    late = [a for a in late if a.delivered_at + timedelta(minutes=a.ack_within_minutes) <= now]
    for alert in late:
        _escalate(db, alert, now)
    return len(late)


def _escalate(db: Session, alert: Alert, now: datetime) -> None:
    case = db.get(Case, alert.case_id)
    role = template_settings(template_ref(db.get(Project, case.project_id)))["alerts"]["substitute_role"]
    told = set(db.scalars(select(Alert.recipient_user_id).where(
        _same_alert(Alert, alert), Alert.escalation_of.is_not(None), Alert.created_at >= alert.delivered_at)))
    substitutes = [u for u in recipients(db, case, role) if u != alert.recipient_user_id and u not in told]
    for user_id in substitutes:
        db.add(Alert(tenant_id=alert.tenant_id, case_id=alert.case_id, deadline_id=alert.deadline_id, kind=alert.kind,
                     subject_key=alert.subject_key, due_at=alert.due_at, recipient_user_id=user_id, send_at=now,
                     escalation_of=alert.id))
    alert.status, alert.escalated_at = "escalated", now
    db.flush()
    audit = record_event(db, tenant_id=alert.tenant_id, actor_user_id=None, action="alert.escalated",
                         resource_type="alert", resource_id=alert.id, case_id=alert.case_id,
                         details={"substitutes": len(substitutes)})
    record_office_event(db, tenant_id=alert.tenant_id, project_id=case.project_id, carteira_id=case.carteira_id,
                        case_id=case.id, actor=SYSTEM, verb="escalated", object_type="alert", object_id=alert.id,
                        to_role=role, outcome=alert.kind, audit_event=audit)


def acknowledge(db: Session, user_id: int, alert_id: int, now: datetime) -> Alert | None:
    """The person's notice of one of their alerts; None when it is not theirs or was cancelled. The caller commits."""
    alert = db.scalar(select(Alert).where(Alert.id == alert_id, Alert.recipient_user_id == user_id,
                                          Alert.status != "cancelled").with_for_update())
    if alert is None or alert.acknowledged_at is not None:
        return alert
    alert.status, alert.acknowledged_at = "acknowledged", now
    db.flush()
    record_event(db, tenant_id=alert.tenant_id, actor_user_id=user_id, action="alert.acknowledged",
                 resource_type="alert", resource_id=alert.id, case_id=alert.case_id, details={})
    return alert


def open_alerts(db: Session, user_id: int, limit: int) -> list[Alert]:
    """The person's alerts delivered or escalated and not yet acknowledged, most urgent first."""
    return list(db.scalars(select(Alert).where(Alert.recipient_user_id == user_id,
                                               Alert.status.in_(("delivered", "escalated")),
                                               Alert.acknowledged_at.is_(None))
                           .order_by(Alert.due_at.asc().nulls_last(), Alert.id).limit(limit)))


# ── Content ──────────────────────────────────────────────────────────────────

def title(alert: Alert, case: Case, settings: dict[str, Any]) -> str:
    texts = settings["alerts"]["texts"]
    return texts[alert.kind].format(kind=alert.subject_key, code=case.code)


def card(alert: Alert, case: Case, settings: dict[str, Any], frontend_url: str) -> Card:
    """What the alert says: the template's texts filled with the case code, the kind and the date only."""
    texts = settings["alerts"]["texts"]
    lines: tuple[str, ...] = ()
    if alert.due_at is not None:
        local = alert.due_at.astimezone(ZoneInfo(settings["deadlines"]["timezone"]))
        lines = (texts["due"].format(date=local.strftime(settings["alerts"]["date_format"])),)
    return Card(title=title(alert, case, settings), lines=lines, button=texts["open"],
                link=f"{frontend_url.rstrip('/')}/cases/{case.id}")


def mail(content: Card, to: str, settings: dict[str, Any]) -> OutgoingMail:
    footer = settings["alerts"]["texts"]["email_footer"]
    return OutgoingMail(to=(to,), subject=content.title, text="\n".join((*content.lines, content.link, "", footer)))


# ── Delivery ─────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Delivery:
    """One claimed alert, with what its sender needs once the transaction is closed."""

    alert_id: int
    card: Card
    email: str | None
    google_id: str | None
    key: str | None
    mailbox: str | None
    settings: dict[str, Any]


def _sender(db: Session, project_id: int) -> tuple[str | None, str | None]:
    """The project's service account key and the mailbox alerts are sent from; None when it has no connection."""
    connection = db.scalar(select(Connection).where(Connection.project_id == project_id).order_by(Connection.id).limit(1))
    if connection is None:
        return None, None
    try:
        key = service_account_key(db, connection)
    except ConnectionRefused:
        return None, None
    return key, connection.mailboxes[0] if connection.mailboxes else None


def claim_due(db: Session, now: datetime, frontend_url: str) -> list[Delivery]:
    """Take the alerts due to be sent, each leased for `DELIVERY_LEASE` so a parallel pass does not send it too."""
    due = list(db.scalars(select(Alert).where(Alert.status == "scheduled", Alert.send_at <= now)
                          .order_by(Alert.send_at, Alert.id).limit(BATCH).with_for_update(skip_locked=True)))
    deliveries = []
    for alert in due:
        alert.attempts += 1
        alert.send_at = now + DELIVERY_LEASE
        case = db.get(Case, alert.case_id)
        settings = template_settings(template_ref(db.get(Project, case.project_id)))
        key, mailbox = _sender(db, case.project_id)
        deliveries.append(Delivery(
            alert_id=alert.id, card=card(alert, case, settings, frontend_url), settings=settings,
            email=db.scalar(select(User.email).where(User.id == alert.recipient_user_id)),
            google_id=db.scalar(select(GoogleIdentity.subject).where(GoogleIdentity.user_id == alert.recipient_user_id)),
            key=key, mailbox=mailbox))
    db.flush()
    return deliveries


def record_delivery(db: Session, alert_id: int, channel: str | None, now: datetime) -> None:
    """The sender's outcome: delivered by `channel`, or not delivered (retried after the lease, failed after
    `MAX_ATTEMPTS`). The caller commits."""
    alert = db.get(Alert, alert_id)
    if alert is None or alert.status != "scheduled":
        return
    if channel is None and alert.attempts < MAX_ATTEMPTS:
        return
    if channel is None:
        alert.status = "failed"
    else:
        alert.status, alert.channel, alert.delivered_at = "delivered", channel, now
    db.flush()
    record_event(db, tenant_id=alert.tenant_id, actor_user_id=None, action=f"alert.{alert.status}",
                 resource_type="alert", resource_id=alert.id, case_id=alert.case_id,
                 details={"channel": channel, "attempts": alert.attempts})
