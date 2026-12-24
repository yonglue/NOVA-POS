"""全库账实核对（只读体检）回归。"""

from datetime import datetime
from decimal import Decimal

from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    InventoryTransaction,
    Order,
    OrderItem,
    Product,
    PurchaseOrder,
    Supplier,
)
from app.services.integrity_check import run_integrity_check


def _order(**kw) -> Order:
    base = dict(
        client_name="QA",
        operator="qa",
        payment_method="Cash_USD",
        bcv_rate=930.0,
        total_bs=0.0,
        paid_at_sale_usd=0.0,
        paid_amount_usd=0.0,
        status="COMPLETED",
        created_at=datetime(2026, 11, 20, 10, 0),
    )
    base.update(kw)
    return Order(**base)


def _item(order_id: int, subtotal: float, **kw) -> OrderItem:
    base = dict(
        order_id=order_id,
        code="IT-1",
        name="Item",
        quantity=Decimal("1"),
        price_usd=subtotal,
        subtotal_usd=subtotal,
    )
    base.update(kw)
    return OrderItem(**base)


def _tx(part, tx_type: str, qty: float, **kw) -> InventoryTransaction:
    base = dict(
        part_id=part.id,
        part_code=part.code,
        part_name=part.name,
        type=tx_type,
        quantity=Decimal(str(qty)),
        unit_price=1.0,
        total_amount=qty,
        customer_or_supplier="QA",
    )
    base.update(kw)
    return InventoryTransaction(**base)


def _po(supplier_id: int, po_no: str, **kw) -> PurchaseOrder:
    base = dict(
        po_no=po_no,
        supplier_id=supplier_id,
        status="RECEIVED",
        total_amount_usd=100.0,
        received_amount_usd=100.0,
        paid_amount_usd=0.0,
        items_json="[]",
    )
    base.update(kw)
    return PurchaseOrder(**base)


def test_integrity_check_empty_database_is_healthy(client):
    res = client.get("/api/system/integrity-check")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["healthy"] is True
    assert set(body["checks"]) == {
        "client_debt",
        "supplier_debt",
        "inventory",
        "order_total",
        "order_paid",
    }
    assert all(item["status"] == "ok" for item in body["summary"].values())
    assert all(item["anomaly_count"] == 0 for item in body["summary"].values())


def test_integrity_check_requires_financial_view_permission(client):
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cajero", role="cashier", permissions=["pos:access"]
    )
    res = client.get("/api/system/integrity-check")
    assert res.status_code == 403


def test_client_debt_drift_reported(client, session):
    bad = Client(name="CLIENTE MAL", debt=100.0)
    good = Client(name="CLIENTE BIEN", debt=40.0)
    session.add_all([bad, good])
    session.commit()
    session.refresh(bad)
    session.refresh(good)
    session.add(
        _order(
            order_no="IC-ORD-1",
            client_id=bad.id,
            total_usd=40.0,
            paid_amount_usd=0.0,
            payment_status="UNPAID",
        )
    )
    session.add(
        _order(
            order_no="IC-ORD-2",
            client_id=good.id,
            total_usd=40.0,
            paid_amount_usd=0.0,
            payment_status="UNPAID",
        )
    )
    session.commit()

    body = client.get("/api/system/integrity-check").json()
    check = body["checks"]["client_debt"]
    assert check["status"] == "error"
    assert check["checked_count"] == 2
    assert check["anomaly_count"] == 1
    assert check["items"][0]["client_name"] == "CLIENTE MAL"
    assert check["items"][0]["stored_debt_usd"] == 100.0
    assert check["items"][0]["difference_usd"] == 60.0
    assert body["healthy"] is False


