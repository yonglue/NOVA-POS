"""全库账实核对（只读体检）。

不修改任何业务数据，也不做自动修复；只把各核心账本的「账面字段」与
「业务单据 / 流水汇总」并排算出来，返回异常计数和 Top-N 差异明细；
明细可通过 run_integrity_check_detail 按分类分页读取全部异常。

核对项：
1. client_debt   Client.debt vs 未结订单合计 - 已冲欠退款
2. supplier_debt Supplier.debt_usd vs 已收货采购单应付 - 已付
3. inventory     Product.stock vs 库存流水净变动（并单独标记负库存）
4. order_total   Order.total_usd vs ΣOrderItem.subtotal_usd + IGTF
5. order_paid    Order.paid_amount_usd vs paid_at_sale_usd + 有效回款核销
"""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import case, func
from sqlmodel import Session, select

from app.models import (
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderRefundRecord,
    Product,
    PurchaseOrder,
    Supplier,
)

CENT = Decimal("0.01")
QTY_STEP = Decimal("0.0001")
_POSITIVE_INVENTORY_TYPES = ("IN", "PURCHASE_RECEIVE", "REFUND")


def _money(value: Any) -> Decimal:
    return Decimal(str(value or 0.0)).quantize(CENT, rounding=ROUND_HALF_UP)


def _qty(value: Any) -> Decimal:
    return Decimal(str(value or 0)).quantize(QTY_STEP, rounding=ROUND_HALF_UP)


def compute_client_debt_drift(session: Session) -> tuple[list[dict], int]:
    """客户档案欠款 vs 未付订单合计，返回 (差异明细, 核对客户数)。

    与 GET /api/clients/debt-drift 共用同一口径：排除已整单退款/取消的订单，
    并扣减未取消订单上的已冲欠退款。
    """
    order_rows = session.exec(
        select(
            Order.client_id,
            func.sum(Order.total_usd - Order.paid_amount_usd),
        )
        .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
        .where(Order.client_id.is_not(None))
        .group_by(Order.client_id)
    ).all()

    refund_rows = session.exec(
        select(
            Order.client_id,
            func.sum(OrderRefundRecord.reversed_debt_usd),
        )
        .join(Order, Order.id == OrderRefundRecord.order_id)
        .where(Order.client_id.is_not(None))
        .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
        .group_by(Order.client_id)
    ).all()

    refunds = {cid: float(total or 0) for cid, total in refund_rows}
    open_by_client: dict[int, float] = {}
    for cid, total in order_rows:
        open_by_client[cid] = float(total or 0) - refunds.get(cid, 0.0)

    clients = session.exec(select(Client)).all()
    items = []
    for client in clients:
        stored = round(float(client.debt or 0), 2)
        derived = round(open_by_client.get(client.id, 0.0), 2)
        diff = round(stored - derived, 2)
        if abs(diff) < 0.01:
            continue
        items.append({
            "client_id": client.id,
            "client_name": client.name,
            "stored_debt_usd": stored,
            "open_orders_usd": derived,
            "difference_usd": diff,
        })

    items.sort(key=lambda item: abs(item["difference_usd"]), reverse=True)
    return items, len(clients)


def compute_supplier_debt_drift(session: Session) -> tuple[list[dict], int]:
    """供应商欠款 vs 已收货未付采购单合计。

    payable 与 PurchaseOrder.payable_amount_usd 属性同口径：
    已收金额 > 0 取已收金额，否则 status == RECEIVED 取订单总额。
    OPENING 期初应付单 received_amount_usd > 0，自然计入。
    """
    payable_expr = case(
        (
            func.coalesce(PurchaseOrder.received_amount_usd, 0.0) > 0,
            PurchaseOrder.received_amount_usd,
        ),
        (
            PurchaseOrder.status == "RECEIVED",
            PurchaseOrder.total_amount_usd,
        ),
        else_=0.0,
    )
    unpaid_expr = payable_expr - func.coalesce(PurchaseOrder.paid_amount_usd, 0.0)
    rows = session.exec(
        select(PurchaseOrder.supplier_id, func.sum(unpaid_expr)).group_by(
            PurchaseOrder.supplier_id
        )
    ).all()
    open_by_supplier = {
        supplier_id: _money(total)
        for supplier_id, total in rows
        if supplier_id is not None
    }

    suppliers = session.exec(select(Supplier)).all()
    items = []
    for supplier in suppliers:
        stored = _money(supplier.debt_usd)
        derived = open_by_supplier.get(supplier.id, Decimal("0.00"))
        diff = (stored - derived).quantize(CENT, rounding=ROUND_HALF_UP)
        if diff.copy_abs() < CENT:
            continue
        items.append({
            "supplier_id": supplier.id,
            "supplier_name": supplier.name,
            "stored_debt_usd": float(stored),
            "open_payables_usd": float(derived),
            "difference_usd": float(diff),
        })

    items.sort(key=lambda item: abs(item["difference_usd"]), reverse=True)
    return items, len(suppliers)


