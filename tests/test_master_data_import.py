import pytest
from datetime import date
from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlmodel import Session, select

from app.models import Client, ClientPaymentRecord, Order, PurchaseOrder, Supplier, SupplierPaymentRecord
from app.services.aging import get_ap_aging, get_ar_aging


CLIENTS_CSV = """codigo_cliente;nombre;nombre_comercial;rif;telefono;direccion;tipo_cliente;limite_credito;dias_credito;deuda_inicial;contribuyente_especial;notas
CLI-001;Cliente Uno;Repuestos Uno;J-11111111-1;0414-1111111;Valencia;Regular;500;30;125,50;Sí;Primero
CLI-002;Cliente Dos;Repuestos Dos;J-22222222-2;0414-2222222;Caracas;Mayorista;1.000,00;15;0;No;Segundo
"""

SUPPLIERS_CSV = """nombre;contacto;telefono;direccion;dias_credito;limite_credito;deuda_inicial
Proveedor Uno;Ana;0414-3333333;Valencia;30;5000;250,75
Proveedor Dos;Luis;0414-4444444;Caracas;0;0;0
"""


def _upload(client: TestClient, path: str, filename: str, content: str, **params):
    query = "&".join(f"{k}={str(v).lower()}" for k, v in params.items())
    return client.post(
        f"{path}{'?' + query if query else ''}",
        files={"file": (filename, content.encode("utf-8"), "text/csv")},
    )


def _opening_client_order(session: Session, client: Client) -> Order:
    return session.exec(
        select(Order).where(Order.client_id == client.id, Order.status == "OPENING")
    ).first()


def test_clients_dry_run_does_not_write_then_imports(client: TestClient, session: Session):
    preview = _upload(client, "/api/import/clients", "clients.csv", CLIENTS_CSV, dry_run=True)
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert data["created_count"] == 2
    assert data["opening_count"] >= 1
    assert data["error_count"] == 0
    assert session.exec(select(Client)).all() == []
    assert session.exec(select(Order)).all() == []

    imported = _upload(client, "/api/import/clients", "clients.csv", CLIENTS_CSV)
    assert imported.status_code == 200, imported.text
    assert imported.json()["created_count"] == 2

    session.expire_all()
    clients = session.exec(select(Client).order_by(Client.name)).all()
    assert [c.name for c in clients] == ["Cliente Dos", "Cliente Uno"]
    assert clients[1].debt == 125.5
    assert clients[1].is_special_taxpayer is True
    assert clients[0].credit_limit == 1000.0
    assert clients[0].payment_terms == 15

    opening = _opening_client_order(session, clients[1])
    assert opening is not None
    assert opening.order_no == f"SALDO-CLI-{clients[1].id}"
    assert opening.total_usd == 125.5
    assert opening.payment_status == "UNPAID"
    assert opening.payment_method == "Saldo_Inicial"

    aging = get_ar_aging(session, date.today())
    assert aging["total_debt"] == 125.5
    assert [e["client_name"] for e in aging["entities"]] == ["Cliente Uno"]


def test_clients_import_accepts_tax_agent_type_and_spe_validity(
    client: TestClient, session: Session
):
    csv_text = (
        "codigo_cliente;nombre;rif;condicion_fiscal;vigencia_spe;contribuyente_especial\n"
        "CLI-TAX;Cliente Fiscal;J-99999999-9;STATE;2027-12-31;No\n"
        "CLI-SPE;Cliente SPE;J-88888888-8;SPE;2028-06-30;Sí\n"
    )
    res = _upload(client, "/api/import/clients", "clients-tax.csv", csv_text)
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 2

    session.expire_all()
    state = session.exec(
        select(Client).where(Client.name == "Cliente Fiscal")
    ).first()
    spe = session.exec(select(Client).where(Client.name == "Cliente SPE")).first()
    assert state.tax_agent_type == "STATE"
    assert state.is_special_taxpayer is True
    assert state.spe_valid_until is None
    assert spe.tax_agent_type == "SPE"
    assert spe.is_special_taxpayer is True
    assert spe.spe_valid_until == date(2028, 6, 30)


