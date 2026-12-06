from datetime import datetime

import pytest

from wharf.errors import IllegalTransition
from wharf.tracking import History, Scan, ScanStatus, apply_scan, new_history, replay, require_scan


OPENED = datetime(2026, 3, 10, 9, 0)


def _scan(status: ScanStatus, hour: int) -> Scan:
    return Scan(status, datetime(2026, 3, 10, hour, 0), "DEN")


def test_happy_path_reaches_delivered():
    history = replay(
        [
            _scan(ScanStatus.ACCEPTED, 10),
            _scan(ScanStatus.IN_TRANSIT, 12),
            _scan(ScanStatus.OUT_FOR_DELIVERY, 15),
            _scan(ScanStatus.DELIVERED, 17),
        ],
        opened_at=OPENED,
    )
    assert history.status is ScanStatus.DELIVERED
    assert history.rejected_count == 0


def test_delivery_scan_does_not_reopen_transit():
    history = replay(
        [
            _scan(ScanStatus.ACCEPTED, 10),
            _scan(ScanStatus.IN_TRANSIT, 12),
            _scan(ScanStatus.DELIVERED, 16),
            _scan(ScanStatus.IN_TRANSIT, 18),
        ],
        opened_at=OPENED,
    )
    assert history.status is ScanStatus.DELIVERED, (
        "After the recipient signed, a later hub scan put the parcel back "
        "in transit and reopened the route. Delivery has to stay terminal."
    )
    assert history.rejected_count == 1


def test_require_scan_raises_on_a_skipped_hop():
    history = new_history(OPENED)
    with pytest.raises(IllegalTransition):
        require_scan(history, _scan(ScanStatus.DELIVERED, 11))


def test_apply_scan_records_the_rejection_without_raising():
    history = new_history(OPENED)
    apply_scan(history, _scan(ScanStatus.DELIVERED, 11))
    assert history.status is ScanStatus.CREATED
    assert history.rejected_count == 1
    assert isinstance(history, History)
