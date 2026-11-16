import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlmodel import Session, select

from app.models import PurchaseOrder, Supplier


MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "c8d7f0a3b91e_normalize_purchase_order_received_status.py"
)


def test_aging_report_includes_uppercase_received_purchase_order(
    client, session: Session
):
    supplier = Supplier(name="Uppercase Status Supplier", debt_usd=125.0)
    session.add(supplier)
    session.flush()
    session.add(
        PurchaseOrder(
            po_no="PO-UPPER-RECEIVED",
            supplier_id=supplier.id,
            status="RECEIVED",
            payment_status="UNPAID",
            total_amount_usd=125.0,
            items_json="[]",
        )
    )
    session.commit()

    response = client.get("/api/suppliers/aging-report")

    assert response.status_code == 200, response.text
    result = next(
        item
        for item in response.json()
        if item["supplier_name"] == "Uppercase Status Supplier"
    )
    assert [item["po_no"] for item in result["details"]] == ["PO-UPPER-RECEIVED"]


def test_migration_normalizes_existing_received_status(session: Session):
    supplier = Supplier(name="Legacy Status Supplier")
    session.add(supplier)
    session.flush()
    legacy_po = PurchaseOrder(
        po_no="PO-LEGACY-RECEIVED",
        supplier_id=supplier.id,
        status="received",
        items_json="[]",
    )
    pending_po = PurchaseOrder(
        po_no="PO-LEGACY-PENDING",
        supplier_id=supplier.id,
        status="PENDING",
        items_json="[]",
    )
    session.add_all([legacy_po, pending_po])
    session.commit()

    spec = importlib.util.spec_from_file_location(
        "normalize_purchase_order_received_status", MIGRATION_PATH
    )
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    connection = session.get_bind().connect()
    try:
        with connection.begin():
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                migration.upgrade()
    finally:
        connection.close()

    session.expire_all()
    assert session.exec(
        select(PurchaseOrder).where(PurchaseOrder.po_no == "PO-LEGACY-RECEIVED")
    ).one().status == "RECEIVED"
    assert session.exec(
        select(PurchaseOrder).where(PurchaseOrder.po_no == "PO-LEGACY-PENDING")
    ).one().status == "PENDING"
