"""第三刀：税控队列/文档与报价单下载的归属范围回归。"""

import json
from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.main import app
from app.models import AuditLog, Client, Order, QuotationRecord, _VENEZUELA_TZ


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def _order(
    session: Session,
    order_no: str,
    operator: str,
    client_id: int,
    total: float,
    *,
    billing_status: str = "NOT_REQUIRED",
    client_rif: str | None = None,
    sales_channel: str = "detal",
    document_kind: str = "INTERNAL_SALE",
) -> Order:
    order = Order(
        order_no=order_no,
        client_id=client_id,
        client_name="Cliente QA",
        operator=operator,
        payment_method="Cash_USD",
        total_usd=total,
        total_bs=total * 10,
        bcv_rate=10,
        base_amount_usd=total,
        status="COMPLETED",
        payment_status="PAID",
        billing_status=billing_status,
        client_rif=client_rif,
        sales_channel=sales_channel,
        document_kind=document_kind,
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def _seed_fiscal(session: Session) -> tuple[Order, Order, FiscalDocument, FiscalDocument]:
    client = Client(name="Cliente QA", phone="0414-000-0000")
    session.add(client)
    session.commit()
    session.refresh(client)
    terminal = FiscalTerminal(
        code="QA-MOCK",
        name="Terminal QA",
        driver_key="mock",
        is_default=True,
    )
    session.add(terminal)
    session.commit()
    session.refresh(terminal)

    own = _order(
        session,
        "QA-FIS-OWN",
        "cajero1",
        client.id,
        10.0,
        billing_status="PENDING",
        client_rif="V-11111111",
        sales_channel="fiscal",
        document_kind="FISCAL_INVOICE",
    )
    other = _order(
        session,
        "QA-FIS-OTHER",
        "cajero2",
        client.id,
        20.0,
        billing_status="PENDING",
        client_rif="V-22222222",
        sales_channel="fiscal",
        document_kind="FISCAL_INVOICE",
    )
    own_doc = FiscalDocument(
        terminal_id=terminal.id,
        order_id=own.id,
        status="ISSUED",
        idempotency_key="qa-fis-own",
        client_name=own.client_name,
        client_rif=own.client_rif,
        fiscal_invoice_no="00000001",
        fiscal_control_no="CTRL-1",
        total_bs=100,
        total_usd_reference=10,
        bcv_rate=10,
    )
    other_doc = FiscalDocument(
        terminal_id=terminal.id,
        order_id=other.id,
        status="ISSUED",
        idempotency_key="qa-fis-other",
        client_name=other.client_name,
        client_rif=other.client_rif,
        fiscal_invoice_no="00000002",
        fiscal_control_no="CTRL-2",
        total_bs=200,
        total_usd_reference=20,
        bcv_rate=10,
    )
    session.add(own_doc)
    session.add(other_doc)
    session.commit()
    session.refresh(own_doc)
    session.refresh(other_doc)
    return own, other, own_doc, other_doc


def _seed_quotations(session: Session) -> tuple[QuotationRecord, QuotationRecord, Order, Order]:
    client = Client(name="Cliente QA", phone="0414-000-0000")
    session.add(client)
    session.commit()
    session.refresh(client)
    own = _order(session, "QA-QUOTE-OWN", "cajero1", client.id, 10.0)
    other = _order(session, "QA-QUOTE-OTHER", "cajero2", client.id, 20.0)

    def quote(no: str, operator: str, total: float) -> QuotationRecord:
        record = QuotationRecord(
            quotation_no=no,
            client_id=client.id,
            client_name="Cliente QA",
            operator=operator,
            total_usd=total,
            total_bs=total * 10,
            bcv_rate=10,
            lang="es",
            items_json=json.dumps(
                [{"code": "QA-1", "name": "Item", "quantity": 1, "price": total}]
            ),
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        return record

    return (
        quote("QA-Q-OWN", "cajero1", 10.0),
        quote("QA-Q-OTHER", "cajero2", 20.0),
        own,
        other,
    )


def test_fiscal_queue_and_documents_are_operator_scoped(
    client: TestClient, session: Session
):
    own, other, _, _ = _seed_fiscal(session)
    _act_as(Actor("cajero1", "cashier", ["pos:access", "pos:checkout"]))

    pending = client.get("/api/fiscal/pending-invoices")
    assert pending.status_code == 200, pending.text
    rows = pending.json()["items"]
    assert [row["order_id"] for row in rows] == [own.id]
    assert rows[0]["client_rif"] is None

    docs = client.get("/api/fiscal/documents")
    assert docs.status_code == 200, docs.text
    doc_rows = docs.json()["items"]
    assert [row["order_id"] for row in doc_rows] == [own.id]
    assert doc_rows[0]["client_rif"] is None

    # 不带 sales:history_all/fiscal:manage 的收银员不能给别人的订单补开票。
    assert client.post(f"/api/fiscal/orders/{other.id}/invoice", json={}).status_code == 403
    assert client.post(f"/api/fiscal/orders/{other.id}/request").status_code == 403


def test_fiscal_manager_can_see_all_and_pii(client: TestClient, session: Session):
    _, _, _, _ = _seed_fiscal(session)
    _act_as(
        Actor(
            "gerente",
            "manager",
            ["pos:access", "pos:checkout", "sales:history_all", "fiscal:manage", "clients:pii"],
        )
    )

    pending = client.get("/api/fiscal/pending-invoices")
    assert pending.status_code == 200, pending.text
    assert pending.json()["total"] == 2
    assert {row["client_rif"] for row in pending.json()["items"]} == {
        "V-11111111",
        "V-22222222",
    }

    docs = client.get("/api/fiscal/documents")
    assert docs.status_code == 200, docs.text
    assert docs.json()["total"] == 2
    assert {row["client_rif"] for row in docs.json()["items"]} == {
        "V-11111111",
        "V-22222222",
    }


def test_quotation_download_and_conversion_are_operator_scoped(
    client: TestClient, session: Session
):
    own_quote, other_quote, own_order, other_order = _seed_quotations(session)
    _act_as(Actor("cajero1", "cashier", ["pos:access"]))

    assert (
        client.get(
            f"/api/quotations/download/{other_quote.id}?source=quotation"
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/quotations/download/{other_order.id}?source=order"
        ).status_code
        == 403
    )
    assert client.get(
        f"/api/quotation/pdf/download?quotation_no={other_quote.quotation_no}"
    ).status_code == 403
    assert client.get(
        f"/api/quotation/image/download?quotation_no={other_quote.quotation_no}"
    ).status_code == 403
    assert (
        client.post(
            f"/api/quotations/{other_quote.id}/mark-converted",
            json={"order_id": own_order.id},
        ).status_code
        == 403
    )

    # 已删除“无单号时返回最新 PDF”的兜底，避免任意收银员拿到别人最近生成的单据。
    assert client.get("/api/quotation/pdf/download").status_code == 404

    # 自己的报价单仍然可以正常下载。
    assert (
        client.get(
            f"/api/quotations/download/{own_quote.id}?source=quotation"
        ).status_code
        == 200
    )


def test_client_ledger_and_pii_export_are_not_open_to_cashier(client: TestClient, session: Session):
    client_row = Client(name="Cliente QA", phone="0414-000-0000")
    session.add(client_row)
    session.commit()
    session.refresh(client_row)

    _act_as(Actor("cajero1", "cashier", ["clients:view", "pos:access"]))
    assert client.get(f"/api/clients/{client_row.id}/statement-data").status_code == 403
    assert client.get(f"/api/clients/{client_row.id}/statement").status_code == 403
    assert client.get(f"/api/clients/{client_row.id}/statement-image").status_code == 403
    assert client.get(f"/api/clients/{client_row.id}/aging").status_code == 403
    assert client.get("/api/export/clients?format=csv&lang=es").status_code == 403

    _act_as(
        Actor(
            "gerente",
            "manager",
            ["clients:view", "clients:pii", "financial:view"],
        )
    )
    assert client.get(f"/api/clients/{client_row.id}/statement-data").status_code == 200
    assert client.get("/api/export/clients?format=csv&lang=es").status_code == 200


def test_client_directory_masks_pii_but_invoice_profile_keeps_rif(
    client: TestClient, session: Session
):
    client_row = Client(
        name="Cliente QA",
        store_name="Tienda QA",
        phone="0414-000-0000",
        address="Av. Principal",
        rif_or_cedula="V-12345678",
        notes="No llamar después de las 6",
    )
    session.add(client_row)
    session.commit()
    session.refresh(client_row)

    _act_as(
        Actor(
            "cajero1",
            "cashier",
            ["clients:view", "pos:access"],
        )
    )
    listing = client.get("/api/clients").json()
    row = next(item for item in listing if item["id"] == client_row.id)
    assert row["name"] == "Cliente QA"
    assert row["phone"] == ""
    assert row["address"] == ""
    assert row["rif_or_cedula"] == ""
    assert row["notes"] == ""
    assert row["search_words"] is None

    page = client.get("/api/clients/paginated?page=1&page_size=20").json()
    page_row = next(item for item in page["items"] if item["id"] == client_row.id)
    assert page_row["phone"] == ""
    assert page_row["rif_or_cedula"] == ""

    detail = client.get(f"/api/clients/{client_row.id}").json()
    assert detail["phone"] == ""
    assert detail["address"] == ""

    invoice_profile = client.get(
        f"/api/clients/{client_row.id}/invoice-profile"
    ).json()
    assert invoice_profile == {
        "id": client_row.id,
        "name": "Cliente QA",
        "store_name": "Tienda QA",
        "rif_or_cedula": "V-12345678",
    }

    # 客户目录仍脱敏；POS 选客接口返回电话/RIF，便于区分同名客户。
    by_phone = client.get(
        "/api/clients/lookup?q=0414-000-0000&limit=10"
    ).json()["items"]
    phone_row = next(item for item in by_phone if item["id"] == client_row.id)
    assert phone_row["phone"] == "0414-000-0000"
    assert phone_row["rif_or_cedula"] == "V-12345678"
    by_rif = client.get("/api/clients/lookup?q=V-12345678&limit=10").json()["items"]
    assert any(item["id"] == client_row.id for item in by_rif)

    _act_as(Actor("gerente", "manager", ["clients:view", "clients:pii"]))
    full = client.get(f"/api/clients/{client_row.id}").json()
    assert full["phone"] == "0414-000-0000"
    assert full["address"] == "Av. Principal"
    assert full["rif_or_cedula"] == "V-12345678"


def test_cashier_clients_edit_updates_and_audits_without_delete(
    client: TestClient, session: Session
):
    """收银台可改客户资料（clients:edit），但删除仍要 clients:manage。"""
    row = Client(
        name="Cliente editable",
        phone="0414-111-1111",
        address="Av. Vieja",
        notes="Nota original",
        credit_limit=100,
    )
    session.add(row)
    session.commit()
    session.refresh(row)

    _act_as(
        Actor(
            "cajero1",
            "cashier",
            ["pos:access", "clients:view", "clients:edit"],
        )
    )
    profile = client.get(f"/api/clients/{row.id}/edit-profile")
    assert profile.status_code == 200, profile.text
    assert profile.json()["address"] == "Av. Vieja"
    assert profile.json()["notes"] == "Nota original"
    assert profile.json()["phone"] == "0414-111-1111"

    body = {
        "name": "Cliente editado",
        "phone": "0414-222-2222",
        "rif_or_cedula": "V-12345678",
        "address": "Av. Nueva",
        "notes": "Actualizado en caja",
        "client_type": "Normal",
        "discount_percent": 0,
        "credit_limit": 100,
        "payment_terms": 30,
    }
    res = client.put(f"/api/clients/{row.id}", json=body)
    assert res.status_code == 200, res.text
    assert res.json()["name"] == "Cliente editado"
    assert res.json()["phone"] == "0414-222-2222"

    log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "UPDATE_CLIENT")
        .order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    assert log.username == "cajero1"
    assert "Cliente editable" in (log.before_json or "")
    assert "Cliente editado" in (log.after_json or "")

    # 编辑不等于管理：删除客户仍被拒绝。
    assert client.delete(f"/api/clients/{row.id}").status_code == 403
