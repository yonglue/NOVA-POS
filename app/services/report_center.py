"""报表中心数据层。

统一口径：
- 销售：Order / OrderItem，金额使用订单快照；已完成订单计入汇总。
- 采购：PurchaseOrder，已收货金额为应付，已付金额为付款。
- 库存 / 客户 / 供应商：当前快照（不受日期范围影响）。
- 收银：CashRegisterSession.closed_at（本地业务时间字符串）。
- 支出：Expense.expense_date（委内瑞拉业务日）。
- 审计：AuditLog.created_at。
"""

from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import case, func
from sqlmodel import Session, select

from app.models import (
    AuditLog,
    CashRegisterSession,
    Client,
    Expense,
    Order,
    OrderItem,
    Product,
    PurchaseOrder,
    Supplier,
    _VENEZUELA_TZ,
)

from app.services.profit_summary import compute_profit_summary
from app.services.report_filters import apply_row_filters
from app.services.tax_books import collect_purchases_book, collect_sales_book, collect_vat_summary
from app.deps import has_permission_set


REPORT_SECTIONS = (
    "summary",
    "sales",
    "sales_book",
    "purchases_book",
    "vat_summary",
    "purchases",
    "inventory",
    "clients",
    "suppliers",
    "cash",
    "expenses",
    "audit",
)

# 每个报表需要的权限；admin / super_admin / "*" 不受限制。
SECTION_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "summary": ("financial:view",),
    "sales": ("financial:view",),
    "sales_book": ("financial:view",),
    "purchases_book": ("financial:view",),
    "vat_summary": ("financial:view",),
    "purchases": ("procurement:view",),
    "inventory": ("parts:view",),
    "clients": ("clients:view",),
    "suppliers": ("procurement:view",),
    "cash": ("shift:report", "financial:view"),
    "expenses": ("financial:view",),
    # 审计只认 super_admin；audit:view 仅用于历史权限错误信息，不再参与放行。
    "audit": ("audit:view",),
}

TITLES = {
    "summary": {"es": "Resumen", "zh": "汇总", "en": "Summary"},
    "sales": {"es": "Ventas", "zh": "销售", "en": "Sales"},
    "sales_book": {"es": "Libro de Ventas", "zh": "销售台账", "en": "Sales Book"},
    "purchases_book": {"es": "Libro de Compras", "zh": "采购台账", "en": "Purchases Book"},
    "vat_summary": {"es": "Resumen IVA", "zh": "IVA 汇总", "en": "VAT Summary"},
    "purchases": {"es": "Compras", "zh": "采购", "en": "Purchases"},
    "inventory": {"es": "Inventario", "zh": "库存", "en": "Inventory"},
    "clients": {"es": "Clientes", "zh": "客户", "en": "Clients"},
    "suppliers": {"es": "Proveedores", "zh": "供应商", "en": "Suppliers"},
    "cash": {"es": "Caja", "zh": "收银", "en": "Cash Register"},
    "expenses": {"es": "Gastos", "zh": "支出", "en": "Expenses"},
    "audit": {"es": "Auditoría", "zh": "审计", "en": "Audit Log"},
}


def actor_allowed(role: str, permissions: list[str], section: str) -> bool:
    # Auditoría 是唯一例外：只看角色，不看 audit:view，也不让普通 admin 旁路。
    if section == "audit":
        return role == "super_admin"
    if role in ("super_admin", "admin") or "*" in (permissions or []):
        return True
    return any(permission in (permissions or []) for permission in SECTION_PERMISSIONS[section])

SCOPE_NOTES = {
    "inventory": {
        "es": "Inventario actual: el rango de fechas no altera existencias ni valorización.",
        "zh": "当前库存快照：日期范围不影响库存数量与估值。",
        "en": "Current inventory snapshot: date range does not change stock or valuation.",
    },
    "clients": {
        "es": "La deuda es el saldo en vivo de hoy, no el saldo al cierre del período: el rango de fechas no la altera. Toca una fila para ver el estado de cuenta.",
        "zh": "欠款是当前实时余额，不是期末余额，日期范围不影响它。点任意一行可看客户对账单。",
        "en": "Debt is today's live balance, not the balance at period end: the date range does not change it. Tap a row to open the statement.",
    },
    "suppliers": {
        "es": "La deuda es el saldo en vivo de hoy, no el saldo al cierre del período: el rango de fechas no la altera. Toca una fila para ver los documentos pendientes.",
        "zh": "欠款是当前实时余额，不是期末余额，日期范围不影响它。点任意一行可看未付单据。",
        "en": "Debt is today's live balance, not the balance at period end: the date range does not change it. Tap a row to open pending documents.",
    },
}

SALES_ORDER_STATUSES = ("COMPLETED", "REFUNDED")

ORDER_STATUS = {
    "COMPLETED": {"es": "Completada", "zh": "已完成", "en": "Completed"},
    "REFUNDED": {"es": "Reembolsada", "zh": "已退款", "en": "Refunded"},
    "PENDING": {"es": "Pendiente", "zh": "待处理", "en": "Pending"},
    "CANCELLED": {"es": "Cancelada", "zh": "已取消", "en": "Cancelled"},
}

PO_STATUS = {
    "PENDING": {"es": "Pendiente", "zh": "待收货", "en": "Pending"},
    "PARTIALLY_RECEIVED": {"es": "Recibida parcial", "zh": "部分收货", "en": "Partially received"},
    "RECEIVED": {"es": "Recibida", "zh": "已收货", "en": "Received"},
    "CANCELLED": {"es": "Cancelada", "zh": "已取消", "en": "Cancelled"},
}

