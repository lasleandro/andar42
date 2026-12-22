"""The assistant's tools (roadmap MR4 step 3): the contract every spec in the registry keeps, and the pipeline every call
goes through (who may call what, the envelope of a refusal, one row in the trail per call). The way a real client signs
in and reaches `/mcp/` is `test_mcp.py`'s."""

from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from backend.app import error_codes
from backend.app.mcp_adapter import pipeline
from backend.app.mcp_adapter.tool_registry import SPECS
from backend.app.models import AuditEvent
from backend.app.services.role_catalog import ACCESS_ACTIONS
from report_shop import Shop

postgres = pytest.mark.postgres
CLIENT = "claude-ai"
ACTIONS = {action.key for action in ACCESS_ACTIONS}
SPEC_LIST = list(SPECS.values())


# The contract of every spec

@pytest.mark.parametrize("spec", SPEC_LIST, ids=lambda s: s.name)
def test_mcp_tools_every_spec_names_an_action_and_reads_only(spec):
    assert spec.action in ACTIONS
    assert spec.read_only
    assert len(spec.description) >= 20 and spec.version


@pytest.mark.parametrize("spec", SPEC_LIST, ids=lambda s: s.name)
def test_mcp_tools_every_model_forbids_extra_and_bounds_every_field(spec):
    """No argument names a tenant or a person's id (both come from the token), and every value is bounded."""
    assert spec.model.model_config.get("extra") == "forbid"
    schema = spec.model.model_json_schema()
    for name, field in schema.get("properties", {}).items():
        assert not name.startswith(("tenant", "user")), name
        kinds = field.get("anyOf", [field])
        for kind in kinds:
            if kind.get("type") == "string":
                assert {"enum", "pattern", "maxLength", "format", "const"} & set(kind), name
            if kind.get("type") == "integer":
                assert "maximum" in kind, name
    if "limit" in schema.get("properties", {}):
        assert schema["properties"]["limit"]["maximum"] <= 50
        assert "cursor" in schema["properties"]


# The pipeline

@pytest.fixture
def shop(pg_engine, make_member):
    return Shop(pg_engine, make_member)


def _call(shop: Shop, user: int, name: str, arguments: dict | None = None):
    return pipeline.call(shop.sessions, shop.tenant, user, CLIENT, name, arguments or {})


def _trail(shop: Shop) -> list[AuditEvent]:
    with shop.db() as db:
        return list(db.scalars(select(AuditEvent).where(AuditEvent.action.like("mcp.%")).order_by(AuditEvent.id)))


@pytest.fixture(autouse=True)
def _fresh_buckets():
    pipeline._BUCKETS.clear()
    yield
    pipeline._BUCKETS.clear()


@postgres
def test_mcp_tools_an_operator_gets_their_tools_and_a_manager_the_office_ones(shop):
    operator = shop.member("operator", function_key="conflitos")
    manager = shop.member("project_admin")

    mine = {spec.name for spec in pipeline.listed(shop.sessions, shop.tenant, operator, CLIENT)}
    office = {spec.name for spec in pipeline.listed(shop.sessions, shop.tenant, manager, CLIENT)}
    assert {"list_my_tasks", "describe_indicators", "get_indicator"} <= mine
    assert not {"list_team", "list_cases", "list_office_work", "query_events"} & mine
    assert {"list_team", "list_cases", "list_office_work", "query_events"} <= office


@postgres
def test_mcp_tools_a_tool_outside_the_roles_answers_unknown_and_is_recorded(shop):
    operator = shop.member("operator", function_key="conflitos")

    assert _call(shop, operator, "list_cases") is None
    assert _call(shop, operator, "no_such_tool") is None
    assert [(e.action, e.resource_id, e.client_id) for e in _trail(shop)] == [
        ("mcp.tool_refused", "list_cases", CLIENT), ("mcp.tool_refused", "no_such_tool", CLIENT)]


@postgres
def test_mcp_tools_a_case_outside_the_managers_carteira_is_not_listed(shop):
    manager = shop.member("project_admin", carteira_id=shop.varejo)
    opened = datetime.now(timezone.utc) - timedelta(days=2)
    shop.case(shop.bancos, opened=opened)
    shop.case(shop.varejo, opened=opened)

    outcome = _call(shop, manager, "list_cases")
    assert outcome.status == "ok"
    assert outcome.payload["total"] == 1 and outcome.payload["items"][0]["age_days"] == 2
    [event] = _trail(shop)
    assert (event.action, event.details["status"], event.details["result_count"]) == ("mcp.tool_called", "ok", 1)
    assert len(event.details["args_sha256"]) == 64 and event.details["truncated"] is False


@postgres
def test_mcp_tools_an_operator_reads_their_own_numbers_and_not_anothers(shop):
    ana = shop.member("operator", function_key="conflitos")
    bruno = shop.member("operator", function_key="conflitos")

    mine = _call(shop, ana, "get_indicator", {"key": "tasks_decided", "member": "me", "period": "7d"})
    assert mine.status == "ok" and mine.payload["member"] == f"user:{ana}" and "/indicators?" in mine.payload["link"]
    theirs = _call(shop, ana, "get_indicator", {"key": "tasks_decided", "member": f"user:{bruno}"})
    assert (theirs.status, theirs.payload["reason_code"]) == ("denied", error_codes.ACCESS_DENIED)
    unknown = _call(shop, ana, "get_indicator", {"key": "no_such_indicator"})
    assert (unknown.status, unknown.payload["reason_code"]) == ("invalid", error_codes.REPORT_UNKNOWN_INDICATOR)
    assert "describe_indicators" in unknown.payload["next_step"]


