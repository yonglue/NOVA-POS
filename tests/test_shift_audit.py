"""班次审计接口：签账 / 重算 / 实盘三方对照，以及归属异常的单据。"""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Order, _VENEZUELA_TZ


def _now_ve() -> datetime:
    return datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)


def _order(order_no: str, shift_id, created_at: datetime, total: float = 100.0) -> Order:
    return Order(
        order_no=order_no,
        client_name="Cliente Auditoría",
        operator="test_bot",
        sale_mode="detal",
        base_amount_usd=total,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        total_usd=total,
        total_bs=total * 900.0,
        bcv_rate=900.0,
        payment_method="Cash_USD",
        status="COMPLETED",
        payment_status="PAID",
        paid_at_sale_usd=total,
        paid_amount_usd=total,
        created_at=created_at,
        shift_id=shift_id,
    )


def _open_and_close(client: TestClient, session: Session, sale=None, actual: float = 100.0):
    opened = client.get("/api/pos/cash-close").json()
    shift_id = opened["shift"]["id"]
    if sale is not None:
        session.add(sale(shift_id))
        session.commit()
    closed = client.post(
        "/api/pos/cash-close/close",
        json={"actual_cash_usd": actual, "actual_cash_bs": 0, "notes": "Auditoría"},
    )
    assert closed.status_code == 200, closed.text
    return shift_id


def test_audit_balanced_shift_has_no_findings(client: TestClient, session: Session):
    shift_id = _open_and_close(
        client,
        session,
        sale=lambda sid: _order("TK-AUD-0001", sid, _now_ve()),
    )

    audit = client.get(f"/api/pos/shifts/{shift_id}/audit")
    assert audit.status_code == 200, audit.text
    body = audit.json()

    cash = next(row for row in body["channels"] if row["key"] == "cashUsd")
    assert cash["booked"] == 100, cash
    assert cash["recomputed"] == 100, cash
    assert cash["actual"] == 100, cash
    assert cash["delta_booked_recomputed"] == 0, cash
    assert cash["delta_recomputed_actual"] == 0, cash

    assert body["checks"] == []
    sales = next(row for row in body["attribution"] if row["type"] == "sales")
    assert sales["owned"]["count"] == 1, sales
    assert sales["owned"]["amount_usd"] == 100, sales


def test_audit_flags_sale_attached_after_close_boundary(
    client: TestClient, session: Session
):
    shift_id = _open_and_close(
        client,
        session,
        sale=lambda sid: _order("TK-AUD-0002", sid, _now_ve()),
    )
    closed_at = datetime.strptime(
        client.get(f"/api/pos/shifts/{shift_id}/audit").json()["shift"]["closed_at"],
        "%Y-%m-%d %H:%M:%S",
    )

    # 关账之后又冒出一张仍挂在本班的单：重算会按上边界把它排除，签账时也没算过。
    # 这不是「差额」，但意味着这张票永远不会进这个班次的账，必须点名。
    session.add(_order("TK-AUD-0003", shift_id, closed_at + timedelta(hours=1)))
    session.commit()

    body = client.get(f"/api/pos/shifts/{shift_id}/audit").json()
    codes = [check["code"] for check in body["checks"]]
    assert "owned_after_boundary" in codes, body["checks"]

    flagged = next(c for c in body["checks"] if c["code"] == "owned_after_boundary")
    assert flagged["params"]["kind"] == "sales", flagged
    assert flagged["params"]["count"] == 1, flagged
    assert flagged["params"]["amount_usd"] == 100, flagged

    # 渠道金额不受影响：重算本来就不含这张单，签账也没含。
    cash = next(row for row in body["channels"] if row["key"] == "cashUsd")
    assert cash["delta_booked_recomputed"] == 0, cash


def test_audit_flags_window_only_sale_without_shift(client: TestClient, session: Session):
    opened = client.get("/api/pos/cash-close").json()
    shift_id = opened["shift"]["id"]
    session.add(_order("TK-AUD-0004", shift_id, _now_ve(), total=100.0))
    # 没挂班次的单，只能靠时间窗兜底计入；审计要把这类历史口径点出来。
    session.add(_order("TK-AUD-0005", None, _now_ve(), total=50.0))
    session.commit()

    closed = client.post(
        "/api/pos/cash-close/close",
        json={"actual_cash_usd": 150, "actual_cash_bs": 0, "notes": "Auditoría"},
    )
    assert closed.status_code == 200, closed.text

    body = client.get(f"/api/pos/shifts/{shift_id}/audit").json()
    sales = next(row for row in body["attribution"] if row["type"] == "sales")
    assert sales["owned"]["count"] == 1, sales
    assert sales["window_only"]["count"] == 1, sales
    assert sales["window_only"]["amount_usd"] == 50, sales

    flagged = next(c for c in body["checks"] if c["code"] == "no_shift_attribution")
    assert flagged["params"]["kind"] == "sales", flagged
    assert flagged["params"]["count"] == 1, flagged

    cash = next(row for row in body["channels"] if row["key"] == "cashUsd")
    assert cash["booked"] == 150, cash
    assert cash["recomputed"] == 150, cash


def test_audit_open_shift_has_no_actual(client: TestClient, session: Session):
    opened = client.get("/api/pos/cash-close").json()
    shift_id = opened["shift"]["id"]
    session.add(_order("TK-AUD-0006", shift_id, _now_ve(), total=30.0))
    session.commit()

    body = client.get(f"/api/pos/shifts/{shift_id}/audit").json()
    assert body["shift"]["status"] == "OPEN"
    cash = next(row for row in body["channels"] if row["key"] == "cashUsd")
    assert cash["actual"] is None, cash
    assert cash["delta_recomputed_actual"] is None, cash
    assert cash["recomputed"] == 30.0, cash
