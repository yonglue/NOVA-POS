"""应收逾期看板 + 订单 A4 交付单 PDF。"""

from datetime import datetime, timedelta

import pymupdf
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Client, Order, OrderItem, SystemSettings, _VENEZUELA_TZ
from app.services.receivables import overdue_summary


def _client(session: Session, name="Bodega La Esquina", debt=770.0, limit=2000.0) -> Client:
    row = Client(name=name, phone="0412-1234567", debt=debt, credit_limit=limit, payment_terms=60)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _order(session: Session, client: Client, no: str, total: float, paid: float, due_days: int, status="COMPLETED") -> Order:
    order = Order(
        order_no=no,
        client_id=client.id,
        client_name=client.name,
        total_usd=total,
        total_bs=total * 36.5,
        bcv_rate=36.5,
        operator="admin",
        payment_method="Pago_Mixto",
        payment_splits='{"cashUsd": %s}' % paid,
        status=status,
        payment_status="PAID" if paid >= total else ("PARTIAL" if paid > 0 else "UNPAID"),
        paid_amount_usd=paid,
        due_date=(
            datetime.now(_VENEZUELA_TZ).replace(tzinfo=None) + timedelta(days=due_days)
            if due_days is not None
            else None
        ),
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def test_overdue_summary_groups_by_client(session: Session):
    client = _client(session)
    _order(session, client, "A-000001", 200.0, 100.0, due_days=-40)   # 逾期 40 天，欠 100
    _order(session, client, "A-000002", 300.0, 0.0, due_days=-10)     # 逾期 10 天，欠 300
    _order(session, client, "A-000003", 500.0, 0.0, due_days=20)      # 未到期，不计入

    result = overdue_summary(session)
    assert result["clients_count"] == 1
    assert result["orders_count"] == 2
    assert result["total_overdue_usd"] == 400.0

    row = result["clients"][0]
    assert row["client_id"] == client.id
    assert row["overdue_amount"] == 400.0
    assert row["max_days_overdue"] == 40
    assert row["oldest_due"] == row["orders"][0]["due_date"]
    assert [o["order_no"] for o in row["orders"]] == ["A-000001", "A-000002"]
    assert row["phone"] == "0412-1234567"


def test_overdue_ignores_paid_and_refunded(session: Session):
    client = _client(session)
    _order(session, client, "A-000010", 100.0, 100.0, due_days=-30)          # 已付清
    _order(session, client, "A-000011", 100.0, 0.0, due_days=-30, status="REFUNDED")  # 已退

    result = overdue_summary(session)
    assert result["clients_count"] == 0
    assert result["total_overdue_usd"] == 0.0


def test_overdue_endpoint(client: TestClient, session: Session):
    c = _client(session)
    _order(session, c, "A-000020", 150.0, 0.0, due_days=-7)
    res = client.get("/api/pos/receivables/overdue")
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["clients_count"] == 1
    assert payload["total_overdue_usd"] == 150.0


def _settings(session: Session):
    if session.get(SystemSettings, 1) is None:
        session.add(
            SystemSettings(id=1, company_name="MI EMPRESA C.A", rif="J-12345678-9", address="Valera", bcv_rate=36.5)
        )
        session.commit()


def test_order_note_pdf_has_prices(client: TestClient, session: Session):
    _settings(session)
    c = _client(session, name="Cliente Entrega")
    order = _order(session, c, "A-000030", 240.0, 0.0, due_days=-1)
    session.add(
        OrderItem(order_id=order.id, oem="AMO-HIL-08", name="Amortiguador Delantero Hilux 2008", quantity=2, price_usd=120.0, subtotal_usd=240.0)
    )
    session.commit()

    res = client.get(f"/api/quotations/download/{order.id}?source=order")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/pdf"

    pdf = pymupdf.open(stream=res.content, filetype="pdf")
    text = pdf[0].get_text()
    assert "FORMA LIBRE" in text
    assert "A-000030" in text
    assert "Cliente Entrega" in text
    assert "$ 120.00" not in text
    assert "120.00" in text
    assert "$" not in text
    # FORMA LIBRE 按要求移除 “TOTAL USD:” 标签，只保留合计数字。
    assert "TOTAL BS:" in text
    assert "240.00" in text
