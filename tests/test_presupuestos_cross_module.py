"""Presupuestos 跨模块闭环：报价 → POS 销售 → 库存/应收/权限/PDF。"""

import json
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import Client, InventoryTransaction, Order, Product, QuotationRecord

from tests.shift_helpers import open_cash_shift


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def _product(session: Session, code: str, stock: int = 10, price: float = 100.0) -> Product:
    part = Product(
        code=code,
        name="Producto Presupuesto",
        brand="GENERAL",
        stock=stock,
        price=price,
        cost_price=50.0,
        tax_rate=0.16,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _client(session: Session, name: str, discount: float = 0.0) -> Client:
    client = Client(
        name=name,
        client_type="Regular",
        discount_percent=discount,
        credit_limit=1000.0,
        payment_terms=30,
        rif_or_cedula="V-12345678",
    )
    session.add(client)
    session.commit()
    session.refresh(client)
    return client


def _quote(
    client: TestClient,
    session: Session,
    *,
    client_row: Client,
    code: str,
    quantity: int,
    price: float,
    payment_method: str = "Cash_USD",
) -> QuotationRecord:
    response = client.post(
        "/api/quotations/generate",
        json={
            "client_id": client_row.id,
            "client_name": client_row.name,
            "payment_method": payment_method,
            "items": [
                {
                    "code": code,
                    "name": "Producto Presupuesto",
                    "brand": "GENERAL",
                    "quantity": quantity,
                    "price": price,
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    session.expire_all()
    record = session.exec(
        select(QuotationRecord).where(
            QuotationRecord.quotation_no == response.json()["quotation_no"]
        )
    ).one()
    return record


def _pos_payload(
    *,
    client_row: Client,
    code: str,
    quantity: int,
    price: float,
    sale_mode: str,
    payment_method: str,
    payment_splits: dict | None,
) -> dict:
    return {
        "client_id": client_row.id,
        "client_name": client_row.name,
        "sale_mode": sale_mode,
        "payment_method": payment_method,
        "payment_splits": payment_splits,
        "igtf_amount": 0,
        "items": [
            {
                "code": code,
                "name": "Producto Presupuesto",
                "brand": "GENERAL",
                "quantity": quantity,
                "price": price,
            }
        ],
    }


def test_quote_to_pos_cash_chain_keeps_amounts_stock_and_pdf(
    client: TestClient, session: Session
):
    part = _product(session, "PRESU-CASH-1")
    customer = _client(session, "Cliente Presupuesto Cash", discount=10.0)
    quote = _quote(
        client,
        session,
        client_row=customer,
        code=part.code,
        quantity=2,
        price=100.0,
    )

    # 报价只生成快照，不碰库存、不产生订单/应收。
    assert quote.client_discount_percent == 10.0
    assert quote.gross_total_usd == 200.0
    assert quote.discount_amount_usd == 20.0
    assert quote.total_usd == 180.0
    session.expire_all()
    assert session.get(Product, part.id).stock == 10
    assert session.get(Client, customer.id).debt == 0.0
    assert session.exec(select(Order)).all() == []

    quote_pdf = client.get(
        f"/api/quotations/download/{quote.id}?source=quotation"
    )
    assert quote_pdf.status_code == 200, quote_pdf.text
    assert quote_pdf.headers["content-type"].startswith("application/pdf")
    assert len(quote_pdf.content) > 1000

    open_cash_shift(client)
    response = client.post(
        "/api/pos/orders",
        json=_pos_payload(
            client_row=customer,
            code=part.code,
            quantity=2,
            price=100.0,
            sale_mode="mayor",
            payment_method="Cash_USD",
            payment_splits={"cashUsd": 180.0},
        ),
    )
    assert response.status_code == 200, response.text
    sale = response.json()
    assert sale["total_usd"] == 180.0
    assert sale["gross_amount_usd"] == 200.0
    assert sale["discount_amount_usd"] == 20.0
    assert sale["client_discount_percent"] == 10.0
    assert sale["payment_status"] == "PAID"
    assert sale["client_debt_after"] == 0.0

    session.expire_all()
    order = session.get(Order, sale["order_id"])
    assert order is not None
    assert order.operator == "test_bot"
    assert order.sale_mode == "mayor"
    assert order.total_usd == 180.0
    assert session.get(Product, part.id).stock == 8
    assert session.get(Client, customer.id).debt == 0.0
    tx = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.part_code == part.code)
        .order_by(InventoryTransaction.id.desc())
    ).first()
    assert tx is not None
    assert tx.type == "OUT"
    assert Decimal(str(tx.quantity)) == Decimal("2.0000")
    assert Decimal(str(tx.balance_after)) == Decimal("8.0000")

    converted = client.post(
        f"/api/quotations/{quote.id}/mark-converted",
        json={"order_id": order.id},
    )
    assert converted.status_code == 200, converted.text
    assert converted.json()["status"] == "success"
    session.expire_all()
    quote = session.get(QuotationRecord, quote.id)
    assert quote.converted_order_id == order.id
    assert quote.converted_at is not None

    again = client.post(
        f"/api/quotations/{quote.id}/mark-converted",
        json={"order_id": order.id},
    )
    assert again.status_code == 200, again.text
    assert again.json()["status"] == "already_converted"
    assert again.json()["order_id"] == order.id

    listed = client.get("/api/quotations")
    assert listed.status_code == 200, listed.text
    row = next(item for item in listed.json() if item["id"] == quote.id)
    assert row["status"] == "CONVERTED"
    assert row["converted_order_id"] == order.id

    order_pdf = client.get(
        f"/api/quotations/download/{order.id}?source=order"
    )
    assert order_pdf.status_code == 200, order_pdf.text
    assert order_pdf.headers["content-type"].startswith("application/pdf")
    assert len(order_pdf.content) > 1000


def test_quote_fiado_only_creates_receivable_at_pos_checkout(
    client: TestClient, session: Session
):
    part = _product(session, "PRESU-FIADO-1", stock=5, price=50.0)
    customer = _client(session, "Cliente Presupuesto Fiado", discount=0.0)
    quote = _quote(
        client,
        session,
        client_row=customer,
        code=part.code,
        quantity=1,
        price=50.0,
        payment_method="Fiado_USD",
    )

    assert quote.total_usd == 50.0
    session.expire_all()
    assert session.get(Client, customer.id).debt == 0.0
    assert session.get(Product, part.id).stock == 5

    open_cash_shift(client)
    response = client.post(
        "/api/pos/orders",
        json=_pos_payload(
            client_row=customer,
            code=part.code,
            quantity=1,
            price=50.0,
            sale_mode="mayor",
            payment_method="Fiado_USD",
            payment_splits=None,
        ),
    )
    assert response.status_code == 200, response.text
    sale = response.json()
    assert sale["total_usd"] == 50.0
    assert sale["paid_amount_usd"] == 0.0
    assert sale["payment_status"] == "UNPAID"
    assert sale["due_date"] is not None
    assert sale["client_debt_after"] == 50.0

    session.expire_all()
    assert session.get(Client, customer.id).debt == 50.0
    assert session.get(Product, part.id).stock == 4
    order = session.get(Order, sale["order_id"])
    assert order.payment_status == "UNPAID"
    assert order.due_date is not None

    marked = client.post(
        f"/api/quotations/{quote.id}/mark-converted",
        json={"order_id": order.id},
    )
    assert marked.status_code == 200, marked.text
    session.expire_all()
    assert session.get(QuotationRecord, quote.id).converted_order_id == order.id


def test_quote_pdf_and_conversion_follow_operator_scope(
    client: TestClient, session: Session
):
    part = _product(session, "PRESU-SCOPE-1")
    customer = _client(session, "Cliente Presupuesto Scope")
    quote = _quote(
        client,
        session,
        client_row=customer,
        code=part.code,
        quantity=1,
        price=30.0,
    )

    _act_as(Actor("cajero_presu", "cashier", ["pos:access", "pos:checkout"]))
    assert (
        client.get(
            f"/api/quotations/download/{quote.id}?source=quotation"
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/quotation/image/download?quotation_no={quote.quotation_no}"
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/quotations/{quote.id}/mark-converted",
            json={"order_id": 999999},
        ).status_code
        == 403
    )
    assert client.get("/api/quotations").status_code == 403

    _act_as(Actor("gerente_presu", "manager", ["pos:access", "sales:history_all"]))
    assert (
        client.get(
            f"/api/quotations/download/{quote.id}?source=quotation"
        ).status_code
        == 200
    )
    image = client.get(
        f"/api/quotation/image/download?quotation_no={quote.quotation_no}"
    )
    assert image.status_code == 200, image.text
    assert image.headers["content-type"].startswith("image/png")

    _act_as(Actor("test_bot", "super_admin", ["*"]))


def test_quotation_generation_rejects_detal_sale_mode(
    client: TestClient, session: Session
):
    """报价只允许 Mayor 生成；旧 Detal 入口传 sale_mode=detal 必须被拒绝。"""
    before = session.exec(select(QuotationRecord)).all()
    response = client.post(
        "/api/quotations/generate",
        json={
            "client_name": "Cliente Detal Rechazado",
            "payment_method": "Cash_USD",
            "sale_mode": "detal",
            "items": [
                {
                    "code": "PRESU-DETAL-BLOCK",
                    "name": "Producto Detal",
                    "brand": "GENERAL",
                    "quantity": 1,
                    "price": 10.0,
                }
            ],
        },
    )
    assert response.status_code == 422, response.text
    session.expire_all()
    assert len(session.exec(select(QuotationRecord)).all()) == len(before)


def test_quotation_cannot_be_converted_to_detal_order(
    client: TestClient, session: Session
):
    """报价单不能被 Detal 订单核销，避免 180 报价被 200 零售单吃掉。"""
    part = _product(session, "PRESU-DETAL-CONV", price=100.0)
    customer = _client(session, "Cliente Detal Conversion")
    quote = _quote(
        client,
        session,
        client_row=customer,
        code=part.code,
        quantity=1,
        price=100.0,
    )

    open_cash_shift(client)
    response = client.post(
        "/api/pos/orders",
        json=_pos_payload(
            client_row=customer,
            code=part.code,
            quantity=1,
            price=100.0,
            sale_mode="detal",
            payment_method="Cash_USD",
            payment_splits={"cashUsd": 100.0},
        ),
    )
    assert response.status_code == 200, response.text
    order = session.get(Order, response.json()["order_id"])
    assert order.sale_mode == "detal"

    converted = client.post(
        f"/api/quotations/{quote.id}/mark-converted",
        json={"order_id": order.id},
    )
    assert converted.status_code == 400, converted.text
    assert "mayor" in converted.json()["detail"].lower()
    session.expire_all()
    assert session.get(QuotationRecord, quote.id).converted_order_id is None


def test_quotation_conversion_rejects_amount_mismatch(
    client: TestClient, session: Session
):
    """报价与订单金额不一致时不能标记转单，防止口径漂移被静默核销。"""
    part = _product(session, "PRESU-AMOUNT-GUARD", price=100.0)
    customer = _client(session, "Cliente Monto Guard")
    quote = _quote(
        client,
        session,
        client_row=customer,
        code=part.code,
        quantity=1,
        price=100.0,
    )
    order = Order(
        order_no="TEST-QUOTE-MISMATCH",
        client_id=customer.id,
        client_name=customer.name,
        operator="test_bot",
        total_usd=90.0,
        total_bs=3285.0,
        bcv_rate=36.5,
        payment_method="Cash_USD",
        sale_mode="mayor",
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    converted = client.post(
        f"/api/quotations/{quote.id}/mark-converted",
        json={"order_id": order.id},
    )
    assert converted.status_code == 409, converted.text
    assert "no coincide" in converted.json()["detail"].lower()
    session.expire_all()
    assert session.get(QuotationRecord, quote.id).converted_order_id is None


def test_quotation_snapshot_keeps_mayor_unit_metadata(
    client: TestClient, session: Session
):
    """报价快照保留销售单位/档位，转回 Mayor 时不会把箱按主单位重算。"""
    part = _product(session, "PRESU-UNIT-SNAPSHOT", price=50.0)
    customer = _client(session, "Cliente Unidad Snapshot")

    response = client.post(
        "/api/quotations/generate",
        json={
            "client_id": customer.id,
            "client_name": customer.name,
            "payment_method": "quotation",
            "sale_mode": "mayor",
            "items": [
                {
                    "code": part.code,
                    "name": part.name,
                    "brand": part.brand,
                    "quantity": 1,
                    "price": 100.0,
                    "unit_code": "box",
                    "base_quantity": 2,
                    "base_price": 50.0,
                    "packaging_price": 100.0,
                    "packaging_qty": 2,
                    "price_tier": "Mayor 1",
                    "tier_manual": True,
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["quotation_id"] > 0
    session.expire_all()
    quote = session.get(QuotationRecord, response.json()["quotation_id"])
    item = json.loads(quote.items_json)[0]
    assert item["unit_code"] == "box"
    assert item["base_quantity"] == 2
    assert item["base_price"] == 50.0
    assert item["packaging_price"] == 100.0
    assert item["packaging_qty"] == 2
    assert item["price_tier"] == "Mayor 1"
    assert item["tier_manual"] is True
