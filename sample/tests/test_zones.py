from datetime import datetime
from decimal import Decimal

import pytest

from wharf.errors import UnknownZone
from wharf.quoting import quote_shipment
from wharf.zones import assign_zone, zone_name


def test_metro_prefix_is_zone_one():
    assert assign_zone("02115") == 1
    assert zone_name(1) == "metro"


def test_inland_boundary_postal_uses_plateau_band():
    """Prefix 459 is the last prefix of the inland plateau, not high plains."""
    zone = assign_zone("45912")
    assert zone == 4, (
        "A parcel addressed to postal 45912 was priced on the high plains "
        "tariff instead of the inland plateau band. The circular keeps "
        "prefixes 450 through 459 on the plateau."
    )


def test_prefix_460_is_high_plains():
    assert assign_zone("46001") == 5


def test_pacific_edge():
    assert assign_zone("99950") == 7


def test_short_postal_is_rejected():
    with pytest.raises(UnknownZone):
        assign_zone("12")


def test_quote_uses_plateau_band_for_boundary_postal():
    quote = quote_shipment(
        weight_lb=Decimal("2"),
        length_in=Decimal("10"),
        width_in=Decimal("10"),
        height_in=Decimal("10"),
        postal_code="45912",
        residential=False,
        posted_at=datetime(2026, 3, 10, 10, 0),
    )
    assert quote.zone == 4
    assert quote.zone_label == "inland plateau"
