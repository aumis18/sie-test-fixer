"""Damage-claim window. The circular closes claims after day 10.

A report filed on the delivery date is day 0. Day 10 is still inside the
window. Day 11 is not.
"""

from __future__ import annotations

from datetime import date, timedelta

CLAIM_WINDOW_DAYS = 10


def claim_deadline(delivered_on: date) -> date:
    return delivered_on + timedelta(days=CLAIM_WINDOW_DAYS)


def claim_accepted(delivered_on: date, filed_on: date) -> bool:
    if filed_on < delivered_on:
        return False
    return filed_on <= claim_deadline(delivered_on)
