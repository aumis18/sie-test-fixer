"""Line-by-line explanation of a quote, for a rater checking a dispute.

The text is what a CI failure often quotes back: band name, cubed weight,
fuel percent, doorstep flat, peak window, and the promise. It does not
decide money; quoting.py does.
"""

from __future__ import annotations

from wharf.quoting import Quote


def explain(quote: Quote) -> list[str]:
    lines = [
        f"Distance band {quote.zone} ({quote.zone_label}).",
        f"Billable weight {quote.billable_lb} lb.",
        f"Base transportation {quote.base_usd:.2f}.",
        f"Fuel percent of the base charge {quote.fuel_usd:.2f}.",
        f"Doorstep flat {quote.residential_usd:.2f}.",
        f"Peak-window flat {quote.peak_usd:.2f}.",
        f"Oversize flat {quote.oversize_usd:.2f}.",
        f"Invoice total {quote.total_usd:.2f}.",
        f"Desk accepted {quote.accepted_on.isoformat()}, promise {quote.promise_date.isoformat()}.",
    ]
    return lines
