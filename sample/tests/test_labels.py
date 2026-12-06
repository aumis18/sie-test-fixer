import pytest

from wharf.errors import BadTrackingNumber
from wharf.labels import check_digit, format_tracking, parse_tracking


def test_label_check_digit_matches_circular():
    # 1*1 + 2*2 + ... + 9*9 + 0*10 = 285, and 285 % 10 = 5.
    assert check_digit("1234567890") == "5", (
        "The printed barcode check digit does not match the circular. "
        "Payload 1234567890 must end in 5 or the tunnel rejects the label."
    )


def test_format_and_parse_round_trip():
    number = format_tracking("1234567890")
    assert number == "NL12345678905"
    assert parse_tracking(number) == "1234567890"


def test_bad_check_digit_is_rejected():
    with pytest.raises(BadTrackingNumber):
        parse_tracking("NL12345678900")


def test_missing_prefix_is_rejected():
    with pytest.raises(BadTrackingNumber):
        parse_tracking("12345678905")