PAYMENT_STATUS = {
    "UNPAID": {"es": "Sin pagar", "zh": "未付款", "en": "Unpaid"},
    "PARTIAL": {"es": "Pago parcial", "zh": "部分付款", "en": "Partial"},
    "PAID": {"es": "Pagada", "zh": "已付款", "en": "Paid"},
}

PAYMENT_METHOD = {
    "CASH_USD": {"es": "Efectivo USD", "zh": "美元现金", "en": "Cash USD"},
    "CASH_BS": {"es": "Efectivo Bs.", "zh": "玻利瓦尔现金", "en": "Cash Bs."},
    "PAGO_MOVIL": {"es": "Pago Móvil", "zh": "移动支付", "en": "Mobile Payment"},
    "TRANSFER_BS": {"es": "Transferencia Bs.", "zh": "玻利瓦尔转账", "en": "Transfer Bs."},
    "TRANSFER": {"es": "Transferencia", "zh": "转账", "en": "Transfer"},
    "ZELLE": {"es": "Zelle", "zh": "Zelle", "en": "Zelle"},
    "USDT": {"es": "USDT", "zh": "USDT", "en": "USDT"},
    "CARD_POS": {"es": "Punto de Venta", "zh": "POS 刷卡", "en": "POS Card"},
    "MIXTO": {"es": "Pago Mixto", "zh": "混合支付", "en": "Mixed Payment"},
}

CLIENT_TYPE = {
    "Normal": {"es": "Normal", "zh": "正常", "en": "Normal"},
    "Regular": {"es": "Normal", "zh": "正常", "en": "Normal"},
    "Mayor 1": {"es": "Mayor 1", "zh": "批发 1", "en": "Wholesale 1"},
    "Mayorista": {"es": "Mayor 1", "zh": "批发 1", "en": "Wholesale 1"},
    "Mayor 2": {"es": "Mayor 2", "zh": "批发 2", "en": "Wholesale 2"},
    "Especial": {"es": "Mayor 2", "zh": "批发 2", "en": "Wholesale 2"},
    "Taller": {"es": "Mayor 2", "zh": "批发 2", "en": "Wholesale 2"},
    "Mayor 3": {"es": "Mayor 3", "zh": "批发 3", "en": "Wholesale 3"},
}


def _labels(es: str, zh: str, en: str) -> dict[str, str]:
    return {"es": es, "zh": zh, "en": en}


def _col(key: str, label: dict[str, str], kind: str, align: str = "left") -> dict[str, Any]:
    return {"key": key, "label": label, "kind": kind, "align": align}


