"""Tracking numbers. Prefix NL, ten payload digits, one check digit.

The check digit is the sum of digit * (position + 1), starting at 1 for
the leftmost payload digit, modulo 10. The circular's worked example is
payload 1234567890, check digit 5.
"""

from __future__ import annotations

from wharf.errors import BadTrackingNumber

PREFIX = "NL"
PAYLOAD_LEN = 10


def check_digit(payload: str) -> str:
    """Carrier check digit for the printed barcode. The sort tunnel rejects a mismatch."""
    if len(payload) != PAYLOAD_LEN or not payload.isdigit():
        raise BadTrackingNumber(payload)
    total = sum(int(digit) * (index + 1) for index, digit in enumerate(payload))
    return str(total % 10)


def format_tracking(payload: str) -> str:
    return f"{PREFIX}{payload}{check_digit(payload)}"


def parse_tracking(number: str) -> str:
    """Return the payload if the prefix and check digit match."""
    compact = number.strip().upper().replace(" ", "")
    if not compact.startswith(PREFIX) or len(compact) != 2 + PAYLOAD_LEN + 1:
        raise BadTrackingNumber(number)
    payload = compact[2:12]
    digit = compact[12]
    if digit != check_digit(payload):
        raise BadTrackingNumber(number)
    return payload
