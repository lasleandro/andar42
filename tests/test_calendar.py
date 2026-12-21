"""Counting a term on the office's calendar (roadmap FC5 step 3), with the border case of the project document:
received on a Friday evening, a local holiday on the Monday after, the term ending around a Monday.

The expected dates follow the policy in `templates/juridico_oficios/template.yaml` (cutoff 18:00, business days
when the document does not say). The office's controladoria gives its own expected result for each case in FC7, and
these cases are replaced by theirs."""

from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from backend.app.services.calendar import (CalendarPolicy, Term, business_days_before, counting_start, due_at,
                                           parse_term)

SP = ZoneInfo("America/Sao_Paulo")
#: Monday 7 December 2026 is a local holiday of the test calendar.
POLICY = CalendarPolicy("America/Sao_Paulo", frozenset({date(2026, 12, 7), date(2026, 12, 25)}), time(18), "business_days")
UNITS = {"dias úteis": "business_days", "dias corridos": "calendar_days", "dias": "default", "horas": "hours"}


@pytest.mark.parametrize("text, term", [
    ("10 dias", Term(10, "business_days", True)),
    ("no prazo de 10 (dez) dias úteis", Term(10, "business_days", False)),
    ("5 DIAS CORRIDOS", Term(5, "calendar_days", False)),
    ("em 48 horas", Term(48, "hours", False)),
    ("Ofício 1234/2026, sem prazo", None),
])
def test_parse_term_reads_the_number_and_unit(text, term):
    assert parse_term(text, UNITS, POLICY) == term


@pytest.mark.parametrize("received, start", [
    (datetime(2026, 12, 4, 17, 59, tzinfo=SP), date(2026, 12, 4)),   # Friday before the cutoff: Friday
    (datetime(2026, 12, 4, 18, 30, tzinfo=SP), date(2026, 12, 8)),   # Friday evening: Monday is a holiday, so Tuesday
    (datetime(2026, 12, 5, 10, 0, tzinfo=SP), date(2026, 12, 8)),    # Saturday: Tuesday
])
def test_counting_start_moves_past_the_cutoff_weekends_and_holidays(received, start):
    assert counting_start(received, POLICY) == start


def test_due_at_border_case_friday_evening_with_a_monday_holiday():
    received = datetime(2026, 12, 4, 18, 30, tzinfo=SP)  # counts from Tuesday 8 December
    assert due_at(received, Term(5, "business_days", False), POLICY) == datetime(2026, 12, 15, 23, 59, tzinfo=SP)
    # 6 calendar days from Tuesday 8 end on Monday 14, a business day
    assert due_at(received, Term(6, "calendar_days", False), POLICY) == datetime(2026, 12, 14, 23, 59, tzinfo=SP)
    # 4 calendar days from Thursday 3 (before the cutoff) end on Monday 7, a holiday, and move to Tuesday 8
    assert due_at(datetime(2026, 12, 3, 9, tzinfo=SP), Term(4, "calendar_days", False), POLICY) == \
        datetime(2026, 12, 8, 23, 59, tzinfo=SP)
    assert due_at(received, Term(48, "hours", False), POLICY) == datetime(2026, 12, 6, 18, 30, tzinfo=SP)


def test_business_days_before_skips_the_holiday():
    protocol = datetime(2026, 12, 9, 23, 59, tzinfo=SP)  # Wednesday
    assert business_days_before(protocol, 2, POLICY) == datetime(2026, 12, 4, 23, 59, tzinfo=SP)  # Tue 8, then Fri 4