@postgres
def test_mcp_tools_an_unknown_argument_is_invalid_and_recorded(shop):
    manager = shop.member("project_admin")

    outcome = _call(shop, manager, "list_cases", {"tenant_id": 1})
    assert (outcome.status, outcome.payload["reason_code"]) == ("invalid", error_codes.VALIDATION_FAILED)
    assert "tenant_id" in outcome.payload["message"]
    [event] = _trail(shop)
    assert (event.details["status"], event.details["reason_code"], event.details["result_count"]) == (
        "invalid", error_codes.VALIDATION_FAILED, None)


@postgres
def test_mcp_tools_a_failing_handler_answers_a_generic_error(shop, monkeypatch):
    manager = shop.member("project_admin")

    def boom(*_):
        raise RuntimeError("internal detail")

    monkeypatch.setitem(SPECS, "list_cases", dataclasses.replace(SPECS["list_cases"], handler=boom))
    outcome = _call(shop, manager, "list_cases")
    assert outcome.payload["reason_code"] == error_codes.INTERNAL_ERROR
    assert "internal detail" not in str(outcome.payload)
    assert _trail(shop)[0].details["status"] == "invalid"


@postgres
def test_mcp_tools_too_many_calls_are_denied(shop, monkeypatch):
    manager = shop.member("project_admin")
    monkeypatch.setattr(pipeline, "get_settings", lambda: type("S", (), {"mcp_calls_per_minute": 1})())

    assert _call(shop, manager, "list_team").status == "ok"
    second = _call(shop, manager, "list_team")
    assert (second.status, second.payload["reason_code"]) == ("denied", error_codes.RATE_LIMITED)
    assert len(_trail(shop)) == 2


# The manager's five questions (roadmap MR4 step 7): the calls an assistant makes for them answer what the page does

def _yesterday() -> dict:
    day = (datetime.now(timezone.utc) - timedelta(days=1)).astimezone(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    return {"period": "custom", "start": day, "end": day}


@postgres
def test_mcp_tools_the_managers_questions_answer_what_the_page_does(shop, api_client):
    now, hour = datetime.now(timezone.utc), timedelta(hours=1)
    ana = shop.member("operator", function_key="conflitos")
    run = shop.run(entry=shop.entry(case=shop.case(opened=now - 30 * hour), received=now - 30 * hour))
    shop.task(run, created=now - 6 * hour, assignee=ana, assigned=now - 5 * hour, reason="taken", decided_by=ana,
              decided=now - timedelta(minutes=1), due=now + 20 * hour)
    shop.task(run, node="triage", role="controladoria", created=now - 28 * hour, decided_by=shop.admin,
              decided=now - 24 * hour, visit=2)
    shop.task(run, node="review_send", role="aprovacao", created=now - 3 * hour, visit=3)  # open, waiting
    shop.deadline(shop.case(opened=now - 4 * hour), now + 2 * hour)
    questions = [  # what each question asks, as `get_indicator` arguments
        {"key": "deadlines_at_risk", "period": "today"},  # "quantos ofícios vencem hoje e com quem estão?"
        {"key": "deadline_met_rate", "period": "custom", "start": "2026-11-01", "end": "2026-11-30",
         "group_by": "function"},  # "qual a taxa de prazos cumpridos em novembro por departamento?": refused, as on
        # the page, since a deadline is a case's and not a function's; the assistant offers it by carteira
        {"key": "deadline_met_rate", "period": "custom", "start": "2026-11-01", "end": "2026-11-30", "group_by": "carteira"},
        {"key": "wait_by_function", "period": "30d", "group_by": "function"},  # "onde os casos mais esperam?"
        {"key": "tasks_decided", "function": "controladoria", **_yesterday()},  # "o que a Controladoria decidiu ontem?"
        {"key": "tasks_decided", "member": f"user:{ana}", "period": "this_month"},  # "quantas tarefas a Ana decidiu
        {"key": "tasks_on_time_rate", "member": f"user:{ana}", "period": "this_month"},  # este mês, e quantas no prazo?"
    ]

    for question in questions:
        tool = _call(shop, shop.admin, "get_indicator", question)
        key, filters = question["key"], {k: v for k, v in question.items() if k != "key"}
        answer = api_client.get(f"/api/v1/indicators/{key}", params=filters, headers=shop.admin_headers)
        if answer.status_code != 200:
            assert (tool.status, tool.payload["reason_code"]) == ("invalid", answer.json()["detail"]["code"]), question
            continue
        page = answer.json()["data"]
        assert tool.status == "ok", question
        for field in ("value", "series", "coverage", "revision", "member", "period"):
            assert tool.payload[field] == page[field], (question, field)
    work = _call(shop, shop.admin, "list_office_work", {"risk": "soon"})  # "... e com quem estão?"
    assert work.status == "ok"

    calls = [e for e in _trail(shop) if e.action == "mcp.tool_called"]
    assert len(calls) == len(questions) + 1 and {e.client_id for e in calls} == {CLIENT}
    assert _call(shop, shop.admin, "get_indicator", questions[-2]).payload["value"]["count"] == 1  # Ana's decision
