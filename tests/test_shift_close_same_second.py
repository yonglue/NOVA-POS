"""关账与销售落在同一秒：重算窗口不能把同秒的单漏掉。"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Order, _VENEZUELA_TZ
from app.services import shifts
from tests.shift_helpers import open_cash_shift


def _order(order_no: str, shift_id: int, created_at: datetime) -> Order:
    return Order(
        order_no=order_no,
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
        created_at=created_at,
        shift_id=shift_id,
    )


def test_close_counts_sale_created_in_the_same_second(
    client: TestClient, session: Session, monkeypatch
):
    shift_id = open_cash_shift(client)["shift"]["id"]

    # 关账时刻带微秒，而落库的 closed_at 只到秒；
    # 这笔单和关账在同一秒内、略早于关账，必须留在本班次里。
    close_time = (
        datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) + timedelta(seconds=2)
    ).replace(microsecond=700000)
    sale_time = close_time.replace(microsecond=100000)

    session.add(_order("TK-SEC-0001", shift_id, sale_time))
    session.commit()

    monkeypatch.setattr(shifts, "now_ve", lambda: close_time)

    closed = client.post(
        "/api/pos/cash-close/close",
        json={"actual_cash_usd": 100, "actual_cash_bs": 0, "notes": "Cierre mismo segundo"},
    )
    assert closed.status_code == 200, closed.text
    body = closed.json()
    assert body["cash"]["expected_usd"] == 100, body["cash"]
    assert body["cash"]["difference_usd"] == 0, body["cash"]

    # 已关班次再读一次（走 closed_at 重算），结果必须与签账时一致
    again = client.get("/api/pos/cash-close").json()
    assert again["cash"]["expected_usd"] == 100, again["cash"]
    assert again["cash"]["difference_usd"] == 0, again["cash"]
