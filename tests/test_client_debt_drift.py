"""欠款对账：档案 debt 必须等于未付订单合计。"""

from datetime import datetime

from sqlmodel import Session

from app.models import Client, Order, OrderRefundRecord


def _order(**kw) -> Order:
    base = dict(
        client_name="QA",
        operator="qa",
        payment_method="Cash_USD",
        bcv_rate=930.0,
        total_bs=0.0,
        paid_at_sale_usd=0.0,
        status="COMPLETED",
        created_at=datetime(2026, 11, 20, 10, 0),
    )
    base.update(kw)
    return Order(**base)


def test_drift_lists_only_mismatched_clients(client, session):
    with Session(session.get_bind()) as s:
        aligned = Client(name="CUADRA", debt=77.0)
        s.add(aligned)
        s.commit()
        s.refresh(aligned)

        drifted = Client(name="DESCUADRA", debt=100.0)
        s.add(drifted)
        s.commit()
        s.refresh(drifted)

        s.add(_order(order_no="OK-1", client_id=aligned.id, total_usd=77.0,
                     paid_amount_usd=0.0, payment_status="UNPAID"))
        s.commit()

    res = client.get("/api/clients/debt-drift")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 1
    row = body["items"][0]
    assert row["client_name"] == "DESCUADRA"
    assert row["stored_debt_usd"] == 100.0
    assert row["open_orders_usd"] == 0.0
    assert row["difference_usd"] == 100.0


def test_drift_accounts_for_refunded_debt(client, session):
    with Session(session.get_bind()) as s:
        owner = Client(name="REFUND CLIENT", debt=50.0)
        s.add(owner)
        s.commit()
        s.refresh(owner)
        order = _order(order_no="RF-1", client_id=owner.id, total_usd=80.0,
                       paid_amount_usd=30.0, payment_status="PARTIAL")
        s.add(order)
        s.commit()
        s.refresh(order)
        s.add(OrderRefundRecord(
            order_id=order.id,
            client_id=owner.id,
            refund_amount_usd=10.0,
            returned_paid_usd=0.0,
            reversed_debt_usd=10.0,
            created_by="qa",
        ))
        s.commit()

    # 80 - 30 - 10 = 40，档案写 50 → 差 10
    res = client.get("/api/clients/debt-drift")
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    assert len(items) == 1
    assert items[0]["open_orders_usd"] == 40.0
    assert items[0]["difference_usd"] == 10.0


def test_drift_ignores_refunded_and_cancelled_orders(client, session):
    with Session(session.get_bind()) as s:
        owner = Client(name="CANCELLED CLIENT", debt=0.0)
        s.add(owner)
        s.commit()
        s.refresh(owner)
        s.add(_order(order_no="CX-1", client_id=owner.id, total_usd=50.0,
                     paid_amount_usd=0.0, payment_status="UNPAID", status="CANCELLED"))
        s.add(_order(order_no="CX-2", client_id=owner.id, total_usd=50.0,
                     paid_amount_usd=0.0, payment_status="UNPAID", status="REFUNDED"))
        s.commit()

    res = client.get("/api/clients/debt-drift")
    assert res.status_code == 200, res.text
    assert res.json()["total"] == 0
