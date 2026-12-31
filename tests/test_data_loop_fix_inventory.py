"""数据闭环审计修复的回归测试（库存链 + 供应商付款幂等）。"""

import json
import os
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy import update
from sqlmodel import Session, select

from app.models import (
    InventoryBalance,
    InventoryTransaction,
    Product,
    PurchaseOrder,
    Supplier,
    SupplierPaymentRecord,
)
from app.services.inventory_balance import ensure_default_context
from tests.concurrent_helpers import run_concurrently


def _create_part(client, code, stock=10, price="10.00", cost="1.00", tax="0.16"):
    response = client.post(
        "/api/parts/json",
        json={
            "code": code,
            "name": f"Producto {code}",
            "brand": "GENERAL",
            "category": "General",
            "stock": stock,
            "price": price,
            "cost_price": cost,
            "tax_rate": tax,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _manual_out(client, code, qty=2):
    response = client.post(
        "/api/transactions",
        json={
            "type": "OUT",
            "part_code": code,
            "part_name": f"Producto {code}",
            "quantity": qty,
            "unit_price": 1.0,
            "customer_or_supplier": "Cliente",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_manual_reversal_single_shot_409(client, session):
    part_id = _create_part(client, "FIX-REV-1", stock=10)
    tx_id = _manual_out(client, "FIX-REV-1", 2)
    first = client.delete(f"/api/transactions/{tx_id}")
    assert first.status_code == 200, first.text
    second = client.delete(f"/api/transactions/{tx_id}")
    assert second.status_code == 409, second.text
    assert second.json()["detail"]["code"] == "TX_ALREADY_REVERSED"
    session.expire_all()
    assert session.get(Product, part_id).stock == Decimal("10.0000")
    rows = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.part_id == part_id)
        .order_by(InventoryTransaction.id)
    ).all()
    assert sum(1 for row in rows if row.customer_or_supplier.startswith("REVERSAL")) == 1
    signed = sum(
        row.quantity if row.type in ("IN", "REFUND", "PURCHASE_RECEIVE") else -row.quantity
        for row in rows
    )
    assert signed == Decimal("10.0000")


def test_manual_reversal_request_id_replays_without_second_reversal(client, session):
    part_id = _create_part(client, "FIX-REV-2", stock=10)
    tx_id = _manual_out(client, "FIX-REV-2", 2)
    headers = {"X-Request-Id": "fix-rev-idem-001"}
    first = client.delete(f"/api/transactions/{tx_id}", headers=headers)
    assert first.status_code == 200, first.text
    replay = client.delete(f"/api/transactions/{tx_id}", headers=headers)
    assert replay.status_code == 200, replay.text
    assert replay.json().get("idempotent") is True
    session.expire_all()
    assert session.get(Product, part_id).stock == Decimal("10.0000")
    again = client.delete(f"/api/transactions/{tx_id}")
    assert again.status_code == 409, again.text
    rows = session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_id == part_id)
    ).all()
    assert sum(1 for row in rows if row.customer_or_supplier.startswith("REVERSAL")) == 1


def test_manual_reversal_uses_part_id_after_code_change(client, session):
    part_id = _create_part(client, "FIX-RENAME-OLD", stock=10)
    tx_id = _manual_out(client, "FIX-RENAME-OLD", 2)
    rename = client.put(
        f"/api/parts/{part_id}/json",
        json={
            "code": "FIX-RENAME-NEW",
            "name": "Producto FIX-RENAME-OLD",
            "brand": "GENERAL",
            "category": "General",
            "stock": 8,
            "expected_stock": 8,
            "price": "10.00",
            "tax_rate": "0.16",
        },
    )
    assert rename.status_code == 200, rename.text
    # 旧 编码 被另一个商品重新占用；撤销旧流水不能去改这个新商品。
    other = client.post(
        "/api/parts/json",
        json={
            "code": "FIX-RENAME-OLD",
            "name": "Otro producto mismo 编码",
            "brand": "OTRA",
            "category": "General",
            "stock": 5,
            "price": "10.00",
            "cost_price": "1.00",
            "tax_rate": "0.16",
        },
    )
    assert other.status_code == 200, other.text
    other_id = other.json()["id"]
    deleted = client.delete(f"/api/transactions/{tx_id}")
    assert deleted.status_code == 200, deleted.text
    session.expire_all()
    assert session.get(Product, part_id).stock == Decimal("10.0000")
    assert session.get(Product, other_id).stock == Decimal("5.0000")
    reversal = session.get(InventoryTransaction, deleted.json()["reversal_id"])
    assert reversal is not None and reversal.part_id == part_id