def compute_inventory_drift(session: Session) -> dict[str, Any]:
    """库存台账：Product.stock vs 流水净变动，并单独列出负库存商品。

    方向必须看 InventoryTransaction.type：kind='adjust' 同时覆盖入库和出库，
    不能用来判断正负。part_id 为空的旧流水单独计入 unlinked_transactions_count。
    """
    tx_type = func.upper(func.trim(func.coalesce(InventoryTransaction.type, "")))
    signed_qty = case(
        (tx_type.in_(list(_POSITIVE_INVENTORY_TYPES)), InventoryTransaction.quantity),
        (tx_type == "OUT", -InventoryTransaction.quantity),
        else_=0.0,
    )
    rows = session.exec(
        select(InventoryTransaction.part_id, func.sum(signed_qty))
        .where(InventoryTransaction.part_id.is_not(None))
        .group_by(InventoryTransaction.part_id)
    ).all()
    ledger_by_part = {
        part_id: _qty(total)
        for part_id, total in rows
        if part_id is not None
    }
    unlinked_count = int(
        session.exec(
            select(func.count(InventoryTransaction.id)).where(
                InventoryTransaction.part_id.is_(None)
            )
        ).one()
        or 0
    )

    products = session.exec(select(Product)).all()
    drift_items = []
    negative_items = []
    for part in products:
        stored = _qty(part.stock)
        ledger = ledger_by_part.get(part.id, Decimal("0.0000"))
        diff = (stored - ledger).quantize(QTY_STEP, rounding=ROUND_HALF_UP)
        if stored < 0:
            negative_items.append({
                "part_id": part.id,
                "code": part.code,
                "name": part.name,
                "brand": part.brand,
                "stock": float(stored),
            })
        if diff.copy_abs() >= QTY_STEP:
            drift_items.append({
                "part_id": part.id,
                "code": part.code,
                "name": part.name,
                "brand": part.brand,
                "stored_stock": float(stored),
                "ledger_stock": float(ledger),
                "difference": float(diff),
            })

    drift_items.sort(key=lambda item: abs(item["difference"]), reverse=True)
    negative_items.sort(key=lambda item: item["stock"])
    anomaly_part_ids = {item["part_id"] for item in drift_items} | {
        item["part_id"] for item in negative_items
    }
    return {
        "checked_count": len(products),
        "items": drift_items,
        "negative_stock_items": negative_items,
        "ledger_drift_count": len(drift_items),
        "negative_stock_count": len(negative_items),
        "anomaly_count": len(anomaly_part_ids),
        "unlinked_transactions_count": unlinked_count,
    }


def compute_order_total_drift(session: Session) -> tuple[list[dict], int]:
    """订单总额 vs ΣOrderItem.subtotal_usd + IGTF。

    OPENING 期初应收单没有明细行，不参与本项核对。
    """
    orders = session.exec(
        select(
            Order.id,
            Order.order_no,
            Order.status,
            Order.total_usd,
            Order.igtf_amount_usd,
        ).where(func.coalesce(Order.status, "") != "OPENING")
    ).all()
    item_rows = session.exec(
        select(OrderItem.order_id, func.sum(OrderItem.subtotal_usd)).group_by(
            OrderItem.order_id
        )
    ).all()
    items_total_by_order = {
        order_id: _money(total) for order_id, total in item_rows
    }

    items = []
    for order_id, order_no, status, total_usd, igtf_usd in orders:
        stored = _money(total_usd)
        items_total = items_total_by_order.get(order_id, Decimal("0.00"))
        igtf = _money(igtf_usd)
        derived = (items_total + igtf).quantize(CENT, rounding=ROUND_HALF_UP)
        diff = (stored - derived).quantize(CENT, rounding=ROUND_HALF_UP)
        if diff.copy_abs() < CENT:
            continue
        items.append({
            "order_id": order_id,
            "order_no": order_no,
            "status": status,
            "stored_total_usd": float(stored),
            "derived_total_usd": float(derived),
            "items_total_usd": float(items_total),
            "igtf_amount_usd": float(igtf),
            "difference_usd": float(diff),
        })

    items.sort(key=lambda item: abs(item["difference_usd"]), reverse=True)
    return items, len(orders)