def test_clients_existing_is_skipped_unless_update_and_balance_overwrite(
    client: TestClient, session: Session
):
    existing = Client(name="Cliente Uno", client_code="CLI-001", debt=100.0, phone="OLD")
    session.add(existing)
    session.commit()

    skipped = _upload(client, "/api/import/clients", "clients.csv", CLIENTS_CSV)
    assert skipped.status_code == 200
    assert skipped.json()["skipped_count"] == 1
    session.expire_all()
    assert session.get(Client, existing.id).phone == "OLD"
    assert session.get(Client, existing.id).debt == 100.0
    assert _opening_client_order(session, existing) is None

    updated = _upload(
        client, "/api/import/clients", "clients.csv", CLIENTS_CSV,
        update_existing=True, overwrite_balances=False,
    )
    assert updated.status_code == 200
    assert updated.json()["updated_count"] == 2
    assert updated.json()["opening_count"] == 0
    session.expire_all()
    row = session.get(Client, existing.id)
    assert row.phone == "0414-1111111"
    assert row.debt == 100.0
    assert _opening_client_order(session, existing) is None

    overwritten = _upload(
        client, "/api/import/clients", "clients.csv", CLIENTS_CSV,
        update_existing=True, overwrite_balances=True,
    )
    assert overwritten.status_code == 200
    assert overwritten.json()["opening_count"] == 1
    session.expire_all()
    assert session.get(Client, existing.id).debt == 125.5
    opening = _opening_client_order(session, existing)
    assert opening is not None
    assert opening.total_usd == 125.5


def test_suppliers_import_creates_opening_ap_and_template(client: TestClient, session: Session):
    imported = _upload(client, "/api/import/suppliers", "suppliers.csv", SUPPLIERS_CSV)
    assert imported.status_code == 200, imported.text
    assert imported.json()["created_count"] == 2
    assert imported.json()["opening_count"] == 1

    session.expire_all()
    suppliers = session.exec(select(Supplier).order_by(Supplier.name)).all()
    assert [s.name for s in suppliers] == ["Proveedor Dos", "Proveedor Uno"]
    assert suppliers[1].debt_usd == 250.75
    assert suppliers[1].contact_person == "Ana"
    assert suppliers[0].credit_limit == 0.0

    opening = session.exec(
        select(PurchaseOrder).where(
            PurchaseOrder.supplier_id == suppliers[1].id,
            PurchaseOrder.status == "OPENING",
        )
    ).first()
    assert opening is not None
    assert opening.total_amount_usd == 250.75
    assert opening.received_amount_usd == 250.75
    assert opening.payable_amount_usd == 250.75

    aging = get_ap_aging(session, date.today())
    assert aging["total_debt"] == 250.75
    assert [e["supplier_name"] for e in aging["entities"]] == ["Proveedor Uno"]

    # 期初单不应污染采购业务列表
    listed = client.get("/api/purchase-orders")
    assert listed.status_code == 200
    assert listed.json() == []

    template = client.get("/api/import/template/suppliers")
    assert template.status_code == 200
    assert "fecha_saldo_inicial" in template.text


def test_opening_client_balance_can_be_repaid_fifo(client: TestClient, session: Session):
    imported = _upload(client, "/api/import/clients", "clients.csv", CLIENTS_CSV)
    assert imported.status_code == 200, imported.text
    session.expire_all()
    customer = session.exec(select(Client).where(Client.name == "Cliente Uno")).first()
    opening = _opening_client_order(session, customer)
    assert opening is not None

    res = client.post("/api/clients/repay", json={
        "client_id": customer.id,
        "client_name": customer.name,
        "amount_paid": 50.0,
        "currency": "USD",
        "payment_method": "Cash_USD",
    })
    assert res.status_code == 200, res.text
    session.expire_all()
    assert session.get(Client, customer.id).debt == 75.5
    assert session.get(Order, opening.id).paid_amount_usd == 50.0
    assert session.get(Order, opening.id).payment_status == "PARTIAL"
    assert get_ar_aging(session, date.today())["total_debt"] == 75.5


def test_opening_supplier_balance_can_be_paid_fifo(client: TestClient, session: Session):
    imported = _upload(client, "/api/import/suppliers", "suppliers.csv", SUPPLIERS_CSV)
    assert imported.status_code == 200, imported.text
    session.expire_all()
    supplier = session.exec(select(Supplier).where(Supplier.name == "Proveedor Uno")).first()
    opening = session.exec(
        select(PurchaseOrder).where(
            PurchaseOrder.supplier_id == supplier.id,
            PurchaseOrder.status == "OPENING",
        )
    ).first()
    assert opening is not None

    res = client.post(f"/api/suppliers/{supplier.id}/pay", json={
        "amount_paid": 100.0,
        "currency": "USD",
        "payment_method": "Cash_USD",
        "attachment_url": "/uploads/test.pdf",
    })
    assert res.status_code == 200, res.text
    session.expire_all()
    assert session.get(Supplier, supplier.id).debt_usd == 150.75
    assert session.get(PurchaseOrder, opening.id).paid_amount_usd == 100.0
    assert session.get(PurchaseOrder, opening.id).payment_status == "PARTIAL"
    assert get_ap_aging(session, date.today())["total_debt"] == 150.75