def test_po_duplicate_lines_rejected_on_create(client, session):
    item = {
        "code": "FIX-PO-DUP-1",
        "name": "Artículo duplicado",
        "brand": "GENERAL",
        "quantity": 5,
        "unit_price": "10.00",
    }
    duplicate = {**item, "code": " fix-po-dup-1 ", "brand": "general"}
    response = client.post(
        "/api/purchase-orders",
        json={"supplier_name": "Proveedor Duplicado", "items": [item, duplicate]},
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"]["code"] == "PO_DUPLICATE_ITEM"
    assert session.exec(select(PurchaseOrder)).all() == []


def test_legacy_duplicate_po_lines_are_aggregated_on_receive(client, session):
    sup = Supplier(name="Proveedor Legado Duplicado", debt_usd=0.0)
    session.add(sup)
    session.commit()
    session.refresh(sup)
    items = [
        {"code": "FIX-PO-LEGACY", "brand": "GENERAL", "name": "Legacy duplicado",
         "quantity": 5, "unit_price": 10.0, "line_total": 50.0},
        {"code": "FIX-PO-LEGACY", "brand": "GENERAL", "name": "Legacy duplicado",
         "quantity": 5, "unit_price": 10.0, "line_total": 50.0},
    ]
    po = PurchaseOrder(
        po_no="PO-FIX-DUP-LEGACY",
        supplier_id=sup.id,
        status="PENDING",
        base_amount_usd=100.0,
        total_amount_usd=100.0,
        items_json=json.dumps(items),
    )
    session.add(po)
    session.commit()
    session.refresh(po)
    response = client.post(f"/api/purchase-orders/{po.id}/receive", json={})
    assert response.status_code == 200, response.text
    assert response.json()["po_status"] == "RECEIVED"
    assert response.json()["received_now_usd"] == 100.0
    session.expire_all()
    po = session.get(PurchaseOrder, po.id)
    assert po.status == "RECEIVED"
    assert po.received_amount_usd == 100.0
    part = session.exec(select(Product).where(Product.code == "FIX-PO-LEGACY")).one()
    assert part.stock == Decimal("10.0000")
    assert session.get(Supplier, sup.id).debt_usd == 100.0


def test_legacy_expected_stock_omitted_edit_records_actual_ledger_delta(
    client, session, monkeypatch
):
    from app.routers import parts_crud as parts_router

    part_id = _create_part(client, "FIX-LEGACY-EDIT", stock=10)
    fired = {"done": False}

    def interleave(db_session, code, brand, exclude_id=None):
        if fired["done"]:
            return
        fired["done"] = True
        # 模拟保存读取 old_stock 之后，另一事务卖掉 1 件并已记账。
        db_session.exec(
            update(Product)
            .where(Product.id == part_id)
            .values(stock=Product.stock - 1)
            .execution_options(synchronize_session=False)
        )
        # P1 多仓：库存真源在 inventory_balances，模拟并发出库需同步扣减仓余额。
        db_session.exec(
            update(InventoryBalance)
            .where(InventoryBalance.product_id == part_id)
            .values(qty=InventoryBalance.qty - 1)
            .execution_options(synchronize_session=False)
        )
        db_session.add(
            InventoryTransaction(
                part_id=part_id,
                part_code="FIX-LEGACY-EDIT",
                part_name="Producto FIX-LEGACY-EDIT",
                type="OUT",
                quantity=1,
                balance_after=9,
                unit_price=1.0,
                total_amount=1.0,
                customer_or_supplier="Cliente",
                reason="POS: 1 Unidad",
            )
        )
        db_session.flush()

    monkeypatch.setattr(parts_router, "_ensure_unique_code_brand", interleave)
    response = client.put(
        f"/api/parts/{part_id}/json",
        json={
            "code": "FIX-LEGACY-EDIT",
            "name": "Producto FIX-LEGACY-EDIT",
            "brand": "GENERAL",
            "category": "General",
            "stock": 12,
            "price": "10.00",
            "tax_rate": "0.16",
        },  # 故意不传 expected_stock：旧客户端差值路径
    )
    assert response.status_code == 200, response.text
    session.expire_all()
    assert session.get(Product, part_id).stock == Decimal("11.0000")
    rows = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.part_id == part_id)
        .order_by(InventoryTransaction.id)
    ).all()
    assert [(r.type, r.quantity, r.balance_after) for r in rows] == [
        ("IN", Decimal("10.0000"), Decimal("10.0000")),
        ("OUT", Decimal("1.0000"), Decimal("9.0000")),
        ("IN", Decimal("2.0000"), Decimal("11.0000")),
    ]
    signed = sum(
        r.quantity if r.type in ("IN", "REFUND", "PURCHASE_RECEIVE") else -r.quantity
        for r in rows
    )
    assert signed == Decimal("11.0000")


