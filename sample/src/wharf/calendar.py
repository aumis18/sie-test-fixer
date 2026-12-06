"""Business-day calendar for promise dates. Holidays are observed days off."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

# Observed holidays for the 2026 operating year. Christmas is Friday 25 Dec.
HOLIDAYS_2026: frozenset[date] = frozenset(
    {
        date(2026, 1, 1),
        date(2026, 5, 25),  # Memorial Day
        date(2026, 7, 3),  # Independence Day observed
        date(2026, 9, 7),  # Labor Day
        date(2026, 11, 26),  # Thanksgiving
        date(2026, 12, 25),
    }
)

DESK_CUTOFF = time(17, 0)


def is_holiday(day: date, holidays: frozenset[date] = HOLIDAYS_2026) -> bool:
    return day in holidays


def is_business_day(day: date, holidays: frozenset[date] = HOLIDAYS_2026) -> bool:
    """Saturday, Sunday, and listed holidays are not working days."""
    return day.weekday() < 5 and not is_holiday(day, holidays)


def next_business_day(day: date, holidays: frozenset[date] = HOLIDAYS_2026) -> date:
    cursor = day + timedelta(days=1)
    while not is_business_day(cursor, holidays):
        cursor += timedelta(days=1)
    return cursor


def add_business_days(day: date, count: int, holidays: frozenset[date] = HOLIDAYS_2026) -> date:
    """Move forward `count` working days. count=0 returns a working day on or after `day`."""
    if count < 0:
        raise ValueError("count must be >= 0")
    cursor = day
    if not is_business_day(cursor, holidays):
        cursor = next_business_day(cursor - timedelta(days=1), holidays)
    for _ in range(count):
        cursor = next_business_day(cursor, holidays)
    return cursor


def acceptance_day(posted_at: datetime, holidays: frozenset[date] = HOLIDAYS_2026) -> date:
    """The working day the desk accepts the tender.

    A tender before 17:00 on a working day is accepted that day. Anything
    later, or a tender on a closed day, waits for the next working day.
    """
    posted_day = posted_at.date()
    if is_business_day(posted_day, holidays) and posted_at.time() < DESK_CUTOFF:
        return posted_day
    if is_business_day(posted_day, holidays):
        return next_business_day(posted_day, holidays)
    return next_business_day(posted_day - timedelta(days=1), holidays)
