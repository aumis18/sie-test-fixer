"""Trailer manifest totals. The header must equal the sum of the lines."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from wharf.money import ZERO, money


@dataclass(frozen=True)
class ManifestLine:
    tracking: str
    charge: Decimal


@dataclass(frozen=True)
class Manifest:
    trailer: str
    lines: tuple[ManifestLine, ...]

    @property
    def header_total(self) -> Decimal:
        return money(sum((line.charge for line in self.lines), ZERO))

    def balanced(self, claimed_total: Decimal) -> bool:
        return money(claimed_total) == self.header_total
