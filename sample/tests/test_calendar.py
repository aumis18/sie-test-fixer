from datetime import datetime

from wharf.calendar import acceptance_day, is_business_day


def test_christmas_is_not_a_working_day():
    assert is_business_day(datetime(2026, 12, 25).date()) is False


def test_christmas_morning_tender_waits_until_monday():
    accepted = acceptance_day(datetime(2026, 12, 25, 10, 0))
    assert accepted.isoformat() == "2026-12-28", (
        "A tender on Christmas was accepted that Friday. The desk is closed "
        "on the holiday, so acceptance waits until Monday."
    )


def test_sunday_tender_waits_until_monday():
    accepted = acceptance_day(datetime(2026, 3, 15, 12, 0))
    assert accepted.isoformat() == "2026-03-16"
