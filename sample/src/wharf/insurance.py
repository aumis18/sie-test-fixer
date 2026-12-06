"""Declared-value coverage. The first $100 of value is included.

Each additional $100, or part of $100, costs 0.90. A declared value at or
below 100 costs nothing extra. Value must be positive when the shipper
asks for the line.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_CEILING

from wharf.money import ZERO, money

INCLUDED = Decimal("100")
STEP = Decimal("100")
STEP_PRICE = Decimal("0.90")


def declared_value_fee(declared_usd: Decimal) -> Decimal:
    if declared_usd < 0:
        raise ValueError("declared value cannot be negative")
    if declared_usd <= INCLUDED:
        return ZERO
    extra = declared_usd - INCLUDED
    steps = (extra / STEP).to_integral_value(rounding=ROUND_CEILING)
    return money(STEP_PRICE * steps)