def compute_order_paid_drift(session: Session) -> tuple[list[dict], int]:
    """订单已付 vs 开单实收 + 有效回款核销（排除已作废回款）。"""
    alloc_rows = session.exec(
        select(
            ClientPaymentAllocation.order_id,
            func.sum(ClientPaymentAllocation.amount_usd),
        )
        .join(
            ClientPaymentRecord,
            ClientPaymentRecord.id == ClientPaymentAllocation.payment_id,
        )
        .where(ClientPaymentRecord.voided_at.is_(None))
        .group_by(ClientPaymentAllocation.order_id)
    ).all()
    alloc_by_order = {
        order_id: _money(total) for order_id, total in alloc_rows
    }

    orders = session.exec(
        select(
            Order.id,
            Order.order_no,
            Order.status,
            Order.paid_amount_usd,
            Order.paid_at_sale_usd,
        )
    ).all()
    items = []
    for order_id, order_no, status, paid_amount_usd, paid_at_sale_usd in orders:
        stored = _money(paid_amount_usd)
        paid_at_sale = _money(paid_at_sale_usd)
        allocated = alloc_by_order.get(order_id, Decimal("0.00"))
        expected = (paid_at_sale + allocated).quantize(CENT, rounding=ROUND_HALF_UP)
        diff = (stored - expected).quantize(CENT, rounding=ROUND_HALF_UP)
        if diff.copy_abs() < CENT:
            continue
        items.append({
            "order_id": order_id,
            "order_no": order_no,
            "status": status,
            "stored_paid_usd": float(stored),
            "expected_paid_usd": float(expected),
            "paid_at_sale_usd": float(paid_at_sale),
            "allocations_usd": float(allocated),
            "difference_usd": float(diff),
        })

    items.sort(key=lambda item: abs(item["difference_usd"]), reverse=True)
    return items, len(orders)


def _simple_check(items: list[dict], checked_count: int, limit: int) -> dict[str, Any]:
    total = len(items)
    return {
        "status": "error" if total > 0 else "ok",
        "checked_count": checked_count,
        "anomaly_count": total,
        "truncated": total > limit,
        "items": items[:limit],
    }


def run_integrity_check(session: Session, limit: int = 20) -> dict[str, Any]:
    """执行五项只读核对并返回汇总 + Top-N 明细。"""
    safe_limit = max(1, min(int(limit or 20), 100))

    client_items, client_checked = compute_client_debt_drift(session)
    supplier_items, supplier_checked = compute_supplier_debt_drift(session)
    inventory = compute_inventory_drift(session)
    order_total_items, order_total_checked = compute_order_total_drift(session)
    order_paid_items, order_paid_checked = compute_order_paid_drift(session)

    checks = {
        "client_debt": _simple_check(client_items, client_checked, safe_limit),
        "supplier_debt": _simple_check(supplier_items, supplier_checked, safe_limit),
        "inventory": {
            "status": "error" if inventory["anomaly_count"] > 0 else "ok",
            "checked_count": inventory["checked_count"],
            "anomaly_count": inventory["anomaly_count"],
            "ledger_drift_count": inventory["ledger_drift_count"],
            "negative_stock_count": inventory["negative_stock_count"],
            "unlinked_transactions_count": inventory["unlinked_transactions_count"],
            "truncated": (
                len(inventory["items"]) > safe_limit
                or len(inventory["negative_stock_items"]) > safe_limit
            ),
            "items": inventory["items"][:safe_limit],
            "negative_stock_items": inventory["negative_stock_items"][:safe_limit],
        },
        "order_total": _simple_check(
            order_total_items, order_total_checked, safe_limit
        ),
        "order_paid": _simple_check(order_paid_items, order_paid_checked, safe_limit),
    }
    summary = {
        key: {
            "status": check["status"],
            "checked_count": check["checked_count"],
            "anomaly_count": check["anomaly_count"],
        }
        for key, check in checks.items()
    }
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "healthy": all(check["status"] == "ok" for check in checks.values()),
        "detail_limit": safe_limit,
        "summary": summary,
        "checks": checks,
    }

