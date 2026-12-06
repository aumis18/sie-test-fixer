"""Process-local shipment store used by the HTTP service."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from wharf.errors import ShipmentNotFound
from wharf.labels import format_tracking
from wharf.quoting import Quote
from wharf.tracking import History, Scan, apply_scan, new_history


@dataclass
class Shipment:
    tracking: str
    postal_code: str
    residential: bool
    quote: Quote
    history: History


@dataclass
class Store:
    _seq: int = 0
    _rows: dict[str, Shipment] = field(default_factory=dict)

    def create(
        self,
        *,
        postal_code: str,
        residential: bool,
        quote: Quote,
        opened_at: datetime,
    ) -> Shipment:
        self._seq += 1
        payload = f"{self._seq:010d}"
        tracking = format_tracking(payload)
        row = Shipment(
            tracking=tracking,
            postal_code=postal_code,
            residential=residential,
            quote=quote,
            history=new_history(opened_at),
        )
        self._rows[tracking] = row
        return row

    def get(self, tracking: str) -> Shipment:
        try:
            return self._rows[tracking]
        except KeyError as exc:
            raise ShipmentNotFound(tracking) from exc

    def scan(self, tracking: str, scan: Scan) -> Shipment:
        row = self.get(tracking)
        apply_scan(row.history, scan)
        return row


def quote_to_dict(quote: Quote) -> dict[str, object]:
    def usd(value: Decimal) -> str:
        return f"{value:.2f}"

    return {
        "zone": quote.zone,
        "zone_label": quote.zone_label,
        "billable_lb": quote.billable_lb,
        "base_usd": usd(quote.base_usd),
        "fuel_usd": usd(quote.fuel_usd),
        "residential_usd": usd(quote.residential_usd),
        "peak_usd": usd(quote.peak_usd),
        "oversize_usd": usd(quote.oversize_usd),
        "total_usd": usd(quote.total_usd),
        "accepted_on": quote.accepted_on.isoformat(),
        "promise_date": quote.promise_date.isoformat(),
    }
