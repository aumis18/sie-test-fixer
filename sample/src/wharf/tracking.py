"""Shipment status machine.

Delivery is terminal. A later hub scan must be rejected and must not put
the parcel back on a truck. Rejected scans stay in the history so a
dispatcher can see them, but they do not change the status.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from wharf.errors import IllegalTransition


class ScanStatus(str, Enum):
    CREATED = "created"
    ACCEPTED = "accepted"
    IN_TRANSIT = "in_transit"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    EXCEPTION = "exception"
    RETURNED = "returned"


def allowed_hops() -> dict[ScanStatus, frozenset[ScanStatus]]:
    """Legal next statuses. Delivery has an empty set: it is terminal."""
    return {
        ScanStatus.CREATED: frozenset({ScanStatus.ACCEPTED}),
        ScanStatus.ACCEPTED: frozenset({ScanStatus.IN_TRANSIT, ScanStatus.EXCEPTION}),
        ScanStatus.IN_TRANSIT: frozenset(
            {ScanStatus.OUT_FOR_DELIVERY, ScanStatus.EXCEPTION, ScanStatus.DELIVERED}
        ),
        ScanStatus.OUT_FOR_DELIVERY: frozenset({ScanStatus.DELIVERED, ScanStatus.EXCEPTION}),
        ScanStatus.DELIVERED: frozenset(),
        ScanStatus.EXCEPTION: frozenset({ScanStatus.IN_TRANSIT, ScanStatus.RETURNED}),
        ScanStatus.RETURNED: frozenset(),
    }


@dataclass(frozen=True)
class Scan:
    status: ScanStatus
    at: datetime
    site: str


@dataclass
class History:
    status: ScanStatus
    events: list[Scan] = field(default_factory=list)
    rejected: list[Scan] = field(default_factory=list)

    @property
    def rejected_count(self) -> int:
        return len(self.rejected)


def apply_scan(history: History, scan: Scan) -> History:
    """Accept a legal scan or record a rejection. Never raises for a bad hop.

    Callers that want the exception, such as a strict ingest worker, use
    `require_scan` instead.
    """
    allowed = allowed_hops()[history.status]
    if scan.status not in allowed:
        history.rejected.append(scan)
        return history
    history.status = scan.status
    history.events.append(scan)
    return history


def require_scan(history: History, scan: Scan) -> History:
    allowed = allowed_hops()[history.status]
    if scan.status not in allowed:
        raise IllegalTransition(f"{history.status.value} -> {scan.status.value}")
    return apply_scan(history, scan)


def new_history(created_at: datetime, site: str = "origin") -> History:
    created = Scan(ScanStatus.CREATED, created_at, site)
    return History(status=ScanStatus.CREATED, events=[created])


def replay(scans: list[Scan], *, opened_at: datetime, site: str = "origin") -> History:
    """Fold a scan list onto a new shipment. Illegal hops are rejected."""
    history = new_history(opened_at, site)
    for scan in scans:
        apply_scan(history, scan)
    return history
