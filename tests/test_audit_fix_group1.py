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
def test_f4_part_create_tax_rate_16_becomes_0_16(client, session):
    r = client.post("/api/parts/json", json={
        "oem": "F4-TAX", "name": "F4-TAX", "brand": "GENERAL", "category": "T",
        "stock": 10, "price": "10", "cost_price": "5", "tax_rate": "16",
    })
    assert r.status_code == 200, r.text
    part = session.exec(select(Product).where(Product.oem == "F4-TAX")).one()
    assert abs(part.tax_rate - 0.16) < 0.0001


def test_f4_part_create_tax_rate_200_rejected(client, session):
    r = client.post("/api/parts/json", json={
        "oem": "F4-TAX2", "name": "F4-TAX2", "brand": "GENERAL", "category": "T",
        "stock": 10, "price": "10", "cost_price": "5", "tax_rate": "200",
    })
    assert r.status_code == 400


def test_f4_checkout_normalizes_legacy_percent_rate(client, session):
    # 直接落一条历史脏数据（16 表示 16%），结账必须按 0.16 算税而不是 /17。
    p = Product(oem="F4-LEGACY", name="x", brand="GENERAL", stock=10,
                price=10.0, cost_price=5.0, tax_rate=16.0)
    session.add(p)
    session.commit()
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"oem": "F4-LEGACY", "name": "x", "brand": "GENERAL",
                   "quantity": 3, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert abs(body["tax_amount_usd"] - 4.14) < 0.01, body  # 30/1.16=25.86, tax 4.14
    assert abs(body["base_amount_usd"] - 25.86) < 0.01, body


# ─────────── F9：IGTF 按净外币现金 + 通道一致性门禁 ───────────
@pytest.fixture
def igtf_on(monkeypatch):
    import app.config as cfg
    monkeypatch.setattr(cfg, "IGTF_RATE", 0.03)


def test_f9_igtf_base_uses_net_cash_after_change(client, session, igtf_on, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(
        "app.routers.pos.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("100"), stale=False
        ),
    )
    p = Product(oem="F9-IGTF", name="x", brand="GENERAL", stock=100,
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
        "items": [{"oem": "F9-IGTF", "name": "x", "brand": "GENERAL",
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
    p = Product(oem="F9-GATE", name="x", brand="GENERAL", stock=100,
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
        "items": [{"oem": "F9-GATE", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code == 400
    assert "IGTF_CASH_CHANNEL_MISMATCH" in r.text


# ─────────── G7：数量上限 ───────────
def test_g7_huge_quantity_rejected_422(client, session):
    p = Product(oem="G7-QTY", name="x", brand="GENERAL", stock=0,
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
        "type": "IN", "part_oem": "G7-QTY", "part_name": "x",
        "quantity": 10**9, "unit_price": 1.0,
    })
    assert r.status_code == 422
