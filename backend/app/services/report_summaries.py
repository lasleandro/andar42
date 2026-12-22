"""The office's numbers by e-mail (roadmap MR6): a member with `reports.view` chooses a summary, daily at 08:00 in the
office's time zone or weekly on Monday at 08:00, and the worker sends it.

What it says: the tiles of the "Indicadores" page for the period, the functions with work open for more than three
days, and a link to the page. Numbers and function names only: no person's numbers (a mail is forwarded), no case
code, party or subject. The numbers come from `compute_indicator` under the member's own visibility, so two managers
of different carteiras get different summaries.

One summary per member and period (`ReportSummary`, unique), claimed with a retry lease, so a restarted worker sends
it once. It goes out by the sender alerts use (the project's connection and mailbox), with their retries. Each send is
recorded (`reports.summary_sent`); one that no try delivered shows on the health page.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..connectors.workspace import OutgoingMail
from ..core.access import Principal, load_principal
from ..models import ReportSubscription, ReportSummary, TenantMembership, User
from ..services.projection import visible_projects
from .alerts import MAX_ATTEMPTS, _sender
from .audit import record_event
from .indicators import Question, ReportRefused, compute_indicator, sees_team

TILES = ("cases_opened", "cases_completed", "deadline_met_rate", "deadlines_at_risk", "deadlines_missed_open",
         "open_load_by_age")
SEND_HOUR = 8
RETRY = timedelta(minutes=10)
OLD_BANDS = ("3_7d", "over_7d")
LOCALE = "pt-BR"


@dataclass(frozen=True)
class Period:
    key: str
    start: date
    end: date


@dataclass(frozen=True)
class SummaryDelivery:
    """One claimed summary, with what its sender needs once the transaction is closed."""

    summary_id: int
    mail: OutgoingMail | None
    key: str | None
    mailbox: str | None


def due_period(frequency: str, now: datetime) -> Period | None:
    """The period whose summary is due now: yesterday from 08:00 (daily), last week from Monday 08:00 (weekly)."""
    local = now.astimezone(ZoneInfo(get_settings().reports_timezone))
    today = local.date()
    if frequency == "daily":
        if local.hour < SEND_HOUR:
            return None
        return Period(f"daily:{today}", today - timedelta(days=1), today - timedelta(days=1))
    monday = today - timedelta(days=today.weekday())
    if today == monday and local.hour < SEND_HOUR:
        monday -= timedelta(days=7)
    return Period(f"weekly:{monday}", monday - timedelta(days=7), monday - timedelta(days=1))


def _headline(unit: str, value: dict) -> str:
    if unit == "rate":
        return "—" if value.get("rate") is None else f"{round(value['rate'] * 100)}%"
    if unit == "hours":
        return "—" if value.get("median") is None else f"{value['median']:.1f} h".replace(".", ",")
    return str(value.get("count", 0))


def _day(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _old_work(db: Session, principal: Principal, now: datetime) -> list[tuple[str, int]]:
    """The functions with tasks open for more than three days, and how many."""
    try:
        load = compute_indicator(db, principal, "open_load_by_age", Question(group_by="function"), now, LOCALE)
    except ReportRefused:
        return []
    old = [(row["label"] or row["key"], sum(row["value"]["bands"].get(band, 0) for band in OLD_BANDS))
           for row in load["series"] or [] if row["key"]]
    return [(name, count) for name, count in old if count]


def content(db: Session, principal: Principal, period: Period, now: datetime) -> tuple[str, str]:
    """The subject and text of a summary, under the member's visibility. Numbers and function names only."""
    question = Question(period="custom", start=period.start, end=period.end)
    when = _day(period.start) if period.start == period.end else f"{_day(period.start)} a {_day(period.end)}"
    lines = [f"Os números do escritório de {when}:", ""]
    for key in TILES:
        try:
            answer = compute_indicator(db, principal, key, question, now, LOCALE)
        except ReportRefused:  # not set up for this office's templates
            continue
        lines.append(f"- {answer['indicator']['title']}: {_headline(answer['indicator']['unit'], answer['value'])}")
    old = _old_work(db, principal, now)
    if old:
        lines += ["", "Funções com trabalho aberto há mais de 3 dias:"]
        lines += [f"- {name}: {count} tarefa(s)" for name, count in old]
    link = f"{get_settings().frontend_url.rstrip('/')}/indicators?{urlencode({'period': '7d'})}"
    lines += ["", f"Ver os números no Andar 42: {link}", "",
              "Você recebe este resumo porque o pediu na página Indicadores; lá também pode cancelá-lo."]
    return f"Resumo do escritório: {when}", "\n".join(lines)


