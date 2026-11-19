from io import BytesIO

from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlmodel import Session, select

from app.models import Client, Supplier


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


def test_clients_dry_run_does_not_write_then_imports(client: TestClient, session: Session):
    preview = _upload(client, "/api/import/clients", "clients.csv", CLIENTS_CSV, dry_run=True)
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert data["created_count"] == 2
    assert data["error_count"] == 0
    assert session.exec(select(Client)).all() == []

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

    updated = _upload(
        client, "/api/import/clients", "clients.csv", CLIENTS_CSV,
        update_existing=True, overwrite_balances=False,
    )
    assert updated.status_code == 200
    assert updated.json()["updated_count"] == 2
    session.expire_all()
    row = session.get(Client, existing.id)
    assert row.phone == "0414-1111111"
    assert row.debt == 100.0

    overwritten = _upload(
        client, "/api/import/clients", "clients.csv", CLIENTS_CSV,
        update_existing=True, overwrite_balances=True,
    )
    assert overwritten.status_code == 200
    session.expire_all()
    assert session.get(Client, existing.id).debt == 125.5


def test_suppliers_import_and_template(client: TestClient, session: Session):
    imported = _upload(client, "/api/import/suppliers", "suppliers.csv", SUPPLIERS_CSV)
    assert imported.status_code == 200, imported.text
    assert imported.json()["created_count"] == 2

    session.expire_all()
    suppliers = session.exec(select(Supplier).order_by(Supplier.name)).all()
    assert [s.name for s in suppliers] == ["Proveedor Dos", "Proveedor Uno"]
    assert suppliers[1].debt_usd == 250.75
    assert suppliers[1].contact_person == "Ana"
    assert suppliers[0].credit_limit == 0.0  # 0 = sin límite, valor explícito del CSV

    template = client.get("/api/import/template/suppliers")
    assert template.status_code == 200
    assert "nombre,contacto,telefono" in template.text


def test_clients_excel_import(client: TestClient, session: Session):
    wb = Workbook()
    ws = wb.active
    ws.append(["codigo_cliente", "nombre", "telefono", "deuda_inicial"])
    ws.append(["XLS-1", "Cliente Excel", "0414-5555555", 42.25])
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
