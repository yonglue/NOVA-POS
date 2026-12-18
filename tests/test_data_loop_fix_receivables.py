"""数据闭环审计修复（应收/应付）回归测试。

覆盖：对账单退款口径、同名客户串单、收款 request_id 生命周期、
欠款对账假阳、backfill 核销重建、CASH_BS 单笔币种与 AP 账龄权限。
"""
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.deps import Actor
from app.models import (
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
    OrderRefundRecord,
)
from app.routers.aging import get_aging_summary_api
from app.schemas import ClientPaymentPayload
from app.services.aging import backfill_allocations
from app.services.client_repayment import calculate_amount_usd_eq


def _order(
    session,
    client,
    order_no,
    total,
    *,
    status="COMPLETED",
    payment_status="UNPAID",
    paid=0.0,
    due=None,
    created_at=None,
):
    order = Order(
        order_no=order_no,
        client_id=client.id,
        client_name=client.name,
        operator="qa",
        total_usd=total,
        total_bs=total * 10,
        bcv_rate=10.0,
        payment_method="Fiado",
        status=status,
        payment_status=payment_status,
        paid_amount_usd=paid,
        paid_at_sale_usd=0.0,
        due_date=due,
        created_at=created_at or datetime(2025, 1, 1),
    )
    session.add(order)
    session.flush()
    return order


def _refund(session, client, order, reversed_debt, *, created_at=None):
    record = OrderRefundRecord(
        order_id=order.id,
        client_id=client.id,
        refund_amount_usd=reversed_debt,
        returned_paid_usd=0.0,
        reversed_debt_usd=reversed_debt,
        created_by="qa",
    )
    if created_at is not None:
        record.created_at = created_at
    session.add(record)
    return record


def _pdf_text(response):
    doc = pymupdf.open(stream=response.content, filetype="pdf")
    try:
        text = "".join(page.get_text() for page in doc)
    finally:
        doc.close()
    return "".join(text.split())


def test_statement_pdf_subtracts_partial_refund_and_hides_refunded_order(client, session):
    owner = Client(name="STMT REFUND FIX", debt=50.0)
    session.add(owner)
    session.flush()
    partial = _order(
        session, owner, "STMT-REF-PARTIAL", 100,
        payment_status="PARTIAL", paid=20.0, due=datetime(2000, 1, 1),
    )
    full = _order(session, owner, "STMT-REF-FULL", 50, status="REFUNDED")
    _refund(session, owner, partial, 30.0)
    _refund(session, owner, full, 50.0)
    session.commit()

    res = client.get(f"/api/clients/{owner.id}/statement")
    assert res.status_code == 200, res.text
    text = _pdf_text(res)
    assert "STMT-REF-PARTIAL" in text
    assert "STMT-REF-FULL" not in text
    assert "MontoVencido:50.00" in text
    assert "$" not in text


def test_statement_scope_is_client_id_with_null_name_fallback(client, session, monkeypatch):
    first = Client(name="STMT DUP NAME", debt=0.0)
    second = Client(name="STMT DUP NAME", debt=0.0)
    session.add_all([first, second])
    session.flush()
    own_order = _order(session, first, "STMT-DUP-OWN", 10.0)
    other_order = _order(session, second, "STMT-DUP-OTHER", 20.0)
    # 老数据 client_id 可为空：此时只允许按姓名兜底，不能把同名的有 id 单也带进来。
    legacy_order = _order(
        session, SimpleNamespace(id=None, name=first.name), "STMT-DUP-LEGACY", 30.0,
    )
    own_payment = ClientPaymentRecord(
        client_id=first.id, client_name=first.name, amount_usd=3.0,
        payment_method="Cash_USD",
    )
    other_payment = ClientPaymentRecord(
        client_id=second.id, client_name=second.name, amount_usd=4.0,
        payment_method="Cash_USD",
    )
    legacy_payment = ClientPaymentRecord(
        client_id=None, client_name=first.name, amount_usd=5.0,
        payment_method="Cash_USD",
    )
    session.add_all([own_payment, other_payment, legacy_payment])
    session.commit()

    captured = {}
    import app.routers.clients as clients_router

    def fake_statement(client_obj, orders, payments, **kwargs):
        captured["order_ids"] = {o.id for o in orders}
        captured["payment_ids"] = {p.id for p in payments}
        return b"%PDF-1.4"

    monkeypatch.setattr(clients_router, "generate_client_statement", fake_statement)
    res = client.get(f"/api/clients/{first.id}/statement")
    assert res.status_code == 200, res.text
    assert captured["order_ids"] == {own_order.id, legacy_order.id}
    assert captured["payment_ids"] == {own_payment.id, legacy_payment.id}
    assert other_order.id not in captured["order_ids"]
    assert other_payment.id not in captured["payment_ids"]