# 列定义同时供接口表头和导出复用，避免两边字段漂移。
COLUMNS: dict[str, list[dict[str, Any]]] = {
    "sales": [
        _col("order_no", _labels("Nro. Orden", "订单号", "Order No."), "code"),
        _col("created_at", _labels("Fecha", "日期", "Date"), "date"),
        _col("client_name", _labels("Cliente", "客户", "Client"), "text"),
        _col("operator", _labels("Operador", "操作员", "Operator"), "text"),
        _col("payment_method", _labels("Método de Pago", "支付方式", "Payment Method"), "payment"),
        _col("base_amount_usd", _labels("Base (USD)", "净额 (USD)", "Base (USD)"), "money", "right"),
        _col("tax_amount_usd", _labels("IVA (USD)", "IVA (USD)", "Tax (USD)"), "money", "right"),
        _col("igtf_amount_usd", _labels("IGTF (USD)", "IGTF (USD)", "IGTF (USD)"), "money", "right"),
        _col("total_usd", _labels("Total (USD)", "总额 (USD)", "Total (USD)"), "money", "right"),
        _col("total_bs", _labels("Total (Bs.)", "总额 (Bs.)", "Total (Bs.)"), "money", "right"),
        _col("status", _labels("Estado", "状态", "Status"), "order_status"),
        _col("payment_status", _labels("Pago", "付款", "Payment"), "payment_status"),
    ],
    "sales_book": [
        _col("date", _labels("Fecha", "日期", "Date"), "date"),
        _col("order_no", _labels("Documento", "单据号", "Document"), "code"),
        _col("client_name", _labels("Cliente", "客户", "Client"), "text"),
        _col("client_rif", _labels("RIF / C.I.", "税号 / 身份证", "RIF / ID"), "code"),
        _col("doc_type", _labels("Tipo", "类型", "Type"), "text"),
        _col("base_amount_usd", _labels("Base (USD)", "底税 (USD)", "Base (USD)"), "money", "right"),
        _col("tax_amount_usd", _labels("IVA (USD)", "IVA (USD)", "VAT (USD)"), "money", "right"),
        _col("igtf_amount_usd", _labels("IGTF (USD)", "IGTF (USD)", "IGTF (USD)"), "money", "right"),
        _col("total_usd", _labels("Total (USD)", "总额 (USD)", "Total (USD)"), "money", "right"),
        _col("bcv_rate", _labels("Tasa BCV", "BCV 汇率", "BCV Rate"), "money", "right"),
        _col("base_amount_bs", _labels("Base (Bs.)", "底税 (Bs.)", "Base (Bs.)"), "money", "right"),
        _col("tax_amount_bs", _labels("IVA (Bs.)", "IVA (Bs.)", "VAT (Bs.)"), "money", "right"),
        _col("igtf_amount_bs", _labels("IGTF (Bs.)", "IGTF (Bs.)", "IGTF (Bs.)"), "money", "right"),
        _col("total_bs", _labels("Total (Bs.)", "总额 (Bs.)", "Total (Bs.)"), "money", "right"),
    ],
    "purchases_book": [
        _col("date", _labels("Fecha", "日期", "Date"), "date"),
        _col("invoice_no", _labels("Factura", "供应商发票号", "Supplier Invoice"), "code"),
        _col("po_no", _labels("Orden", "采购单号", "PO"), "code"),
        _col("supplier_name", _labels("Proveedor", "供应商", "Supplier"), "text"),
        _col("supplier_rif", _labels("RIF / C.I.", "税号", "RIF / ID"), "code"),
        _col("base_amount_usd", _labels("Base (USD)", "底税 (USD)", "Base (USD)"), "money", "right"),
        _col("iva_amount_usd", _labels("IVA (USD)", "IVA (USD)", "VAT (USD)"), "money", "right"),
        _col("igtf_amount_usd", _labels("IGTF (USD)", "IGTF (USD)", "IGTF (USD)"), "money", "right"),
        _col("total_amount_usd", _labels("Total (USD)", "总额 (USD)", "Total (USD)"), "money", "right"),
        _col("bcv_rate", _labels("Tasa BCV", "BCV 汇率", "BCV Rate"), "money", "right"),
        _col("base_amount_bs", _labels("Base (Bs.)", "底税 (Bs.)", "Base (Bs.)"), "money", "right"),
        _col("iva_amount_bs", _labels("IVA (Bs.)", "IVA (Bs.)", "VAT (Bs.)"), "money", "right"),
        _col("igtf_amount_bs", _labels("IGTF (Bs.)", "IGTF (Bs.)", "IGTF (Bs.)"), "money", "right"),
        _col("total_amount_bs", _labels("Total (Bs.)", "总额 (Bs.)", "Total (Bs.)"), "money", "right"),
    ],
    "vat_summary": [
        _col("month", _labels("Mes", "月份", "Month"), "code"),
        _col("sales_base_usd", _labels("Base Ventas (USD)", "销售底税 (USD)", "Sales Base (USD)"), "money", "right"),
        _col("sales_iva_usd", _labels("IVA Ventas (USD)", "销售 IVA (USD)", "Sales VAT (USD)"), "money", "right"),
        _col("sales_igtf_usd", _labels("IGTF Ventas (USD)", "销售 IGTF (USD)", "Sales IGTF (USD)"), "money", "right"),
        _col("purchases_base_usd", _labels("Base Compras (USD)", "采购底税 (USD)", "Purchases Base (USD)"), "money", "right"),
        _col("purchases_iva_usd", _labels("IVA Compras (USD)", "采购 IVA (USD)", "Purchases VAT (USD)"), "money", "right"),
        _col("purchases_igtf_usd", _labels("IGTF Compras (USD)", "采购 IGTF (USD)", "Purchases IGTF (USD)"), "money", "right"),
        _col("sales_iva_bs", _labels("IVA Ventas (Bs.)", "销售 IVA (Bs.)", "Sales VAT (Bs.)"), "money", "right"),
        _col("purchases_iva_bs", _labels("IVA Compras (Bs.)", "采购 IVA (Bs.)", "Purchases VAT (Bs.)"), "money", "right"),
    ],
    "purchases": [
        _col("po_no", _labels("Nro. Orden", "采购单号", "PO No."), "code"),
        _col("created_at", _labels("Fecha", "日期", "Date"), "date"),
        _col("supplier_name", _labels("Proveedor", "供应商", "Supplier"), "text"),
        _col("status", _labels("Estado", "状态", "Status"), "po_status"),
        _col("total_amount_usd", _labels("Total (USD)", "总额 (USD)", "Total (USD)"), "money", "right"),
        _col("received_amount_usd", _labels("Recibido (USD)", "已收货 (USD)", "Received (USD)"), "money", "right"),
        _col("paid_amount_usd", _labels("Pagado (USD)", "已付款 (USD)", "Paid (USD)"), "money", "right"),
        _col("payable_amount_usd", _labels("Por Pagar (USD)", "应付 (USD)", "Payable (USD)"), "money", "right"),
        _col("due_date", _labels("Vence", "到期日", "Due Date"), "date"),
        _col("expected_date", _labels("Llegada", "预计到货", "Expected"), "date"),
        _col("payment_status", _labels("Pago", "付款", "Payment"), "payment_status"),
        _col("supplier_invoice_no", _labels("Factura Proveedor", "供应商发票号", "Supplier Invoice"), "code"),
    ],
    "inventory": [
        _col("oem", _labels("Código", "编码", "Code"), "code"),
        _col("name", _labels("Nombre", "商品名称", "Name"), "text"),
        _col("brand", _labels("Marca", "品牌", "Brand"), "text"),
        _col("category", _labels("Categoría", "分类", "Category"), "text"),
        _col("stock", _labels("Stock", "库存", "Stock"), "int", "right"),
        _col("cost_price", _labels("Costo (USD)", "成本 (USD)", "Cost (USD)"), "money", "right"),
        _col("price", _labels("Precio Venta (USD)", "零售价 (USD)", "Retail Price (USD)"), "money", "right"),
        _col("cost_value", _labels("Valor a Costo (USD)", "库存成本 (USD)", "Value at Cost (USD)"), "money", "right"),
        _col("retail_value", _labels("Valor a Venta (USD)", "零售价值 (USD)", "Value at Retail (USD)"), "money", "right"),
        _col("min_stock", _labels("Punto Reposición", "补货线", "Reorder Point"), "int", "right"),
        _col("is_active", _labels("Activo", "启用", "Active"), "bool", "center"),
    ],
    "clients": [
        _col("client_code", _labels("Código", "客户编号", "Code"), "code"),
        _col("name", _labels("Nombre", "客户名称", "Name"), "text"),
        _col("phone", _labels("Teléfono", "电话", "Phone"), "code"),
        _col("client_type", _labels("Tipo", "类型", "Type"), "client_type"),
        _col("debt", _labels("Deuda (USD)", "欠款 (USD)", "Debt (USD)"), "money", "right"),
        _col("credit_limit", _labels("Límite (USD)", "信用额度 (USD)", "Credit Limit (USD)"), "money", "right"),
        _col("payment_terms", _labels("Plazo (días)", "账期（天）", "Terms (days)"), "int", "right"),
        _col("over_limit", _labels("Sobre Límite", "超额", "Over Limit"), "bool", "center"),
    ],
    "suppliers": [
        _col("name", _labels("Proveedor", "供应商", "Supplier"), "text"),
        _col("contact_person", _labels("Contacto", "联系人", "Contact"), "text"),
        _col("phone", _labels("Teléfono", "电话", "Phone"), "code"),
        _col("debt_usd", _labels("Deuda (USD)", "欠款 (USD)", "Debt (USD)"), "money", "right"),
        _col("payment_terms", _labels("Plazo (días)", "账期（天）", "Terms (days)"), "int", "right"),
        _col("credit_limit", _labels("Límite (USD)", "信用额度 (USD)", "Credit Limit (USD)"), "money", "right"),
        _col("over_limit", _labels("Sobre Límite", "超额", "Over Limit"), "bool", "center"),
        _col("updated_at", _labels("Actualizado", "更新时间", "Updated"), "date"),
    ],
    "cash": [
        _col("closed_at", _labels("Cierre", "关班时间", "Closed"), "date"),
        _col("operator", _labels("Cajero", "收银员", "Cashier"), "text"),
        _col("total_revenue_usd", _labels("Ingresos (USD)", "营收 (USD)", "Revenue (USD)"), "money", "right"),
        _col("bcv_rate_snapshot", _labels("Tasa BCV", "BCV 汇率", "BCV Rate"), "money", "right"),
        _col("system_total_usd", _labels("Sistema (USD)", "系统应有 (USD)", "System (USD)"), "money", "right"),
        _col("actual_total_usd", _labels("Contado (USD)", "实点 (USD)", "Actual (USD)"), "money", "right"),
        _col("difference_usd", _labels("Diferencia (USD)", "差异 (USD)", "Difference (USD)"), "money", "right"),
        _col("system_cash_usd", _labels("Efectivo Sistema", "系统现金", "System Cash"), "money", "right"),
        _col("actual_cash_usd", _labels("Efectivo Contado", "实点现金", "Actual Cash"), "money", "right"),
        _col("notes", _labels("Notas", "备注", "Notes"), "text"),
    ],
    "expenses": [
        _col("expense_date", _labels("Fecha", "日期", "Date"), "date"),
        _col("category", _labels("Categoría", "类别", "Category"), "text"),
        _col("description", _labels("Descripción", "说明", "Description"), "text"),
        _col("amount", _labels("Monto", "金额", "Amount"), "money", "right"),
        _col("currency", _labels("Moneda", "币种", "Currency"), "text"),
        _col("exchange_rate", _labels("Tasa", "汇率", "Rate"), "money", "right"),
        _col("amount_usd", _labels("Monto (USD)", "金额 (USD)", "Amount (USD)"), "money", "right"),
        _col("payment_method", _labels("Método de Pago", "支付方式", "Payment Method"), "payment"),
        _col("created_by", _labels("Registrado por", "录入人", "Created By"), "text"),
    ],
    "audit": [
        _col("created_at", _labels("Fecha", "时间", "Date"), "date"),
        _col("username", _labels("Usuario", "用户", "User"), "text"),
        _col("role", _labels("Rol", "角色", "Role"), "text"),
        _col("action", _labels("Acción", "操作", "Action"), "text"),
        _col("details", _labels("Detalle", "详情", "Details"), "text"),
    ],
}