DETAIL_CATEGORIES = (
    "client_debt",
    "supplier_debt",
    "inventory_drift",
    "inventory_negative",
    "order_total",
    "order_paid",
)
DETAIL_PAGE_MAX = 200


def run_integrity_check_detail(
    session: Session,
    category: str,
    skip: int = 0,
    limit: int = DETAIL_PAGE_MAX,
) -> dict[str, Any]:
    """按分类分页读取全量差异明细（只读）。

    前端首次拿到汇总后，按需逐页请求更多明细；每次只计算所请求的分类，
    避免为加载某一类明细重复返回其他四类数据。
    """
    if category not in DETAIL_CATEGORIES:
        raise ValueError(f"categoría no válida: {category}")

    if category == "client_debt":
        items, _ = compute_client_debt_drift(session)
    elif category == "supplier_debt":
        items, _ = compute_supplier_debt_drift(session)
    elif category in ("inventory_drift", "inventory_negative"):
        inventory = compute_inventory_drift(session)
        items = (
            inventory["items"]
            if category == "inventory_drift"
            else inventory["negative_stock_items"]
        )
    elif category == "order_total":
        items, _ = compute_order_total_drift(session)
    else:
        items, _ = compute_order_paid_drift(session)

    safe_skip = max(0, int(skip or 0))
    safe_limit = max(1, min(int(limit or DETAIL_PAGE_MAX), DETAIL_PAGE_MAX))
    total = len(items)
    page = items[safe_skip:safe_skip + safe_limit]
    return {
        "category": category,
        "items": page,
        "total": total,
        "skip": safe_skip,
        "limit": safe_limit,
        "has_more": safe_skip + len(page) < total,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }

# ---------------------------------------------------------------------------
# CSV 导出（全量异常）：按分类或 category=all 合并导出。
# 只负责收集二维表数据；CSV BOM / 公式注入防护由导出路由统一处理。
# ---------------------------------------------------------------------------

INTEGRITY_EXPORT_CATEGORIES = ("all", *DETAIL_CATEGORIES)

_EXPORT_CATEGORY_LABELS = {
    "client_debt": {"zh": "客户应收", "es": "Cuentas por cobrar", "en": "Accounts receivable"},
    "supplier_debt": {"zh": "供应商应付", "es": "Cuentas por pagar", "en": "Accounts payable"},
    "inventory_drift": {"zh": "库存流水", "es": "Diferencia de inventario", "en": "Inventory ledger drift"},
    "inventory_negative": {"zh": "负库存商品", "es": "Stock negativo", "en": "Negative stock"},
    "order_total": {"zh": "订单总额", "es": "Total de órdenes", "en": "Order total"},
    "order_paid": {"zh": "订单已付", "es": "Pagado en órdenes", "en": "Order paid"},
}


def _tr(lang: str, zh: str, es: str, en: str) -> str:
    return {"zh": zh, "es": es, "en": en}.get(lang, es)


