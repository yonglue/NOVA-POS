"""paralelo 每日汇率、未付单据接口与混合支付币种口径。"""

from sqlmodel import Session, select

from app.models import Client, DailyExchangeRate, Order


def test_paralelo_rate_upserts_one_row_per_day(concurrent_client, concurrent_engine):
    body = concurrent_client.get("/api/settings/paralelo-rate").json()
    assert body["rate"] == 0
    assert body["is_today"] is False

    res = concurrent_client.post("/api/settings/paralelo-rate", json={"rate": 215.5})
    assert res.status_code == 200, res.text
    saved = res.json()
    assert saved["rate"] == 215.5
    assert saved["is_today"] is True
    assert saved["operator"] == "test_bot"

    body = concurrent_client.get("/api/settings/paralelo-rate").json()
    assert body["rate"] == 215.5
    assert body["is_today"] is True
    assert body["operator"] == "test_bot"

    # 同一天再填只更新，不新增第二行
    concurrent_client.post("/api/settings/paralelo-rate", json={"rate": 220})
    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        assert len(rows) == 1
        assert rows[0].rate == 220


def test_paralelo_rate_from_previous_day_is_not_today(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as session:
        session.add(
            DailyExchangeRate(
                rate_date="2020-01-01", kind="paralelo", rate=100.0, operator="qa"
            )
        )
        session.commit()

    body = concurrent_client.get("/api/settings/paralelo-rate").json()
    assert body["rate"] == 100.0
    assert body["date"] == "2020-01-01"
    assert body["is_today"] is False


def test_paralelo_rate_rejects_invalid_values(concurrent_client):
    assert (
        concurrent_client.post(
            "/api/settings/paralelo-rate", json={"rate": 0}
        ).status_code
        == 400
    )
    assert (
        concurrent_client.post(
            "/api/settings/paralelo-rate", json={"rate": -5}
        ).status_code
        == 400
    )


def test_open_orders_expose_invoice_rate(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as session:
        client_row = Client(name="FERRETERIA ABIERTA", debt=15.0)
        session.add(client_row)
        session.commit()
        session.refresh(client_row)
        client_id = client_row.id

        session.add(
            Order(
                order_no="OPEN-1",
                client_id=client_id,
                client_name="FERRETERIA ABIERTA",
                operator="qa",
                payment_method="Cash_USD",
                bcv_rate=100.0,
                total_usd=10.0,
                total_bs=1000.0,
                paid_amount_usd=4.0,
                paid_at_sale_usd=0.0,
                payment_status="PARTIAL",
                status="COMPLETED",
            )
        )
        session.add(
            Order(
                order_no="PAID-1",
                client_id=client_id,
                client_name="FERRETERIA ABIERTA",
                operator="qa",
                payment_method="Cash_USD",
                bcv_rate=100.0,
                total_usd=5.0,
                total_bs=500.0,
                paid_amount_usd=5.0,
                paid_at_sale_usd=0.0,
                payment_status="PAID",
                status="COMPLETED",
            )
        )
        session.commit()

    res = concurrent_client.get(f"/api/clients/{client_id}/open-orders")
    assert res.status_code == 200, res.text
    orders = res.json()["orders"]
    assert len(orders) == 1
    assert orders[0]["order_no"] == "OPEN-1"
    assert orders[0]["unpaid_usd"] == 6.0
    assert orders[0]["bcv_rate"] == 100.0


def test_mixed_payment_uses_declared_currency(
    concurrent_client, concurrent_engine, monkeypatch
):
    """Bs 行按 Bs 折美元，USD 行直加；卡片金额不会被当成美元。"""
    from decimal import Decimal
    from types import SimpleNamespace

    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda: SimpleNamespace(rate=Decimal("1000"), stale=False),
    )

    with Session(concurrent_engine) as session:
        client_row = Client(name="PAGO MIXTO", debt=10.0)
        session.add(client_row)
        session.commit()
        session.refresh(client_row)
        client_id = client_row.id

    res = concurrent_client.post(
        "/api/clients/repay",
        json={
            "client_id": client_id,
            "client_name": "PAGO MIXTO",
            "payment_method": "Pago_Mixto",
            "currency": "USD",
            "bcv_rate": 1000.0,
            "splits": [
                {"method": "CARD_POS", "amount": 5000, "currency": "BS"},
                {"method": "CASH_USD", "amount": 5, "currency": "USD"},
            ],
        },
    )
    assert res.status_code == 200, res.text
    assert abs(res.json()["amount_usd_equivalent"] - 10.0) < 0.01
    assert abs(res.json()["remaining_debt"]) < 0.01
