"""Trailer cube check. A line fits when the running cube stays under the cap.

Cube is length * width * height in cubic inches. The regional trailer cap
used by the desk is 4_000_000 cubic inches, about a small straight truck.
"""

from __future__ import annotations

from decimal import Decimal

TRAILER_CUBE_IN3 = Decimal("4000000")


def piece_cube(length_in: Decimal, width_in: Decimal, height_in: Decimal) -> Decimal:
    return length_in * width_in * height_in


def trailer_has_room(used_in3: Decimal, length_in: Decimal, width_in: Decimal, height_in: Decimal) -> bool:
    return used_in3 + piece_cube(length_in, width_in, height_in) <= TRAILER_CUBE_IN3
