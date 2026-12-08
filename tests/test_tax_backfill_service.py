"""PR6 历史税务数据回填：只补空值、不覆盖、审计与复核清单。"""

from datetime import datetime

from sqlmodel import Session, select

from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.models import AuditLog, Client, Order, PurchaseOrder, Supplier
from app.services.tax_backfill_service import (
    MARKER_ESTIMATED,
    apply_backfill_plan,
    build_backfill_plan,
)


def _client(session: Session, name: str, rif: str | None) -> Client:
    client = Client(name=name, rif_or_cedula=rif)
    session.add(client)
    session.commit()
    session.refresh(client)
    return client


def _order(session: Session, client: Client, *, order_no: str, rif: str | None) -> Order:
    order = Order(
        order_no=order_no,
        client_id=client.id,
        client_name=client.name,
        operator="test",
        total_usd=10.0,
        total_bs=100.0,
        bcv_rate=10.0,
        payment_method="cash",
        client_rif=rif,
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def _supplier(session: Session, name: str, rif: str | None) -> Supplier:
    supplier = Supplier(name=name, rif_or_cedula=rif)
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier


def _purchase(
    session: Session,
    supplier: Supplier,
    *,
    po_no: str,
    status: str = "RECEIVED",
    name_snapshot: str | None = None,
    rif_snapshot: str | None = None,
) -> PurchaseOrder:
    order = PurchaseOrder(
        po_no=po_no,
        supplier_id=supplier.id,
        status=status,
        supplier_name_snapshot=name_snapshot,
        supplier_rif_snapshot=rif_snapshot,
        total_amount_usd=10.0,
        received_at=datetime(2026, 6, 1, 10, 0) if status != "PENDING" else None,
        items_json="[]",
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def _terminal(session: Session) -> FiscalTerminal:
    terminal = FiscalTerminal(code="T-BF-01", name="Caja backfill")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    return terminal


def test_build_plan_only_includes_safe_fillable_rows(session: Session):
    with_rif = _client(session, "Cliente con RIF", "J-12345678-9")
    without_rif = _client(session, "Cliente sin RIF", "")
    order_to_fill = _order(session, with_rif, order_no="O-FILL", rif=None)
    order_existing = _order(session, with_rif, order_no="O-KEEP", rif="V-11111111-1")
    order_no_client_rif = _order(session, without_rif, order_no="O-NO-RIF", rif=None)

    supplier = _supplier(session, "Proveedor Uno", "J-98765432-1")
    supplier_no_rif = _supplier(session, "Proveedor Sin RIF", None)
    po_to_fill = _purchase(session, supplier, po_no="PO-FILL")
    po_existing = _purchase(
        session,
        supplier,
        po_no="PO-KEEP",
        name_snapshot="Nombre histórico",
        rif_snapshot="J-00000000-0",
    )
    po_pending = _purchase(session, supplier, po_no="PO-PENDING", status="PENDING")
    po_no_rif = _purchase(session, supplier_no_rif, po_no="PO-NO-RIF")

    terminal = _terminal(session)
    session.add(
        FiscalDocument(
            terminal_id=terminal.id,
            status="ISSUED",
            idempotency_key="bf-doc-1",
            fiscal_invoice_no="F-BF-1",
            client_name="Cliente histórico",
        )
    )
    session.commit()

    plan = build_backfill_plan(session)
    assert [item["record_id"] for item in plan.orders] == [order_to_fill.id]
    assert plan.orders[0]["new_value"] == "J-12345678-9"
    assert plan.orders[0]["marker"] == MARKER_ESTIMATED
    assert "order_client_rif_missing" in plan.skipped

    # PO-FILL 补名称 + RIF；PO-NO-RIF 只能补名称；已存在的快照和未收货单不进入清单。
    assert [item["record_id"] for item in plan.purchase_orders] == [
        po_to_fill.id,
        po_no_rif.id,
    ]
    assert plan.purchase_orders[0]["fields"]["supplier_rif_source"] == MARKER_ESTIMATED
    assert plan.purchase_orders[1]["fields"] == {"supplier_name_snapshot": supplier_no_rif.name}
    assert plan.fiscal_document_missing_rif == 1
    assert plan.fiscal_document_samples[0]["doc_no"] == "F-BF-1"

    # 预检不写库。
    assert order_to_fill.client_rif is None
    assert po_to_fill.supplier_rif_snapshot is None


def test_apply_only_fills_empty_values_and_writes_audit(session: Session):
    client = _client(session, "Cliente", "J-12345678-9")
    order = _order(session, client, order_no="O-APPLY", rif=None)
    supplier = _supplier(session, "Proveedor", "J-98765432-1")
    purchase = _purchase(session, supplier, po_no="PO-APPLY")

    plan = build_backfill_plan(session)
    result = apply_backfill_plan(session, plan, username="tester", role="system")
    session.commit()

    assert result["applied_orders"] == 1
    assert result["applied_purchase_orders"] == 1
    session.refresh(order)
    session.refresh(purchase)
    assert order.client_rif == "J-12345678-9"
    assert purchase.supplier_name_snapshot == "Proveedor"
    assert purchase.supplier_rif_snapshot == "J-98765432-1"
    assert purchase.supplier_rif_source == MARKER_ESTIMATED

    audit = session.exec(
        select(AuditLog).where(AuditLog.action == "BACKFILL_TAX_DATA")
    ).one()
    assert "RIF_ESTIMADO" in audit.details

    # 第二次应用不会重复补值。
    second = apply_backfill_plan(session, build_backfill_plan(session), username="tester")
    assert second["applied_total"] == 0


def test_apply_skips_rows_changed_after_preview(session: Session):
    client = _client(session, "Cliente", "J-12345678-9")
    order = _order(session, client, order_no="O-RACE", rif=None)
    plan = build_backfill_plan(session)

    order.client_rif = "V-99999999-9"
    session.add(order)
    session.commit()

    result = apply_backfill_plan(session, plan, username="tester")
    assert result["applied_orders"] == 0
    assert result["skipped_changed"] == 1
    session.refresh(order)
    assert order.client_rif == "V-99999999-9"


def test_apply_does_not_touch_existing_snapshots(session: Session):
    supplier = _supplier(session, "Proveedor", "J-98765432-1")
    purchase = _purchase(
        session,
        supplier,
        po_no="PO-KEEP",
        name_snapshot="Nombre original",
        rif_snapshot="J-11111111-1",
    )
    plan = build_backfill_plan(session)
    apply_backfill_plan(session, plan, username="tester")
    session.commit()
    session.refresh(purchase)
    assert purchase.supplier_name_snapshot == "Nombre original"
    assert purchase.supplier_rif_snapshot == "J-11111111-1"