def test_supplier_debt_drift_uses_received_and_opening_payables(client, session):
    supplier = Supplier(name="PROV INTEGRIDAD", debt_usd=150.0)
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    # RECEIVED: 100 - 20 = 80；OPENING: 70 - 0 = 70；PENDING 不计入 = 150 正好一致
    session.add(_po(supplier.id, "PO-IC-1", paid_amount_usd=20.0))
    session.add(
        _po(
            supplier.id,
            "PO-IC-2",
            status="OPENING",
            total_amount_usd=70.0,
            received_amount_usd=70.0,
        )
    )
    session.add(
        _po(
            supplier.id,
            "PO-IC-3",
            status="PENDING",
            total_amount_usd=500.0,
            received_amount_usd=0.0,
        )
    )
    session.commit()

    check = client.get("/api/system/integrity-check").json()["checks"]["supplier_debt"]
    assert check["status"] == "ok"
    assert check["anomaly_count"] == 0

    supplier.debt_usd = 140.0
    session.add(supplier)
    session.commit()

    check = client.get("/api/system/integrity-check").json()["checks"]["supplier_debt"]
    assert check["status"] == "error"
    assert check["anomaly_count"] == 1
    row = check["items"][0]
    assert row["supplier_name"] == "PROV INTEGRIDAD"
    assert row["stored_debt_usd"] == 140.0
    assert row["open_payables_usd"] == 150.0
    assert row["difference_usd"] == -10.0


def test_inventory_drift_and_negative_stock_are_separate(client, session):
    balanced = Product(code="IC-STOCK-OK", name="OK", stock=Decimal("4"), cost_price=1, price=2)
    drifted = Product(code="IC-STOCK-BAD", name="BAD", stock=Decimal("5"), cost_price=1, price=2)
    negative = Product(code="IC-STOCK-NEG", name="NEG", stock=Decimal("-2"), cost_price=1, price=2)
    session.add_all([balanced, drifted, negative])
    session.commit()
    for part in (balanced, drifted, negative):
        session.refresh(part)

    session.add_all(
        [
            _tx(balanced, "IN", 6),
            _tx(balanced, "OUT", 2),
            # 流水净额 10 - 3 + 1 + 2 = 10，但账面只写 5 → 差 -5
            _tx(drifted, "IN", 10),
            _tx(drifted, "OUT", 3),
            _tx(drifted, "REFUND", 1),
            _tx(drifted, "PURCHASE_RECEIVE", 2),
            # 负库存但流水与账面一致：只进负库存清单，不报流水差额
            _tx(negative, "OUT", 2),
        ]
    )
    session.commit()

    check = client.get("/api/system/integrity-check").json()["checks"]["inventory"]
    assert check["status"] == "error"
    assert check["checked_count"] == 3
    assert check["ledger_drift_count"] == 1
    assert check["negative_stock_count"] == 1
    assert check["anomaly_count"] == 2
    drift = check["items"][0]
    assert drift["code"] == "IC-STOCK-BAD"
    assert drift["stored_stock"] == 5.0
    assert drift["ledger_stock"] == 10.0
    assert drift["difference"] == -5.0
    neg = check["negative_stock_items"][0]
    assert neg["code"] == "IC-STOCK-NEG"
    assert neg["stock"] == -2.0


def test_order_total_drift_excludes_opening_orders(client, session):
    balanced = _order(
        order_no="IC-TOTAL-OK",
        total_usd=116.0,
        igtf_amount_usd=4.0,
        base_amount_usd=100.0,
        tax_amount_usd=12.0,
    )
    bad = _order(
        order_no="IC-TOTAL-BAD",
        total_usd=100.0,
        igtf_amount_usd=0.0,
        base_amount_usd=90.0,
        tax_amount_usd=10.0,
    )
    opening = _order(
        order_no="SALDO-CLI-IC",
        status="OPENING",
        total_usd=50.0,
        base_amount_usd=50.0,
        tax_amount_usd=0.0,
    )
    session.add_all([balanced, bad, opening])
    session.commit()
    for o in (balanced, bad, opening):
        session.refresh(o)
    session.add(_item(balanced.id, 100.0))
    session.add(_item(balanced.id, 12.0))
    session.add(_item(bad.id, 90.0))
    session.commit()

    check = client.get("/api/system/integrity-check").json()["checks"]["order_total"]
    assert check["status"] == "error"
    assert check["checked_count"] == 2  # OPENING 不计入
    assert check["anomaly_count"] == 1
    row = check["items"][0]
    assert row["order_no"] == "IC-TOTAL-BAD"
    assert row["stored_total_usd"] == 100.0
    assert row["derived_total_usd"] == 90.0
    assert row["difference_usd"] == 10.0