def _export_headers(category: str, lang: str) -> list[str]:
    if category == "client_debt":
        return [
            _tr(lang, "客户ID", "ID Cliente", "Client ID"),
            _tr(lang, "客户名称", "Cliente", "Client"),
            _tr(lang, "账面欠款(USD)", "Deuda registrada (USD)", "Recorded debt (USD)"),
            _tr(lang, "未结订单合计(USD)", "Órdenes abiertas (USD)", "Open orders (USD)"),
            _tr(lang, "差额(USD)", "Diferencia (USD)", "Difference (USD)"),
        ]
    if category == "supplier_debt":
        return [
            _tr(lang, "供应商ID", "ID Proveedor", "Supplier ID"),
            _tr(lang, "供应商名称", "Proveedor", "Supplier"),
            _tr(lang, "账面欠款(USD)", "Deuda registrada (USD)", "Recorded debt (USD)"),
            _tr(lang, "未付采购单合计(USD)", "Cuentas por pagar (USD)", "Open payables (USD)"),
            _tr(lang, "差额(USD)", "Diferencia (USD)", "Difference (USD)"),
        ]
    if category == "inventory_drift":
        return [
            _tr(lang, "商品ID", "ID Producto", "Product ID"),
            _tr(lang, "编码", "Código", "Code"),
            _tr(lang, "商品名称", "Nombre", "Name"),
            _tr(lang, "品牌", "Marca", "Brand"),
            _tr(lang, "账面库存", "Stock registrado", "Recorded stock"),
            _tr(lang, "流水净额", "Stock en movimientos", "Ledger stock"),
            _tr(lang, "差额", "Diferencia", "Difference"),
        ]
    if category == "inventory_negative":
        return [
            _tr(lang, "商品ID", "ID Producto", "Product ID"),
            _tr(lang, "编码", "Código", "Code"),
            _tr(lang, "商品名称", "Nombre", "Name"),
            _tr(lang, "品牌", "Marca", "Brand"),
            _tr(lang, "当前库存", "Stock actual", "Current stock"),
        ]
    if category == "order_total":
        return [
            _tr(lang, "订单ID", "ID Orden", "Order ID"),
            _tr(lang, "订单号", "N° Orden", "Order No."),
            _tr(lang, "状态", "Estado", "Status"),
            _tr(lang, "账面总额(USD)", "Total registrado (USD)", "Recorded total (USD)"),
            _tr(lang, "明细+IGTF合计(USD)", "Total calculado (USD)", "Calculated total (USD)"),
            _tr(lang, "明细合计(USD)", "Total de ítems (USD)", "Items total (USD)"),
            _tr(lang, "IGTF(USD)", "IGTF (USD)", "IGTF (USD)"),
            _tr(lang, "差额(USD)", "Diferencia (USD)", "Difference (USD)"),
        ]
    if category == "order_paid":
        return [
            _tr(lang, "订单ID", "ID Orden", "Order ID"),
            _tr(lang, "订单号", "N° Orden", "Order No."),
            _tr(lang, "状态", "Estado", "Status"),
            _tr(lang, "账面已付(USD)", "Pagado registrado (USD)", "Recorded paid (USD)"),
            _tr(lang, "期望已付(USD)", "Pagado esperado (USD)", "Expected paid (USD)"),
            _tr(lang, "开单实收(USD)", "Pagado en venta (USD)", "Paid at sale (USD)"),
            _tr(lang, "有效回款核销(USD)", "Aplicaciones vigentes (USD)", "Active allocations (USD)"),
            _tr(lang, "差额(USD)", "Diferencia (USD)", "Difference (USD)"),
        ]
    # category == "all"：统一列，带分类列，合并全量异常。
    return [
        _tr(lang, "分类", "Categoría", "Category"),
        _tr(lang, "参考ID", "ID Referencia", "Reference ID"),
        _tr(lang, "名称/单号", "Nombre / Documento", "Name / Document"),
        _tr(lang, "账面值", "Valor registrado", "Recorded value"),
        _tr(lang, "计算值", "Valor calculado", "Calculated value"),
        _tr(lang, "差额", "Diferencia", "Difference"),
        _tr(lang, "明细", "Detalle", "Detail"),
    ]


