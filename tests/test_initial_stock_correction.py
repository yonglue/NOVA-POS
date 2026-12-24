"""期初修正单：保留原始 INIT 流水，按净差额调整库存并留审计。"""
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import InitialStockCorrection, InventoryTransaction, Product


def _create_part(client: TestClient, code: str, stock: int):
    response = client.post(
        "/api/parts/json",
        json={
            "code": code,
            "name": f"Producto {code}",
            "brand": "GENERAL",
            "category": "General",
            "stock": stock,
            "price": "12.00",
            "cost_price": "5.00",
            "tax_rate": "0.16",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["id"]


def test_get_initial_stock_info(client: TestClient, session: Session):
    part_id = _create_part(client, "INIT-GET-1", 10)

    response = client.get(f"/api/parts/{part_id}/initial-stock")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["initial_quantity"] == 10
    assert body["current_stock"] == 10
    assert body["can_correct"] is True
    assert body["batch_no"].startswith("INIT-")


def test_correction_keeps_original_and_writes_net_delta(
    client: TestClient, session: Session
):
    part_id = _create_part(client, "INIT-CORR-1", 10)
    original = session.exec(
        select(InventoryTransaction).where(
            InventoryTransaction.part_id == part_id,
            InventoryTransaction.batch_no.like("INIT-%"),
        )
    ).one()

    response = client.post(
        f"/api/parts/{part_id}/initial-stock/correction",
        json={"new_quantity": 6, "reason": "Conteo físico inicial"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["original_quantity"] == 10
    assert body["new_quantity"] == 6
    assert body["delta"] == -4
    assert body["new_stock"] == 6
    assert body["batch_no"].startswith("INIT-ADJ-")

    session.expire_all()
    assert session.get(Product, part_id).stock == 6
    # 原始 INIT 流水不能被改
    assert session.get(InventoryTransaction, original.id).quantity == 10
    correction = session.exec(
        select(InitialStockCorrection).where(
            InitialStockCorrection.part_id == part_id
        )
    ).one()
    assert correction.original_quantity == 10
    assert correction.new_quantity == 6
    assert correction.delta == -4
    assert correction.new_stock_after == 6
    adjustment = session.exec(
        select(InventoryTransaction).where(
            InventoryTransaction.batch_no == body["batch_no"]
        )
    ).one()
    assert adjustment.type == "OUT"
    assert adjustment.quantity == 4
    assert adjustment.balance_after == 6


def test_correction_upward_and_idempotent(client: TestClient, session: Session):
    part_id = _create_part(client, "INIT-CORR-2", 4)
    payload = {
        "new_quantity": 9,
        "reason": "Factura de compra inicial",
        "request_id": "init-corr-idem-1",
    }

    first = client.post(
        f"/api/parts/{part_id}/initial-stock/correction", json=payload
    )
    second = client.post(
        f"/api/parts/{part_id}/initial-stock/correction", json=payload
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["new_stock"] == 9
    assert second.json()["idempotent"] is True

    session.expire_all()
    assert session.get(Product, part_id).stock == 9
    corrections = session.exec(
        select(InitialStockCorrection).where(
            InitialStockCorrection.part_id == part_id
        )
    ).all()
    assert len(corrections) == 1


def test_correction_rejects_if_it_would_make_stock_negative(
    client: TestClient, session: Session
):
    part_id = _create_part(client, "INIT-CORR-3", 10)
    out = client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "OUT",
            "reason": "Venta",
            "items": [{"part_id": part_id, "quantity": 9, "unit_price": 12}],
        },
    )
    assert out.status_code == 200, out.text

    response = client.post(
        f"/api/parts/{part_id}/initial-stock/correction",
        json={"new_quantity": 0, "reason": "Corrección imposible"},
    )

    assert response.status_code == 400, response.text
    session.expire_all()
    assert session.get(Product, part_id).stock == 1


def test_correction_requires_initial_transaction(client: TestClient, session: Session):
    part_id = _create_part(client, "INIT-CORR-4", 0)

    info = client.get(f"/api/parts/{part_id}/initial-stock")
    assert info.status_code == 200
    assert info.json()["initial_quantity"] is None
    assert info.json()["can_correct"] is False

    response = client.post(
        f"/api/parts/{part_id}/initial-stock/correction",
        json={"new_quantity": 5, "reason": "No hay carga inicial"},
    )
    assert response.status_code == 400, response.text
    assert "carga inicial" in response.text.lower()
