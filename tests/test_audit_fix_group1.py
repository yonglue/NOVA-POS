"""审计修复组1的可证伪测试：F3 币种冲突 / F4 税率边界 / F9 IGTF 净口径 / G7 数量上限。"""
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Client, Order, Product
from app.schemas import ClientPaymentPayload, PaymentSplitItem
from app.services import client_repayment
from app.services import pos_checkout


# ─────────── F3：Bs 渠道声明成 USD → 400 ───────────
def test_f3_bs_channel_declared_usd_rejected():
    payload = ClientPaymentPayload(
        client_name="x",
        splits=[PaymentSplitItem(method="PAGO_MOVIL", amount=1_000_000, currency="USD")],
    )
    with pytest.raises(HTTPException) as exc:
        client_repayment.calculate_amount_usd_eq(payload, Decimal("900"))
    assert exc.value.status_code == 400


def test_f3_bs_channel_without_currency_still_converts_by_rate():
    payload = ClientPaymentPayload(
        client_name="x",
        splits=[PaymentSplitItem(method="PAGO_MOVIL", amount=900_000)],
    )
    value = client_repayment.calculate_amount_usd_eq(payload, Decimal("900"))
    assert value == Decimal("1000.00")


# ─────────── F4：税率入口边界 ───────────
def test_f4_part_create_tax_rate_16_rejected(client, session):
    # 4.12 #17 用户拍板：严格只收 0–1，>1 直接 400（不再静默 ÷100）。
    r = client.post("/api/parts/json", json={
        "code": "F4-TAX", "name": "F4-TAX", "brand": "GENERAL", "category": "T",
        "stock": 10, "price": "10", "cost_price": "5", "tax_rate": "16",
    })
    assert r.status_code == 400
    assert not session.exec(select(Product).where(Product.code == "F4-TAX")).all()


def test_f4_part_create_tax_rate_0_16_accepted(client, session):
    r = client.post("/api/parts/json", json={
        "code": "F4-TAXOK", "name": "F4-TAXOK", "brand": "GENERAL", "category": "T",
        "stock": 10, "price": "10", "cost_price": "5", "tax_rate": "0.16",
    })
    assert r.status_code == 200, r.text
    part = session.exec(select(Product).where(Product.code == "F4-TAXOK")).one()
    assert abs(part.tax_rate - 0.16) < 0.0001


def test_f4_part_create_tax_rate_200_rejected(client, session):
    r = client.post("/api/parts/json", json={
        "code": "F4-TAX2", "name": "F4-TAX2", "brand": "GENERAL", "category": "T",
        "stock": 10, "price": "10", "cost_price": "5", "tax_rate": "200",
    })
    assert r.status_code == 400


def test_f4_checkout_rejects_legacy_percent_rate(client, session):
    # 4.12 #17 用户拍板：历史脏数据（16 表示 16%）不再静默换算，
    # 结账直接 400，逼数据修复而不是把税额悄悄算错。
    p = Product(code="F4-LEGACY", name="x", brand="GENERAL", stock=10,
                price=10.0, cost_price=5.0, tax_rate=16.0)
    session.add(p)
    session.commit()
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"code": "F4-LEGACY", "name": "x", "brand": "GENERAL",
                   "quantity": 3, "price": "10"}],
    })
    assert r.status_code == 400
    assert session.get(Product, p.id).stock == 10  # 事务回滚，库存未扣


# ─────────── F9：IGTF 按净外币现金 + 通道一致性门禁 ───────────
@pytest.fixture
def igtf_on(monkeypatch):
    import app.config as cfg
    monkeypatch.setattr(cfg, "IGTF_RATE", 0.03)


