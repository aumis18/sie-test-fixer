from decimal import Decimal

import pytest

from wharf.dimweight import billable_weight_lb, dimensional_weight_lb
from wharf.errors import WeightOutOfRange


def test_cubed_weight_rounds_any_fraction_up():
    """18 x 12 x 8 inches is 1728 cubic inches. 1728 / 139 is just over 12."""
    cubed = dimensional_weight_lb(Decimal("18"), Decimal("12"), Decimal("8"))
    assert cubed == 13, (
        "An 18 by 12 by 8 inch carton was billed at 12 lb. The circular "
        "says any fraction of a cubed pound rounds up, so this carton is 13 lb."
    )


def test_billable_weight_is_the_greater_of_scale_and_cube():
    billable = billable_weight_lb(
        Decimal("2"), Decimal("18"), Decimal("12"), Decimal("8")
    )
    assert billable == 13


def test_scale_weight_wins_when_the_carton_is_dense():
    billable = billable_weight_lb(
        Decimal("20"), Decimal("10"), Decimal("10"), Decimal("10")
    )
    assert billable == 20


def test_exact_divisor_does_not_add_a_pound():
    # 10 * 10 * 13.9 = 1390, and 1390 / 139 = 10 exactly.
    assert dimensional_weight_lb(Decimal("10"), Decimal("10"), Decimal("13.9")) == 10


def test_zero_dimension_is_rejected():
    with pytest.raises(WeightOutOfRange):
        dimensional_weight_lb(Decimal("0"), Decimal("10"), Decimal("10"))
