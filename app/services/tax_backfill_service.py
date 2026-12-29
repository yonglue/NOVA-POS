"""PR6 历史税务数据回填：只补空值，不覆盖既有快照。

回填范围：
- `Order.client_rif`：历史订单缺客户 RIF 时，用客户档案当前值补，标记 `RIF_ESTIMADO`。
- `PurchaseOrder.supplier_name_snapshot` / `supplier_rif_snapshot`：已收货采购单缺供应商
  快照时，用供应商档案当前值补，RIF 来源写 `RIF_ESTIMADO`。
- `FiscalDocument.client_rif` 只做复核清单，不自动改；历史税票的 RIF 属于票面快照，
  自动补值会改变已申报口径，必须逐票人工确认。

本模块不 commit。CLI/调用方负责备份、事务和审计。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import func, or_
from sqlmodel import Session, select

from app.fiscal.models import FiscalDocument
from app.models import Client, Order, PurchaseOrder, Supplier
from app.services.audit import audit_detail, log_action

MARKER_ESTIMATED = "RIF_ESTIMADO"
PURCHASE_SNAPSHOT_STATUSES = {"RECEIVED", "PARTIALLY_RECEIVED"}


def _blank(value: Any) -> bool:
    return value is None or not str(value).strip()


@dataclass
class BackfillPlan:
    """一次回填预检结果；只包含可安全补值的记录。"""

    orders: list[dict] = field(default_factory=list)
    purchase_orders: list[dict] = field(default_factory=list)
    fiscal_document_missing_rif: int = 0
    fiscal_document_samples: list[dict] = field(default_factory=list)
    skipped: dict[str, int] = field(default_factory=dict)

    @property
    def total_changes(self) -> int:
        return len(self.orders) + len(self.purchase_orders)

    def summary(self) -> dict:
        return {
            "orders_fillable": len(self.orders),
            "purchase_orders_fillable": len(self.purchase_orders),
            "fiscal_documents_missing_rif": self.fiscal_document_missing_rif,
            "total_changes": self.total_changes,
            "skipped": dict(sorted(self.skipped.items())),
            "marker": MARKER_ESTIMATED,
        }

    def preview(self, limit: int = 20) -> dict:
        return {
            "summary": self.summary(),
            "orders": self.orders[:limit],
            "purchase_orders": self.purchase_orders[:limit],
            "fiscal_documents": self.fiscal_document_samples[:limit],
        }


def _count_skipped(plan: BackfillPlan, key: str) -> None:
    plan.skipped[key] = plan.skipped.get(key, 0) + 1


def build_backfill_plan(
    session: Session,
    *,
    include_orders: bool = True,
    include_purchases: bool = True,
    review_limit: int = 50,
) -> BackfillPlan:
    """只读预检：生成可回填清单，不修改任何数据。"""
    plan = BackfillPlan()

    if include_orders:
        rows = session.exec(
            select(Order, Client)
            .join(Client, Order.client_id == Client.id)
            .where(
                Order.client_id.is_not(None),
                or_(
                    Order.client_rif.is_(None),
                    func.trim(Order.client_rif) == "",
                ),
            )
            .order_by(Order.id.asc())
        ).all()
        for order, client in rows:
            rif = (client.rif_or_cedula or "").strip()
            if not rif:
                _count_skipped(plan, "order_client_rif_missing")
                continue
            plan.orders.append(
                {
                    "entity": "ORDER",
                    "record_id": order.id,
                    "label": order.order_no,
                    "client_name": order.client_name,
                    "field": "client_rif",
                    "new_value": rif,
                    "marker": MARKER_ESTIMATED,
                }
            )

    if include_purchases:
        rows = session.exec(
            select(PurchaseOrder, Supplier)
            .join(Supplier, PurchaseOrder.supplier_id == Supplier.id)
            .where(
                PurchaseOrder.status.in_(PURCHASE_SNAPSHOT_STATUSES),
                or_(
                    PurchaseOrder.supplier_name_snapshot.is_(None),
                    func.trim(PurchaseOrder.supplier_name_snapshot) == "",
                    PurchaseOrder.supplier_rif_snapshot.is_(None),
                    func.trim(PurchaseOrder.supplier_rif_snapshot) == "",
                ),
            )
            .order_by(PurchaseOrder.id.asc())
        ).all()
        for order, supplier in rows:
            fields: dict[str, str] = {}
            if _blank(order.supplier_name_snapshot) and not _blank(supplier.name):
                fields["supplier_name_snapshot"] = supplier.name.strip()
            if _blank(order.supplier_rif_snapshot):
                rif = (supplier.rif_or_cedula or "").strip()
                if rif:
                    fields["supplier_rif_snapshot"] = rif
                    fields["supplier_rif_source"] = MARKER_ESTIMATED
            if not fields:
                _count_skipped(plan, "purchase_supplier_identity_missing")
                continue
            plan.purchase_orders.append(
                {
                    "entity": "PURCHASE_ORDER",
                    "record_id": order.id,
                    "label": order.po_no,
                    "supplier_name": supplier.name,
                    "fields": fields,
                    "marker": MARKER_ESTIMATED if "supplier_rif_snapshot" in fields else None,
                }
            )

    missing_rif_filter = or_(
        FiscalDocument.client_rif.is_(None),
        func.trim(FiscalDocument.client_rif) == "",
    )
    plan.fiscal_document_missing_rif = int(
        session.exec(
            select(func.count()).select_from(FiscalDocument).where(missing_rif_filter)
        ).one()
    )
    plan.fiscal_document_samples = [
        {
            "id": doc.id,
            "doc_no": doc.fiscal_invoice_no,
            "status": doc.status,
            "client_name": doc.client_name,
            "order_id": doc.order_id,
        }
        for doc in session.exec(
            select(FiscalDocument)
            .where(missing_rif_filter)
            .order_by(FiscalDocument.id.asc())
            .limit(max(0, review_limit))
        ).all()
    ]
    return plan


def apply_backfill_plan(
    session: Session,
    plan: BackfillPlan,
    *,
    username: str,
    role: str = "system",
) -> dict:
    """应用预检清单；只改当前仍为空值的字段，不 commit。"""
    applied_orders = 0
    applied_purchase_orders = 0
    skipped_changed = 0

    for item in plan.orders:
        order = session.get(Order, item["record_id"])
        if order is None or not _blank(order.client_rif):
            skipped_changed += 1
            continue
        order.client_rif = item["new_value"]
        applied_orders += 1

    for item in plan.purchase_orders:
        order = session.get(PurchaseOrder, item["record_id"])
        if order is None:
            skipped_changed += 1
            continue
        changed = False
        fields = item["fields"]
        if (
            "supplier_name_snapshot" in fields
            and _blank(order.supplier_name_snapshot)
        ):
            order.supplier_name_snapshot = fields["supplier_name_snapshot"]
            changed = True
        if (
            "supplier_rif_snapshot" in fields
            and _blank(order.supplier_rif_snapshot)
        ):
            order.supplier_rif_snapshot = fields["supplier_rif_snapshot"]
            order.supplier_rif_source = fields["supplier_rif_source"]
            changed = True
        if changed:
            applied_purchase_orders += 1
        else:
            skipped_changed += 1

    if applied_orders or applied_purchase_orders or plan.fiscal_document_missing_rif:
        log_action(
            session=session,
            username=username,
            role=role,
            action="BACKFILL_TAX_DATA",
            details=(
                audit_detail(
                    '回填历史税务数据：订单 RIF {applied_orders} 条，采购供应商快照 {applied_purchase_orders} 条，税票缺 RIF 复核 {fiscal_document_missing_rif} 条；标记 {MARKER_ESTIMATED}',
                    applied_orders=applied_orders,
                    applied_purchase_orders=applied_purchase_orders,
                    fiscal_document_missing_rif=plan.fiscal_document_missing_rif,
                    MARKER_ESTIMATED=MARKER_ESTIMATED,
                )
            ),
        )

    result = {
        "applied_orders": applied_orders,
        "applied_purchase_orders": applied_purchase_orders,
        "applied_total": applied_orders + applied_purchase_orders,
        "skipped_changed": skipped_changed,
        "fiscal_document_missing_rif": plan.fiscal_document_missing_rif,
        "marker": MARKER_ESTIMATED,
    }
    session.flush()
    return result
