"""Assemble a rated quote and a delivery promise from the circular."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from wharf.calendar import acceptance_day, add_business_days
from wharf.dimweight import billable_weight_lb
from wharf.money import money
from wharf.ratecard import base_rate
from wharf.surcharges import (
    accessorial_total,
    fuel_surcharge,
    oversize_surcharge,
    peak_surcharge,
    residential_surcharge,
)
from wharf.zones import assign_zone, zone_name


def transit_business_days(zone: int) -> int:
    """Zone 1 delivers the next working day; each further zone adds a day."""
    return zone


@dataclass(frozen=True)
class Quote:
    zone: int
    zone_label: str
    billable_lb: int
    base_usd: Decimal
    fuel_usd: Decimal
    residential_usd: Decimal
    peak_usd: Decimal
    oversize_usd: Decimal
    total_usd: Decimal
    accepted_on: date
    promise_date: date


def promise_date(posted_at: datetime, zone: int) -> tuple[date, date]:
    """Return (acceptance day, promise date) for a tender."""
    accepted = acceptance_day(posted_at)
    promised = add_business_days(accepted, transit_business_days(zone))
    return accepted, promised


def quote_shipment(
    *,
    weight_lb: Decimal,
    length_in: Decimal,
    width_in: Decimal,
    height_in: Decimal,
    postal_code: str,
    residential: bool,
    posted_at: datetime,
) -> Quote:
    """Price one parcel and name the day it should arrive."""
    zone = assign_zone(postal_code)
    billable = billable_weight_lb(weight_lb, length_in, width_in, height_in)
    base = base_rate(zone, billable)
    fuel = fuel_surcharge(base)
    doorstep = residential_surcharge(residential)
    peak = peak_surcharge(posted_at)
    bulky = oversize_surcharge(length_in, width_in, height_in)
    total = money(base + fuel + doorstep + peak + bulky)
    # Recompute via the accessorial helper so a drift between the two
    # paths fails a test instead of shipping a quiet mismatch.
    bundled = accessorial_total(
        base=base,
        residential=residential,
        posted_at=posted_at,
        length_in=length_in,
        width_in=width_in,
        height_in=height_in,
    )
    if money(fuel + doorstep + peak + bulky) != bundled:
        raise RuntimeError("accessorial lines do not match the bundled total")
    accepted, promised = promise_date(posted_at, zone)
    return Quote(
        zone=zone,
        zone_label=zone_name(zone),
        billable_lb=billable,
        base_usd=base,
        fuel_usd=fuel,
        residential_usd=doorstep,
        peak_usd=peak,
        oversize_usd=bulky,
        total_usd=total,
        accepted_on=accepted,
        promise_date=promised,
    )
