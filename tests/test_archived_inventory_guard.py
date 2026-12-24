"""归档商品不得再进入任何库存写路径。

归档规则：商品归档后只能作为历史主数据存在，不能再收货、出库、盘点或手录流水。
"""
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Product, Supplier


def _archived_part(session: Session, code: str) -> Product:
    part = Product(
        code=code,
        name=f"Archivado {code}",
        brand="GENERAL",
        stock=0,
        price=10.0,
        cost_price=5.0,
        is_active=False,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _assert_archived_error(response):
    assert response.status_code == 409, response.text
    body = response.json()["detail"]
    assert body["code"] == "PART_ARCHIVED"
    assert "archivado" in body["message"].lower()


def test_batch_movement_rejects_archived_part(client: TestClient, session: Session):
    part = _archived_part(session, "ARCH-BATCH")
    part_id = part.id

    response = client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "IN",
            "reason": "MANUAL_RECEIPT",
            "items": [{"part_id": part_id, "quantity": 3, "unit_price": 5}],
        },
    )

    _assert_archived_error(response)
    session.expire_all()
    assert session.get(Product, part_id).stock == 0


def test_mobile_stock_in_rejects_archived_part(client: TestClient, session: Session):
    part = _archived_part(session, "ARCH-MOBILE")
    part_id = part.id

    response = client.post(
        "/api/inventory/stock-in",
        json={"items": [{"part_id": part_id, "quantity": 3}]},
    )

    _assert_archived_error(response)
    session.expire_all()
    assert session.get(Product, part_id).stock == 0


def test_manual_transaction_rejects_archived_part(client: TestClient, session: Session):
    part = _archived_part(session, "ARCH-MANUAL")
    part_id = part.id

    response = client.post(
        "/api/transactions",
        json={
            "type": "IN",
            "part_code": part.code,
            "part_name": part.name,
            "quantity": 3,
            "unit_price": 5,
        },
    )

    _assert_archived_error(response)
    session.expire_all()
    assert session.get(Product, part_id).stock == 0


def test_product_edit_rejects_archived_part(client: TestClient, session: Session):
    part = _archived_part(session, "ARCH-EDIT")
    part_id = part.id

    response = client.put(
        f"/api/parts/{part_id}/json",
        json={
            "code": part.code,
            "name": part.name,
            "brand": "GENERAL",
            "category": "General",
            "stock": 5,
            "price": "10.00",
            "cost_price": "5.00",
            "tax_rate": "0.16",
        },
    )

    _assert_archived_error(response)
    session.expire_all()
    assert session.get(Product, part_id).stock == 0


def test_purchase_receive_rejects_archived_part(client: TestClient, session: Session):
    part = _archived_part(session, "ARCH-PO")
    supplier = Supplier(name="Proveedor archivo")
    session.add(supplier)
    session.commit()
    session.refresh(supplier)

    created = client.post(
        "/api/purchase-orders",
        json={
            "supplier_id": supplier.id,
            "supplier_name": supplier.name,
            "items": [{
                "code": part.code,
                "name": part.name,
                "brand": "GENERAL",
                "quantity": 2,
                "unit_price": 5.0,
            }],
        },
    )
    assert created.status_code == 200, created.text

    response = client.post(
        f"/api/purchase-orders/{created.json()['po_id']}/receive",
        json={"confirm_price_anomaly": True},
    )

    _assert_archived_error(response)
    session.expire_all()
    assert session.get(Product, part.id).stock == 0


def test_parts_import_does_not_increase_archived_stock(
    client: TestClient, session: Session
):
    part = _archived_part(session, "ARCH-IMPORT")
    part_id = part.id
    csv_body = (
        "Código,Nombre,Marca,Categoría,Stock,Precio Venta (USD)\n"
        f"{part.code},Archivado import,GENERAL,General,5,10.00\n"
    )

    response = client.post(
        "/api/import/parts?update_stock=true",
        files={"file": ("parts.csv", csv_body.encode("utf-8"), "text/csv")},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["has_errors"] is True
    assert any("archivado" in error.lower() for error in body["errors"])
    session.expire_all()
    assert session.get(Product, part_id).stock == 0