def test_debt_drift_ignores_fully_refunded_order_and_its_refund(client, session):
    owner = Client(name="DRIFT REFUND FIX", debt=0.0)
    session.add(owner)
    session.flush()
    refunded = _order(session, owner, "DRIFT-REF-FULL", 100.0, status="REFUNDED")
    _refund(session, owner, refunded, 100.0)
    session.commit()

    res = client.get("/api/clients/debt-drift")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 0, body
    assert body["items"] == []


def test_backfill_skips_refunded_uses_net_change_and_subtracts_refund(session):
    owner = Client(name="BACKFILL REFUND FIX", debt=0.0)
    session.add(owner)
    session.flush()
    active = _order(
        session, owner, "BACKFILL-ACTIVE", 100.0,
        due=datetime(2025, 12, 1), created_at=datetime(2025, 11, 1),
    )
    refunded = _order(
        session, owner, "BACKFILL-REFUNDED", 50.0, status="REFUNDED",
        created_at=datetime(2025, 11, 1),
    )
    _refund(
        session, owner, active, 30.0,
        created_at=datetime(2026, 1, 5),
    )
    _refund(
        session, owner, refunded, 50.0,
        created_at=datetime(2026, 1, 5),
    )
    payment = ClientPaymentRecord(
        client_id=owner.id,
        client_name=owner.name,
        amount_usd=100.0,
        change_usd=10.0,
        change_method="CASH_USD",
        payment_method="Cash_USD",
        timestamp=datetime(2026, 1, 10, 12, 0),
    )
    session.add(payment)
    session.commit()

    result = backfill_allocations(session)
    assert result["created"] == 1, result
    rows = session.exec(select(ClientPaymentAllocation)).all()
    assert len(rows) == 1
    assert rows[0].order_id == active.id
    assert rows[0].amount_usd == 70.0  # 100 - 30 退款 - 10 找零，且不碰 REFUNDED 单

    again = backfill_allocations(session)
    assert again.get("skipped") == "all_payments_allocated"


def test_single_payment_cash_bs_currency_is_converted_as_bs():
    payload = ClientPaymentPayload(
        client_name="CASH BS CURRENCY",
        amount_paid=1000.0,
        currency="CASH_BS",
        payment_method="CASH_BS",
    )
    assert calculate_amount_usd_eq(payload, Decimal("100")) == Decimal("10.00")


def test_ap_aging_summary_requires_supplier_debt_permission(session):
    viewer = Actor(username="viewer", role="staff", permissions=["procurement:view"])
    with pytest.raises(HTTPException) as exc:
        get_aging_summary_api(as_of="2026-01-01", side="ap", session=session, actor=viewer)
    assert exc.value.status_code == 403

    for permissions in (["financial:view"], ["procurement:pay"]):
        actor = Actor(username="allowed", role="staff", permissions=permissions)
        body = get_aging_summary_api(as_of="2026-01-01", side="ap", session=session, actor=actor)
        assert body["currency"] == "USD"


def test_clients_view_repay_request_id_is_stable_for_form_lifetime():
    path = Path(__file__).resolve().parents[1] / "frontend/src/components/ClientsView.vue"
    source = path.read_text(encoding="utf-8")
    assert "const repayRequestId = ref(\"\")" in source
    assert "request_id: repayRequestId.value" in source
    assert "requestId: repayRequestId.value" in source

    start = source.index("const submitRepayment")
    block = source[start:source.index("\n};", start) + 3]
    assert "randomUUID" not in block
    assert "resetRepayRequestId()" in block