def build_integrity_csv_data(
    session: Session,
    category: str = "all",
    lang: str = "es",
) -> tuple[list[str], list[list]]:
    """收集账实核对异常为 CSV 表头 + 数据行（只读）。"""
    if category not in INTEGRITY_EXPORT_CATEGORIES:
        raise ValueError(f"categoría no válida: {category}")

    data: dict[str, list[dict]] = {}
    if category in ("all", "client_debt"):
        data["client_debt"], _ = compute_client_debt_drift(session)
    if category in ("all", "supplier_debt"):
        data["supplier_debt"], _ = compute_supplier_debt_drift(session)
    if category in ("all", "inventory_drift", "inventory_negative"):
        inventory = compute_inventory_drift(session)
        data["inventory_drift"] = inventory["items"]
        data["inventory_negative"] = inventory["negative_stock_items"]
    if category in ("all", "order_total"):
        data["order_total"], _ = compute_order_total_drift(session)
    if category in ("all", "order_paid"):
        data["order_paid"], _ = compute_order_paid_drift(session)

    headers = _export_headers(category, lang)
    rows: list[list] = []

    if category != "all":
        for item in data.get(category, []):
            if category == "client_debt":
                rows.append([
                    item["client_id"], item["client_name"], item["stored_debt_usd"],
                    item["open_orders_usd"], item["difference_usd"],
                ])
            elif category == "supplier_debt":
                rows.append([
                    item["supplier_id"], item["supplier_name"], item["stored_debt_usd"],
                    item["open_payables_usd"], item["difference_usd"],
                ])
            elif category == "inventory_drift":
                rows.append([
                    item["part_id"], item["code"], item["name"], item["brand"],
                    item["stored_stock"], item["ledger_stock"], item["difference"],
                ])
            elif category == "inventory_negative":
                rows.append([
                    item["part_id"], item["code"], item["name"], item["brand"],
                    item["stock"],
                ])
            elif category == "order_total":
                rows.append([
                    item["order_id"], item["order_no"], item["status"],
                    item["stored_total_usd"], item["derived_total_usd"],
                    item["items_total_usd"], item["igtf_amount_usd"],
                    item["difference_usd"],
                ])
            elif category == "order_paid":
                rows.append([
                    item["order_id"], item["order_no"], item["status"],
                    item["stored_paid_usd"], item["expected_paid_usd"],
                    item["paid_at_sale_usd"], item["allocations_usd"],
                    item["difference_usd"],
                ])
        return headers, rows

    def _label(key: str) -> str:
        return _EXPORT_CATEGORY_LABELS[key].get(lang, _EXPORT_CATEGORY_LABELS[key]["es"])

    for item in data.get("client_debt", []):
        rows.append([
            _label("client_debt"), item["client_id"], item["client_name"],
            item["stored_debt_usd"], item["open_orders_usd"],
            item["difference_usd"], "",
        ])
    for item in data.get("supplier_debt", []):
        rows.append([
            _label("supplier_debt"), item["supplier_id"], item["supplier_name"],
            item["stored_debt_usd"], item["open_payables_usd"],
            item["difference_usd"], "",
        ])
    for item in data.get("inventory_drift", []):
        rows.append([
            _label("inventory_drift"), item["part_id"], f'{item["code"]} · {item["name"]}',
            item["stored_stock"], item["ledger_stock"], item["difference"],
            item["brand"] or "",
        ])
    for item in data.get("inventory_negative", []):
        rows.append([
            _label("inventory_negative"), item["part_id"], f'{item["code"]} · {item["name"]}',
            item["stock"], "", "", item["brand"] or "",
        ])
    for item in data.get("order_total", []):
        detail = (
            f'{_tr(lang, "状态", "Estado", "Status")}={item["status"]}; '
            f'{_tr(lang, "明细合计", "Total ítems", "Items total")}={item["items_total_usd"]:.2f}; '
            f'IGTF={item["igtf_amount_usd"]:.2f}'
        )
        rows.append([
            _label("order_total"), item["order_id"], item["order_no"],
            item["stored_total_usd"], item["derived_total_usd"],
            item["difference_usd"], detail,
        ])
    for item in data.get("order_paid", []):
        detail = (
            f'{_tr(lang, "状态", "Estado", "Status")}={item["status"]}; '
            f'{_tr(lang, "开单实收", "Pagado en venta", "Paid at sale")}={item["paid_at_sale_usd"]:.2f}; '
            f'{_tr(lang, "有效回款核销", "Aplicaciones vigentes", "Active allocations")}={item["allocations_usd"]:.2f}'
        )
        rows.append([
            _label("order_paid"), item["order_id"], item["order_no"],
            item["stored_paid_usd"], item["expected_paid_usd"],
            item["difference_usd"], detail,
        ])
    return headers, rows
