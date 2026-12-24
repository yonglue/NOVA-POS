"""数据闭环修复回归：IGTF 结算不动点、整行改价容差、幂等回放同构响应。"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Client, Order, Product
from app.services import pos_checkout
from app.services.pos_order_calculation import compute_order_totals
from tests.shift_helpers import open_cash_shift


def _compute(**overrides):
    params = {
        "sale_mode": "detal",
        "client": None,
        "client_name": "Cliente",
        "bcv_rate": Decimal("100"),
        "goods_total": Decimal("100.00"),
        "payment_method": "Cash_USD",
        "payment_splits": None,
        "document_kind": "INTERNAL_SALE",
        "declared_igtf": Decimal("0"),
        "payment_terms_days": None,
    }
    params.update(overrides)
    return compute_order_totals(**params)


def test_fiscal_igtf_settlement_recomputes_collected_and_change(monkeypatch):
    """审计 F10：validate 后重算 IGTF 必须同时重算 collected/change，不能 paid>total。"""
    monkeypatch.setattr("app.config.IGTF_RATE", 0.03)

    totals = _compute(
        document_kind="FISCAL_INVOICE",
        payment_splits={"cashUsd": 100, "cardPos": 5000},  # card 50 USD @ rate 100
        declared_igtf=Decimal("1.55"),
    )

    assert totals.igtf_amount == Decimal("1.55")
    assert totals.total_usd == Decimal("101.55")
    assert totals.collected_usd == Decimal("101.55")
    assert totals.change_usd == Decimal("48.45")
    assert totals.debt_amount == Decimal("0.00")
    assert totals.payment_status == "PAID"
    assert totals.normalized_splits["cashUsd"] == 51.55
    assert totals.total_usd == totals.goods_total + totals.igtf_amount
    assert totals.collected_usd + totals.debt_amount == totals.total_usd
    assert totals.collected_usd + totals.change_usd == totals.tendered_usd
    assert totals.tendered_usd == Decimal("150")


@pytest.mark.parametrize(
    "splits, expected_igtf, expected_change",
    [
        ({"cashUsd": 103}, "3.00", "0.00"),
        ({"cashUsd": 120}, "3.00", "17.00"),
        ({"cashUsd": 100, "cashBs": 5000}, "3.00", "47.00"),
        ({"cashUsd": 100, "cardPos": 5000}, "1.55", "48.45"),
        ({"cashUsd": 100, "cardPos": 5000, "cashBs": 1000}, "1.55", "58.45"),
        ({"cashUsd": 100, "cardPos": 2000}, "2.47", "17.53"),
    ],
)
def test_fiscal_igtf_settlement_boundaries_keep_conservation(
    monkeypatch, splits, expected_igtf, expected_change
):
    """混合渠道 + 找零的 IGTF 边界：最终 total/collected/change 必须自洽。"""
    monkeypatch.setattr("app.config.IGTF_RATE", 0.03)
    totals = _compute(
        document_kind="FISCAL_INVOICE",
        payment_splits=splits,
        declared_igtf=Decimal(expected_igtf),
    )
    assert totals.igtf_amount == Decimal(expected_igtf)
    assert totals.change_usd == Decimal(expected_change)
    assert totals.total_usd == totals.goods_total + totals.igtf_amount
    assert totals.collected_usd <= totals.total_usd
    assert totals.debt_amount >= Decimal("0.00")
    assert totals.collected_usd + totals.debt_amount == totals.total_usd
    assert totals.collected_usd + totals.change_usd == totals.tendered_usd
    assert totals.payment_status == "PAID"


def test_fiscal_igtf_settlement_rejects_stale_declared_value(monkeypatch):
    """旧的 1.59 是错误临时值：修正后服务端只接受不动点上的 expected IGTF。"""
    monkeypatch.setattr("app.config.IGTF_RATE", 0.03)
    with pytest.raises(HTTPException):
        _compute(
            document_kind="FISCAL_INVOICE",
            payment_splits={"cashUsd": 100, "cardPos": 5000},
            declared_igtf=Decimal("1.59"),
        )


def _seed_part(session, *, code="DATA-LOOP-PRICE", stock=1000000, price=100.0):
    part = Product(
        code=code,
        name="数据闭环测试件",
        brand="GENERAL",
        stock=stock,
        price=price,
        cost_price=40.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _price_item(part, *, quantity, price, brand="GENERAL"):
    return SimpleNamespace(
        code=part.code,
        name=part.name,
        brand=brand,
        quantity=Decimal(str(quantity)),
        price=Decimal(str(price)),
        unit_code=None,
        base_quantity=None,
        price_tier=None,
    )


def test_manual_price_tolerance_is_line_total_not_per_unit(session):
    """审计 M1：100000 件 × 每件少 0.01 = 1000 USD，不能再无 PIN 放行。"""
    part = _seed_part(session)
    item = _price_item(part, quantity=100000, price="99.99")

    assert pos_checkout.line_price_gap(
        Decimal("99.99"), Decimal("100"), Decimal("100000")
    ) == Decimal("1000.00")
    assert pos_checkout.collect_manual_price_overrides(
        session, [item], "Normal", sale_mode="detal"
    )
    with pytest.raises(HTTPException) as exc:
        pos_checkout.assert_manual_price_approval(
            session, [item], "Normal", None, sale_mode="detal"
        )
    assert exc.value.status_code == 403
    assert exc.value.detail["code"] == "PRICE_APPROVAL_REQUIRED"


def test_manual_price_one_cent_tolerance_still_allows_single_unit_rounding(session):
    part = _seed_part(session, code="DATA-LOOP-PRICE-CENT")
    item = _price_item(part, quantity=1, price="99.99")
    assert pos_checkout.collect_manual_price_overrides(
        session, [item], "Normal", sale_mode="detal"
    ) == []


def test_manual_price_tolerance_cannot_be_split_across_lines(session):
    """两条各差 0.01 的行（同 编码 不同 brand 不合并）也必须整单合计判定。"""
    part = _seed_part(session, code="DATA-LOOP-PRICE-SPLIT")
    items = [
        _price_item(part, quantity=1, price="99.99", brand="GENERAL"),
        _price_item(part, quantity=1, price="99.99", brand="OTRA"),
    ]
    overrides = pos_checkout.collect_manual_price_overrides(
        session, items, "Normal", sale_mode="detal"
    )
    assert len(overrides) == 2
    with pytest.raises(HTTPException) as exc:
        pos_checkout.assert_manual_price_approval(
            session, items, "Normal", None, sale_mode="detal"
        )
    assert exc.value.detail["code"] == "PRICE_APPROVAL_REQUIRED"


def test_manual_price_large_quantity_discount_blocked_before_stock(
    concurrent_client, concurrent_engine
):
    """API 级：大数量每件 0.01 的差必须 403，且库存/订单都不动。"""
    with Session(concurrent_engine) as s:
        part = _seed_part(s, code="DATA-LOOP-PRICE-API")
        part_id = part.id
    open_cash_shift(concurrent_client)

    payload = {
        "client_name": "Cliente General",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 9999000},
        "items": [{
            "code": "DATA-LOOP-PRICE-API",
            "name": "数据闭环测试件",
            "brand": "GENERAL",
            "quantity": 100000,
            "price": 99.99,
        }],
    }
    res = concurrent_client.post("/api/pos/orders", json=payload)
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "PRICE_APPROVAL_REQUIRED"

    with Session(concurrent_engine) as s:
        assert s.get(Product, part_id).stock == 1000000
        assert s.exec(select(Order)).all() == []


def test_idempotent_replay_response_is_identical_to_first(
    concurrent_client, concurrent_engine
):
    """审计 L1：幂等回放与首次响应共用装配，字段和值必须一致。"""
    with Session(concurrent_engine) as s:
        part = _seed_part(s, code="DATA-LOOP-IDEM", stock=20, price=10.0)
        client = Client(
            name="数据闭环幂等客户",
            client_type="Normal",
            discount_percent=0.0,
            payment_terms=30,
        )
        s.add(client)
        s.commit()
        s.refresh(client)
        client_id = client.id
    open_cash_shift(concurrent_client)

    payload = {
        "client_id": client_id,
        "client_name": "数据闭环幂等客户",
        "payment_method": "Pago_Mixto",
        "sale_mode": "mayor",
        "payment_splits": {"cashUsd": 5.0},
        "request_id": "data-loop-idem-001",
        "items": [{
            "code": "DATA-LOOP-IDEM",
            "name": "数据闭环测试件",
            "brand": "GENERAL",
            "quantity": 2,
            "price": 10.0,
        }],
    }
    first = concurrent_client.post("/api/pos/orders", json=payload)
    retry = concurrent_client.post("/api/pos/orders", json=payload)
    assert first.status_code == 200, first.text
    assert retry.status_code == 200, retry.text
    first_body = first.json()
    retry_body = retry.json()
    assert retry_body.pop("idempotent") is True
    assert retry_body == first_body

    # 这些是旧回放漏掉、前端会用 || 0 兜底的字段
    assert retry_body["client_debt_after"] == 15.0
    assert retry_body["payment_terms"] == 30
    assert retry_body["gross_amount_usd"] == 20.0
    assert retry_body["shift_id"] == first_body["shift_id"]
    assert retry_body["payment_status"] == "PARTIAL"

def test_fiscal_mixed_change_checkout_persists_paid_amount_equal_total(
    concurrent_client, concurrent_engine, monkeypatch
):
    """API 级 F10：混合渠道找零的税票落库后 paid==total，不再负欠款。"""
    monkeypatch.setattr("app.config.IGTF_RATE", 0.03)
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("100")),
    )
    with Session(concurrent_engine) as s:
        part = _seed_part(s, code="DATA-LOOP-IGTF", stock=5, price=100.0)
        buyer = Client(
            name="数据闭环税票客户",
            rif_or_cedula="J-12345678-9",
            client_type="Normal",
        )
        s.add(buyer)
        s.commit()
        s.refresh(buyer)
        buyer_id = buyer.id
    open_cash_shift(concurrent_client)

    payload = {
        "client_id": buyer_id,
        "client_name": "数据闭环税票客户",
        "client_rif": "J-12345678-9",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "document_kind": "FISCAL_INVOICE",
        "payment_splits": {"cashUsd": 100, "cardPos": 5000},
        "igtf_amount": 1.55,
        "items": [{
            "code": "DATA-LOOP-IGTF",
            "name": "数据闭环测试件",
            "brand": "GENERAL",
            "quantity": 1,
            "price": 100.0,
        }],
    }
    res = concurrent_client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["igtf_amount_usd"] == 1.55
    assert data["total_usd"] == 101.55
    assert data["paid_amount_usd"] == 101.55
    assert data["change_usd"] == 48.45
    assert data["payment_status"] == "PAID"

    with Session(concurrent_engine) as s:
        order = s.get(Order, data["order_id"])
        assert order.paid_amount_usd == order.total_usd == 101.55
        assert order.paid_amount_usd <= order.total_usd
