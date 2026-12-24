"""Operational channel split: Facturación, Detal and Mayor."""

import pytest
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import (
    CashRegisterSession,
    Client,
    Order,
    OrderItem,
    OrderRefundRecord,
    Product,
    _VENEZUELA_TZ,
)
from app.services import shifts


def _setup(session: Session) -> None:
    for code in ("CH-FIS-1", "CH-DET-1", "CH-MAY-1"):
        session.add(
            Product(
                code=code,
                name=f"Producto {code}",
                brand="GENERAL",
                stock=10,
                price=10.0,
                cost_price=5.0,
                tax_rate=0.0,
            )
        )
    session.commit()


def _fiscal_client(session: Session) -> Client:
    """税控正单必须落建档客户，测试统一建一个带 RIF 的买家。"""
    buyer = Client(name="Cliente canal fiscal", rif_or_cedula="J-12345678-9")
    session.add(buyer)
    session.commit()
    session.refresh(buyer)
    return buyer


def _payload(
    code: str,
    *,
    sale_mode: str = "detal",
    document_kind: str = "INTERNAL_SALE",
    price: float = 10.0,
    cash_usd: float = 10.0,
    client_id: int | None = None,
    price_tier: str | None = None,
):
    body = {
        "client_name": "Consumidor final" if client_id is None else "Cliente canal fiscal",
        "client_id": client_id,
        "document_kind": document_kind,
        "payment_method": "Cash_USD",
        "sale_mode": sale_mode,
        "payment_splits": {"cashUsd": cash_usd},
        "items": [
            {
                "code": code,
                "name": f"Producto {code}",
                "brand": "GENERAL",
                "quantity": 1,
                "price": price,
                "price_tier": price_tier,
                "unit_code": "base",
            }
        ],
    }
    if document_kind == "FISCAL_INVOICE":
        body["client_rif"] = "J-12345678-9"
    return body


def test_channel_is_inferred_and_history_scopes_are_separate(
    client: TestClient, session: Session
):
    _setup(session)
    fiscal = client.post(
        "/api/pos/orders",
        json=_payload(
            "CH-FIS-1",
            document_kind="FISCAL_INVOICE",
            client_id=_fiscal_client(session).id,
        ),
    )
    detal = client.post("/api/pos/orders", json=_payload("CH-DET-1"))
    mayor = client.post("/api/pos/orders", json=_payload("CH-MAY-1", sale_mode="mayor"))
    assert fiscal.status_code == 200, fiscal.text
    assert detal.status_code == 200, detal.text
    assert mayor.status_code == 200, mayor.text

    fiscal_order = session.get(Order, fiscal.json()["order_id"])
    detal_order = session.get(Order, detal.json()["order_id"])
    mayor_order = session.get(Order, mayor.json()["order_id"])
    assert fiscal_order.sales_channel == "fiscal"
    assert fiscal_order.sale_mode == "detal"  # pricing/stock semantics stay retail
    assert fiscal_order.order_no.startswith("FAC-")
    assert detal_order.order_no.startswith("D-")
    assert mayor_order.order_no.startswith("M-")
    assert detal_order.sales_channel == "detal"
    assert mayor_order.sales_channel == "mayor"

    fiscal_only = client.get("/api/pos/orders?sales_channel=fiscal")
    assert fiscal_only.status_code == 200, fiscal_only.text
    numbers = {row["orderId"] for row in fiscal_only.json()}
    assert fiscal_order.order_no in numbers

    detal_history = client.get("/api/pos/orders?sales_channel=detal&include_fiscal=true")
    assert detal_history.status_code == 200, detal_history.text
    numbers = {row["orderId"] for row in detal_history.json()}
    assert detal_order.order_no in numbers
    assert fiscal_order.order_no in numbers
    assert mayor_order.order_no not in numbers

    mayor_history = client.get("/api/pos/orders?sales_channel=mayor&include_fiscal=true")
    assert mayor_history.status_code == 200, mayor_history.text
    numbers = {row["orderId"] for row in mayor_history.json()}
    assert mayor_order.order_no in numbers
    assert fiscal_order.order_no in numbers
    assert detal_order.order_no not in numbers


