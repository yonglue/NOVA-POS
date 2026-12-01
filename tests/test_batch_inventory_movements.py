from sqlmodel import Session, select

from app.models import Product, InventoryTransaction


def _create_part(session: Session, *, oem: str, stock: int, barcode: str = "") -> Product:
    part = Product(
        oem=oem,
        name=f"Part {oem}",
        brand="GENERAL",
        stock=stock,
        barcode=barcode or None,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def test_batch_stock_in_creates_auditable_transaction_and_searches_barcode(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as session:
        part = _create_part(
            session, oem="BATCH-IN-1", stock=4, barcode="SCAN-987654"
        )
        part_id = part.id

    response = concurrent_client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "IN",
            "reason": "MANUAL_RECEIPT",
            "reference": "REF-100",
            "items": [{"part_id": part_id, "quantity": 3, "unit_price": 8.5}],
        },
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["processed_count"] == 1
    assert result["direction"] == "IN"

    with Session(concurrent_engine) as session:
        updated_part = session.get(Product, part_id)
        transaction = session.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.batch_no == result["batch_no"]
            )
        ).one()
        assert updated_part.stock == 7
        assert transaction.type == "IN"
        assert transaction.quantity == 3
        assert transaction.balance_after == 7
        assert transaction.total_amount == 25.5
        assert transaction.reason == "MANUAL_RECEIPT"
        assert transaction.customer_or_supplier == "REF-100"
        assert transaction.operator == "test_bot"

    search_response = concurrent_client.get("/api/parts/search?q=987654")
    assert search_response.status_code == 200
    assert [part["id"] for part in search_response.json()] == [part_id]


def test_batch_stock_out_updates_multiple_parts(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as session:
        first = _create_part(session, oem="BATCH-OUT-1", stock=8)
        second = _create_part(session, oem="BATCH-OUT-2", stock=5)
        first_id, second_id = first.id, second.id

    response = concurrent_client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "OUT",
            "reason": "DAMAGE",
            "reference": "CHECK-20",
            "items": [
                {"part_id": first_id, "quantity": 2, "unit_price": 3},
                {"part_id": second_id, "quantity": 4, "unit_price": 7},
            ],
        },
    )

    assert response.status_code == 200, response.text
    batch_no = response.json()["batch_no"]
    with Session(concurrent_engine) as session:
        assert session.get(Product, first_id).stock == 6
        assert session.get(Product, second_id).stock == 1
        transactions = session.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.batch_no == batch_no
            )
        ).all()
        assert len(transactions) == 2
        assert {tx.type for tx in transactions} == {"OUT"}
        assert {tx.operator for tx in transactions} == {"test_bot"}


def test_batch_stock_out_insufficient_stock_writes_nothing(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as session:
        part = _create_part(session, oem="BATCH-OUT-LOW", stock=3)
        part_id = part.id

    response = concurrent_client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "OUT",
            "reason": "DAMAGE",
            "items": [
                {"part_id": part_id, "quantity": 2, "unit_price": 1},
                {"part_id": part_id, "quantity": 2, "unit_price": 1},
            ],
        },
    )

    assert response.status_code == 400
    with Session(concurrent_engine) as session:
        assert session.get(Product, part_id).stock == 3
        assert session.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.part_id == part_id
            )
        ).all() == []


def test_batch_movement_converts_packaging_units_to_base_units(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as session:
        part = _create_part(session, oem="BATCH-PACK-1", stock=10)
        part.packaging_qty = 24
        session.add(part)
        session.commit()
        part_id = part.id

    response = concurrent_client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "IN",
            "reason": "MANUAL_RECEIPT",
            "items": [
                {
                    "part_id": part_id,
                    "quantity": 2,
                    "unit": "packaging",
                    "unit_price": 1.5,
                }
            ],
        },
    )

    assert response.status_code == 200, response.text
    batch_no = response.json()["batch_no"]
    with Session(concurrent_engine) as session:
        assert session.get(Product, part_id).stock == 58
        transaction = session.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.batch_no == batch_no
            )
        ).one()
        assert transaction.quantity == 48
        assert transaction.balance_after == 58
        assert transaction.total_amount == 72


def test_batch_packaging_stock_out_checks_base_unit_quantity(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as session:
        part = _create_part(session, oem="BATCH-PACK-LOW", stock=23)
        part.packaging_qty = 24
        session.add(part)
        session.commit()
        part_id = part.id

    response = concurrent_client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "OUT",
            "reason": "DAMAGE",
            "items": [
                {
                    "part_id": part_id,
                    "quantity": 1,
                    "unit": "packaging",
                    "unit_price": 1,
                }
            ],
        },
    )

    assert response.status_code == 400
    with Session(concurrent_engine) as session:
        assert session.get(Product, part_id).stock == 23
        assert session.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.part_id == part_id
            )
        ).all() == []


def test_batch_movement_is_idempotent_with_request_id(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as session:
        part = _create_part(session, oem="BATCH-IDEMPOTENT", stock=4)
        part_id = part.id

    body = {
        "direction": "IN",
        "reason": "MANUAL_RECEIPT",
        "items": [{"part_id": part_id, "quantity": 3, "unit_price": 8.5}],
        "request_id": "batch-req-001",
    }
    first = concurrent_client.post("/api/inventory/batch-movements", json=body)
    second = concurrent_client.post("/api/inventory/batch-movements", json=body)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["batch_no"] == second.json()["batch_no"]

    with Session(concurrent_engine) as session:
        assert session.get(Product, part_id).stock == 7
        txs = session.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.batch_no == first.json()["batch_no"]
            )
        ).all()
        assert len(txs) == 1
