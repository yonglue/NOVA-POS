from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import ClientPaymentRecord, Order


def test_dashboard_collections_merge_pos_and_client_payments(
    client: TestClient, session: Session
):
    paid_order = Order(
        order_no="ORD-CASH-1",
        client_name="Cliente POS",
        operator="test_bot",
        total_usd=100.0,
        total_bs=10000.0,
        bcv_rate=100.0,
        payment_method="Cash_USD",
        payment_reference="POS-REF-1",
        status="COMPLETED",
        payment_status="PAID",
        paid_at_sale_usd=100.0,
        paid_amount_usd=100.0,
    )
    refunded_order = Order(
        order_no="ORD-CASH-REFUNDED",
        client_name="Cliente Reembolsado",
        operator="test_bot",
        total_usd=50.0,
        total_bs=5000.0,
        bcv_rate=100.0,
        payment_method="Cash_USD",
        status="REFUNDED",
        payment_status="PAID",
        paid_at_sale_usd=50.0,
        paid_amount_usd=50.0,
    )
    payment = ClientPaymentRecord(
        client_name="Cliente Fiado",
        amount_usd=40.0,
        payment_method="Pago_Movil",
        reference_no="COB-REF-1",
    )
    session.add(paid_order)
    session.add(refunded_order)
    session.add(payment)
    session.commit()

    res = client.get("/api/dashboard/collections?limit=10")
    assert res.status_code == 200, res.text
    items = res.json()["items"]

    refs = {item["reference_no"] for item in items}
    assert "POS-REF-1" in refs
    assert "COB-REF-1" in refs
    assert "ORD-CASH-REFUNDED" not in refs

    pos = next(item for item in items if item["reference_no"] == "POS-REF-1")
    cobro = next(item for item in items if item["reference_no"] == "COB-REF-1")
    assert pos["source"] == "POS"
    assert pos["amount_usd"] == 100.0
    assert cobro["source"] == "COBRO"
    assert cobro["amount_usd"] == 40.0
    assert pos["timestamp"] and cobro["timestamp"]