MONEY_KEYS = {
    "summary": (),
    "sales": ("base_amount_usd", "tax_amount_usd", "igtf_amount_usd", "total_usd", "total_bs"),
    "sales_book": ("base_amount_usd", "tax_amount_usd", "igtf_amount_usd", "total_usd", "base_amount_bs", "tax_amount_bs", "igtf_amount_bs", "total_bs"),
    "purchases_book": ("base_amount_usd", "iva_amount_usd", "igtf_amount_usd", "total_amount_usd", "base_amount_bs", "iva_amount_bs", "igtf_amount_bs", "total_amount_bs"),
    "vat_summary": ("sales_base_usd", "sales_iva_usd", "sales_igtf_usd", "purchases_base_usd", "purchases_iva_usd", "purchases_igtf_usd", "sales_iva_bs", "purchases_iva_bs"),
    "purchases": ("total_amount_usd", "received_amount_usd", "paid_amount_usd", "payable_amount_usd"),
    "inventory": ("cost_value", "retail_value", "stock"),
    "clients": ("debt", "credit_limit"),
    "suppliers": ("debt_usd", "credit_limit"),
    "cash": ("total_revenue_usd", "system_total_usd", "actual_total_usd", "difference_usd", "system_cash_usd", "actual_cash_usd"),
    "expenses": ("amount_usd",),
    "audit": (),
}


