"""Cash-on-delivery fee. A COD tender adds a flat collection charge.

The fee does not depend on the amount collected. The amount itself is
recorded so the manifest can list it, but it is not added to the
transportation total.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from wharf.money import ZERO, money

COD_FEE = Decimal("8.00")


@dataclass(frozen=True)
class CodLine:
    collect_usd: Decimal
    fee_usd: Decimal


def cod_line(collect_usd: Decimal | None) -> CodLine:
    if collect_usd is None:
        return CodLine(ZERO, ZERO)
    if collect_usd <= 0:
        raise ValueError("COD collect amount must be positive")
    return CodLine(money(collect_usd), COD_FEE)
