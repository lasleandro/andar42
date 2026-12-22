"""The office's numbers (roadmap MR1): the template bindings, the periods and units, each reader on a few rows, who
sees whose numbers, and the API's wiring."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import select

from backend.app import error_codes
from backend.app.models import Alert, AuditEvent, ModelCall
from backend.app.services import indicators, sessions
from backend.app.services.indicator_catalog import BindingInvalid, bindings, parse_bindings
from backend.app.services.indicator_facts import Fact
from backend.app.services.indicators import Question, ReportRefused, aggregate, compute_indicator
from backend.app.services.templates import TEMPLATES
from report_shop import NOW, H, Shop


# The template's bindings

def test_indicators_every_template_binds_known_verbs_and_kinds():
    for key in TEMPLATES:
        bindings.cache_clear()
        bindings(key)
    found = bindings("oficios")
    assert found.deadlines == {"protocolo": "sent"}
    assert found.milestones == {"time_to_triage": ("received", "decided"), "cycle_time": ("received", "sent")}


@pytest.mark.parametrize("block", [
    {"deadlines": {"protocolo": {"met_by": "posted"}}},
    {"deadlines": {"audiencia": {"met_by": "sent"}}},
    {"milestones": [{"key": "x", "title": {"pt-BR": "X", "en-US": "X"}, "from": "received", "to": "flown"}]},
    {"milestones": [{"key": "x", "title": {"pt-BR": "X"}, "from": "received", "to": "sent"}]},
    {"milestones": [{"key": "cases_opened", "title": {"pt-BR": "X", "en-US": "X"}, "from": "received", "to": "sent"}]},
    {"formulas": {}},
])
def test_indicators_binding_naming_what_the_platform_does_not_know_is_refused(block):
    with pytest.raises(BindingInvalid):
        parse_bindings(block, {"protocolo"})


def test_indicators_template_without_the_block_binds_nothing():
    found = parse_bindings(None, {"protocolo"})
    assert (found.deadlines, found.milestones, found.indicators) == ({}, {}, ())


# Periods and units

@pytest.mark.parametrize(("question", "expected"), [
    (Question("today"), (date(2026, 12, 15), date(2026, 12, 15))),
    (Question("7d"), (date(2026, 12, 9), date(2026, 12, 15))),
    (Question("this_month"), (date(2026, 12, 1), date(2026, 12, 15))),
    (Question("last_month"), (date(2026, 11, 1), date(2026, 11, 30))),
    (Question("custom", date(2026, 1, 1), date(2026, 12, 31)), (date(2026, 1, 1), date(2026, 12, 31))),
])
def test_indicators_period_resolves_to_local_days(question, expected):
    assert indicators.resolve_period(question, NOW) == expected


@pytest.mark.parametrize("question", [
    Question("custom"), Question("custom", date(2026, 2, 1), date(2026, 1, 1)),
    Question("custom", date(2025, 1, 1), date(2026, 1, 2)),
])
def test_indicators_period_out_of_order_or_over_a_year_is_refused(question):
    with pytest.raises(ReportRefused) as refused:
        indicators.resolve_period(question, NOW)
    assert refused.value.code == error_codes.REPORT_PERIOD_INVALID


def _facts(*values, cases=None) -> list[Fact]:
    return [Fact(f"f:{i}", 1, None, NOW, value, case_id=(cases or {}).get(i)) for i, value in enumerate(values)]


@pytest.mark.parametrize(("unit", "facts", "expected"), [
    ("count", _facts(None, None), {"count": 2}),
    ("rate", _facts(True, False, True, True), {"count": 4, "met": 3, "rate": 0.75}),
    ("rate", [], {"count": 0, "met": 0, "rate": None}),
    ("hours", _facts(1.0, 2.0, 6.0), {"count": 3, "median": 2.0, "average": 3.0}),
    ("bands", _facts("under_1d", "over_7d", "under_1d"),
     {"count": 3, "bands": {"under_1d": 2, "1_3d": 0, "3_7d": 0, "over_7d": 1}}),
    ("split", _facts(("queue", 2.0), ("queue", 4.0), ("person", 1.0)),
     {"count": 3, "split": {"queue": 3.0, "person": 1.0, "machine": None}}),
    ("per_case", _facts(100, 300, 200, cases={0: 1, 1: 1, 2: 2}),
     {"count": 3, "cases": 2, "per_case": 1.5, "tokens_per_case": 300}),
])
def test_indicators_units_add_their_facts_up(unit, facts, expected):
    assert aggregate(unit, facts) == expected


# The readers, on a few rows

@pytest.fixture
def shop(pg_engine, make_member):
    return Shop(pg_engine, make_member)


postgres = pytest.mark.postgres


@postgres
def test_indicators_each_person_numbers_come_from_the_tasks_they_decided(shop):
    ana, bruno = shop.member("operator", function_key="conflitos"), shop.member("operator", function_key="conflitos")
    run = shop.run()
    shop.task(run, decided_by=ana, decided=NOW - 4 * H, assignee=ana, assigned=NOW - 6 * H, reason="distribution")
    shop.task(run, decided_by=ana, decided=NOW - 2 * H, assignee=ana, assigned=NOW - 8 * H, reason="manager",
              due=NOW - 3 * H, visit=2)
    shop.task(run, node="review_send", role="aprovacao", decided_by=bruno, decided=NOW - H, assignee=bruno,
              assigned=NOW - 2 * H, reason="taken")
    shop.task(run, node="triage", role="controladoria", created=NOW - 42 * 24 * H, decided_by=bruno,
              decided=NOW - 40 * 24 * H, assignee=bruno, assigned=NOW - 41 * 24 * H, reason="taken")  # before the period

    by_member = {row["key"]: row for row in shop.ask("tasks_decided", period="7d", group_by="member")["series"]}
    assert {k: r["value"]["count"] for k, r in by_member.items()} == {f"user:{ana}": 2, f"user:{bruno}": 1}
    assert by_member[f"user:{ana}"]["reasons"] == {"distribution": 1, "manager": 1}
    assert by_member[f"user:{ana}"]["kind"] == "user" and by_member[f"user:{ana}"]["label"]
    assert shop.ask("time_to_decide", period="7d", member=f"user:{ana}")["value"] == {"count": 2, "median": 4.0, "average": 4.0}
    assert shop.ask("tasks_on_time_rate", period="7d", member=f"user:{ana}")["value"]["rate"] == 0.5
    desks = {r["key"]: r["value"]["count"] for r in shop.ask("tasks_decided", period="7d", group_by="desk")["series"]}
    assert desks == {"cadastro": 2, "secretaria": 1}
    assert shop.ask("rework_rate", period="7d")["value"] == {"count": 3, "met": 1, "rate": 0.3333}

    listed = shop.items("tasks_decided", period="7d")
    assert listed["total"] == 3 and listed["revision"] == shop.ask("tasks_decided", period="7d")["revision"]
    assert set(listed["data"][0]) == {"id", "kind", "case_id", "case_code", "project", "carteira", "function", "desk",
                                      "member", "member_name", "at", "value", "reason"}


@postgres
def test_indicators_deadline_met_by_the_bound_verb_by_the_revision_in_force(shop):
    met, late, pending, unbound, revised = (shop.case() for _ in range(5))
    shop.deadline(met, NOW - 24 * H)
    shop.event("sent", NOW - 30 * H, case=met)
    shop.deadline(late, NOW - 24 * H)
    shop.event("sent", NOW - 20 * H, case=late)
    shop.deadline(pending, NOW + 2 * H)
    shop.deadline(unbound, NOW - 24 * H, kind="cliente")
    shop.deadline(revised, NOW - 72 * H, status="superseded", created=NOW - 120 * H)
    shop.deadline(revised, NOW - 24 * H, revision=2, created=NOW - 60 * H)
    shop.event("sent", NOW - 100 * H, case=revised)  # after the chain began, before the revision

    answer = shop.ask("deadline_met_rate", period="this_month")
    assert answer["value"] == {"count": 3, "met": 2, "rate": 0.6667}
    assert {c["code"]: c["count"] for c in answer["coverage"]} == {"deadline_not_yet_due": 1, "deadline_revised": 1}
    assert answer["indicator"]["bound"] is True
    assert shop.ask("deadlines_at_risk")["value"]["count"] == 1
    assert shop.ask("deadlines_missed_open")["value"]["count"] == 0


@postgres
def test_indicators_a_carteira_reader_counts_only_their_carteira(shop):
    reader = shop.member("project_admin", carteira_id=shop.bancos)
    ana = shop.member("operator", function_key="conflitos")
    for carteira in (shop.bancos, shop.varejo):
        shop.task(shop.run(carteira), decided_by=ana, decided=NOW - H, assignee=ana, assigned=NOW - 2 * H, reason="taken")
        shop.case(carteira)
    shop.case(shop.varejo)

    assert shop.ask("tasks_decided", period="7d", member=f"user:{ana}")["value"]["count"] == 2
    assert shop.ask("tasks_decided", reader, period="7d", member=f"user:{ana}")["value"]["count"] == 1
    assert shop.ask("cases_opened", reader, period="7d")["value"]["count"] == 1
    with shop.db() as db, pytest.raises(ReportRefused) as refused:
        compute_indicator(db, shop.principal(reader), "cases_opened", Question(project_id=shop.project + 10_000), NOW)
    assert refused.value.code == error_codes.NOT_FOUND


@postgres
def test_indicators_a_member_reads_only_their_own_numbers(shop):
    ana, bruno = shop.member("operator", function_key="conflitos"), shop.member("operator", function_key="conflitos")
    for person in (ana, bruno):
        shop.task(shop.run(), decided_by=person, decided=NOW - H, assignee=person, assigned=NOW - 2 * H, reason="taken")

    mine = shop.ask("tasks_decided", ana, period="7d")
    assert (mine["member"], mine["value"]["count"]) == (f"user:{ana}", 1)
    for key, question in (("tasks_decided", {"member": f"user:{bruno}"}), ("cases_opened", {}), ("agent_steps", {})):
        with pytest.raises(ReportRefused) as refused:
            shop.ask(key, ana, **question)
        assert refused.value.code == error_codes.ACCESS_DENIED
    with shop.db() as db:
        listed = indicators.indicator_catalogue(db, shop.principal(ana))
    assert listed and all(i["members"] == "people" for i in listed)


@postgres
@pytest.mark.parametrize(("key", "question", "code"), [
    ("deadlines_at_risk", {"group_by": "day"}, error_codes.REPORT_GROUPING_INVALID),
    ("cases_opened", {"group_by": "member"}, error_codes.REPORT_GROUPING_INVALID),
    ("no_such_number", {}, error_codes.REPORT_UNKNOWN_INDICATOR),
])
def test_indicators_question_the_indicator_does_not_answer_is_refused(shop, key, question, code):
    with pytest.raises(ReportRefused) as refused:
        shop.ask(key, **question)
    assert refused.value.code == code


@postgres
def test_indicators_event_readers_count_milestones_completions_reassignments_and_agents(shop):
    ana = shop.member("operator", function_key="conflitos")
    case = shop.case()
    entry = shop.entry(case)
    shop.event("received", NOW - 30 * H, entry=entry, case=case)
    shop.event("decided", NOW - 27 * H, entry=entry, case=case)
    shop.event("decided", NOW - 20 * H, entry=entry, case=case)  # a later decision: the first one counts
    shop.event("completed", NOW - 5 * H, case=case)
    shop.event("completed", NOW - 4 * H, case=case)  # a second run of the same case
    shop.event("completed", NOW - 3 * H, case=case, details={"simulation": True})
    task = shop.task(shop.run())
    audit = shop.add(AuditEvent(tenant_id=shop.tenant, action="task.reassigned", resource_type="flow_task",
                                resource_id=str(task), details={"from": ana}))
    shop.event("reassigned", NOW - 2 * H, case=case, task=task, audit=audit)
    shop.event("stored", NOW - 2 * H, case=case, agent="arquivo")
    shop.event("failed", NOW - H, case=case, agent="controladoria")

    assert shop.ask("time_to_triage", period="7d")["value"] == {"count": 1, "median": 3.0, "average": 3.0}
    assert shop.ask("cases_completed", period="7d")["value"]["count"] == 1
    away = shop.ask("tasks_reassigned_away", period="7d", group_by="member")["series"]
    assert [(r["key"], r["value"]["count"]) for r in away] == [(f"user:{ana}", 1)]
    agents = shop.ask("agent_steps", period="7d", group_by="member")["series"]
    assert [(r["label"], r["kind"]) for r in agents] == [("Arquivista", "agent")]
    assert shop.ask("agent_failures", period="7d")["value"]["count"] == 1


@postgres
def test_indicators_work_readers_split_waits_age_open_load_and_count_alerts_and_calls(shop):
    ana = shop.member("operator", function_key="conflitos")
    run = shop.run(status="done", created_at=NOW - 20 * H, finished_at=NOW - 2 * H)
    shop.task(run, created=NOW - 10 * H, assigned=NOW - 6 * H, assignee=ana, reason="taken", decided=NOW - 4 * H,
              decided_by=ana)
    shop.task(shop.run(), created=NOW - 2 * H)
    shop.task(shop.run(), node="review_send", created=NOW - 100 * H, assignee=ana, assigned=NOW - 90 * H, reason="manager")
    case = shop.case()
    shop.add(Alert(tenant_id=shop.tenant, case_id=case, kind="milestone", subject_key="protocolo", recipient_user_id=ana,
                   send_at=NOW - 5 * H, status="acknowledged", delivered_at=NOW - 5 * H, acknowledged_at=NOW - 4 * H))
    shop.add(Alert(tenant_id=shop.tenant, case_id=case, kind="milestone", subject_key="protocolo", recipient_user_id=ana,
                   send_at=NOW - 5 * H, status="escalated", delivered_at=NOW - 5 * H, escalated_at=NOW - 3 * H))
    for tokens in (100, 300):
        shop.add(ModelCall(tenant_id=shop.tenant, purpose="extract", model="m", outcome="ok", input_tokens=tokens,
                           output_tokens=0, case_id=case, created_at=NOW - H))

    assert shop.ask("wait_by_function", period="7d")["value"]["split"] == {"queue": 4.0, "person": 2.0, "machine": 12.0}
    load = shop.ask("open_load_by_age")["value"]["bands"]
    assert load == {"under_1d": 1, "1_3d": 0, "3_7d": 1, "over_7d": 0}
    assert shop.ask("open_load_by_age", member=f"user:{ana}")["value"]["count"] == 1
    assert shop.ask("escalations", period="7d")["value"]["count"] == 1
    assert shop.ask("alerts_acknowledged_rate", period="7d")["value"]["rate"] == 0.5
    assert shop.ask("ai_calls_per_case", period="7d")["value"] == {"count": 2, "cases": 1, "per_case": 2.0,
                                                                   "tokens_per_case": 400}


@postgres
def test_indicators_api_answers_the_catalogue_a_number_and_its_list(shop, api_client, make_member):
    _, _, outsider_headers = make_member((), tenant_id=shop.tenant)
    shop.case(opened=datetime.now(timezone.utc) - H)  # the API counts at the real time
    catalogue = api_client.get("/api/v1/indicators", headers=shop.admin_headers).json()
    assert catalogue["team"] is True and "time_to_triage" in {i["key"] for i in catalogue["data"]}

    answer = api_client.get("/api/v1/indicators/cases_opened", params={"period": "7d", "group_by": "week"},
                            headers=shop.admin_headers)
    assert answer.status_code == 200 and answer.json()["data"]["value"]["count"] == 1
    listed = api_client.get("/api/v1/indicators/cases_opened/items", params={"period": "7d"}, headers=shop.admin_headers)
    assert listed.json()["total"] == 1 and listed.json()["data"][0]["case_code"].startswith("C-")
    refused = api_client.get("/api/v1/indicators/cases_opened", params={"period": "custom"}, headers=shop.admin_headers)
    assert refused.status_code == 400 and refused.json()["detail"]["code"] == error_codes.REPORT_PERIOD_INVALID
    assert api_client.get("/api/v1/indicators/Bad-Key", headers=shop.admin_headers).status_code == 422
    assert api_client.get("/api/v1/indicators", headers=outsider_headers).status_code == 403  # no role of the work


# Exports (roadmap MR3)

@pytest.mark.parametrize(("cell", "written"), [
    ("=SUM(A1:A2)", "'=SUM(A1:A2)"), ("+1", "'+1"), ("-1", "'-1"), ("@cmd", "'@cmd"), ("\tx", "'\tx"), ("\rx", "'\rx"),
    ("Ana", "Ana"), (-3, -3), (None, None),
])
def test_indicators_export_cell_a_spreadsheet_would_run_is_escaped(cell, written):
    from backend.app.services.report_exports import safe
    assert safe(cell) == written


def test_indicators_export_escapes_in_csv_and_xlsx():
    import io
    from openpyxl import load_workbook
    from backend.app.services.report_exports import Sheet, to_csv, to_xlsx
    sheet = Sheet("list", ["Caso"], [["=HYPERLINK(\"x\")"], ["OF-1"]])
    assert to_csv(sheet).decode("utf-8-sig").splitlines() == ["Caso", "\"'=HYPERLINK(\"\"x\"\")\"", "OF-1"]
    book = load_workbook(io.BytesIO(to_xlsx([sheet])))
    assert [c.value for c in book["list"]["A"]] == ["Caso", "'=HYPERLINK(\"x\")", "OF-1"]


@postgres
def test_indicators_export_api_rows_visibility_trail_and_cap(shop, api_client, monkeypatch):
    from backend.app.services import report_exports
    opened = datetime.now(timezone.utc) - H
    for carteira in (shop.bancos, shop.bancos, shop.varejo):
        shop.case(carteira, opened=opened)
    reader = shop.member("project_admin", carteira_id=shop.bancos)
    headers = {"Authorization": f"Bearer {sessions.create_access_token(reader, shop.tenant, 0)}"}

    listed = api_client.get("/api/v1/indicators/cases_opened/items/export", params={"period": "7d"}, headers=headers)
    assert listed.status_code == 200 and listed.headers["content-type"].startswith("text/csv")
    assert len(listed.content.decode("utf-8-sig").splitlines()) == 1 + 2  # the header and the two of Bancos
    number = api_client.get("/api/v1/indicators/cases_opened/export", params={"period": "7d", "format": "xlsx"},
                            headers=shop.admin_headers)
    assert number.status_code == 200 and number.content[:2] == b"PK"
    with shop.db() as db:
        trail = db.scalars(select(AuditEvent).where(AuditEvent.action == "reports.exported").order_by(AuditEvent.id)).all()
    assert [(t.actor_user_id, t.details["kind"], t.details["rows"]) for t in trail] == [(reader, "items", 2), (shop.admin, "indicator", 1)]
    assert trail[0].details["filters"] == {"period": "7d"} and trail[0].resource_id == "cases_opened"

    monkeypatch.setattr(report_exports, "MAX_ROWS", 1)
    too_large = api_client.get("/api/v1/indicators/cases_opened/items/export", params={"period": "7d"}, headers=shop.admin_headers)
    assert too_large.status_code == 400 and too_large.json()["detail"]["code"] == error_codes.REPORT_EXPORT_TOO_LARGE


@postgres
def test_indicators_team_and_monthly_exports_are_for_the_managers(shop, api_client):
    ana = shop.member("operator", function_key="conflitos")
    shop.task(shop.run(), decided_by=ana, decided=datetime.now(timezone.utc) - H, assignee=ana,
              assigned=datetime.now(timezone.utc) - 2 * H, reason="taken")
    ana_headers = {"Authorization": f"Bearer {sessions.create_access_token(ana, shop.tenant, 0)}"}

    assert api_client.get("/api/v1/indicators/team/export", headers=ana_headers).status_code == 403
    assert api_client.get("/api/v1/indicators/monthly-report", params={"month": "2026-12"}, headers=ana_headers).status_code == 403
    mine = api_client.get("/api/v1/indicators/tasks_decided/export", params={"period": "7d"}, headers=ana_headers)
    assert mine.status_code == 200 and mine.content.decode("utf-8-sig").splitlines()[1].endswith(",1")

    team = api_client.get("/api/v1/indicators/team/export", params={"period": "7d"}, headers=shop.admin_headers)
    lines = team.content.decode("utf-8-sig").splitlines()
    assert team.status_code == 200 and lines[0].startswith("Quem,tasks_decided.count") and len(lines) == 2
    import io
    from openpyxl import load_workbook
    month = api_client.get("/api/v1/indicators/monthly-report", params={"month": "2026-12"}, headers=shop.admin_headers)
    sheets = load_workbook(io.BytesIO(month.content)).sheetnames
    assert month.status_code == 200 and "cases_opened" in sheets and "time_to_triage" in sheets and sheets[-1] == "coverage"
    assert "deadlines_at_risk" not in sheets  # a number of this moment has no month
