"""全局应收流水查询：跨客户翻账、单号反查、冲抵明细。"""

from datetime import date, datetime

from sqlmodel import Session

from app.models import Client, ClientPaymentAllocation, ClientPaymentRecord, Order


def _seed(engine):
    with Session(engine) as session:
        client = Client(name="AUTO REPUESTOS ELIAS", client_code="C-001", debt=52.2)
        session.add(client)
        session.commit()
        session.refresh(client)

        older = Order(
            order_no="FAC-0001",
            client_id=client.id,
            client_name=client.name,
            operator="qa",
            payment_method="Cash_USD",
            bcv_rate=930.0,
            total_usd=27.9,
            total_bs=25947.0,
            paid_amount_usd=0.0,
            paid_at_sale_usd=0.0,
            payment_status="UNPAID",
            status="COMPLETED",
            created_at=datetime(2026, 11, 1, 14, 0),
        )
        newer = Order(
            order_no="FAC-0002",
            client_id=client.id,
            client_name=client.name,
            operator="qa",
            payment_method="Cash_USD",
            bcv_rate=932.0,
            total_usd=25.0,
            total_bs=23300.0,
            paid_amount_usd=10.7,
            paid_at_sale_usd=0.0,
            payment_status="PARTIAL",
            status="COMPLETED",
            created_at=datetime(2026, 11, 10, 9, 30),
        )
        session.add(older)
        session.add(newer)
        session.commit()
        session.refresh(newer)

        payment = ClientPaymentRecord(
            client_id=client.id,
            client_name=client.name,
            amount_usd=10.7,
            payment_method="CASH_BS",
            reference_no="REC-77",
            operator="maria",
            bcv_rate=930.0,
            original_currency="BS",
            original_amount=9951.0,
            timestamp=datetime(2026, 11, 12, 16, 0),
        )
        session.add(payment)
        session.commit()
        session.refresh(payment)

        session.add(
            ClientPaymentAllocation(
                payment_id=payment.id,
                order_id=newer.id,
                amount_usd=10.7,
                effective_date=date(2026, 11, 12),
            )
        )
        session.commit()
        return client.id


def test_movements_lists_charges_and_payments(concurrent_client, concurrent_engine):
    client_id = _seed(concurrent_engine)

    body = concurrent_client.get("/api/clients/movements").json()
    assert body["total"] == 3
    types = [item["type"] for item in body["items"]]
    assert types.count("ORDER_CHARGE") == 2
    assert types.count("CLIENT_REPAYMENT") == 1
    # 最新在前
    assert body["items"][0]["type"] == "CLIENT_REPAYMENT"
    assert body["items"][0]["client_name"] == "AUTO REPUESTOS ELIAS"

    payment = body["items"][0]
    assert payment["operator"] == "maria"
    assert payment["method"] == "CASH_BS"
    allocs = payment["allocations"]
    assert len(allocs) == 1
    assert allocs[0]["order_no"] == "FAC-0002"
    assert allocs[0]["amount_usd"] == 10.7

    assert body["totals"]["charges_usd"] == 52.9
    assert body["totals"]["payments_usd"] == 10.7


def test_movements_search_by_order_no_includes_its_payment(
    concurrent_client, concurrent_engine
):
    _seed(concurrent_engine)

    body = concurrent_client.get(
        "/api/clients/movements", params={"q": "FAC-0002"}
    ).json()
    assert body["total"] == 2
    refs = {item["reference"] for item in body["items"]}
    assert refs == {"FAC-0002", "REC-77"}


def test_movements_search_by_client_name(concurrent_client, concurrent_engine):
    _seed(concurrent_engine)

    body = concurrent_client.get(
        "/api/clients/movements", params={"q": "elias"}
    ).json()
    assert body["total"] == 3


def test_movements_filter_by_date_method_operator(
    concurrent_client, concurrent_engine
):
    _seed(concurrent_engine)

    only_new = concurrent_client.get(
        "/api/clients/movements", params={"date_from": "2026-11-05"}
    ).json()
    assert only_new["total"] == 2  # FAC-0002 + 还款

    only_bs = concurrent_client.get(
        "/api/clients/movements", params={"method": "CASH_BS"}
    ).json()
    assert only_bs["total"] == 1

    only_maria = concurrent_client.get(
        "/api/clients/movements", params={"operator": "maria"}
    ).json()
    assert only_maria["total"] == 1


def test_movements_client_scope_returns_running_balance(
    concurrent_client, concurrent_engine
):
    client_id = _seed(concurrent_engine)

    body = concurrent_client.get(
        "/api/clients/movements", params={"client_id": client_id}
    ).json()
    charges = [item for item in body["items"] if item["type"] == "ORDER_CHARGE"]
    assert all(item["balance_after_usd"] is not None for item in charges)
    assert body["total"] == 3


def test_movements_rejects_bad_date(concurrent_client):
    res = concurrent_client.get(
        "/api/clients/movements", params={"date_from": "2026-13-40"}
    )
    assert res.status_code == 400
