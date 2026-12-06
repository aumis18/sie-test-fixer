"""Dimensional weight. The tariff rounds any fraction up to the next pound."""

from __future__ import annotations

from decimal import Decimal, ROUND_CEILING

from wharf.errors import WeightOutOfRange

# Cubic inches per billable pound, from the regional parcel circular.
DIM_DIVISOR = Decimal("139")
MAX_BILLABLE_LB = 70


def _ceil_pounds(raw: Decimal) -> int:
    """Round a fractional pound up. 12.01 lb bills as 13, 12.00 stays 12."""
    whole = raw.to_integral_value(rounding=ROUND_CEILING)
    return int(whole)


def dimensional_weight_lb(length_in: Decimal, width_in: Decimal, height_in: Decimal) -> int:
    """Cubed weight from the three outer dimensions, in whole pounds."""
    if min(length_in, width_in, height_in) <= 0:
        raise WeightOutOfRange("dimensions must be positive")
    cubic = length_in * width_in * height_in
    return _ceil_pounds(cubic / DIM_DIVISOR)


def scale_weight_lb(weight_lb: Decimal) -> int:
    if weight_lb <= 0:
        raise WeightOutOfRange(str(weight_lb))
    return _ceil_pounds(weight_lb)


def billable_weight_lb(
    weight_lb: Decimal,
    length_in: Decimal,
    width_in: Decimal,
    height_in: Decimal,
) -> int:
    """The greater of scale weight and cubed weight, in whole pounds."""
    billable = max(
        scale_weight_lb(weight_lb),
        dimensional_weight_lb(length_in, width_in, height_in),
    )
    if billable > MAX_BILLABLE_LB:
        raise WeightOutOfRange(str(billable))
    return billable