def test_transactions_date_filter_uses_caracas_business_day(client, session):
    late_nov1 = InventoryTransaction(
        type="IN", part_code="FIX-TZ", part_name="TZ", quantity=1,
        unit_price=1.0, total_amount=1.0, customer_or_supplier="Prov",
        timestamp=datetime(2026, 11, 2, 2, 0, 0),
    )
    early_nov2 = InventoryTransaction(
        type="IN", part_code="FIX-TZ", part_name="TZ", quantity=1,
        unit_price=1.0, total_amount=1.0, customer_or_supplier="Prov",
        timestamp=datetime(2026, 11, 2, 4, 0, 0),
    )
    session.add(late_nov1)
    session.add(early_nov2)
    session.commit()
    session.refresh(late_nov1)
    session.refresh(early_nov2)
    nov1 = client.get(
        "/api/transactions",
        params={"start_date": "2026-11-01", "end_date": "2026-11-01"},
    )
    assert nov1.status_code == 200, nov1.text
    assert nov1.json()["total"] == 1
    assert nov1.json()["items"][0]["id"] == late_nov1.id
    nov2 = client.get(
        "/api/transactions",
        params={"start_date": "2026-11-02", "end_date": "2026-11-02"},
    )
    assert nov2.status_code == 200, nov2.text
    assert nov2.json()["total"] == 1
    assert nov2.json()["items"][0]["id"] == early_nov2.id
    assert client.get("/api/transactions", params={"start_date": "bad"}).status_code == 400


def test_mobile_stock_in_sets_batch_no(client, session):
    part_id = _create_part(client, "FIX-MOBILE-1", stock=5)
    response = client.post(
        "/api/inventory/stock-in",
        json={"items": [{"part_id": part_id, "quantity": 3}]},
    )
    assert response.status_code == 200, response.text
    session.expire_all()
    tx = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.part_id == part_id)
        .order_by(InventoryTransaction.id.desc())
    ).first()
    assert tx is not None
    assert tx.batch_no and tx.batch_no.startswith("MOBILE-IN-")
    assert tx.type == "PURCHASE_RECEIVE"
    assert tx.quantity == Decimal("3.0000")
    assert tx.balance_after == Decimal("8.0000")
    assert tx.kind == "mobile_in"


def _supplier(session, name, debt=100.0):
    sup = Supplier(name=name, debt_usd=debt)
    session.add(sup)
    session.commit()
    session.refresh(sup)
    return sup.id


