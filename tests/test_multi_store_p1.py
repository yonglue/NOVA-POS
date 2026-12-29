"""多店多仓 P1 底座：默认门店/仓库/账套 + 按仓库存真源守门。"""

from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models import (
    InventoryBalance,
    InventoryTransaction,
    Ledger,
    Product,
    Store,
    Warehouse,
)
from app.services.inventory_balance import (
    apply_balance_delta,
    assert_balances_match_product_stock,
    ensure_default_context,
    get_default_warehouse_id,
    get_or_create_balance,
    transfer_between_warehouses,
)


def _create_part(client, code="P1-1", stock=10, cost="2.00"):
    resp = client.post(
        "/api/parts/json",
        json={
            "code": code,
            "name": f"Producto {code}",
            "brand": "GENERAL",
            "category": "General",
            "stock": stock,
            "price": "10.00",
            "cost_price": cost,
            "tax_rate": "0.16",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["id"]


def test_default_context_seeded_and_bound(session):
    store, warehouse, ledger = ensure_default_context(session)
    assert store.code == "S01"
    assert warehouse.code == "W-S01"
    assert warehouse.kind == "STORE"
    assert store.default_warehouse_id == warehouse.id
    assert store.ledger_id == ledger.id
    assert ledger.kind == "STORE"
    # 总部账套同时存在
    hq = session.exec(select(Ledger).where(Ledger.code == "L-HQ")).one()
    assert hq.kind == "HQ"


def test_part_initial_stock_lands_in_default_warehouse(client, session):
    part_id = _create_part(client, "P1-INIT", stock=10)
    session.expire_all()
    part = session.get(Product, part_id)
    wid = get_default_warehouse_id(session)
    balance = session.exec(
        select(InventoryBalance).where(InventoryBalance.product_id == part_id)
    ).one()
    assert balance.warehouse_id == wid
    assert balance.qty == Decimal("10.0000")
    assert balance.avg_cost == Decimal("2.0000")
    assert part.stock == Decimal("10.0000")
    tx = session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_id == part_id)
    ).first()
    assert tx.warehouse_id == wid
    assert assert_balances_match_product_stock(session, part_id) == []


def test_outbound_respects_reserved_available_qty(client, session):
    part_id = _create_part(client, "P1-RESERVE", stock=10)
    session.expire_all()
    part = session.get(Product, part_id)
    wid = get_default_warehouse_id(session)
    balance = get_or_create_balance(session, part, wid)
    balance.reserved_qty = Decimal("8")
    session.add(balance)
    session.commit()

    resp = client.post(
        "/api/transactions",
        json={
            "type": "OUT",
            "part_code": "P1-RESERVE",
            "part_name": "Producto P1-RESERVE",
            "quantity": 3,
            "unit_price": 2.0,
            "customer_or_supplier": "Cliente",
        },
    )
    assert resp.status_code == 400, resp.text
    session.expire_all()
    assert session.get(Product, part_id).stock == Decimal("10.0000")
    assert assert_balances_match_product_stock(session, part_id) == []

    # 可用量 2 之内允许出库
    ok = client.post(
        "/api/transactions",
        json={
            "type": "OUT",
            "part_code": "P1-RESERVE",
            "part_name": "Producto P1-RESERVE",
            "quantity": 2,
            "unit_price": 2.0,
            "customer_or_supplier": "Cliente",
        },
    )
    assert ok.status_code == 200, ok.text
    session.expire_all()
    part = session.get(Product, part_id)
    assert part.stock == Decimal("8.0000")
    assert assert_balances_match_product_stock(session, part_id) == []


def test_weighted_cost_and_guard(session):
    part = Product(code="P1-COST", name="Costo", stock=0, price=10.0, cost_price=0)
    session.add(part)
    session.commit()
    session.refresh(part)
    wid = get_default_warehouse_id(session)
    apply_balance_delta(
        session, part, delta=Decimal("4"), warehouse_id=wid, inbound_unit_cost=Decimal("5")
    )
    apply_balance_delta(
        session, part, delta=Decimal("6"), warehouse_id=wid, inbound_unit_cost=Decimal("8")
    )
    session.commit()
    bal = get_or_create_balance(session, part, wid)
    assert bal.qty == Decimal("10.0000")
    # (4*5 + 6*8) / 10 = 6.8
    assert bal.avg_cost == Decimal("6.8000")
    assert part.stock == Decimal("10.0000")
    assert assert_balances_match_product_stock(session, part.id) == []


def test_oversell_rejected_and_transfer_between_warehouses(session):
    part = Product(code="P1-XFER", name="Transfer", stock=5, price=10.0, cost_price=2)
    session.add(part)
    session.commit()
    session.refresh(part)
    wid = get_default_warehouse_id(session)
    get_or_create_balance(session, part, wid)
    with pytest.raises(HTTPException):
        apply_balance_delta(session, part, delta=Decimal("-6"), warehouse_id=wid)
    # 第二家仓：调拨 3 件平移成本，合计不变
    wh2 = Warehouse(code="W-TEST-2", name="Almacén 2", kind="REGION")
    session.add(wh2)
    session.commit()
    session.refresh(wh2)
    source, target = transfer_between_warehouses(
        session,
        part,
        from_warehouse_id=wid,
        to_warehouse_id=wh2.id,
        quantity=Decimal("3"),
    )
    assert source.qty == Decimal("2.0000")
    assert target.qty == Decimal("3.0000")
    assert target.avg_cost == source.avg_cost
    assert part.stock == Decimal("5.0000")
    assert assert_balances_match_product_stock(session, part.id) == []