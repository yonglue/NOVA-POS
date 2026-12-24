"""4.12.0 钱箱规范化：终端绑定、点钞开班、盲点关班。

这三条是本轮（build.4）放开的范围：3 → 1 → 2。
交班分段、现金动作单据化、终端日结只在数据模型上预留，界面留到 build.5。
"""

import json
from datetime import datetime

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import CashRegisterSession, Order, Product, _VENEZUELA_TZ
from app.services import shifts

TERM_A = {"X-Terminal-Id": "caja-a"}
TERM_B = {"X-Terminal-Id": "caja-b"}


def _payload(code="NOVA-TERM", price=100.0):
    return {
        "client_name": "Cliente General",
        "items": [
            {"code": code, "name": "Prueba", "brand": "GENERAL", "quantity": 1, "price": price}
        ],
        "payment_method": "Cash_USD",
        "bcv_rate": 100.0,
    }


def _seed_product(session: Session, code="NOVA-TERM"):
    session.add(
        Product(code=code, name="Prueba", brand="GENERAL", stock=10, price=100.0, cost_price=50.0)
    )
    session.commit()


def _open(client, headers=None, usd=0.0, bs=0.0):
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": usd, "opening_float_bs": bs},
        headers=headers or {},
    )
    assert res.status_code == 200, res.text
    return res.json()["shift"]


# ─────────────── 1. 开班必须点钞，不再自动建班次 ───────────────


def test_sale_without_open_shift_is_rejected(client, session):
    _seed_product(session)

    res = client.post("/api/pos/orders", json=_payload())
    assert res.status_code == 409, res.text
    assert "abrir la caja" in res.json()["detail"].lower()

    # 也不能因为“卖了一单”就凭空多出一个钱箱
    assert session.exec(select(CashRegisterSession)).all() == []


def test_open_shift_stores_counted_float(client, session):
    shift = _open(client, usd=150.0, bs=3600.0)

    assert shift["opening_float_usd"] == 150.0
    assert shift["opening_float_bs"] == 3600.0
    assert shift["opening_counted"] is True
    assert shift["opened_automatically"] is False
    assert shift["opening_float_pending"] is False


def test_client_repayment_without_open_shift_is_rejected(client, session):
    from app.models import Client

    session.add(Client(name="Cliente Deuda", debt=50.0))
    session.commit()

    res = client.post(
        "/api/clients/repay",
        json={
            "client_name": "Cliente Deuda",
            "amount_paid": 10.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "bcv_rate": 100.0,
        },
    )
    assert res.status_code == 409, res.text
    assert "abrir la caja" in res.json()["detail"].lower()


# ─────────────── 3. 一抽屉一人：同一账号只能有一个 OPEN 钱箱 ───────────────


def test_same_cashier_cannot_open_second_drawer_on_another_terminal(client, session):
    """终端号是前端生成的，换浏览器就会变；开班按 operator 全局去重，不能靠换终端多开。"""
    a = _open(client, headers=TERM_A, usd=10.0)
    assert a["terminal_id"] == "caja-a"

    blocked = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 20.0, "opening_float_bs": 0.0},
        headers=TERM_B,
    )
    assert blocked.status_code == 409, blocked.text
    assert "otro terminal" in blocked.json()["detail"]

    rows = session.exec(
        select(CashRegisterSession).where(CashRegisterSession.status == "OPEN")
    ).all()
    assert len(rows) == 1
    assert rows[0].terminal_id == "caja-a"


def test_open_twice_on_same_terminal_reuses_drawer(client, session):
    first = _open(client, headers=TERM_A, usd=10.0)
    second = _open(client, headers=TERM_A, usd=99.0)

    assert first["id"] == second["id"]
    # 已经开着的抽屉不会被第二次点击改写期初
    assert second["opening_float_usd"] == 10.0


def test_sale_is_blocked_on_terminal_without_drawer(client, session):
    _seed_product(session)
    _open(client, headers=TERM_A, usd=10.0)

    ok = client.post("/api/pos/orders", json=_payload(), headers=TERM_A)
    assert ok.status_code == 200, ok.text

    blocked = client.post("/api/pos/orders", json=_payload(), headers=TERM_B)
    assert blocked.status_code == 409, blocked.text

    with Session(session.get_bind()) as s:
        open_ids = [
            row.terminal_id
            for row in s.exec(
                select(CashRegisterSession).where(CashRegisterSession.status == "OPEN")
            ).all()
        ]
    assert open_ids == ["caja-a"]


def test_shift_service_scopes_by_terminal_context(session, monkeypatch):
    from app import terminal as terminal_ctx

    terminal_ctx.set_terminal("caja-a")
    a, _ = shifts.open_shift(session, "cajero", opening_float_usd=10.0)
    session.commit()

    terminal_ctx.set_terminal("caja-b")
    # 换终端看不到 A 的抽屉（当前班次仍按终端隔离）
    assert shifts.get_open_shift(session, "cajero") is None
    # 但开班按 operator 全局去重，不能靠换终端再开一个
    with pytest.raises(HTTPException) as exc:
        shifts.open_shift(session, "cajero", opening_float_usd=20.0)
    assert exc.value.status_code == 409

    terminal_ctx.set_terminal("caja-a")
    assert shifts.get_open_shift(session, "cajero").id == a.id


# ─────────────── 2. 盲点关班 ───────────────


def _order_for_shift(shift_id: int, order_no: str, cash_usd: float, cash_bs: float):
    return Order(
        order_no=order_no,
        client_name="Cliente Caja",
        operator="test_bot",
        sale_mode="detal",
        base_amount_usd=cash_usd,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        total_usd=cash_usd,
        total_bs=cash_bs,
        bcv_rate=900.0,
        payment_method="Cash_USD",
        payment_splits=json.dumps({"cashUsd": cash_usd, "cashBs": cash_bs}),
        status="COMPLETED",
        payment_status="PAID",
        paid_at_sale_usd=cash_usd,
        paid_amount_usd=cash_usd,
        shift_id=shift_id,
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )


def test_cashier_close_is_blind_but_manager_sees_expected(client, session):
    shift = _open(client, usd=0.0)
    session.add(_order_for_shift(shift["id"], "TK-BLIND-0001", 100.0, 9000.0))
    session.commit()

    # 收银员（无 shift:manage）：看不到系统应收
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="test_bot", role="cashier", permissions=["pos:access", "pos:checkout"]
    )
    blind = client.get("/api/pos/cash-close").json()
    assert blind["blind"] is True
    assert blind["cash"]["expected_usd"] is None
    assert blind["channels"]["cashUsd"]["expected"] is None
    # 只泄露“有没有走过账”，不泄露金额：前端据此折叠并一键记 0
    assert blind["channels"]["cashUsd"]["has_movement"] is True
    assert blind["channels"]["cardPos"]["has_movement"] is False

    # 主管：能看到应收，用于核对与授权
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="test_bot", role="super_admin", permissions=["*"]
    )
    full = client.get("/api/pos/cash-close").json()
    assert full["blind"] is False
    assert full["cash"]["expected_usd"] == 100.0
    assert full["channels"]["cashUsd"]["expected"] == 100.0