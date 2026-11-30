"""每日钱箱极简关账：自动开箱、只盘现金、一次保存。"""

import json
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import CashRegisterSession, Order, _VENEZUELA_TZ
from app.deps import Actor, get_current_actor
from app.main import app


def _order(**kw):
    defaults = dict(
        order_no="TK-DAILY-0001",
        client_name="Cliente Caja",
        operator="test_bot",
        sale_mode="detal",
        base_amount_usd=100.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        total_usd=100.0,
        total_bs=90000.0,
        bcv_rate=900.0,
        payment_method="Cash_USD",
        status="COMPLETED",
        payment_status="PAID",
        paid_at_sale_usd=100.0,
        paid_amount_usd=100.0,
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    defaults.update(kw)
    return Order(**defaults)


def test_daily_cash_auto_open_and_cash_only_close(client: TestClient, session: Session):
    first = client.get("/api/pos/cash-close")
    assert first.status_code == 200, first.text
    data = first.json()
    shift = data["shift"]
    assert data["created"] is True
    assert shift["status"] == "OPEN"
    assert shift["opened_automatically"] is True
    assert shift["opening_float_pending"] is False
    assert data["cash"]["expected_usd"] == 0

    # 再取一次仍是同一个钱箱，不会重复开
    again = client.get("/api/pos/cash-close").json()
    assert again["shift"]["id"] == shift["id"]
    assert again["created"] is False

    session.add(
        _order(
            order_no="TK-DAILY-0001",
            shift_id=shift["id"],
            payment_splits=json.dumps({"cashUsd": 100, "cashBs": 9000}),
        )
    )
    session.commit()

    summary = client.get("/api/pos/cash-close").json()
    assert summary["cash"]["expected_usd"] == 100
    assert summary["cash"]["expected_bs"] == 9000
    assert summary["day"]["retail_sales_usd"] == 100

    closed = client.post(
        "/api/pos/cash-close/close",
        json={
            "actual_cash_usd": 100,
            "actual_cash_bs": 9000,
            "difference_reason": "",
            "notes": "Cierre normal",
        },
    )
    assert closed.status_code == 200, closed.text
    closed_data = closed.json()
    assert closed_data["closed"] is True
    assert closed_data["cash"]["difference_usd"] == 0

    # 同一天再次打开只能看到已关账记录
    same_day = client.get("/api/pos/cash-close").json()
    assert same_day["shift"]["id"] == shift["id"]
    assert same_day["closed"] is True
    assert same_day["created"] is False


def test_daily_cash_close_requires_reason_on_difference(client: TestClient, session: Session):
    shift = client.get("/api/pos/cash-close").json()["shift"]
    session.add(
        _order(
            order_no="TK-DAILY-0002",
            shift_id=shift["id"],
            payment_splits=json.dumps({"cashUsd": 100}),
        )
    )
    session.commit()

    res = client.post(
        "/api/pos/cash-close/close",
        json={"actual_cash_usd": 90, "actual_cash_bs": 0, "difference_reason": "", "notes": ""},
    )
    assert res.status_code == 400, res.text
    assert "motivo" in res.json()["detail"].lower()

    res = client.post(
        "/api/pos/cash-close/close",
        json={"actual_cash_usd": 90, "actual_cash_bs": 0, "difference_reason": "Faltante", "notes": ""},
    )
    assert res.status_code == 200, res.text
    assert res.json()["cash"]["difference_usd"] == -10


def test_daily_cash_carries_previous_actual_cash(client: TestClient, session: Session):
    yesterday = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) - timedelta(days=1)
    session.add(
        CashRegisterSession(
            opened_at=yesterday.strftime("%Y-%m-%d 08:00:00"),
            closed_at=yesterday.strftime("%Y-%m-%d 20:00:00"),
            status="CLOSED",
            operator="test_bot",
            opened_by="test_bot",
            closed_by="test_bot",
            bcv_rate_snapshot=900.0,
            actual_cash_usd=50.0,
            actual_cash_bs=1000.0,
        )
    )
    session.commit()

    data = client.get("/api/pos/cash-close").json()
    assert data["created"] is True
    assert data["shift"]["opening_float_usd"] == 50.0
    assert data["shift"]["opening_float_bs"] == 1000.0
    assert data["cash"]["expected_usd"] == 50.0
    assert data["cash"]["expected_bs"] == 1000.0


def test_previous_open_cash_is_returned_as_stale_not_reopened(client: TestClient, session: Session):
    yesterday = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) - timedelta(days=1)
    old = CashRegisterSession(
        opened_at=yesterday.strftime("%Y-%m-%d 08:00:00"),
        status="OPEN",
        operator="test_bot",
        opened_by="test_bot",
        opening_float_pending=True,
    )
    session.add(old)
    session.commit()
    session.refresh(old)

    data = client.get("/api/pos/cash-close").json()
    assert data["shift"]["id"] == old.id
    assert data["stale"] is True
    assert data["created"] is False
    assert data["closed"] is False


def test_cash_close_requires_supervisor_permission(client: TestClient, session: Session):
    """收银员可查看当日钱箱，但不能执行 Cierre（关账需要 shift:report/manage）。"""
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cashier_bot",
        role="cashier",
        permissions=["pos:access", "pos:checkout"],
    )
    opened = client.get("/api/pos/cash-close")
    assert opened.status_code == 200, opened.text
    assert opened.json()["closed"] is False

    res = client.post(
        "/api/pos/cash-close/close",
        json={
            "actual_cash_usd": 0,
            "actual_cash_bs": 0,
            "actual_card_pos": 0,
            "actual_pago_movil": 0,
            "difference_reason": "",
            "notes": "",
        },
    )
    assert res.status_code == 403, res.text
