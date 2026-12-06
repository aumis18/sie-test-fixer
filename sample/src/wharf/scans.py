"""Parse one row from a hub scan export.

The export is comma-separated, no quotes:

    NL12345678905,2026-03-13T15:04:00,in_transit,DEN
"""

from __future__ import annotations

from datetime import datetime

from wharf.errors import BadTrackingNumber
from wharf.labels import parse_tracking
from wharf.tracking import Scan, ScanStatus


def parse_scan_row(line: str) -> tuple[str, Scan]:
    parts = [part.strip() for part in line.split(",")]
    if len(parts) != 4:
        raise ValueError(f"scan row needs 4 fields, got {len(parts)}")
    number, stamp, status_name, site = parts
    try:
        payload = parse_tracking(number)
    except BadTrackingNumber:
        raise
    try:
        status = ScanStatus(status_name.lower())
    except ValueError as exc:
        raise ValueError(f"unknown scan status {status_name}") from exc
    when = datetime.fromisoformat(stamp)
    return payload, Scan(status=status, at=when, site=site)
