"""Regression tests for POS money-calculation edge cases."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models import Order, OrderItem
from app.routers.pos_order_history import _serialize_order_items
from app.services.pos_order_calculation import compute_order_totals


def test_detal_rejects_one_cent_short_payment_after_quantization():
    """Because both total_usd and collected_usd are quantized to 0.01,
    a 0.008 USD shortfall rounds to 0.01 USD and Detal rejects it cleanly."""
    with pytest.raises(HTTPException) as exc:
        compute_order_totals(
            sale_mode="detal",
            client=None,
            client_name="Cliente General",
            bcv_rate=Decimal("50.00"),
            goods_total=Decimal("10.00"),
            payment_method="Cash_BS",
            payment_splits={
                "cashUsd": 0,
                "cardPos": 0,
                "biopago": 0,
                "pagoMovil": 0,
                "cashBs": 499.60,
            },
            document_kind="internal",
            declared_igtf=Decimal("0.00"),
            payment_terms_days=None,
        )
    assert exc.value.status_code == 400


def test_detal_sub_half_cent_bs_shortfall_rounds_to_paid():
    """A sub-half-cent shortfall (<=0.005 USD) quantizes to full collected_usd."""
    totals = compute_order_totals(
        sale_mode="detal",
        client=None,
        client_name="Cliente General",
        bcv_rate=Decimal("50.00"),
        goods_total=Decimal("10.00"),
        payment_method="Cash_BS",
        payment_splits={
            "cashUsd": 0,
            "cardPos": 0,
            "biopago": 0,
            "pagoMovil": 0,
            "cashBs": 499.80,  # 9.996 USD -> quantizes to 10.00 USD
        },
        document_kind="internal",
        declared_igtf=Decimal("0.00"),
        payment_terms_days=None,
    )
    assert totals.debt_amount == Decimal("0.00")
    assert totals.collected_usd == Decimal("10.00")
    assert totals.payment_status == "PAID"


def test_serialize_order_items_zero_base_subtotal_does_not_double_count_tax(tmp_path):
    """base_subtotal_usd == 0.0 must not fall back to subtotal_usd and double-count tax."""
    from sqlmodel import Session, SQLModel, create_engine

    eng = create_engine(f"sqlite:///{tmp_path}/hist.db")
    wanted = ("products", "units")
    tables = [t for name, t in SQLModel.metadata.tables.items() if name in wanted]
    SQLModel.metadata.create_all(eng, tables=tables)

    item = OrderItem(
        id=1,
        order_id=1,
        part_id=None,
        code="SKU-ZERO",
        name="Zero Base",
        quantity=1,
        price_usd=1.16,
        subtotal_usd=1.16,
        base_subtotal_usd=0.0,
        tax_subtotal_usd=0.16,
        refunded_amount_usd=0.0,
        refunded_quantity=0,
    )
    order = Order(
        id=1,
        order_no="ORD-1",
        client_name="Cliente General",
        payment_method="Cash_USD",
        total_usd=0.16,
        igtf_amount_usd=0.0,
    )
    order.items = [item]
    actor = SimpleNamespace(username="tester", role="super_admin", permissions=["*"])

    with Session(eng) as s:
        out = _serialize_order_items(s, [order], actor)
    assert out[1][0]["refundable_amount_usd"] == 0.16
