from fastapi.testclient import TestClient

from wharf.scans import parse_scan_row
from wharf.service import app
from wharf.store import Store


def test_parse_scan_row_checks_the_digit():
    payload, scan = parse_scan_row("NL12345678905,2026-03-13T15:04:00,in_transit,DEN")
    assert payload == "1234567890"
    assert scan.site == "DEN"
    assert scan.status.value == "in_transit"


def test_health_and_boundary_quote_over_http():
    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    response = client.post(
        "/v1/quotes",
        json={
            "weight_lb": "2",
            "length_in": "10",
            "width_in": "10",
            "height_in": "10",
            "postal_code": "45912",
            "residential": False,
            "posted_at": "2026-03-10T10:00:00",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["zone"] == 4, (
        "The quote API priced postal 45912 on the wrong distance band."
    )
    assert body["zone_label"] == "inland plateau"


def test_shipment_scan_flow():
    app.state.store = Store()
    client = TestClient(app)
    created = client.post(
        "/v1/shipments",
        json={
            "weight_lb": "1",
            "length_in": "10",
            "width_in": "10",
            "height_in": "10",
            "postal_code": "02115",
            "residential": True,
            "posted_at": "2026-03-10T10:00:00",
        },
    )
    assert created.status_code == 201
    tracking = created.json()["tracking"]
    scanned = client.post(
        f"/v1/shipments/{tracking}/scans",
        json={"status": "accepted", "at": "2026-03-10T11:00:00", "site": "BOS"},
    )
    assert scanned.status_code == 200
    assert scanned.json()["status"] == "accepted"
    fetched = client.get(f"/v1/shipments/{tracking}")
    assert fetched.json()["quote"]["residential_usd"] == "1.40"
    missing = client.get("/v1/shipments/NL00000000999")
    assert missing.status_code == 404


def test_unknown_postal_is_a_client_error():
    client = TestClient(app)
    response = client.post(
        "/v1/quotes",
        json={
            "weight_lb": "1",
            "length_in": "10",
            "width_in": "10",
            "height_in": "10",
            "postal_code": "12",
            "residential": False,
            "posted_at": "2026-03-10T10:00:00",
        },
    )
    assert response.status_code == 400
