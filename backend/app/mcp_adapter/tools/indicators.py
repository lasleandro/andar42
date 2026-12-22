"""The office's numbers (roadmap MR4): the catalogue and one indicator, from the same service as the Indicadores page.

A new indicator, or a milestone a template binds, reaches the assistant here with no change: these tools read the
catalogue. A member who does not see the team asks only for their own numbers (`member: "me"`).
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal
from urllib.parse import urlencode

from pydantic import BaseModel, ConfigDict, Field

from ... import error_codes
from ...config import get_settings
from ...services import indicators
from ..tool_spec import ToolRefusal, ToolSpec, not_found
from .team import member_key

INSTRUCTIONS = ("Start with describe_indicators. Take every number from get_indicator, never by counting a list; "
                "quote its computed_at and coverage notes, and give its link to the page.")
_KEY = r"^[a-z][a-z0-9_]{0,62}$"
_NEXT = {
    error_codes.REPORT_UNKNOWN_INDICATOR: "Use describe_indicators for the keys.",
    error_codes.REPORT_PERIOD_INVALID: "Narrow the period: from a day to a later one, within 12 months.",
    error_codes.REPORT_GROUPING_INVALID: "Use one of the groupings describe_indicators lists for it.",
    error_codes.ACCESS_DENIED: "Ask with member \"me\": you see your own numbers.",
}


def refusal_of(refused: indicators.ReportRefused) -> ToolRefusal:
    """The service's refusal as the assistant's answer."""
    if refused.code == error_codes.NOT_FOUND:
        return not_found("Project")
    status = "denied" if refused.code == error_codes.ACCESS_DENIED else "invalid"
    return ToolRefusal(status, refused.code, "This question cannot be answered as asked.", _NEXT.get(refused.code))


class DescribeIndicators(BaseModel):
    model_config = ConfigDict(extra="forbid")
    locale: Literal["pt-BR", "en-US"] = "pt-BR"


class GetIndicator(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=_KEY)
    period: Literal["today", "7d", "30d", "this_month", "last_month", "custom"] = "30d"
    start: date | None = None
    end: date | None = None
    project_id: int | None = Field(None, ge=1, le=2_147_483_647)
    carteira_id: int | None = Field(None, ge=1, le=2_147_483_647)
    function: str | None = Field(None, pattern=_KEY)
    member: str | None = Field(None, min_length=1, max_length=120,
                               description='"me", or a name or key from list_team')
    group_by: Literal["project", "carteira", "function", "desk", "member", "day", "week"] | None = None
    locale: Literal["pt-BR", "en-US"] = "pt-BR"


def describe_indicators(db, principal, args: DescribeIndicators, now) -> dict[str, Any]:
    found = indicators.indicator_catalogue(db, principal, args.locale)
    return {"items": found, "team": indicators.sees_team(principal), "total": len(found)}


def _link(args: GetIndicator) -> str:
    query = {"period": args.period, "project": args.project_id}
    return f"{get_settings().frontend_url}/indicators?{urlencode({k: v for k, v in query.items() if v is not None})}"


def get_indicator(db, principal, args: GetIndicator, now) -> dict[str, Any]:
    member = member_key(db, principal, args.member)  # anyone but "me" is refused by the service for a member
    question = indicators.Question(args.period, args.start, args.end, args.project_id, args.carteira_id, args.function,
                                   member, args.group_by)
    try:
        answer = indicators.compute_indicator(db, principal, args.key, question, now, args.locale)
    except indicators.ReportRefused as refused:
        raise refusal_of(refused) from None
    return answer | {"link": _link(args), "total": len(answer["series"] or [])}


TOOLS = (
    ToolSpec("describe_indicators", "1",
             "The office's indicators: key, title, definition, unit, the groupings each allows, and whether it is set up.",
             "reports.own", DescribeIndicators, describe_indicators),
    ToolSpec("get_indicator", "1",
             "One indicator over a period, filtered and grouped: its value or series, the dates, when it was computed, "
             "what it left out, and a link to the page.", "reports.own", GetIndicator, get_indicator),
)