def normalize_lang(lang: Optional[str]) -> str:
    value = (lang or "es").strip().lower()[:2]
    return value if value in ("es", "zh", "en") else "es"


def parse_range(
    start_date: Optional[str], end_date: Optional[str]
) -> tuple[datetime, datetime, date, date]:
    today = datetime.now(_VENEZUELA_TZ).date()
    start = today.replace(day=1)
    end = today
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError("invalid_start_date") from exc
    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError("invalid_end_date") from exc
    if end < start:
        start, end = end, start
    if (end - start).days > 3660:
        raise ValueError("range_too_large")
    start_dt = datetime.combine(start, datetime.min.time())
    end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time())
    return start_dt, end_dt, start, end


def purchase_utc_range(start_dt: datetime, end_dt: datetime) -> tuple[datetime, datetime]:
    """采购单 created_at 存 UTC；报表按委内瑞拉营业日，需先换算成 UTC 边界。"""
    start_local = start_dt.replace(tzinfo=_VENEZUELA_TZ)
    end_local = end_dt.replace(tzinfo=_VENEZUELA_TZ)
    return (
        start_local.astimezone(timezone.utc).replace(tzinfo=None),
        end_local.astimezone(timezone.utc).replace(tzinfo=None),
    )


def _search_match(values: list[Any], q: str) -> bool:
    if not q:
        return True
    return any(q in str(value or "").lower() for value in values)


def _money_sum(rows: list[dict], keys: tuple[str, ...]) -> dict[str, float]:
    return {
        key: round(sum(float(row.get(key) or 0.0) for row in rows), 2)
        for key in keys
    }


def _payment_label(method: str, lang: str) -> str:
    key = (method or "").upper()
    for token in ("CASH_BS", "CASH_USD", "PAGO_MOVIL", "TRANSFER_BS", "TRANSFER", "CARD_POS", "ZELLE", "USDT", "MIXTO"):
        if token in key:
            return PAYMENT_METHOD[token][lang]
    return method or "-"


def value_label(kind: str, value: Any, lang: str) -> str:
    if value is None:
        return ""
    if kind == "order_status":
        return ORDER_STATUS.get(str(value), {}).get(lang, str(value))
    if kind == "po_status":
        return PO_STATUS.get(str(value), {}).get(lang, str(value))
    if kind == "payment_status":
        return PAYMENT_STATUS.get(str(value), {}).get(lang, str(value))
    if kind == "payment":
        return _payment_label(str(value), lang)
    if kind == "client_type":
        return CLIENT_TYPE.get(str(value), {}).get(lang, str(value))
    return str(value)


def _format_value(kind: str, value: Any, lang: str) -> Any:
    if value is None:
        return ""
    if kind == "bool":
        return {"es": "Sí", "zh": "是", "en": "Yes"}[lang] if value else {"es": "No", "zh": "否", "en": "No"}[lang]
    if kind in ("order_status", "po_status", "payment_status", "payment", "client_type"):
        return value_label(kind, value, lang)
    if kind == "date" and hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M")
    return value


def _columns_for(section: str, lang: str) -> list[dict[str, Any]]:
    columns = deepcopy(COLUMNS[section])
    for col in columns:
        col["label"] = col["label"][lang]
        mapping = {
            "order_status": ORDER_STATUS,
            "po_status": PO_STATUS,
            "payment_status": PAYMENT_STATUS,
            "payment": PAYMENT_METHOD,
            "client_type": CLIENT_TYPE,
        }.get(col["kind"])
        if mapping:
            col["value_labels"] = {
                key: value[lang] for key, value in mapping.items()
            }
    return columns


def _cash_total(session_obj: CashRegisterSession) -> tuple[float, float, float]:
    rate = float(session_obj.bcv_rate_snapshot or 0.0) or 1.0
    system = (
        float(session_obj.system_cash_usd or 0.0)
        + float(session_obj.system_zelle or 0.0)
        + float(session_obj.system_usdt or 0.0)
        + (
            float(session_obj.system_pago_movil or 0.0)
            + float(session_obj.system_transfer_bs or 0.0)
            + float(session_obj.system_card_pos or 0.0)
            + float(session_obj.system_biopago or 0.0)
            + float(session_obj.system_cash_bs or 0.0)
        ) / rate
    )
    actual = (
        float(session_obj.actual_cash_usd or 0.0)
        + float(session_obj.actual_zelle or 0.0)
        + float(session_obj.actual_usdt or 0.0)
        + (
            float(session_obj.actual_pago_movil or 0.0)
            + float(session_obj.actual_transfer_bs or 0.0)
            + float(session_obj.actual_card_pos or 0.0)
            + float(session_obj.actual_biopago or 0.0)
            + float(session_obj.actual_cash_bs or 0.0)
        ) / rate
    )
    return round(system, 2), round(actual, 2), round(actual - system, 2)