def _payment_body(amount=10.0, request_id="fix-supplier-pay-idem-1"):
    return {
        "amount_paid": amount,
        "currency": "USD",
        "payment_method": "Cash_USD",
        "attachment_url": "/uploads/test.pdf",
        "request_id": request_id,
    }


def test_supplier_payment_request_id_checks_supplier_and_payload(client, session):
    a = _supplier(session, "Sup pago idem A", 100.0)
    b = _supplier(session, "Sup pago idem B", 100.0)
    body = _payment_body(10.0)
    first = client.post(f"/api/suppliers/{a}/pay", json=body)
    assert first.status_code == 200, first.text
    replay = client.post(f"/api/suppliers/{a}/pay", json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json().get("idempotent") is True
    wrong_supplier = client.post(f"/api/suppliers/{b}/pay", json=body)
    assert wrong_supplier.status_code == 409, wrong_supplier.text
    wrong_payload = client.post(
        f"/api/suppliers/{a}/pay", json=_payment_body(20.0)
    )
    assert wrong_payload.status_code == 409, wrong_payload.text
    session.expire_all()
    assert len(session.exec(select(SupplierPaymentRecord)).all()) == 1
    assert session.get(Supplier, a).debt_usd == 90.0
    assert session.get(Supplier, b).debt_usd == 100.0


def test_supplier_payment_same_request_id_concurrent_returns_replay(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Sup pago idem concurrente", debt_usd=1000.0)
        s.add(sup)
        s.commit()
        s.refresh(sup)
        sup_id = sup.id
    body = _payment_body(100.0, "fix-supplier-pay-concurrent-1")

    def call():
        r = concurrent_client.post(f"/api/suppliers/{sup_id}/pay", json=body)
        return ("OK", r.status_code, r.text[:200])

    results = run_concurrently(call, n=2)
    statuses = [r[1] for r in results if r and r[0] == "OK"]
    assert statuses == [200, 200], results
    with Session(concurrent_engine) as s:
        records = s.exec(select(SupplierPaymentRecord)).all()
        assert len(records) == 1
        assert s.get(Supplier, sup_id).debt_usd == 900.0


def test_manual_reversal_concurrent_only_once(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        part = Product(
            code="FIX-REV-CONC", name="Producto FIX-REV-CONC", brand="GENERAL",
            stock=10, price=10.0, cost_price=1.0, tax_rate=0.16,
        )
        s.add(part)
        s.commit()
        s.refresh(part)
        part_id = part.id
    created = concurrent_client.post(
        "/api/transactions",
        json={"type": "OUT", "part_code": "FIX-REV-CONC", "part_name": "Producto FIX-REV-CONC",
              "quantity": 2, "unit_price": 1.0, "customer_or_supplier": "Cliente"},
    )
    assert created.status_code == 200, created.text
    tx_id = created.json()["id"]

    def call():
        r = concurrent_client.delete(f"/api/transactions/{tx_id}")
        return r.status_code

    results = run_concurrently(call, n=2)
    codes = sorted(r for r in results if isinstance(r, int))
    assert codes == [200, 409], results
    with Session(concurrent_engine) as s:
        assert s.get(Product, part_id).stock == Decimal("10.0000")
        rows = s.exec(
            select(InventoryTransaction).where(InventoryTransaction.part_id == part_id)
        ).all()
        assert sum(1 for row in rows if row.customer_or_supplier.startswith("REVERSAL")) == 1


def test_purchase_receive_same_request_id_concurrent_replays_once(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Proveedor receive concurrente", debt_usd=0.0)
        s.add(sup)
        s.commit()
        s.refresh(sup)
        sup_id = sup.id
        items = [{
            "code": "FIX-RCV-CONC", "brand": "GENERAL", "name": "Receive concurrente",
            "quantity": 10, "unit_price": 10.0, "line_total": 100.0,
        }]
        po = PurchaseOrder(
            po_no="PO-FIX-RCV-CONC", supplier_id=sup_id, status="PENDING",
            base_amount_usd=100.0, total_amount_usd=100.0,
            items_json=json.dumps(items),
        )
        s.add(po)
        # 迁移后的真实库已预置默认门店/仓库/账套；并发测试建库用 create_all，
        # 这里补齐，避免两个并发收货线程在默认账套创建上先发生唯一约束冲突。
        ensure_default_context(s)
        s.commit()
        s.refresh(po)
        po_id = po.id
    body = {
        "request_id": "fix-receive-concurrent-idem-1",
        "items": [{"code": "FIX-RCV-CONC", "brand": "GENERAL", "quantity": 4}],
    }

    def call():
        r = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json=body)
        return r.status_code

    results = run_concurrently(call, n=2)
    assert results == [200, 200], results
    with Session(concurrent_engine) as s:
        assert s.get(PurchaseOrder, po_id).status == "PARTIALLY_RECEIVED"
        assert s.get(PurchaseOrder, po_id).received_amount_usd == 40.0
        part = s.exec(select(Product).where(Product.code == "FIX-RCV-CONC")).one()
        assert part.stock == Decimal("4.0000")
        assert s.get(Supplier, sup_id).debt_usd == 40.0
        txs = s.exec(
            select(InventoryTransaction).where(InventoryTransaction.part_id == part.id)
        ).all()
        assert len(txs) == 1 and txs[0].quantity == Decimal("4.0000")


@pytest.mark.skipif(
    os.getenv("TEST_DB_URL") is None,
    reason="同 request_id 并发回放依赖行锁；SQLite 下 FOR UPDATE 失效，第二个请求会正确报 409 需重盘",
)
def test_stock_audit_same_request_id_concurrent_replays_once(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as s:
        part = Product(
            code="FIX-AUDIT-CONC", name="Audit concurrencia", brand="GENERAL",
            stock=10, price=10.0, cost_price=1.0, tax_rate=0.16,
        )
        s.add(part)
        s.commit()
        s.refresh(part)
        part_id = part.id
    body = {
        "request_id": "fix-audit-concurrent-idem-1",
        "items": [{"part_id": part_id, "expected_stock": 10, "actual_stock": 7, "reason": "x"}],
        "reason": "x",
    }

    def call():
        r = concurrent_client.post("/api/inventory/audit", json=body)
        return r.status_code

    results = run_concurrently(call, n=2)
    assert results == [200, 200], results
    with Session(concurrent_engine) as s:
        assert s.get(Product, part_id).stock == Decimal("7.0000")
        rows = s.exec(
            select(InventoryTransaction).where(InventoryTransaction.part_id == part_id)
        ).all()
        assert len(rows) == 1
        assert rows[0].type == "OUT" and rows[0].quantity == Decimal("3.0000")


def test_stock_audit_conflict_detail_is_json_serializable(session):
    """锁内复核冲突要能以 409 返回：Decimal 直接进 detail 会变成 500。"""
    from fastapi import HTTPException
    from app.deps import Actor
    from app.services.stock import StockLine, apply_stock_lines

    part = Product(
        code="FIX-AUDIT-JSON", name="Conflicto serializable", brand="GENERAL",
        stock=7, price=10.0, cost_price=1.0, tax_rate=0.16,
    )
    session.add(part)
    session.commit()
    session.refresh(part)

    with pytest.raises(HTTPException) as excinfo:
        apply_stock_lines(
            session,
            actor=Actor(username="tester", role="super_admin", permissions=["*"]),
            lines=[
                StockLine(
                    part_id=part.id,
                    target_stock=Decimal("5"),
                    expected_stock=Decimal("10"),
                    unit_price=1.0,
                    reason="x",
                )
            ],
        )
    assert excinfo.value.status_code == 409
    payload = excinfo.value.detail
    assert payload["code"] == "AUDIT_STOCK_CONFLICT"
    # 必须能原样序列化进响应体
    json.dumps(payload)
    assert isinstance(payload["conflicts"][0]["expected_stock"], float)