def test_order_paid_drift_excludes_voided_payments(client, session):
    balanced = _order(
        order_no="IC-PAID-OK",
        total_usd=50.0,
        paid_at_sale_usd=20.0,
        paid_amount_usd=50.0,
    )
    bad = _order(
        order_no="IC-PAID-BAD",
        total_usd=100.0,
        paid_at_sale_usd=20.0,
        paid_amount_usd=80.0,
    )
    session.add_all([balanced, bad])
    session.commit()
    for o in (balanced, bad):
        session.refresh(o)

    active_payment = ClientPaymentRecord(
        client_name="QA", amount_usd=30.0, payment_method="Cash_USD"
    )
    voided_payment = ClientPaymentRecord(
        client_name="QA",
        amount_usd=40.0,
        payment_method="Cash_USD",
        voided_at=datetime(2026, 11, 21, 10, 0),
    )
    session.add_all([active_payment, voided_payment])
    session.commit()
    session.refresh(active_payment)
    session.refresh(voided_payment)
    session.add_all(
        [
            ClientPaymentAllocation(
                payment_id=active_payment.id,
                order_id=balanced.id,
                amount_usd=30.0,
                effective_date=datetime(2026, 11, 20).date(),
            ),
            ClientPaymentAllocation(
                payment_id=voided_payment.id,
                order_id=bad.id,
                amount_usd=40.0,
                effective_date=datetime(2026, 11, 21).date(),
            ),
        ]
    )
    session.commit()

    check = client.get("/api/system/integrity-check").json()["checks"]["order_paid"]
    assert check["status"] == "error"
    assert check["checked_count"] == 2
    assert check["anomaly_count"] == 1
    row = check["items"][0]
    assert row["order_no"] == "IC-PAID-BAD"
    assert row["stored_paid_usd"] == 80.0
    assert row["expected_paid_usd"] == 20.0
    assert row["allocations_usd"] == 0.0
    assert row["difference_usd"] == 60.0


def test_integrity_check_limit_truncates_details_but_keeps_total(client, session):
    for i in range(3):
        c = Client(name=f"CLIENTE LIMITE {i}", debt=10.0 + i)
        session.add(c)
    session.commit()

    res = client.get("/api/system/integrity-check", params={"limit": 1})
    assert res.status_code == 200
    body = res.json()
    check = body["checks"]["client_debt"]
    assert check["anomaly_count"] == 3
    assert check["truncated"] is True
    assert len(check["items"]) == 1
    assert body["detail_limit"] == 1


def test_integrity_details_paginate_full_results(client, session):
    for i in range(5):
        session.add(Client(name=f"CLIENTE PAGINADO {i}", debt=10.0 + i))
    session.commit()

    first = client.get(
        "/api/system/integrity-check/details",
        params={"category": "client_debt", "skip": 0, "limit": 2},
    )
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["category"] == "client_debt"
    assert first_body["total"] == 5
    assert first_body["has_more"] is True
    assert len(first_body["items"]) == 2

    seen = [item["client_name"] for item in first_body["items"]]
    skip = 2
    while True:
        page = client.get(
            "/api/system/integrity-check/details",
            params={"category": "client_debt", "skip": skip, "limit": 2},
        )
        assert page.status_code == 200
        body = page.json()
        seen.extend(item["client_name"] for item in body["items"])
        skip += len(body["items"])
        if not body["has_more"]:
            break

    assert len(seen) == 5
    assert set(seen) == {f"CLIENTE PAGINADO {i}" for i in range(5)}


