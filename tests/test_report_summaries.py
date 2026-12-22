"""The office's numbers by e-mail (roadmap MR6): when a summary is due, that it goes once per period, only to a member
who still reads the team's numbers, with numbers and function names only, and what happens when no try delivers it."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, select

from backend.app.digest_worker import DigestWorker
from backend.app.models import AccessGrant, AuditEvent, Project, ReportSummary, TenantMembership
from backend.app.services import health, report_summaries
from report_shop import NOW, H, Shop

postgres = pytest.mark.postgres


@pytest.mark.parametrize(("frequency", "now", "expected"), [
    ("daily", datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc), None),  # 07:00 in São Paulo
    ("daily", NOW, ("daily:2026-12-15", date(2026, 12, 14), date(2026, 12, 14))),
    ("weekly", NOW, ("weekly:2026-12-14", date(2026, 12, 7), date(2026, 12, 13))),
    ("weekly", datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc), ("weekly:2026-12-07", date(2026, 11, 30), date(2026, 12, 6))),
])
def test_due_period_by_frequency_and_hour(frequency, now, expected):
    period = report_summaries.due_period(frequency, now)
    assert (period and (period.key, period.start, period.end)) == expected


class Outbox:
    def __init__(self, fails: bool = False):
        self.sent: list = []
        self.fails = fails

    def send_mail(self, mailbox, mail):
        if self.fails:
            raise RuntimeError("down")
        self.sent.append(mail)


@pytest.fixture
def shop(pg_engine, make_member, monkeypatch):
    monkeypatch.setattr(report_summaries, "_sender_of", lambda db, principal: ("key", "office@a.test"))
    return Shop(pg_engine, make_member)


def _worker(shop: Shop, outbox: Outbox, clock=lambda: NOW) -> DigestWorker:
    return DigestWorker(shop.sessions.kw["bind"], workspace_for=lambda key, mailbox: outbox, tenant_id=shop.tenant,
                        clock=clock)


def _subscribe(shop: Shop, user: int, frequency: str = "weekly") -> None:
    with shop.db() as db:
        report_summaries.choose(db, shop.principal(user), frequency, NOW)
        db.commit()


@postgres
def test_summary_two_ticks_in_the_same_period_send_once(shop):
    manager = shop.member("project_admin")
    _subscribe(shop, manager)
    outbox = Outbox()
    worker = _worker(shop, outbox)

    assert worker.tick() is True
    assert worker.tick() is False
    assert len(outbox.sent) == 1 and outbox.sent[0].subject == "Resumo do escritório: 07/12/2026 a 13/12/2026"
    with shop.db() as db:
        row = db.scalar(select(ReportSummary))
        assert (row.period_key, row.status, row.attempts) == ("weekly:2026-12-14", "sent", 1)
        assert db.scalar(select(AuditEvent.action).where(AuditEvent.resource_id == str(row.id))) == "reports.summary_sent"


@postgres
def test_summary_member_who_lost_reports_view_gets_none(shop):
    manager = shop.member("project_admin")
    _subscribe(shop, manager)
    with shop.db() as db:
        membership = db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == manager))
        db.execute(delete(AccessGrant).where(AccessGrant.membership_id == membership))
        db.add(AccessGrant(tenant_id=shop.tenant, membership_id=membership, role="operator", project_id=shop.project,
                               function_key="conflitos"))
        db.commit()
    outbox = Outbox()

    assert _worker(shop, outbox).tick() is False
    assert outbox.sent == []


@postgres
def test_summary_text_has_numbers_and_functions_but_no_case_nor_person(shop):
    manager = shop.member("project_admin")
    ana = shop.member("operator", function_key="conflitos")
    case = shop.case(opened=NOW - 5 * 24 * H, reference="OF-SIGILO-77")
    run = shop.run(entry=shop.entry(case=case))
    shop.task(run, created=NOW - 5 * 24 * H, assignee=ana, assigned=NOW - 5 * 24 * H, reason="taken")
    _subscribe(shop, manager, "daily")
    outbox = Outbox()

    _worker(shop, outbox).tick()
    text = outbox.sent[0].text
    assert "Funções com trabalho aberto há mais de 3 dias:\n- conflitos: 1 tarefa(s)" in text
    assert "/indicators?period=7d" in text
    with shop.db() as db:
        email = db.get(TenantMembership, db.scalar(select(TenantMembership.id).where(TenantMembership.user_id == ana))).user.email
    for secret in (shop.code_of(case), "OF-SIGILO-77", email, f"user:{ana}"):
        assert secret not in text


@postgres
def test_summary_not_delivered_after_three_tries_fails_and_shows_on_health(shop):
    _subscribe(shop, shop.member("project_admin"))
    ticks = iter(range(100))
    worker = _worker(shop, Outbox(fails=True), clock=lambda: NOW + next(ticks) * timedelta(minutes=6))  # past the lease each tick

    for _ in range(4):
        worker.tick()
    with shop.db() as db:
        row = db.scalar(select(ReportSummary))
        assert (row.status, row.attempts) == ("failed", 3)
        assert db.scalar(select(AuditEvent.action).where(AuditEvent.resource_id == str(row.id))) == "reports.summary_failed"
        body = health.project_health(db, db.get(Project, shop.project), NOW)
    assert body["summaries"] == [{"id": row.id, "period": "weekly:2026-12-14", "attempts": 3,
                                  "causes": ["summary_undelivered"], "acts": "tenant_admin"}]
    assert body["problems"] >= 1


@postgres
def test_email_summary_api_choice_by_a_manager_only(shop, api_client):
    _, manager_headers = shop.person("project_admin")
    _, operator_headers = shop.person("operator", function_key="conflitos")
    url = "/api/v1/indicators/email-summary"

    assert api_client.get(url, headers=manager_headers).json() == {"data": {"frequency": None}}
    assert api_client.put(url, json={"frequency": "weekly"}, headers=manager_headers).status_code == 200
    assert api_client.get(url, headers=manager_headers).json() == {"data": {"frequency": "weekly"}}
    assert api_client.put(url, json={"frequency": "monthly"}, headers=manager_headers).status_code == 422
    assert api_client.get(url, headers=operator_headers).status_code == 403
    assert api_client.put(url, json={"frequency": "daily"}, headers=operator_headers).status_code == 403
    assert api_client.put(url, json={"frequency": None}, headers=manager_headers).status_code == 200
    with shop.db() as db:
        chosen = db.scalars(select(AuditEvent.details).where(AuditEvent.action == "reports.summary_chosen")).all()
    assert chosen == [{"frequency": "weekly"}, {"frequency": None}]
