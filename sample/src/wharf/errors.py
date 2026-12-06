"""Domain errors raised by the rating and tracking core."""

from __future__ import annotations


class WharfError(Exception):
    """Base class for errors a caller can show to a dispatcher."""


class UnknownZone(WharfError):
    """The postal code is outside the published band table."""


class WeightOutOfRange(WharfError):
    """Billable weight is below 1 lb or above the parcel tariff."""


class IllegalTransition(WharfError):
    """A scan asked the shipment to leave its current status illegally."""


class BadTrackingNumber(WharfError):
    """The barcode failed the check digit or the carrier prefix."""


class BadAddress(WharfError):
    """The street line is empty after normalization."""


class ShipmentNotFound(WharfError):
    """No shipment with that id exists in this process."""