def _sender_of(db: Session, principal: Principal) -> tuple[str | None, str | None]:
    """The first of the member's projects with a connection: its key and mailbox."""
    for project in db.scalars(visible_projects(principal)):
        key, mailbox = _sender(db, project.id)
        if key is not None and mailbox is not None:
            return key, mailbox
    return None, None


def _principal(db: Session, membership_id: int) -> tuple[Principal | None, str | None]:
    membership = db.get(TenantMembership, membership_id)
    if membership is None or membership.status != "active":
        return None, None
    user = db.get(User, membership.user_id)
    return load_principal(db, user.id, membership.tenant_id, user.session_version), user.email


def _pending(db: Session, subscription: ReportSubscription, period: Period, now: datetime) -> tuple[bool, ReportSummary | None]:
    """Whether the period's summary is to be sent now, and its row when one exists. Not when sent, failed or leased
    by another pass."""
    row = db.scalar(select(ReportSummary).where(ReportSummary.membership_id == subscription.membership_id,
                                                ReportSummary.period_key == period.key).with_for_update(skip_locked=True))
    if row is None:
        return True, None
    return row.status == "pending" and (row.retry_at is None or row.retry_at <= now), row


def _create(db: Session, subscription: ReportSubscription, period: Period, now: datetime) -> ReportSummary | None:
    """The period's new summary; None when a parallel pass created it first (that pass sends it)."""
    try:
        with db.begin_nested():
            row = ReportSummary(tenant_id=subscription.tenant_id, membership_id=subscription.membership_id,
                                period_key=period.key, status="pending", attempts=0, created_at=now)
            db.add(row)
    except IntegrityError:
        return None
    return row


def claim_due(db: Session, now: datetime) -> list[SummaryDelivery]:
    """Take the summaries due in the session's office, each leased for `RETRY`. A member who lost `reports.view`
    gets none."""
    deliveries = []
    for subscription in db.scalars(select(ReportSubscription).order_by(ReportSubscription.id)):
        period = due_period(subscription.frequency, now)
        if period is None:
            continue
        due, row = _pending(db, subscription, period, now)
        if not due:
            continue
        principal, email = _principal(db, subscription.membership_id)
        if principal is None or not sees_team(principal):
            continue
        row = row or _create(db, subscription, period, now)
        if row is None:
            continue
        row.attempts += 1
        row.retry_at = now + RETRY
        subject, text = content(db, principal, period, now)
        key, mailbox = _sender_of(db, principal)
        mail = OutgoingMail(to=(email,), subject=subject, text=text) if email else None
        db.flush()
        deliveries.append(SummaryDelivery(row.id, mail, key, mailbox))
    return deliveries


def record(db: Session, summary_id: int, sent: bool, now: datetime) -> None:
    """The sender's outcome: sent, or retried after the lease, failed after `MAX_ATTEMPTS`. The caller commits."""
    row = db.get(ReportSummary, summary_id)
    if row is None or row.status != "pending" or (not sent and row.attempts < MAX_ATTEMPTS):
        return
    row.status, row.sent_at = ("sent", now) if sent else ("failed", None)
    record_event(db, tenant_id=row.tenant_id, actor_user_id=None, action=f"reports.summary_{row.status}",
                 resource_type="indicator", resource_id=row.id,
                 details={"period": row.period_key, "attempts": row.attempts})


# ── The member's choice ──────────────────────────────────────────────────────


def choice(db: Session, principal: Principal) -> str | None:
    return db.scalar(select(ReportSubscription.frequency).where(ReportSubscription.membership_id == principal.membership_id))


def choose(db: Session, principal: Principal, frequency: str | None, now: datetime) -> None:
    """No summary (None), daily or weekly; recorded. The caller commits."""
    row = db.scalar(select(ReportSubscription).where(ReportSubscription.membership_id == principal.membership_id))
    if frequency is None and row is not None:
        db.delete(row)
    elif frequency is not None and row is None:
        db.add(ReportSubscription(tenant_id=principal.tenant_id, membership_id=principal.membership_id,
                                  frequency=frequency, updated_at=now))
    elif frequency is not None:
        row.frequency, row.updated_at = frequency, now
    record_event(db, tenant_id=principal.tenant_id, actor_user_id=principal.user_id, action="reports.summary_chosen",
                 resource_type="indicator", resource_id="email-summary", details={"frequency": frequency})