def test_fiscal_invoice_forces_retail_even_if_payload_says_mayor(
    client: TestClient, session: Session
):
    """税票是比 sale_mode 更硬的口径：传 mayor + Mayor 档位也必须按 Normal 收。"""
    session.add(
        Product(
            code="CH-FIS-NORM",
            name="Factura Normal",
            brand="GENERAL",
            stock=10,
            price=10.0,
            mayorista_price=6.0,
            cost_price=5.0,
            tax_rate=0.0,
        )
    )
    buyer = Client(
        name="Cliente canal fiscal",
        rif_or_cedula="J-12345678-9",
        client_type="Mayorista",
        discount_percent=20.0,
    )
    session.add(buyer)
    session.commit()
    session.refresh(buyer)

    payload = _payload(
        "CH-FIS-NORM",
        sale_mode="mayor",
        document_kind="FISCAL_INVOICE",
        price=10.0,
        cash_usd=10.0,
        client_id=buyer.id,
        price_tier="Mayor 1",
    )
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text

    order = session.get(Order, res.json()["order_id"])
    assert order.sale_mode == "detal"
    assert order.sales_channel == "fiscal"
    assert order.client_discount_percent == 0.0
    assert order.discount_amount_usd == 0.0
    assert order.total_usd == 10.0

    item = session.exec(select(OrderItem).where(OrderItem.order_id == order.id)).one()
    assert item.price_tier == "Normal"
    assert item.list_price_usd == 10.0
    assert item.price_usd == 10.0
    assert item.discount_percent == 0.0