def test_integrity_details_inventory_negative_and_validation(client, session):
    neg = Product(code="IC-DET-NEG", name="NEG", stock=Decimal("-3"), cost_price=1, price=2)
    session.add(neg)
    session.commit()

    res = client.get(
        "/api/system/integrity-check/details",
        params={"category": "inventory_negative", "skip": 0, "limit": 200},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 1
    assert body["has_more"] is False
    assert body["items"][0]["code"] == "IC-DET-NEG"

    bad = client.get(
        "/api/system/integrity-check/details",
        params={"category": "no_existe"},
    )
    assert bad.status_code == 400


def test_integrity_details_requires_financial_view_permission(client):
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cajero", role="cashier", permissions=["pos:access"]
    )
    res = client.get(
        "/api/system/integrity-check/details",
        params={"category": "client_debt"},
    )
    assert res.status_code == 403


def test_integrity_export_all_combines_categories_and_guards_csv(client, session):
    import csv
    import io

    from app.models import AuditLog

    bad_client = Client(name="=CMD()", debt=100.0)
    supplier = Supplier(name="PROV EXPORT", debt_usd=50.0)
    part = Product(code="IC-EXP-1", name="Parte", stock=Decimal("5"), cost_price=1, price=2)
    order = _order(order_no="IC-EXP-ORD", total_usd=30.0, paid_amount_usd=10.0)
    session.add_all([bad_client, supplier, part, order])
    session.commit()
    session.refresh(order)
    session.add(_item(order.id, 20.0))
    session.commit()

    res = client.get("/api/export/integrity-check", params={"category": "all", "lang": "zh"})
    assert res.status_code == 200, res.text
    assert res.content.startswith(b"\xef\xbb\xbf")
    text = res.content.decode("utf-8-sig")
    parsed = list(csv.reader(io.StringIO(text)))
    assert parsed[0] == ["分类", "参考ID", "名称/单号", "账面值", "计算值", "差额", "明细"]
    categories = {row[0] for row in parsed[1:]}
    assert {"客户应收", "供应商应付", "库存流水", "订单总额", "订单已付"} <= categories
    assert any(row[2] == "'=CMD()" for row in parsed[1:])

    log = session.exec(
        AuditLog.__table__.select().where(AuditLog.action == "EXPORT_INTEGRITY_CHECK")
    ).first()
    assert log is not None
    assert "categoría=all" in log.details
    assert "lang=zh" in log.details
    assert log.ip_address


def test_integrity_export_by_category_and_empty_and_validation(client, session):
    import csv
    import io

    # 空库依然导出带表头的合法 CSV
    empty = client.get(
        "/api/export/integrity-check", params={"category": "client_debt", "lang": "es"}
    )
    assert empty.status_code == 200
    rows = list(csv.reader(io.StringIO(empty.content.decode("utf-8-sig"))))
    assert len(rows) == 1
    assert rows[0][1] == "Cliente"

    session.add(Client(name="CLIENTE EXPORT", debt=25.0))
    session.add(Client(name="CLIENTE SANO", debt=0.0))
    session.commit()
    res = client.get(
        "/api/export/integrity-check", params={"category": "client_debt", "lang": "es"}
    )
    rows = list(csv.reader(io.StringIO(res.content.decode("utf-8-sig"))))
    assert len(rows) == 2  # 表头 + 1 条异常
    assert rows[1][1] == "CLIENTE EXPORT"
    assert rows[1][2] == "25.0"

    bad = client.get(
        "/api/export/integrity-check", params={"category": "no_existe"}
    )
    assert bad.status_code == 400


def test_integrity_export_requires_financial_view_permission(client):
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cajero", role="cashier", permissions=["pos:access"]
    )
    res = client.get("/api/export/integrity-check", params={"category": "all"})
    assert res.status_code == 403