def test_f9_igtf_base_uses_net_cash_after_change(client, session, igtf_on, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(
        "app.routers.pos_orders.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("100"), stale=False
        ),
    )
    p = Product(code="F9-IGTF", name="x", brand="GENERAL", stock=100,
                price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(p)
    session.commit()
    c = Client(name="F9 CLIENTE", debt=0, credit_limit=1000, rif_or_cedula="J-12345678-9")
    session.add(c)
    session.commit()
    session.refresh(c)
    # 商品 100，税 0。美元现金 100 + Bs 卡 500(=5 USD，rate 100) → 实付 105，
    # 找零 2 先从 USD 现金扣 → 净入箱现金 98。
    r = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id,
        "document_kind": "FISCAL_INVOICE", "payment_method": "Cash_USD",
        "igtf_amount": "2.94",
        "payment_splits": {"cashUsd": 100, "cardPos": 500, "pagoMovil": 0, "cashBs": 0},
        "items": [{"code": "F9-IGTF", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    body = r.json()
    # 税基 = 净现金 98 × 3% = 2.94（旧口径会按毛现金 100 → 3.00）
    assert abs(body["igtf_amount_usd"] - 2.94) < 0.001, body
    assert abs(body["total_usd"] - 102.94) < 0.001, body
    order = session.get(Order, body["order_id"])
    assert abs(order.igtf_amount_usd - 2.94) < 0.001


def test_f9_fiscal_cash_declared_without_cash_split_rejected(client, session, igtf_on):
    p = Product(code="F9-GATE", name="x", brand="GENERAL", stock=100,
                price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(p)
    session.commit()
    c = Client(name="F9 GATE CLIENTE", debt=0, credit_limit=1000,
               rif_or_cedula="V-12345678-9")
    session.add(c)
    session.commit()
    session.refresh(c)
    r = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id,
        "document_kind": "FISCAL_INVOICE", "payment_method": "Cash_USD",
        "igtf_amount": "0",
        "payment_splits": {"cashUsd": 0, "cardPos": 100, "pagoMovil": 0, "cashBs": 0},
        "items": [{"code": "F9-GATE", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code == 400
    assert "IGTF_CASH_CHANNEL_MISMATCH" in r.text


# ─────────── 2026-12-05：Bs 现金开税控票不得被通道门禁误拦 ───────────
def _fiscal_product(session, code="F9-BS-CASH"):
    p = Product(code=code, name="x", brand="GENERAL", stock=100,
                price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(p)
    session.commit()
    c = Client(name=f"{code} CLIENTE", debt=0, credit_limit=1000,
               rif_or_cedula="V-12345678-9")
    session.add(c)
    session.commit()
    session.refresh(c)
    return c


def test_f9_fiscal_bs_cash_invoice_is_not_blocked(client, session, igtf_on, monkeypatch):
    """Cash_Bs 是 Bs 现金：不计 IGTF，也不该被“声明现金无现金”门禁打回。"""
    from types import SimpleNamespace
    monkeypatch.setattr(
        "app.routers.pos_orders.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("100"), stale=False
        ),
    )
    c = _fiscal_product(session)
    r = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id,
        "document_kind": "FISCAL_INVOICE", "payment_method": "Cash_Bs",
        "igtf_amount": "0",
        # 100 USD 应收，按 rate 100 以玻利瓦尔现金付 10000 Bs。
        "payment_splits": {"cashUsd": 0, "cardPos": 0, "pagoMovil": 0, "cashBs": 10000},
        "items": [{"code": "F9-BS-CASH", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert abs(body["igtf_amount_usd"] - 0.0) < 0.001, body
    assert abs(body["total_usd"] - 100.0) < 0.001, body
    order = session.get(Order, body["order_id"])
    assert abs(order.igtf_amount_usd - 0.0) < 0.001


def test_f9_fiscal_usd_cash_declared_without_usd_cash_still_rejected(
    client, session, igtf_on, monkeypatch
):
    """门禁不能因为放宽 Bs 现金就失灵：声明 USD 现金却只有 Bs 现金，仍是矛盾。"""
    from types import SimpleNamespace
    monkeypatch.setattr(
        "app.routers.pos_orders.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("100"), stale=False
        ),
    )
    c = _fiscal_product(session, code="F9-USD-CASH")
    r = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id,
        "document_kind": "FISCAL_INVOICE", "payment_method": "Cash_USD",
        "igtf_amount": "0",
        "payment_splits": {"cashUsd": 0, "cardPos": 0, "pagoMovil": 0, "cashBs": 10000},
        "items": [{"code": "F9-USD-CASH", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code == 400
    assert "IGTF_CASH_CHANNEL_MISMATCH" in r.text


def test_f9_fiscal_generic_cash_declared_with_only_card_rejected(
    client, session, igtf_on, monkeypatch
):
    """通用“现金”声明 + 全卡支付：仍按通道矛盾拒绝。"""
    from types import SimpleNamespace
    monkeypatch.setattr(
        "app.routers.pos_orders.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("100"), stale=False
        ),
    )
    c = _fiscal_product(session, code="F9-EFECTIVO")
    r = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id,
        "document_kind": "FISCAL_INVOICE", "payment_method": "Efectivo",
        "igtf_amount": "0",
        "payment_splits": {"cashUsd": 0, "cardPos": 10000, "pagoMovil": 0, "cashBs": 0},
        "items": [{"code": "F9-EFECTIVO", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code == 400
    assert "IGTF_CASH_CHANNEL_MISMATCH" in r.text


def test_f9_fiscal_cash_without_splits_keeps_legacy_full_cash(client, session, igtf_on):
    """旧客户端不带 payment_splits：仍按全额现金计税，不得被新门禁拦掉。"""
    c = _fiscal_product(session, code="F9-LEGACY")
    r = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id,
        "document_kind": "FISCAL_INVOICE", "payment_method": "Cash_USD",
        "igtf_amount": "3.00",
        "items": [{"code": "F9-LEGACY", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert abs(body["igtf_amount_usd"] - 3.0) < 0.001, body
    assert abs(body["total_usd"] - 103.0) < 0.001, body


# ─────────── G7：数量上限 ───────────
def test_g7_huge_quantity_rejected_422(client, session):
    p = Product(code="G7-QTY", name="x", brand="GENERAL", stock=0,
                price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(p)
    session.commit()
    session.refresh(p)
    r = client.post("/api/inventory/batch-movements", json={
        "direction": "IN", "reason": "t",
        "items": [{"part_id": p.id, "quantity": 10**9, "unit_price": 1.0}],
    })
    assert r.status_code == 422
    r = client.post("/api/transactions", json={
        "type": "IN", "part_code": "G7-QTY", "part_name": "x",
        "quantity": 10**9, "unit_price": 1.0,
    })
    assert r.status_code == 422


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
