"""采购入库、加权平均成本与供应商付款的边界加固回归。"""

import json
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models import (
    AuditLog,
    InventoryTransaction,
    Product,
    PurchaseOrder,
    Supplier,
    SupplierPaymentAllocation,
)
from app.services.purchase_receive import detect_price_anomalies, process_part_receive
from app.services.supplier_payment import (
    resolve_payment_amount,
    validate_payment_amount,
)


@pytest.mark.parametrize("currency", ["BS", "VES", "CNY"])
@pytest.mark.parametrize("rate", [-5, "-0.01", "NaN", "Infinity"])
def test_payment_rejects_negative_or_non_finite_manual_rate(currency, rate):
    with pytest.raises(HTTPException) as exc:
        resolve_payment_amount(
            currency=currency, amount_paid=100, exchange_rate=rate
        )
    assert exc.value.status_code == 400


def test_cny_zero_rate_is_rejected():
    with pytest.raises(HTTPException) as exc:
        resolve_payment_amount(currency="CNY", amount_paid=100, exchange_rate=0)
    assert exc.value.status_code == 400


@pytest.mark.parametrize("amount", [0, -10, "NaN", "Infinity", "abc"])
def test_payment_rejects_non_positive_or_non_finite_original_amount(amount):
    with pytest.raises(HTTPException) as exc:
        resolve_payment_amount(currency="USD", amount_paid=amount)
    assert exc.value.status_code == 400


def test_validate_payment_amount_rejects_non_finite_values():
    with pytest.raises(HTTPException) as exc:
        validate_payment_amount(Decimal("NaN"), Decimal("100"))
    assert exc.value.status_code == 400


def test_price_anomaly_compares_taxed_cost_to_taxed_baseline(session):
    session.add(
        Product(
            code="TAX-ANOM-1",
            name="Producto con IVA",
            brand="GENERAL",
            stock=10,
            price=50.0,
            cost_price=11.6,
        )
    )
    session.commit()

    row = {
        "item": {
            "code": "TAX-ANOM-1",
            "name": "Producto con IVA",
            "brand": "GENERAL",
            "unit_price": 14.0,
        },
        # 14.00 * 1.16 = 16.24；含税涨幅 (16.24-11.60)/11.60 = 40%
        "unit_cost": 16.24,
    }
    anomalies = detect_price_anomalies(session, [row])
    assert len(anomalies) == 1
    assert anomalies[0]["unit_price"] == 16.24
    assert abs(anomalies[0]["deviation_pct"] - 40.0) < 0.01
    assert anomalies[0]["requires_admin"] is False


def test_receive_price_anomaly_uses_taxed_cost_via_api(client, session):
    session.add(
        Product(
            code="TAX-ANOM-2",
            name="Producto con IVA API",
            brand="GENERAL",
            stock=10,
            price=50.0,
            cost_price=11.6,
        )
    )
    session.commit()

    created = client.post(
        "/api/purchase-orders",
        json={
            "supplier_name": "Proveedor anomalía IVA",
            "po_no": "PO-TAX-ANOM-1",
            "iva_amount_usd": 2.24,
            "igtf_amount_usd": 0.0,
            "items": [
                {
                    "code": "TAX-ANOM-2",
                    "brand": "GENERAL",
                    "name": "Producto con IVA API",
                    "quantity": 1,
                    "unit_price": 14.0,
                }
            ],
        },
    )
    assert created.status_code == 200, created.text
    po_id = created.json()["po_id"]

    payload = {
        "confirm_price_anomaly": False,
        "items": [{"code": "TAX-ANOM-2", "brand": "GENERAL", "quantity": 1}],
    }
    res = client.post(f"/api/purchase-orders/{po_id}/receive", json=payload)
    assert res.status_code == 409, res.text
    detail = res.json()["detail"]
    assert detail["code"] == "PURCHASE_PRICE_ANOMALY"
    assert abs(detail["items"][0]["deviation_pct"] - 40.0) < 0.01

    confirmed = client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={**payload, "confirm_price_anomaly": True},
    )
    assert confirmed.status_code == 200, confirmed.text


def test_weighted_cost_uses_non_negative_stock_baseline(session):
    session.add(
        Product(
            code="NEG-STOCK-1",
            name="Producto stock negativo",
            brand="GENERAL",
            stock=-2,
            cost_price=100.0,
            price=50.0,
        )
    )
    session.commit()

    process_part_receive(
        session,
        {
            "code": "NEG-STOCK-1",
            "name": "Producto stock negativo",
            "brand": "GENERAL",
            "quantity": 5,
            "unit_price": 10.0,
            "line_total": 50.0,
        },
        "Proveedor stock",
        "tester",
    )
    session.commit()
    session.expire_all()

    part = session.exec(
        select(Product).where(Product.code == "NEG-STOCK-1")
    ).one()
    assert float(part.stock) == 3
    # 原库存按 max(-2, 0)=0 截断：新成本应为本次进价 10，而不是 (-200+50)/3。
    assert abs(part.cost_price - 10.0) < 0.001


