"""Counting a term on the office's calendar (roadmap FC5 step 3).

The policy is data: the office's time zone, its holidays (national and local, listed by the installation), the hour
after which something received counts as received on the next business day, and how a term in days is counted when
the document does not say. The rule applied is the usual one for procedural terms: the day of the start is left out,
counting starts on the next business day, and a term that ends on a day without business ends on the next business
day. A term in hours runs from the moment of receipt. Every date computed here is a suggestion a person confirms.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

Unit = Literal["business_days", "calendar_days", "hours"]
END_OF_DAY = time(23, 59)


@dataclass(frozen=True)
class CalendarPolicy:
    timezone: str
    holidays: frozenset[date]
    cutoff: time
    default_day_unit: Unit

    def is_business_day(self, day: date) -> bool:
        return day.weekday() < 5 and day not in self.holidays

    def next_business_day(self, day: date) -> date:
        day += timedelta(days=1)
        while not self.is_business_day(day):
            day += timedelta(days=1)
        return day


@dataclass(frozen=True)
class Term:
    amount: int
    unit: Unit
    #: True when the document did not say how days are counted and the policy's default was taken.
    assumed_unit: bool


def policy_of(deadlines: dict, holidays: list[str]) -> CalendarPolicy:
    hour, minute = (int(part) for part in deadlines["cutoff"].split(":"))
    return CalendarPolicy(deadlines["timezone"], frozenset(date.fromisoformat(d) for d in holidays), time(hour, minute),
                          deadlines["default_day_unit"])


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


def parse_term(text: str, units: dict[str, str], policy: CalendarPolicy) -> Term | None:
    """A term as written (`10 dias`, `10 (dez) dias úteis`, `48 horas`), with the unit names the template gives; the
    longest unit name that follows the number wins. None when the text has no number followed by a known unit."""
    plain = _plain(text)
    names = sorted(((_plain(name), unit) for name, unit in units.items()), key=lambda item: -len(item[0]))
    for match in re.finditer(r"(\d+)\s*(?:\([^)]*\))?\s*", plain):
        rest = plain[match.end():]
        for name, unit in names:
            if rest.startswith(name):
                if unit == "default":
                    return Term(int(match.group(1)), policy.default_day_unit, True)
                return Term(int(match.group(1)), unit, False)  # type: ignore[arg-type]
    return None


def counting_start(received_at: datetime, policy: CalendarPolicy) -> date:
    """The day the receipt counts as made: the same day when it is a business day and before the cutoff, otherwise
    the next business day."""
    local = received_at.astimezone(ZoneInfo(policy.timezone))
    day = local.date()
    if policy.is_business_day(day) and local.time() < policy.cutoff:
        return day
    return policy.next_business_day(day)


def due_at(received_at: datetime, term: Term, policy: CalendarPolicy) -> datetime:
    """When the term ends: the end of its last day in the office's time zone (or the exact hour, for hours)."""
    if term.unit == "hours":
        return received_at + timedelta(hours=term.amount)
    day = counting_start(received_at, policy)
    if term.unit == "business_days":
        for _ in range(term.amount):
            day = policy.next_business_day(day)
    else:
        day += timedelta(days=term.amount)
        if not policy.is_business_day(day):
            day = policy.next_business_day(day)
    return datetime.combine(day, END_OF_DAY, tzinfo=ZoneInfo(policy.timezone))


def business_days_before(moment: datetime, days: int, policy: CalendarPolicy) -> datetime:
    """The end of the business day `days` business days before `moment`'s day."""
    day = moment.astimezone(ZoneInfo(policy.timezone)).date()
    for _ in range(days):
        day -= timedelta(days=1)
        while not policy.is_business_day(day):
            day -= timedelta(days=1)
    return datetime.combine(day, END_OF_DAY, tzinfo=ZoneInfo(policy.timezone))