def collect_section(
    session: Session,
    section: str,
    *,
    lang: str = "es",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    q: str = "",
    operator: str = "",
    filters: Optional[dict[str, Any]] = None,
    actor_permissions: Optional[list[str]] = None,
    actor_role: str = "staff",
) -> dict[str, Any]:
    lang = normalize_lang(lang)
    if section not in REPORT_SECTIONS:
        raise ValueError("unknown_section")
    start_dt, end_dt, start, end = parse_range(start_date, end_date)
    purchase_start, purchase_end = purchase_utc_range(start_dt, end_dt)
    q = (q or "").strip().lower()
    operator = (operator or "").strip()
    filters = filters or {}
    actor_permissions = actor_permissions or []
    is_admin = actor_role in ("super_admin", "admin") or "*" in actor_permissions
    can_see_client_pii = has_permission_set(actor_role, actor_permissions, "clients:pii")
    # 审计是 super_admin 专属；即使旧员工档案还带着 audit:view，也不能在
    # 数据层直接调用 collect_section 时绕过角色边界。
    if section == "audit":
        if actor_role != "super_admin":
            raise PermissionError(section)
    elif section != "summary" and not is_admin:
        perms = SECTION_PERMISSIONS[section]
        if not any(permission in actor_permissions for permission in perms):
            raise PermissionError(section)

    rows: list[dict[str, Any]] = []
    summary: dict[str, Any] = {}
    top_products: list[dict[str, Any]] = []

    if section == "sales_book":
        book = collect_sales_book(
            session,
            start_dt=start_dt,
            end_dt=end_dt,
            lang=lang,
            q=q,
        )
        return {
            "section": section,
            "title": TITLES[section][lang],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "scope_note": (
                "Facturas emitidas y notas de crédito del período. "
                "La nota de crédito revierte base, IVA e IGTF en la proporción del reembolso."
                if lang == "es"
                else "本期已开发票与红字发票；红字按退款比例冲减底税、IVA 和 IGTF。"
                if lang == "zh"
                else "Invoices issued and credit notes in the period. Credit notes reverse base, VAT and IGTF in the refund proportion."
            ),
            "columns": _columns_for(section, lang),
            "rows": book["rows"],
            "total": book["total"],
            "totals": book["totals"],
            "summary": book["summary"],
            "top_products": [],
            "generated_at": datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        }

    if section == "purchases_book":
        book = collect_purchases_book(
            session,
            start_dt=purchase_start,
            end_dt=purchase_end,
            lang=lang,
            q=q,
        )
        return {
            "section": section,
            "title": TITLES[section][lang],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "scope_note": (
                "Facturas de compra recibidas y registradas en el período. "
                "No se incluyen órdenes pendientes de recepción ni recepciones sin número de factura del proveedor. "
                "El IVA y el IGTF no son acreditables: ya están incluidos en el costo de inventario y en la cuenta por pagar."
                if lang == "es"
                else "本期已收货且登记供应商发票号的采购发票。未收货采购单和无发票号的收货单不计入。采购 IVA、IGTF 均不可抵扣，已计入库存成本和应付。"
                if lang == "zh"
                else "Received supplier purchase invoices with an invoice number in the period. Pending orders and receipts without a supplier invoice number are excluded. Purchase VAT and IGTF are non-creditable and already included in inventory cost and payables."
            ),
            "columns": _columns_for(section, lang),
            "rows": book["rows"],
            "total": book["total"],
            "totals": book["totals"],
            "summary": book["summary"],
            "top_products": [],
            "generated_at": datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        }

    if section == "vat_summary":
        data = collect_vat_summary(
            session,
            start_dt=start_dt,
            end_dt=end_dt,
            purchase_start=purchase_start,
            purchase_end=purchase_end,
            lang=lang,
        )
        return {
            "section": section,
            "title": TITLES[section][lang],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "scope_note": (
                "IVA e IGTF de ventas y compras por mes. El IVA y el IGTF de compras no son acreditables "
                "en este régimen: se muestran aparte y no se restan del IVA de ventas."
                if lang == "es"
                else "按月汇总销售与采购的 IVA、IGTF。本账套采购 IVA/IGTF 不可抵扣，因此单列，不冲减销售 IVA。"
                if lang == "zh"
                else "Monthly sales and purchase VAT/IGTF. Purchase VAT and IGTF are non-creditable in this regime: they are shown separately and not netted against sales VAT."
            ),
            "columns": _columns_for(section, lang),
            "rows": data["rows"],
            "total": data["total"],
            "totals": data["totals"],
            "summary": data["summary"],
            "top_products": [],
            "generated_at": datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        }

    if section == "summary":
        profit = compute_profit_summary(session, start, end)
        inventory_cost, inventory_retail = session.exec(
            select(
                func.coalesce(func.sum(Product.stock * Product.cost_price), 0.0),
                func.coalesce(func.sum(Product.stock * Product.price), 0.0),
            ).where(Product.is_active == True)  # noqa: E712
        ).one()
        # 与移动端库存页一致：有库存且 <= max(min_stock, 5)，售罄归入 Agotados。
        low_stock = int(
            session.exec(
                select(func.count(Product.id)).where(
                    Product.stock > 0,
                    Product.stock <= case((Product.min_stock > 5, Product.min_stock), else_=5),
                    Product.is_active == True,  # noqa: E712
                )
            ).one()
            or 0
        )
        ar = float(
            session.exec(select(func.coalesce(func.sum(Client.debt), 0.0))).one() or 0.0
        )
        ap = float(
            session.exec(select(func.coalesce(func.sum(Supplier.debt_usd), 0.0))).one()
            or 0.0
        )
        purchase_total, purchase_payable = session.exec(
            select(
                func.coalesce(func.sum(PurchaseOrder.total_amount_usd), 0.0),
                func.coalesce(
                    func.sum(
                        case(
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
                    ),
                    0.0,
                ),
            ).where(
                PurchaseOrder.created_at >= purchase_start,
                PurchaseOrder.created_at < purchase_end,
                PurchaseOrder.status != "OPENING",
            )
        ).one()
        cash_count = int(
            session.exec(
                select(func.count(CashRegisterSession.id)).where(
                    CashRegisterSession.closed_at >= start.isoformat(),
                    CashRegisterSession.closed_at <= f"{end.isoformat()} 23:59",
                )
            ).one()
            or 0
        )

        product_key = func.coalesce(
            func.nullif(OrderItem.oem, ""),
            func.nullif(OrderItem.name, ""),
            "-",
        )
        product_amount = func.coalesce(func.sum(OrderItem.subtotal_usd), 0.0)
        top_rows = session.exec(
            select(
                product_key.label("key"),
                func.min(OrderItem.oem).label("oem"),
                func.min(OrderItem.name).label("name"),
                func.coalesce(func.sum(OrderItem.quantity), 0).label("qty"),
                product_amount.label("amount"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(
                Order.status == "COMPLETED",
                Order.created_at >= start_dt,
                Order.created_at < end_dt,
            )
            .group_by(product_key)
            .order_by(product_amount.desc())
            .limit(5)
        ).all()
        top_products = [
            {
                "oem": row.oem,
                "name": row.name,
                "qty": float(row.qty or 0),
                "amount": round(float(row.amount or 0.0), 2),
            }
            for row in top_rows
        ]

        summary = {
            "revenue_net": profit["revenue_net"],
            "revenue_total": profit["revenue_total"],
            "tax": profit["tax"],
            "igtf": profit["igtf"],
            "collected": profit["collected"],
            "cost": profit["cost"],
            "gross_profit": profit["gross_profit"],
            "operating_expenses": profit["operating_expenses"],
            "payroll": profit["payroll"],
            "expenses": profit["expenses"],
            "net_profit": profit["net_profit"],
            "margin": profit["margin"],
            "cost_missing_count": profit["cost_missing_count"],
            "cost_coverage_pct": profit["cost_coverage_pct"],
            "orders": profit["orders"],
            "avg_ticket": profit["avg_ticket"],
            "inventory_cost": round(inventory_cost, 2),
            "inventory_retail": round(inventory_retail, 2),
            "low_stock": low_stock,
            "ar": round(ar, 2),
            "ap": round(ap, 2),
            "purchase_total": round(purchase_total, 2),
            "purchase_payable": round(purchase_payable, 2),
            "cash_sessions": cash_count,
            "bcv_rate": 0.0,
        }
        try:
            from app.services.fx import get_effective_rate

            summary["bcv_rate"] = round(float(get_effective_rate(session=session).rate), 2)
        except Exception:
            summary["bcv_rate"] = 0.0

    elif section == "sales":
        query = select(Order).where(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            Order.status.in_(SALES_ORDER_STATUSES),
        )
        if operator:
            query = query.where(Order.operator == operator)
        orders = session.exec(query.order_by(Order.created_at.desc())).all()
        for order in orders:
            row = {
                "id": order.id,
                "order_no": order.order_no,
                "created_at": order.created_at,
                "client_name": order.client_name,
                "operator": order.operator,
                "payment_method": order.payment_method,
                "base_amount_usd": round(float(order.base_amount_usd or 0.0), 2),
                "tax_amount_usd": round(float(order.tax_amount_usd or 0.0), 2),
                "igtf_amount_usd": round(float(order.igtf_amount_usd or 0.0), 2),
                "total_usd": round(float(order.total_usd or 0.0), 2),
                "total_bs": round(float(order.total_bs or 0.0), 2),
                "status": order.status,
                "payment_status": order.payment_status,
            }
            if _search_match([row["order_no"], row["client_name"], row["operator"], row["payment_method"]], q):
                rows.append(row)

    elif section == "purchases":
        suppliers = {supplier.id: supplier.name for supplier in session.exec(select(Supplier)).all()}
        orders = session.exec(
            select(PurchaseOrder)
            .where(
                PurchaseOrder.created_at >= purchase_start,
                PurchaseOrder.created_at < purchase_end,
                PurchaseOrder.status != "OPENING",
            )
            .order_by(PurchaseOrder.created_at.desc())
        ).all()
        for order in orders:
            row = {
                "id": order.id,
                "po_no": order.po_no,
                "created_at": order.created_at,
                "supplier_id": order.supplier_id,
                "supplier_name": suppliers.get(order.supplier_id, "-"),
                "status": order.status,
                "total_amount_usd": round(float(order.total_amount_usd or 0.0), 2),
                "received_amount_usd": round(float(order.received_amount_usd or 0.0), 2),
                "paid_amount_usd": round(float(order.paid_amount_usd or 0.0), 2),
                "payable_amount_usd": round(float(order.payable_amount_usd or 0.0), 2),
                "due_date": order.due_date,
                "expected_date": order.expected_date,
                "payment_status": order.payment_status,
                "supplier_invoice_no": order.supplier_invoice_no,
            }
            if _search_match([row["po_no"], row["supplier_name"], row["supplier_invoice_no"]], q):
                rows.append(row)

    elif section == "inventory":
        products = session.exec(select(Product).order_by(Product.oem.asc())).all()
        for product in products:
            row = {
                "id": product.id,
                "oem": product.oem,
                "name": product.name,
                "brand": product.brand,
                "category": product.category,
                "stock": float(product.stock or 0),
                "cost_price": round(float(product.cost_price or 0.0), 2),
                "price": round(float(product.price or 0.0), 2),
                "cost_value": round(float(product.stock or 0) * float(product.cost_price or 0.0), 2),
                "retail_value": round(float(product.stock or 0) * float(product.price or 0.0), 2),
                "min_stock": float(product.min_stock or 0),
                "is_active": bool(product.is_active),
            }
            if _search_match([row["oem"], row["name"], row["brand"], row["category"]], q):
                rows.append(row)

    elif section == "clients":
        clients = session.exec(select(Client).order_by(Client.name.asc())).all()
        for client in clients:
            limit = float(client.credit_limit or 0.0)
            debt = float(client.debt or 0.0)
            row = {
                "id": client.id,
                "client_code": client.client_code or "",
                "name": client.name,
                "phone": client.phone or "",
                "client_type": client.client_type or "Normal",
                "debt": round(debt, 2),
                "credit_limit": round(limit, 2),
                "payment_terms": int(client.payment_terms or 0),
                "over_limit": bool(limit > 0 and debt > limit),
            }
            search_values = [row["client_code"], row["name"]]
            if can_see_client_pii:
                search_values.append(row["phone"])
            if _search_match(search_values, q):
                rows.append(row)

    elif section == "suppliers":
        suppliers = session.exec(select(Supplier).order_by(Supplier.name.asc())).all()
        for supplier in suppliers:
            limit = float(supplier.credit_limit or 0.0)
            debt = float(supplier.debt_usd or 0.0)
            row = {
                "id": supplier.id,
                "name": supplier.name,
                "contact_person": supplier.contact_person or "",
                "phone": supplier.phone or "",
                "debt_usd": round(debt, 2),
                "payment_terms": int(supplier.payment_terms or 0),
                "credit_limit": round(limit, 2),
                "over_limit": bool(limit > 0 and debt > limit),
                "updated_at": supplier.updated_at,
            }
            if _search_match([row["name"], row["contact_person"], row["phone"]], q):
                rows.append(row)

    elif section == "cash":
        cash_query = select(CashRegisterSession).where(
            CashRegisterSession.closed_at >= start.isoformat(),
            CashRegisterSession.closed_at <= f"{end.isoformat()} 23:59",
        )
        if operator:
            cash_query = cash_query.where(CashRegisterSession.operator == operator)
        sessions = session.exec(
            cash_query.order_by(CashRegisterSession.closed_at.desc())
        ).all()
        for cash_session in sessions:
            system_total, actual_total, difference = _cash_total(cash_session)
            row = {
                "id": cash_session.id,
                "closed_at": cash_session.closed_at,
                "operator": cash_session.operator,
                "total_revenue_usd": round(float(cash_session.total_revenue_usd or 0.0), 2),
                "bcv_rate_snapshot": round(float(cash_session.bcv_rate_snapshot or 0.0), 2),
                "system_total_usd": system_total,
                "actual_total_usd": actual_total,
                "difference_usd": difference,
                "system_cash_usd": round(float(cash_session.system_cash_usd or 0.0), 2),
                "actual_cash_usd": round(float(cash_session.actual_cash_usd or 0.0), 2),
                "notes": cash_session.notes or "",
            }
            if _search_match([row["operator"], row["notes"]], q):
                rows.append(row)

    elif section == "expenses":
        expenses = session.exec(
            select(Expense)
            .where(
                Expense.expense_date >= start.isoformat(),
                Expense.expense_date <= end.isoformat(),
                Expense.voided_at.is_(None),
            )
            .order_by(Expense.expense_date.desc())
        ).all()
        for expense in expenses:
            rate = float(expense.exchange_rate or 1.0) or 1.0
            amount = float(expense.amount or 0.0)
            amount_usd = amount if (expense.currency or "USD").upper() == "USD" else amount / rate
            row = {
                "id": expense.id,
                "expense_date": expense.expense_date,
                "category": expense.category,
                "description": expense.description,
                "amount": round(amount, 2),
                "currency": expense.currency,
                "exchange_rate": round(rate, 4),
                "amount_usd": round(amount_usd, 2),
                "payment_method": expense.payment_method,
                "created_by": expense.created_by,
            }
            if _search_match([row["category"], row["description"], row["created_by"]], q):
                rows.append(row)

    elif section == "audit":
        logs = session.exec(
            select(AuditLog)
            .where(
                AuditLog.created_at >= start.isoformat(),
                AuditLog.created_at <= f"{end.isoformat()} 23:59:59",
            )
            .order_by(AuditLog.created_at.desc())
        ).all()
        for log in logs:
            row = {
                "id": log.id,
                "created_at": log.created_at,
                "username": log.username,
                "role": log.role,
                "action": log.action,
                "details": log.details,
            }
            if _search_match([row["username"], row["role"], row["action"], row["details"]], q):
                rows.append(row)

    if filters:
        rows = apply_row_filters(section, rows, filters)

    totals = _money_sum(rows, MONEY_KEYS[section])
    return {
        "section": section,
        "title": TITLES[section][lang],
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "scope_note": SCOPE_NOTES.get(section, {}).get(lang, ""),
        "columns": _columns_for(section, lang) if section != "summary" else [],
        "rows": rows,
        "total": len(rows),
        "totals": totals,
        "summary": summary,
        "top_products": top_products,
        "generated_at": datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
    }


def format_rows(section: str, rows: list[dict[str, Any]], lang: str) -> list[list[Any]]:
    """按列定义格式化导出矩阵。"""
    lang = normalize_lang(lang)
    return [
        [_format_value(col["kind"], row.get(col["key"]), lang) for col in COLUMNS[section]]
        for row in rows
    ]
