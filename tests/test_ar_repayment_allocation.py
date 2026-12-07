"""回款核销：手改分配、多收当场退现、找零只扣净额。"""

import pytest
from datetime import datetime

from sqlmodel import Session, select

from app.models import CashMovement, Client, ClientPaymentAllocation, ClientPaymentRecord, Order


def _seed_client(session: Session, debt: float = 177.0) -> tuple[Client, Order, Order]:
    client = Client(name="REPUESTOS CARACAS", debt=debt)
    session.add(client)
    session.commit()
    session.refresh(client)

    first = Order(
        order_no="FAC-1001",
        client_id=client.id,
        client_name=client.name,
        operator="qa",
        payment_method="Cash_USD",
        bcv_rate=930.0,
        total_usd=77.0,
        total_bs=71610.0,
        paid_amount_usd=0.0,
        paid_at_sale_usd=0.0,
        payment_status="UNPAID",
        status="COMPLETED",
        created_at=datetime(2026, 11, 20, 10, 0),
    )
    second = Order(
        order_no="FAC-1002",
        client_id=client.id,
        client_name=client.name,
        operator="qa",
        payment_method="Cash_USD",
        bcv_rate=930.0,
        total_usd=100.0,
        total_bs=93000.0,
        paid_amount_usd=0.0,
        paid_at_sale_usd=0.0,
        payment_status="UNPAID",
        status="COMPLETED",
        created_at=datetime(2026, 11, 22, 10, 0),
    )
    session.add(first)
    session.add(second)
    session.commit()
    session.refresh(first)
    session.refresh(second)
    return client, first, second


def _seed_single_order(session: Session, total: float = 77.0) -> tuple[Client, Order]:
    client = Client(name="REPUESTOS CARACAS", debt=total)
    session.add(client)
    session.commit()
    session.refresh(client)
    order = Order(
        order_no="FAC-2001",
        client_id=client.id,
        client_name=client.name,
        operator="qa",
        payment_method="Cash_USD",
        bcv_rate=930.0,
        total_usd=total,
        total_bs=round(total * 930.0, 2),
        paid_amount_usd=0.0,
        paid_at_sale_usd=0.0,
        payment_status="UNPAID",
        status="COMPLETED",
        created_at=datetime(2026, 11, 20, 10, 0),
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return client, order


def test_manual_allocations_apply_exactly_where_told(client, session):
    owner, first, second = _seed_client(session)

    resp = client.post("/api/clients/repay", json={
        "client_id": owner.id,
        "client_name": owner.name,
        "amount_paid": 120.0,
        "currency": "USD",
        "payment_method": "CASH_USD",
        "bcv_rate": 930.0,
        "allocations": [
            {"order_id": second.id, "amount_usd": 100.0},
            {"order_id": first.id, "amount_usd": 20.0},
        ],
    })
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["applied_usd"] == 120.0
    assert body["change_usd"] == 0.0
    assert body["remaining_debt"] == 57.0

    session.expire_all()
    paid_second = session.get(Order, second.id)
    paid_first = session.get(Order, first.id)
    assert paid_second.payment_status == "PAID"
    assert paid_second.paid_amount_usd == 100.0
    assert paid_first.payment_status == "PARTIAL"
    assert paid_first.paid_amount_usd == 20.0

    allocs = session.exec(select(ClientPaymentAllocation)).all()
    assert sorted((a.order_id, round(a.amount_usd, 2)) for a in allocs) == [
        (first.id, 20.0),
        (second.id, 100.0),
    ]
    assert {a.allocation_type for a in allocs} == {"MANUAL"}


def test_overpayment_requires_cash_change_method(client, session):
    owner, _first = _seed_single_order(session)

    resp = client.post("/api/clients/repay", json={
        "client_id": owner.id,
        "client_name": owner.name,
        "amount_paid": 100.0,
        "currency": "USD",
        "payment_method": "CASH_USD",
        "bcv_rate": 930.0,
    })
    assert resp.status_code == 400
    assert "vuelto" in resp.text.lower()


def test_overpayment_refunds_change_and_only_clears_applied(client, session):
    owner, _first = _seed_single_order(session)

    resp = client.post("/api/clients/repay", json={
        "client_id": owner.id,
        "client_name": owner.name,
        "amount_paid": 100.0,
        "currency": "USD",
        "payment_method": "CASH_USD",
        "bcv_rate": 930.0,
        "change_method": "CASH_BS",
    })
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["applied_usd"] == 77.0
    assert body["change_usd"] == 23.0
    assert body["change_method"] == "CASH_BS"
    assert body["remaining_debt"] == 0.0

    session.expire_all()
    record = session.exec(select(ClientPaymentRecord)).one()
    assert round(record.amount_usd, 2) == 100.0
    assert round(record.change_usd, 2) == 23.0
    assert record.change_method == "CASH_BS"

    movement = session.exec(select(CashMovement)).one()
    assert movement.movement_type == "CASH_OUT"
    assert movement.currency == "BS"
    assert round(movement.amount, 2) == round(23.0 * 930.0, 2)


def test_allocation_above_order_balance_is_rejected(client, session):
    owner, first, _ = _seed_client(session)

    resp = client.post("/api/clients/repay", json={
        "client_id": owner.id,
        "client_name": owner.name,
        "amount_paid": 90.0,
        "currency": "USD",
        "payment_method": "CASH_USD",
        "bcv_rate": 930.0,
        "allocations": [{"order_id": first.id, "amount_usd": 90.0}],
    })
    assert resp.status_code == 400
    assert "supera su saldo" in resp.text

    session.expire_all()
    assert session.get(Order, first.id).paid_amount_usd == 0.0


def test_allocation_sum_cannot_exceed_amount(client, session):
    owner, first, second = _seed_client(session)

    resp = client.post("/api/clients/repay", json={
        "client_id": owner.id,
        "client_name": owner.name,
        "amount_paid": 50.0,
        "currency": "USD",
        "payment_method": "CASH_USD",
        "bcv_rate": 930.0,
        "allocations": [
            {"order_id": first.id, "amount_usd": 40.0},
            {"order_id": second.id, "amount_usd": 40.0},
        ],
    })
    assert resp.status_code == 400
    assert "supera el monto" in resp.text


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
