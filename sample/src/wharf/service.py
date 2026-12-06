"""HTTP front door for quotes, shipments, and scans.

Run from the sample tree:

    uvicorn wharf.service:app --app-dir src --host 127.0.0.1 --port 8766
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from wharf import __version__
from wharf.errors import BadTrackingNumber, IllegalTransition, ShipmentNotFound, UnknownZone, WeightOutOfRange, WharfError
from wharf.quoting import quote_shipment
from wharf.store import Store, quote_to_dict
from wharf.tracking import Scan, ScanStatus

app = FastAPI(title="Wharf", version=__version__)
app.state.store = Store()


class QuoteIn(BaseModel):
    weight_lb: Decimal = Field(gt=0)
    length_in: Decimal = Field(gt=0)
    width_in: Decimal = Field(gt=0)
    height_in: Decimal = Field(gt=0)
    postal_code: str
    residential: bool = False
    posted_at: datetime


class ShipmentIn(QuoteIn):
    pass


class ScanIn(BaseModel):
    status: str
    at: datetime
    site: str


def _quote(body: QuoteIn):
    try:
        return quote_shipment(
            weight_lb=body.weight_lb,
            length_in=body.length_in,
            width_in=body.width_in,
            height_in=body.height_in,
            postal_code=body.postal_code,
            residential=body.residential,
            posted_at=body.posted_at,
        )
    except (UnknownZone, WeightOutOfRange, WharfError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "wharf", "version": __version__}


@app.post("/v1/quotes")
def create_quote(body: QuoteIn) -> dict[str, object]:
    return quote_to_dict(_quote(body))


@app.post("/v1/shipments", status_code=201)
def create_shipment(body: ShipmentIn) -> dict[str, object]:
    quote = _quote(body)
    row = app.state.store.create(
        postal_code=body.postal_code,
        residential=body.residential,
        quote=quote,
        opened_at=body.posted_at,
    )
    return {"tracking": row.tracking, "quote": quote_to_dict(quote), "status": row.history.status.value}


@app.get("/v1/shipments/{tracking}")
def read_shipment(tracking: str) -> dict[str, object]:
    try:
        row = app.state.store.get(tracking)
    except ShipmentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "tracking": row.tracking,
        "status": row.history.status.value,
        "rejected": row.history.rejected_count,
        "quote": quote_to_dict(row.quote),
    }


@app.post("/v1/shipments/{tracking}/scans")
def post_scan(tracking: str, body: ScanIn) -> dict[str, object]:
    try:
        status = ScanStatus(body.status.lower())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"unknown status {body.status}") from exc
    try:
        row = app.state.store.scan(tracking, Scan(status=status, at=body.at, site=body.site))
    except ShipmentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (BadTrackingNumber, IllegalTransition) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "tracking": row.tracking,
        "status": row.history.status.value,
        "rejected": row.history.rejected_count,
    }
