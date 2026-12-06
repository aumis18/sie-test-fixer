"""Accessorials added on top of the base transportation charge.

Fuel is a percent of the base charge. Doorstep delivery adds a flat fee.
The peak flat applies only during the published peak window, which for
this circular is 8 December through 14 December. Length plus girth at or
above 130 inches adds the oversize flat. A March tender is not peak.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from wharf.money import ZERO, money

FUEL_RATE = Decimal("0.165")
RESIDENTIAL_FLAT = Decimal("1.40")
PEAK_FLAT = Decimal("1.40")
OVERSIZE_FLAT = Decimal("18.00")
OVERSIZE_GIRTH_IN = Decimal("130")
PEAK_START = date(2026, 12, 8)
PEAK_END = date(2026, 12, 14)


def fuel_surcharge(base: Decimal) -> Decimal:
    """Fuel percent from the monthly circular, applied to the base charge."""
    return money(base * FUEL_RATE)


def residential_surcharge(residential: bool) -> Decimal:
    """Flat fee for a doorstep stop. Commercial docks pay nothing here."""
    if not residential:
        return ZERO
    return RESIDENTIAL_FLAT


def is_peak_window(posted_at: datetime) -> bool:
    day = posted_at.date()
    return PEAK_START <= day <= PEAK_END


def peak_surcharge(posted_at: datetime) -> Decimal:
    """Peak-season flat. Outside the published window this is zero."""
    if is_peak_window(posted_at):
        return PEAK_FLAT
    return ZERO


def length_plus_girth(length_in: Decimal, width_in: Decimal, height_in: Decimal) -> Decimal:
    sides = sorted((length_in, width_in, height_in), reverse=True)
    longest = sides[0]
    return longest + Decimal(2) * (sides[1] + sides[2])


def oversize_surcharge(length_in: Decimal, width_in: Decimal, height_in: Decimal) -> Decimal:
    """Oversize accessorial when length plus girth reaches 130 inches."""
    if length_plus_girth(length_in, width_in, height_in) >= OVERSIZE_GIRTH_IN:
        return OVERSIZE_FLAT
    return ZERO


def accessorial_total(
    *,
    base: Decimal,
    residential: bool,
    posted_at: datetime,
    length_in: Decimal,
    width_in: Decimal,
    height_in: Decimal,
) -> Decimal:
    parts = (
        fuel_surcharge(base),
        residential_surcharge(residential),
        peak_surcharge(posted_at),
        oversize_surcharge(length_in, width_in, height_in),
    )
    return money(sum(parts, ZERO))