def test_existing_client_with_activity_blocks_balance_overwrite(
    client: TestClient, session: Session
):
    customer = Client(name="Cliente Uno", client_code="CLI-001", debt=100.0)
    session.add(customer)
    session.commit()
    session.add(Order(
        order_no="TEST-ACTIVE-1",
        client_id=customer.id,
        client_name=customer.name,
        total_usd=50.0,
        total_bs=50.0,
        bcv_rate=1.0,
        payment_method="Cash_USD",
        operator="test",
        status="COMPLETED",
        payment_status="PAID",
    ))
    session.commit()

    res = _upload(
        client, "/api/import/clients", "clients.csv", CLIENTS_CSV,
        update_existing=True, overwrite_balances=True,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["skipped_count"] == 1
    assert data["error_count"] == 1
    assert "ya tiene operaciones" in data["errors"][0]["error"]
    session.expire_all()
    assert session.get(Client, customer.id).debt == 100.0
    assert _opening_client_order(session, customer) is None


def test_clients_excel_import_creates_opening(client: TestClient, session: Session):
    wb = Workbook()
    ws = wb.active
    ws.append(["codigo_cliente", "nombre", "telefono", "deuda_inicial", "fecha_saldo_inicial"])
    ws.append(["XLS-1", "Cliente Excel", "0414-5555555", 42.25, "2025-12-31"])
    buf = BytesIO()
    wb.save(buf)

    res = client.post(
        "/api/import/clients",
        files={"file": ("clients.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 1
    session.expire_all()
    row = session.exec(select(Client).where(Client.client_code == "XLS-1")).first()
    assert row.debt == 42.25
    opening = _opening_client_order(session, row)
    assert opening is not None
    assert opening.created_at.date() == date(2025, 12, 31)


def test_opening_documents_render_client_and_supplier_statements(
    client: TestClient, session: Session
):
    _upload(client, "/api/import/clients", "clients.csv", CLIENTS_CSV)
    _upload(client, "/api/import/suppliers", "suppliers.csv", SUPPLIERS_CSV)
    session.expire_all()
    customer = session.exec(select(Client).where(Client.name == "Cliente Uno")).first()
    supplier = session.exec(select(Supplier).where(Supplier.name == "Proveedor Uno")).first()

    assert client.get(f"/api/clients/{customer.id}/statement-data").status_code == 200
    assert client.get(f"/api/clients/{customer.id}/statement-image").status_code == 200
    assert client.get(f"/api/suppliers/{supplier.id}/statement").status_code == 200


def test_delete_client_after_opening_document_is_paid(client: TestClient, session: Session):
    _upload(client, "/api/import/clients", "clients.csv", CLIENTS_CSV)
    session.expire_all()
    customer = session.exec(select(Client).where(Client.name == "Cliente Uno")).first()
    resp = client.post("/api/clients/repay", json={
        "client_id": customer.id, "client_name": customer.name,
        "amount_paid": 125.5, "currency": "USD", "payment_method": "Cash_USD",
    })
    assert resp.status_code == 200, resp.text
    assert client.delete(f"/api/clients/{customer.id}").status_code == 200
    session.expire_all()
    assert session.exec(select(Client).where(Client.id == customer.id)).first() is None
    assert session.exec(select(Order).where(Order.client_id == customer.id)).all() == []
    assert session.exec(select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == customer.id)).all() == []


def test_delete_supplier_after_opening_document_is_paid(client: TestClient, session: Session):
    _upload(client, "/api/import/suppliers", "suppliers.csv", SUPPLIERS_CSV)
    session.expire_all()
    supplier = session.exec(select(Supplier).where(Supplier.name == "Proveedor Uno")).first()
    resp = client.post(f"/api/suppliers/{supplier.id}/pay", json={
        "amount_paid": 250.75, "currency": "USD", "payment_method": "Cash_USD",
        "attachment_url": "/uploads/test.pdf",
    })
    assert resp.status_code == 200, resp.text
    assert client.delete(f"/api/suppliers/{supplier.id}").status_code == 200
    session.expire_all()
    assert session.exec(select(Supplier).where(Supplier.id == supplier.id)).first() is None
    assert session.exec(select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier.id)).all() == []
    assert session.exec(select(SupplierPaymentRecord).where(SupplierPaymentRecord.supplier_id == supplier.id)).all() == []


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
