from fastapi.testclient import TestClient
from app.main import app

def test_pos_order_payload_precision(client):
    payload = {
        "client_name": "elias",
        "client_id": None,
        "request_id": "test-precision-uuid",
        "payment_method": "Fiado",
        "bcv_rate": 900.0,
        "igtf_amount": 0.0,
        "items": [{
            "code": "SKU-100",
            "name": "Producto de ejemplo",
            "brand": "GENERAL",
            "quantity": 1,
            "price": 10.70156,
            "unit_code": "base",
            "base_quantity": 1,
            "tax_rate": 0.16
        }]
    }
    res = client.post("/api/pos/orders", json=payload)
    print(f"Status: {res.status_code}")
    print(f"Body: {res.json()}")
    assert res.status_code != 422, f"Schema Validation Error: {res.json()}"