def test_cierre_scope_subtotals_do_not_overlap(client: TestClient, session: Session):
    _setup(session)
    for code, mode, kind in (
        ("CH-FIS-1", "detal", "FISCAL_INVOICE"),
        ("CH-DET-1", "detal", "INTERNAL_SALE"),
        ("CH-MAY-1", "mayor", "INTERNAL_SALE"),
    ):
        res = client.post(
            "/api/pos/orders",
            json=_payload(
                code,
                sale_mode=mode,
                document_kind=kind,
                client_id=_fiscal_client(session).id if kind == "FISCAL_INVOICE" else None,
            ),
        )
        assert res.status_code == 200, res.text

    now = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    shift = CashRegisterSession(
        opened_at=(now - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
        closed_at=(now + timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S"),
        status="CLOSED",
        operator="Scope Test",
        opened_by="Scope Test",
        closed_by="Scope Test",
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)

    # 关账分渠道按归属统计：把这些单挂到该班次，才属于这个钱箱
    for order in session.exec(select(Order)).all():
        order.shift_id = shift.id
    session.commit()

    rows = {row["key"]: row for row in shifts.build_scope_summary(session, shift)}
    assert rows["fiscal"]["sales_usd"] == 10.0
    assert rows["detal"]["sales_usd"] == 10.0
    assert rows["mayor"]["sales_usd"] == 10.0
    assert rows["total"]["sales_usd"] == 30.0
    # Presupuestos 的 Total 必须合并 Facturación；Facturación 自己只有 fiscal。
    assert rows["total"]["net_sales_usd"] == 30.0
    assert rows["fiscal"]["net_sales_usd"] == 10.0


def test_cierre_fiscal_scope_skips_internal_receipts(
    client: TestClient, session: Session
):
    """Facturación 的关账只算税控正单；收银台开出的内部单不计入。"""
    _setup(session)
    fiscal = client.post(
        "/api/pos/orders",
        json=_payload(
            "CH-FIS-1",
            document_kind="FISCAL_INVOICE",
            client_id=_fiscal_client(session).id,
        ),
    )
    assert fiscal.status_code == 200, fiscal.text
    body = _payload("CH-DET-1")
    body["sales_channel"] = "fiscal"
    internal = client.post("/api/pos/orders", json=body)
    assert internal.status_code == 200, internal.text
    assert session.get(Order, internal.json()["order_id"]).sales_channel == "fiscal"

    now = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    shift = CashRegisterSession(
        opened_at=(now - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
        closed_at=(now + timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S"),
        status="CLOSED",
        operator="Scope Test",
        opened_by="Scope Test",
        closed_by="Scope Test",
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)

    # 关账分渠道按归属统计：把这些单挂到该班次，才属于这个钱箱
    for order in session.exec(select(Order)).all():
        order.shift_id = shift.id
    session.commit()

    rows = {row["key"]: row for row in shifts.build_scope_summary(session, shift)}
    assert rows["fiscal"]["sales_usd"] == 10.0
    assert rows["fiscal"]["tickets"] == 1
    assert rows["total"]["sales_usd"] == 20.0


def test_wholesale_uses_mayor_price_and_independent_number(
    client: TestClient, session: Session
):
    session.add(
        Product(
            code="CH-MAY-PRICE",
            name="Producto Mayor Precio",
            brand="GENERAL",
            stock=10,
            price=10.0,
            mayorista_price=8.0,
            cost_price=5.0,
            tax_rate=0.0,
        )
    )
    session.commit()
    res = client.post(
        "/api/pos/orders",
        json=_payload(
            "CH-MAY-PRICE",
            sale_mode="mayor",
            price=8.0,
            cash_usd=8.0,
            price_tier="Mayor 1",
        ),
    )
    assert res.status_code == 200, res.text
    order = session.get(Order, res.json()["order_id"])
    assert order.order_no.startswith("M-")
    assert order.total_usd == 8.0
    assert order.paid_amount_usd == 8.0
    assert order.payment_status == "PAID"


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


def test_cross_shift_refund_shows_negative_net_sales(client: TestClient, session: Session):
    """上一班卖、这一班退：本班 cierre 必须出现负数冲销，而不是 0 或消失。"""
    now = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    old_shift = CashRegisterSession(
        opened_at=(now - timedelta(days=1, hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
        closed_at=(now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),
        status="CLOSED",
        operator="Scope Test",
        opened_by="Scope Test",
        closed_by="Scope Test",
    )
    new_shift = CashRegisterSession(
        opened_at=(now - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"),
        closed_at=(now + timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S"),
        status="CLOSED",
        operator="Scope Test",
        opened_by="Scope Test",
        closed_by="Scope Test",
    )
    session.add(old_shift)
    session.add(new_shift)
    session.commit()
    session.refresh(old_shift)
    session.refresh(new_shift)

    order = Order(
        order_no="TK-REF-1",
        client_name="Consumidor final",
        operator="Scope Test",
        payment_method="Cash_USD",
        total_usd=100.0,
        total_bs=1000.0,
        bcv_rate=10.0,
        base_amount_usd=100.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        status="REFUNDED",
        payment_status="PAID",
        shift_id=old_shift.id,
        created_at=(now - timedelta(days=1, hours=1)).replace(tzinfo=None),
        sales_channel="detal",
        document_kind="INTERNAL_SALE",
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    session.add(
        OrderRefundRecord(
            order_id=order.id,
            refund_amount_usd=100.0,
            returned_paid_usd=100.0,
            reversed_debt_usd=0.0,
            created_by="Scope Test",
            shift_id=new_shift.id,
            created_at=(now - timedelta(minutes=10)).replace(tzinfo=None),
        )
    )
    session.commit()

    rows = {row["key"]: row for row in shifts.build_scope_summary(session, new_shift)}
    assert rows["total"]["sales_usd"] == 0.0
    assert rows["total"]["refunds_usd"] == 100.0
    assert rows["total"]["net_sales_usd"] == -100.0
    assert rows["detal"]["net_sales_usd"] == -100.0


def test_cash_close_summary_pdf_is_available_while_shift_open(client: TestClient):
    """#5：班次未关也能打印 Resumen de caja（不是正式关账 PDF）。"""
    res = client.get("/api/pos/cash-close/summary.pdf")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("application/pdf")
    assert res.content.startswith(b"%PDF")
    import fitz

    text = "".join(page.get_text() for page in fitz.open(stream=res.content, filetype="pdf"))
    assert "$" not in text
