from datetime import date
from decimal import Decimal

import pytest

from wharf.address import normalize_address
from wharf.capacity import trailer_has_room
from wharf.claims import claim_accepted, claim_deadline
from wharf.cod import cod_line
from wharf.errors import BadAddress
from wharf.insurance import declared_value_fee
from wharf.manifest import Manifest, ManifestLine


def test_street_suffix_and_unit_are_split():
    parsed = normalize_address("123 main st apt 4b", postal_code="45912")
    assert parsed.street == "123 MAIN STREET", (
        "Unit 4B was left on the street line and ST was not expanded, so "
        "the row missed the delivery file."
    )
    assert parsed.unit == "4B"
    assert parsed.postal_code == "45912"


def test_empty_address_is_rejected():
    with pytest.raises(BadAddress):
        normalize_address("   ")


def test_claim_window_includes_day_10_and_not_day_11():
    delivered = date(2026, 3, 1)
    assert claim_deadline(delivered).isoformat() == "2026-03-11"
    assert claim_accepted(delivered, date(2026, 3, 11)) is True
    assert claim_accepted(delivered, date(2026, 3, 12)) is False, (
        "A damage report filed 11 days after delivery was accepted. The "
        "circular closes the window at the end of day 10."
    )


def test_manifest_header_matches_the_lines():
    manifest = Manifest(
        "T-18",
        (
            ManifestLine("NL00000000018", Decimal("10.00")),
            ManifestLine("NL00000000026", Decimal("5.50")),
        ),
    )
    assert manifest.header_total == Decimal("15.50")
    assert manifest.balanced(Decimal("15.50"))
    assert manifest.balanced(Decimal("15.49")) is False


def test_declared_value_fee_steps():
    assert declared_value_fee(Decimal("100")) == Decimal("0.00")
    assert declared_value_fee(Decimal("100.01")) == Decimal("0.90")
    assert declared_value_fee(Decimal("250")) == Decimal("1.80")


def test_cod_fee_is_flat():
    line = cod_line(Decimal("40"))
    assert line.collect_usd == Decimal("40.00")
    assert line.fee_usd == Decimal("8.00")
    assert cod_line(None).fee_usd == Decimal("0.00")


def test_trailer_cube_cap():
    assert trailer_has_room(Decimal("3999000"), Decimal("10"), Decimal("10"), Decimal("10"))
    assert trailer_has_room(Decimal("3999000"), Decimal("50"), Decimal("50"), Decimal("50")) is False
