from datetime import date, datetime
from decimal import Decimal

from sqlmodel import select

from app.models import (
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
    PurchaseOrder,
    Supplier,
    SupplierPaymentAllocation,
    SupplierPaymentRecord,
)
from app.services.aging import get_ap_aging, get_ar_aging, get_client_aging
from app.services.client_repayment import allocate_payment_to_orders


def _client_order(session):
    client = Client(name="Aging AR", client_code="AGING-AR", debt=0)
    session.add(client)
    session.flush()

    order = Order(
        order_no="AGING-AR-1",
        client_id=client.id,
        client_name=client.name,
        operator="test",
        base_amount_usd=100,
        tax_amount_usd=0,
        igtf_amount_usd=0,
        total_usd=100,
        total_bs=90000,
        bcv_rate=900,
        payment_method="CASH",
        status="COMPLETED",
        payment_status="UNPAID",
        paid_amount_usd=0,
        paid_at_sale_usd=0,
        due_date=datetime(2026, 2, 1),
        created_at=datetime(2026, 1, 1),
    )
    session.add(order)
    session.flush()
    return client, order


def test_ar_aging_respects_as_of_date(session):
    client, order = _client_order(session)
    payment = ClientPaymentRecord(
        client_id=client.id,
        client_name=client.name,
        amount_usd=30,
        payment_method="CASH",
        timestamp=datetime(2026, 2, 10, 14, 0),
    )
    session.add(payment)
    session.flush()
    session.add(
        ClientPaymentAllocation(
            payment_id=payment.id,
            order_id=order.id,
            amount_usd=30,
            effective_date=date(2026, 2, 10),
        )
    )
    session.flush()

    jan = get_ar_aging(session, date(2026, 1, 31))
    assert jan["total_debt"] == 100
    assert jan["current"] == 100

    feb_5 = get_ar_aging(session, date(2026, 2, 5))
    assert feb_5["total_debt"] == 100
    assert feb_5["overdue_1_30"] == 100

    feb_28 = get_ar_aging(session, date(2026, 2, 28))
    assert feb_28["total_debt"] == 70
    assert feb_28["overdue_1_30"] == 70

    mar_31 = get_ar_aging(session, date(2026, 3, 31))
    assert mar_31["total_debt"] == 70
    assert mar_31["overdue_31_60"] == 70


def test_ap_aging_respects_as_of_date(session):
    supplier = Supplier(name="Aging AP", debt_usd=50)
    session.add(supplier)
    session.flush()

    po = PurchaseOrder(
        po_no="AGING-AP-1",
        supplier_id=supplier.id,
        status="RECEIVED",
        total_amount_usd=100,
        paid_amount_usd=50,
        payment_status="PARTIAL",
        due_date=datetime(2026, 2, 1),
        items_json="[]",
        created_at=datetime(2026, 1, 1),
        received_at=datetime(2026, 1, 2),
    )
    session.add(po)
    session.flush()

    payment = SupplierPaymentRecord(
        supplier_id=supplier.id,
        supplier_name=supplier.name,
        amount_usd=50,
        payment_method="CASH",
        created_at=datetime(2026, 2, 10, 14, 0),
    )
    session.add(payment)
    session.flush()
    session.add(
        SupplierPaymentAllocation(
            payment_id=payment.id,
            purchase_order_id=po.id,
            amount_usd=50,
            effective_date=date(2026, 2, 10),
        )
    )
    session.flush()

    jan = get_ap_aging(session, date(2026, 1, 31))
    assert jan["total_debt"] == 100
    assert jan["current"] == 100

    feb_5 = get_ap_aging(session, date(2026, 2, 5))
    assert feb_5["total_debt"] == 100
    assert feb_5["overdue_1_30"] == 100

    feb_28 = get_ap_aging(session, date(2026, 2, 28))
    assert feb_28["total_debt"] == 50
    assert feb_28["overdue_1_30"] == 50


