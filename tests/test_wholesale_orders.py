"""批发开单：单据级账期 / 送货信息 / 客户单号，不得影响 POS 现结单。"""

import pytest
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
import pymupdf
from sqlmodel import Session, select

from app.models import Client, Order, Product, _VENEZUELA_TZ


def _setup(session: Session) -> tuple[Product, Client]:
    part = Product(
        code="TEST-WS-001",
        name="批发测试件",
        brand="GENERAL",
        stock=50,
        price=10.0,
        mayorista_price=9.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    client_obj = Client(
        name="Mayorista Test",
        client_type="Mayorista",
        payment_terms=15,
        credit_limit=10000.0,
        debt=0.0,
    )
    session.add(part)
    session.add(client_obj)
    session.commit()
    session.refresh(part)
    session.refresh(client_obj)
    return part, client_obj


def _payload(client_obj: Client, **extra):
    base = {
        "client_id": client_obj.id,
        "client_name": client_obj.name,
        "payment_method": "Pago_Mixto",
        "sale_mode": "mayor",
        "payment_splits": {"cardPos": 0, "pagoMovil": 0, "cashBs": 0, "cashUsd": 0},
        "igtf_amount": 0,
        "items": [
            {
                "code": "TEST-WS-001",
                "name": "批发测试件",
                "brand": "GENERAL",
                "quantity": 5,
                "price": 9.0,
                "unit_code": "base",
            }
        ],
    }
    base.update(extra)
    return base


def test_wholesale_order_overrides_terms_and_stores_delivery(
    client: TestClient, session: Session
):
    client_obj = _setup(session)[1]

    res = client.post(
        "/api/pos/orders",
        json=_payload(
            client_obj,
            payment_terms_days=60,
            delivery_date="2026-11-25",
            delivery_address="Av. Principal 123",
            client_ref="PO-8891",
        ),
    )
    assert res.status_code == 200, res.text
    data = res.json()

    # 未收款 → 全部挂账，账期按单据级 60 天，不是客户档案的 15 天
    assert data["paid_amount_usd"] == 0
    assert data["sale_mode"] == "mayor"
    assert data["payment_terms"] == 60
    assert data["delivery_date"] == "2026-11-25"
    assert data["delivery_address"] == "Av. Principal 123"
    assert data["client_ref"] == "PO-8891"
    expected_due = (datetime.now(_VENEZUELA_TZ).date() + timedelta(days=60)).isoformat()
    assert data["due_date"] == expected_due

    session.expire_all()
    order = session.exec(select(Order).where(Order.order_no == data["order_no"])).first()
    assert order is not None
    assert order.sale_mode == "mayor"
    assert order.payment_terms_days == 60
    assert order.delivery_date == date(2026, 11, 25)
    assert order.delivery_address == "Av. Principal 123"
    assert order.client_ref == "PO-8891"
    assert order.due_date is not None

    # 历史列表要能回读到批发字段
    hist = client.get("/api/pos/orders")
    assert hist.status_code == 200
    row = next(r for r in hist.json() if r["orderId"] == data["order_no"])
    assert row["client_ref"] == "PO-8891"
    assert row["delivery_date"] == "2026-11-25"
    assert row["payment_terms_days"] == 60
    assert row["sale_mode"] == "mayor"


def test_wholesale_without_terms_falls_back_to_client_profile(
    client: TestClient, session: Session
):
    client_obj = _setup(session)[1]
    res = client.post("/api/pos/orders", json=_payload(client_obj))
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["payment_terms"] == 15
    assert data["due_date"] is not None


def test_wholesale_order_note_pdf(client: TestClient, session: Session):
    client_obj = _setup(session)[1]
    res = client.post(
        "/api/pos/orders",
        json=_payload(client_obj, payment_terms_days=30, delivery_address="Calle 5, Galpón B"),
    )
    payload = res.json()
    order_id = payload["order_id"]

    note = client.get(f"/api/quotations/download/{order_id}?source=order")
    assert note.status_code == 200
    assert note.headers["content-type"] == "application/pdf"

    pdf = pymupdf.open(stream=note.content, filetype="pdf")
    text = pdf[0].get_text()
    # Mayor 订单套打 COMERCIAL 88BQTO 预印 Control Interno 单页纸：
    # 只打印可变数据，旧 FORMA LIBRE 正式单据版式不再用于 Mayor。
    assert "FORMA LIBRE" not in text
    assert "CONTROL INTERNO" not in text
    assert payload["order_no"] in text
    assert "Mayorista Test" in text
    assert "CLIENTE:" in text
    assert "RIF / C.I.:" in text
    assert "TELÉFONO:" in text
    assert "DIRECCIÓN:" in text
    assert "VENDEDOR:" in text
    assert "DESCRIPCIÓN" in text
    assert "UNIDAD" in text
    assert "REF." in text
    assert "TOTAL" in text
    assert "OBSERVACIONES:" in text
    assert "Subtotal USD" in text
    assert "Total USD" in text
    assert "Tasa de cambio BCV" in text
    assert "Total Bs" in text
    assert len(pdf) == 1


def test_unknown_api_path_returns_real_404(client: TestClient):
    """SPA 兜底不能把未注册的 API 路径变成 200+JSON（前端会当 PDF 打开）。"""
    res = client.get("/api/definitely-not-a-route")
    assert res.status_code == 404


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
