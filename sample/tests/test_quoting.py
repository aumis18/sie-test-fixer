from datetime import datetime
from decimal import Decimal

from wharf.quoting import quote_shipment
from wharf.ratecard import base_rate
from wharf.surcharges import fuel_surcharge, length_plus_girth, oversize_surcharge


POSTED = datetime(2026, 3, 10, 10, 0)  # Tuesday, before the desk cutoff, not peak


def test_base_rate_zone_four_thirteen_pounds():
    assert base_rate(4, 13) == Decimal("23.44")


def test_fuel_is_sixteen_and_a_half_percent_of_base():
    assert fuel_surcharge(Decimal("23.44")) == Decimal("3.87")


def test_commercial_quote_without_flats():
    quote = quote_shipment(
        weight_lb=Decimal("2"),
        length_in=Decimal("10"),
        width_in=Decimal("10"),
        height_in=Decimal("13.9"),
        postal_code="45000",
        residential=False,
        posted_at=POSTED,
    )
    # Cube is exact 10 lb, zone 4. head 13.00 + 0.87 * 9 = 20.83.
    assert quote.zone == 4
    assert quote.billable_lb == 10
    assert quote.base_usd == Decimal("20.83")
    assert quote.fuel_usd == Decimal("3.44")
    assert quote.residential_usd == Decimal("0.00")
    assert quote.peak_usd == Decimal("0.00")
    assert quote.oversize_usd == Decimal("0.00")
    assert quote.total_usd == Decimal("24.27")


def test_march_doorstep_adds_only_the_residential_flat():
    quote = quote_shipment(
        weight_lb=Decimal("2"),
        length_in=Decimal("10"),
        width_in=Decimal("10"),
        height_in=Decimal("13.9"),
        postal_code="45000",
        residential=True,
        posted_at=POSTED,
    )
    assert quote.residential_usd == Decimal("1.40")
    assert quote.peak_usd == Decimal("0.00"), (
        "Accessorials on a March tender came out high. The circular adds "
        "a 1.40 doorstep flat for a residence and the same 1.40 flat only "
        "during the published December peak window. March is not that window."
    )
    assert quote.total_usd == Decimal("25.67")


def test_december_peak_window_adds_its_own_flat():
    quote = quote_shipment(
        weight_lb=Decimal("2"),
        length_in=Decimal("10"),
        width_in=Decimal("10"),
        height_in=Decimal("13.9"),
        postal_code="45000",
        residential=False,
        posted_at=datetime(2026, 12, 10, 9, 0),
    )
    assert quote.peak_usd == Decimal("1.40")
    assert quote.total_usd == Decimal("25.67")


def test_oversize_when_length_plus_girth_reaches_130():
    # longest 50, other sides 20 and 20 -> 50 + 2*(20+20) = 130.
    assert length_plus_girth(Decimal("50"), Decimal("20"), Decimal("20")) == Decimal("130")
    assert oversize_surcharge(Decimal("50"), Decimal("20"), Decimal("20")) == Decimal("18.00")


def test_tuesday_morning_zone_one_promises_wednesday():
    quote = quote_shipment(
        weight_lb=Decimal("1"),
        length_in=Decimal("10"),
        width_in=Decimal("10"),
        height_in=Decimal("10"),
        postal_code="02115",
        residential=False,
        posted_at=POSTED,
    )
    assert quote.accepted_on.isoformat() == "2026-03-10"
    assert quote.promise_date.isoformat() == "2026-03-11"


def test_friday_after_cutoff_zone_one_promises_tuesday():
    quote = quote_shipment(
        weight_lb=Decimal("1"),
        length_in=Decimal("10"),
        width_in=Decimal("10"),
        height_in=Decimal("10"),
        postal_code="02115",
        residential=False,
        posted_at=datetime(2026, 3, 13, 17, 30),
    )
    assert quote.accepted_on.isoformat() == "2026-03-16"
    assert quote.promise_date.isoformat() == "2026-03-17", (
        "A Friday tender after the desk closed was given a promise that "
        "ignored the cutoff. Acceptance should roll to Monday and a metro "
        "parcel should then take one further working day."
    )