def test_client_payment_allocation_is_written(session):
    client, order = _client_order(session)
    payment = ClientPaymentRecord(
        client_id=client.id,
        client_name=client.name,
        amount_usd=30,
        payment_method="CASH",
        timestamp=datetime(2026, 2, 10, 14, 0),
    )
    session.add(payment)
    session.flush()

    allocate_payment_to_orders(
        session, client, Decimal("30.00"), target_order_id=None, payment_record=payment
    )
    session.flush()

    allocation = session.exec(
        select(ClientPaymentAllocation).where(ClientPaymentAllocation.payment_id == payment.id)
    ).one()
    assert allocation.order_id == order.id
    assert allocation.amount_usd == 30
    assert allocation.effective_date == date(2026, 2, 10)
    assert allocation.allocation_type == "FIFO"
    assert allocation.reconstructed is False
    assert order.paid_amount_usd == 30
    assert order.payment_status == "PARTIAL"


def test_aging_summary_api_uses_as_of(client, session):
    client_record, order = _client_order(session)
    payment = ClientPaymentRecord(
        client_id=client_record.id,
        client_name=client_record.name,
        amount_usd=30,
        payment_method="CASH",
        timestamp=datetime(2026, 2, 10, 14, 0),
    )
    session.add(payment)
    session.flush()
    session.add(
        ClientPaymentAllocation(
            payment_id=payment.id,
            order_id=order.id,
            amount_usd=30,
            effective_date=date(2026, 2, 10),
        )
    )
    session.flush()

    response = client.get("/api/finance/aging-summary?side=ar&as_of=2026-02-28")
    assert response.status_code == 200
    body = response.json()
    assert body["as_of"] == "2026-02-28"
    assert body["total_debt"] == 70
    assert body["overdue_1_30"] == 70
    entity = next(item for item in body["entities"] if item["client_id"] == client_record.id)
    assert entity["total_overdue"] == 70
    assert entity["max_overdue_days"] == 27


def test_supplier_aging_report_api_uses_as_of(client, session):
    supplier = Supplier(name="Aging API AP", debt_usd=50)
    session.add(supplier)
    session.flush()
    po = PurchaseOrder(
        po_no="AGING-API-AP-1",
        supplier_id=supplier.id,
        status="RECEIVED",
        total_amount_usd=100,
        paid_amount_usd=50,
        payment_status="PARTIAL",
        due_date=datetime(2026, 2, 1),
        items_json="[]",
        created_at=datetime(2026, 1, 1),
        received_at=datetime(2026, 1, 2),
    )
    session.add(po)
    session.flush()
    payment = SupplierPaymentRecord(
        supplier_id=supplier.id,
        supplier_name=supplier.name,
        amount_usd=50,
        payment_method="CASH",
        created_at=datetime(2026, 2, 10, 14, 0),
    )
    session.add(payment)
    session.flush()
    session.add(
        SupplierPaymentAllocation(
            payment_id=payment.id,
            purchase_order_id=po.id,
            amount_usd=50,
            effective_date=date(2026, 2, 10),
        )
    )
    session.flush()

    response = client.get("/api/suppliers/aging-report?as_of=2026-02-28")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["as_of"] == "2026-02-28"
    assert rows[0]["total_debt"] == 50
    assert rows[0]["overdue_1_30"] == 50


def test_client_aging_exposes_order_due_dates(session):
    client, order = _client_order(session)
    aging = get_client_aging(session, client.id, date(2026, 2, 5))
    assert aging["unpaid_order_count"] == 1
    assert aging["orders"][0]["order_no"] == order.order_no
    assert aging["orders"][0]["unpaid"] == 100
    assert aging["nearest_due_date"] == "2026-02-01"
    assert aging["nearest_due_amount"] == 100
    assert aging["total_overdue"] == 100
    assert aging["max_overdue_days"] == 4
