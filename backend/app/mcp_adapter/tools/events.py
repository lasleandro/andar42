"""What happened in the office (roadmap MR4): the Eventos feed's rows, in its words and with its visibility."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ...models.events import VERBS
from ...services import event_feed
from ...services.projection import visible_projects
from ..tool_spec import ToolSpec, not_found
from .team import member_key

INSTRUCTIONS = "query_events answers what happened, at most 20 events, newest first, in the office's words."
MAX_EVENTS = 20
_KEY = r"^[a-z][a-z0-9_]{0,62}$"
_PERIODS = {"today": timedelta(days=1), "7d": timedelta(days=7), "30d": timedelta(days=30)}


class QueryEvents(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verb: Literal[VERBS] | None = None  # type: ignore[valid-type]
    function: str | None = Field(None, pattern=_KEY)
    member: str | None = Field(None, min_length=1, max_length=120, description="a name or key from list_team")
    actor_kind: Literal["member", "agent"] | None = None
    period: Literal["today", "7d", "30d"] = "7d"
    project_id: int | None = Field(None, ge=1, le=2_147_483_647)
    locale: Literal["pt-BR", "en-US"] = "pt-BR"


def event_row(row: dict[str, Any]) -> dict[str, Any]:
    """An event in an allowlist of fields."""
    return {"at": row["at"], "verb": row["verb"], "phrase": row["phrase"], "term": row["term"], "outcome": row["outcome"],
            # An outside sender's name is the e-mail of who wrote to the office: left out.
            "actor": {"kind": row["actor"]["kind"],
                      "name": None if row["actor"]["kind"] == "external" else row["actor"].get("name")},
            "case": row["case"]["code"] if row["case"] else None, "task": row["task_title"],
            "desk": row["desk"]["title"] if row["desk"] else None, "to": row["to"]["label"] if row["to"] else None}


def query_events(db, principal, args: QueryEvents, now: datetime) -> dict[str, Any]:
    projects = list(db.scalars(visible_projects(principal)))
    if args.project_id is not None:
        projects = [p for p in projects if p.id == args.project_id]
        if not projects:
            raise not_found("Project")
    member = member_key(db, principal, args.member)
    filters = event_feed.Filters(
        verb=args.verb, role=args.function, since=now - _PERIODS[args.period],
        member=int(member.split(":", 1)[1]) if member and member.startswith("user:") else None,
        agent=member.split(":", 1)[1] if member and member.startswith("agent:") else None)
    rows: list[dict[str, Any]] = []
    for project in projects:
        page, _ = event_feed.feed(db, principal, project, filters, limit=event_feed.MAX_PAGE, locale=args.locale)
        rows += [r for r in page if args.actor_kind is None or r["actor"]["kind"] == args.actor_kind]
    rows.sort(key=lambda r: r["at"], reverse=True)
    return {"items": [event_row(r) for r in rows[:MAX_EVENTS]], "total": len(rows[:MAX_EVENTS]),
            "truncated": len(rows) > MAX_EVENTS, "next_cursor": None}


TOOLS = (
    ToolSpec("query_events", "1", "What happened in the office, newest first: at most 20 events, filtered by verb, "
             "function, member, kind of actor and a recent period.", "reports.view", QueryEvents, query_events),
)
