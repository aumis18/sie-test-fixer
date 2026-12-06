"""Postal-prefix distance bands for the Northline regional tariff.

Prefixes are the first three digits of a US postal code. Both ends of a
band are inclusive: prefix 459 is still the inland plateau, not the high
plains band that starts at 460.
"""

from __future__ import annotations

from wharf.errors import UnknownZone

def bands() -> tuple[tuple[int, int, int], ...]:
    """Closed prefix ranges published in the circular.

    The inland plateau is 450 through 459 inclusive (zone 4). The high
    plains band starts at 460 (zone 5). Zone 1 is the home metro.
    """
    return (
        (0, 99, 1),
        (100, 199, 2),
        (200, 299, 3),
        (300, 449, 4),
        (450, 459, 4),
        (460, 599, 5),
        (600, 799, 6),
        (800, 999, 7),
    )

ZONE_NAMES = {
    1: "metro",
    2: "near region",
    3: "coastal",
    4: "inland plateau",
    5: "high plains",
    6: "mountain",
    7: "pacific",
}


def postal_prefix(postal_code: str) -> int:
    digits = "".join(ch for ch in postal_code if ch.isdigit())
    if len(digits) < 3:
        raise UnknownZone(postal_code)
    return int(digits[:3])


def prefix_in_band(prefix: int, low: int, high: int) -> bool:
    """Return whether prefix sits inside a closed band."""
    return low <= prefix <= high


def assign_zone(postal_code: str) -> int:
    """Map a postal code to a tariff zone.

    The inland plateau band is prefixes 450 through 459 inclusive. A code
    such as 45912 must stay on zone 4.
    """
    prefix = postal_prefix(postal_code)
    for low, high, zone in bands():
        if prefix_in_band(prefix, low, high):
            return zone
    raise UnknownZone(postal_code)


def zone_name(zone: int) -> str:
    try:
        return ZONE_NAMES[zone]
    except KeyError as exc:
        raise UnknownZone(str(zone)) from exc