def test_partial_receives_do_not_drift_from_po_total(client, session):
    created = client.post(
        "/api/purchase-orders",
        json={
            "supplier_name": "Proveedor drift",
            "po_no": "PO-DRIFT-TAX-1",
            "iva_amount_usd": 0.16,
            "igtf_amount_usd": 0.04,
            "items": [
                {
                    "code": "DRIFT-001",
                    "brand": "GENERAL",
                    "name": "Producto drift",
                    "quantity": 3,
                    "unit_price": 0.33,
                }
            ],
        },
    )
    assert created.status_code == 200, created.text
    po_id = created.json()["po_id"]

    received_now_total = 0.0
    for _ in range(3):
        res = client.post(
            f"/api/purchase-orders/{po_id}/receive",
            json={
                "confirm_price_anomaly": True,
                "items": [
                    {"code": "DRIFT-001", "brand": "GENERAL", "quantity": 1}
                ],
            },
        )
        assert res.status_code == 200, res.text
        received_now_total += float(res.json()["received_now_usd"])

    session.expire_all()
    po = session.get(PurchaseOrder, po_id)
    supplier = session.get(Supplier, po.supplier_id)
    assert abs(po.total_amount_usd - 1.19) < 1e-9
    assert abs(received_now_total - 1.19) < 1e-9
    assert abs(po.received_amount_usd - 1.19) < 1e-9
    assert abs(supplier.debt_usd - 1.19) < 1e-9

    part = session.exec(select(Product).where(Product.code == "DRIFT-001")).one()
    assert float(part.stock) == 3
    txs = session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_id == part.id)
    ).all()
    assert abs(sum(float(tx.total_amount) for tx in txs) - 1.19) < 1e-9


def test_manual_allocation_uses_half_up_cent_rounding(client, session):
    sup = Supplier(name="Proveedor precisión manual", debt_usd=100.0)
    session.add(sup)
    session.commit()
    session.refresh(sup)
    po = PurchaseOrder(
        po_no="PO-MAN-PRECISION",
        supplier_id=sup.id,
        status="RECEIVED",
        payment_status="UNPAID",
        total_amount_usd=100.0,
        received_amount_usd=100.0,
        items_json="[]",
    )
    session.add(po)
    session.commit()
    session.refresh(po)

    res = client.post(
        f"/api/suppliers/{sup.id}/pay",
        json={
            "amount_paid": 1.01,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "allocation_mode": "MANUAL",
            "allocations": [
                {"purchase_order_id": po.id, "amount_usd": 1.005}
            ],
            "attachment_url": "/uploads/test.pdf",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["allocations"][0]["amount"] == 1.01
    assert abs(body["remaining_debt"] - 98.99) < 1e-9

    session.expire_all()
    po_db = session.get(PurchaseOrder, po.id)
    assert po_db.paid_amount_usd == 1.01
    assert po_db.payment_status == "PARTIAL"
    alloc = session.exec(
        select(SupplierPaymentAllocation).where(
            SupplierPaymentAllocation.purchase_order_id == po.id
        )
    ).one()
    assert alloc.amount_usd == 1.01
    sup_db = session.get(Supplier, sup.id)
    assert abs(sup_db.debt_usd - 98.99) < 1e-9


def test_supplier_debt_atomic_writeoff_accepts_float_tolerance(client, session):
    sup = Supplier(name="Proveedor deuda flotante", debt_usd=99.996)
    session.add(sup)
    session.commit()
    session.refresh(sup)

    res = client.post(
        f"/api/suppliers/{sup.id}/pay",
        json={
            "amount_paid": 100.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "attachment_url": "/uploads/test.pdf",
        },
    )
    assert res.status_code == 200, res.text
    assert abs(res.json()["remaining_debt"]) < 0.005

    session.expire_all()
    sup_db = session.get(Supplier, sup.id)
    # 差额在 0.005 容差内，欠款钳制为 0 而不是负数或 409。
    assert abs(sup_db.debt_usd) < 1e-9


def test_supplier_create_and_delete_are_audited(client, session):
    res = client.post(
        "/api/suppliers",
        json={
            "name": "Proveedor auditado",
            "contact_person": "Ana",
            "phone": "555-0100",
            "rif_or_cedula": "J-100",
            "address": "Calle 1",
        },
    )
    assert res.status_code == 200, res.text
    sid = res.json()["id"]

    session.expire_all()
    create_log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "CREATE_SUPPLIER")
        .order_by(AuditLog.id.desc())
    ).first()
    assert create_log is not None
    assert "Proveedor auditado" in create_log.details
    assert json.loads(create_log.after_json)["rif_or_cedula"] == "J-100"

    deleted = client.delete(f"/api/suppliers/{sid}")
    assert deleted.status_code == 200, deleted.text

    session.expire_all()
    delete_log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "DELETE_SUPPLIER")
        .order_by(AuditLog.id.desc())
    ).first()
    assert delete_log is not None
    assert str(sid) in delete_log.details
    assert "Proveedor auditado" in delete_log.details
    assert json.loads(delete_log.before_json)["name"] == "Proveedor auditado"
