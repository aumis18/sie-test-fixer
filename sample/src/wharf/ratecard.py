"""Base transportation charge, before accessorials.

The circular publishes one formula rather than a grid:

    head = 8.00 + 1.25 * zone
    step = 0.55 + 0.08 * zone
    base = head + step * (billable_pounds - 1)

Money is half-up to the cent. Zones are 1..7 and billable pounds are 1..70.
"""

from __future__ import annotations

from decimal import Decimal

from wharf.dimweight import MAX_BILLABLE_LB
from wharf.errors import UnknownZone, WeightOutOfRange
from wharf.money import money


def base_rate(zone: int, billable_lb: int) -> Decimal:
    if zone < 1 or zone > 7:
        raise UnknownZone(str(zone))
    if billable_lb < 1 or billable_lb > MAX_BILLABLE_LB:
        raise WeightOutOfRange(str(billable_lb))
    head = Decimal("8.00") + Decimal("1.25") * zone
    step = Decimal("0.55") + Decimal("0.08") * zone
    raw = head + step * (billable_lb - 1)
    return money(raw)
