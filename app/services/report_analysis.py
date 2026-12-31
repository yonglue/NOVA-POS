"""报表中心分析型子报表：Ventas / Caja。

只使用现有订单、订单行、退款和关班数据，不新增数据库字段。
"""

from __future__ import annotations

import json
from collections import defaultdict
from decimal import Decimal
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlmodel import Session, select

from app.services.margin import markup_pct
from app.services.order_money import effective_collected_usd
from app.services.refund_math import item_base_usd
from app.models import (
    CashRegisterSession,
    Order,
    OrderItem,
    OrderRefundRecord,
    Product,
)
from app.services.report_center import (
    ORDER_STATUS,
    PAYMENT_METHOD,
    SALES_ORDER_STATUSES,
    normalize_lang,
    parse_range,
)


def _l(es: str, zh: str, en: str) -> dict[str, str]:
    return {"es": es, "zh": zh, "en": en}


def _col(key: str, label: dict[str, str], kind: str, align: str = "left") -> dict[str, Any]:
    return {"key": key, "label": label, "kind": kind, "align": align}


SALES_CATALOG = [
    {"key": "overview", "title": _l("Resumen de ventas", "销售概览", "Sales Overview"), "default_mode": ""},
    {
        "key": "products",
        "title": _l("Por producto", "按商品", "By Product"),
        "default_mode": "resumido",
        "modes": ["resumido", "detallado"],
    },
    {"key": "daily", "title": _l("Por día", "按日", "By Day"), "default_mode": ""},
    {"key": "sellers", "title": _l("Por vendedor", "按销售员", "By Seller"), "default_mode": ""},
    {"key": "payments", "title": _l("Por método de pago", "按支付方式", "By Payment"), "default_mode": ""},
    {"key": "items", "title": _l("Transacciones por producto", "按商品明细", "By Product Detail"), "default_mode": ""},
    {"key": "refunds", "title": _l("Devoluciones", "退款", "Refunds"), "default_mode": ""},
    {"key": "orders", "title": _l("Órdenes", "订单明细", "Orders"), "default_mode": ""},
]

CASH_CATALOG = [
    {"key": "sessions", "title": _l("Sesiones", "关班记录", "Sessions"), "default_mode": ""},
    {"key": "daily", "title": _l("Cierre diario", "每日关账", "Daily Close"), "default_mode": ""},
    {"key": "by_cashier", "title": _l("Por cajero", "按收银员", "By Cashier"), "default_mode": ""},
    {"key": "audit", "title": _l("Auditoría de caja", "收银审计", "Cash Audit"), "default_mode": ""},
]

CATALOG = {"sales": SALES_CATALOG, "cash": CASH_CATALOG}

ANALYSIS_SCOPE = {
    "sales": _l(
        "Incluye órdenes completadas y órdenes devueltas después (se conserva la venta original). "
        "Las devoluciones se listan aparte y no se descuentan del total bruto.",
        "包含已完成订单，以及之后发生退款的订单（保留原销售记录）。退款在单独报表中展示，不从销售额总额中重复扣减。",
        "Includes completed orders and orders refunded later (the original sale is kept). "
        "Refunds are listed separately and are not deducted again from gross sales.",
    )
}

# 列定义。金额统一为 USD；Bs. 支付渠道按订单 BCV 汇率折算。
COLUMNS: dict[str, dict[str, list[dict[str, Any]]]] = {
    "sales": {
        "overview": [],
        "products_resumido": [
            _col("rank", _l("#", "#", "#"), "int", "right"),
            _col("name", _l("Producto", "商品", "Product"), "text"),
            _col("category", _l("Categoría", "分类", "Category"), "text"),
            _col("units", _l("Unidades", "数量", "Units"), "int", "right"),
            _col("revenue", _l("Ventas (USD)", "销售额 (USD)", "Sales (USD)"), "money", "right"),
            _col("share", _l("% del total", "占比", "Share"), "pct", "right"),
        ],
        "products_detallado": [
            _col("rank", _l("#", "#", "#"), "int", "right"),
            _col("name", _l("Producto", "商品", "Product"), "text"),
            _col("code", _l("Código", "编码", "Code"), "code"),
            _col("category", _l("Categoría", "分类", "Category"), "text"),
            _col("brand", _l("Marca", "品牌", "Brand"), "text"),
            _col("units", _l("Unidades", "数量", "Units"), "int", "right"),
            _col("orders", _l("Órdenes", "订单数", "Orders"), "int", "right"),
            _col("revenue", _l("Ventas (USD)", "销售额 (USD)", "Sales (USD)"), "money", "right"),
            _col("cost", _l("Costo (USD)", "成本 (USD)", "Cost (USD)"), "money", "right"),
            _col("profit", _l("Utilidad (USD)", "毛利 (USD)", "Profit (USD)"), "money", "right"),
            _col("margin", _l("Margen s/ costo", "成本加成率", "Markup"), "pct", "right"),
            _col("share", _l("% del total", "占比", "Share"), "pct", "right"),
            _col("last_sale", _l("Última venta", "最近销售", "Last Sale"), "date"),
        ],
        "daily": [
            _col("report_date", _l("Fecha", "日期", "Date"), "date"),
            _col("orders", _l("Órdenes", "订单数", "Orders"), "int", "right"),
            _col("units", _l("Unidades", "数量", "Units"), "int", "right"),
            _col("revenue_net", _l("Ventas brutas (USD)", "销售额 (USD)", "Gross Sales (USD)"), "money", "right"),
            _col("tax", _l("IVA (USD)", "IVA (USD)", "Tax (USD)"), "money", "right"),
            _col("igtf", _l("IGTF (USD)", "IGTF (USD)", "IGTF (USD)"), "money", "right"),
            _col("total", _l("Total (USD)", "总额 (USD)", "Total (USD)"), "money", "right"),
            _col("cost", _l("Costo (USD)", "成本 (USD)", "Cost (USD)"), "money", "right"),
            _col("profit", _l("Utilidad (USD)", "毛利 (USD)", "Profit (USD)"), "money", "right"),
            _col("margin", _l("Margen s/ costo", "成本加成率", "Markup"), "pct", "right"),
            _col("refunds", _l("Devoluciones (USD)", "退款 (USD)", "Refunds (USD)"), "money", "right"),
        ],
        "sellers": [
            _col("rank", _l("#", "#", "#"), "int", "right"),
            _col("operator", _l("Vendedor", "销售员", "Seller"), "text"),
            _col("orders", _l("Órdenes", "订单数", "Orders"), "int", "right"),
            _col("units", _l("Unidades", "数量", "Units"), "int", "right"),
            _col("revenue", _l("Ventas (USD)", "销售额 (USD)", "Sales (USD)"), "money", "right"),
            _col("avg_ticket", _l("Ticket promedio", "平均客单价", "Average Ticket"), "money", "right"),
            _col("profit", _l("Utilidad (USD)", "毛利 (USD)", "Profit (USD)"), "money", "right"),
            _col("margin", _l("Margen s/ costo", "成本加成率", "Markup"), "pct", "right"),
            _col("share", _l("% del total", "占比", "Share"), "pct", "right"),
        ],
        "payments": [
            _col("method", _l("Método de pago", "支付方式", "Payment Method"), "payment"),
            _col("orders", _l("Órdenes", "订单数", "Orders"), "int", "right"),
            _col("amount", _l("Monto (USD)", "金额 (USD)", "Amount (USD)"), "money", "right"),
            _col("share", _l("% del total", "占比", "Share"), "pct", "right"),
        ],
        "items": [
            _col("order_no", _l("Nro. Orden", "订单号", "Order No."), "code"),
            _col("created_at", _l("Fecha", "日期", "Date"), "date"),
            _col("client_name", _l("Cliente", "客户", "Client"), "text"),
            _col("operator", _l("Operador", "操作员", "Operator"), "text"),
            _col("status", _l("Estado", "状态", "Status"), "order_status"),
            _col("code", _l("Código", "编码", "Code"), "code"),
            _col("name", _l("Producto", "商品", "Product"), "text"),
            _col("quantity", _l("Cantidad", "数量", "Qty."), "int", "right"),
            _col("base_quantity", _l("Unid. base", "基本单位", "Base Units"), "int", "right"),
            _col("unit_code", _l("Unidad", "单位", "Unit"), "text"),
            _col("revenue", _l("Ventas (USD)", "销售额 (USD)", "Sales (USD)"), "money", "right"),
            _col("cost", _l("Costo (USD)", "成本 (USD)", "Cost (USD)"), "money", "right"),
            _col("profit", _l("Utilidad (USD)", "毛利 (USD)", "Profit (USD)"), "money", "right"),
            _col("margin", _l("Margen s/ costo", "成本加成率", "Markup"), "pct", "right"),
        ],
        "refunds": [
            _col("created_at", _l("Fecha", "日期", "Date"), "date"),
            _col("order_no", _l("Orden original", "原订单", "Original Order"), "code"),
            _col("client_name", _l("Cliente", "客户", "Client"), "text"),
            _col("refund_amount_usd", _l("Reembolso (USD)", "退款金额 (USD)", "Refund (USD)"), "money", "right"),
            _col("returned_paid_usd", _l("Devuelto al cliente (USD)", "退还客户 (USD)", "Returned to Customer (USD)"), "money", "right"),
            _col("reversed_debt_usd", _l("Deuda revertida (USD)", "冲减欠款 (USD)", "Debt Reversed (USD)"), "money", "right"),
            _col("created_by", _l("Registrado por", "操作人", "Created By"), "text"),
        ],
    },
    "cash": {
        "sessions": [],
        "daily": [
            _col("report_date", _l("Fecha", "日期", "Date"), "date"),
            _col("sessions", _l("Cierres", "关班次数", "Closings"), "int", "right"),
            _col("revenue", _l("Ingresos (USD)", "营收 (USD)", "Revenue (USD)"), "money", "right"),
            _col("system_total", _l("Sistema (USD)", "系统应有 (USD)", "System (USD)"), "money", "right"),
            _col("actual_total", _l("Contado (USD)", "实点 (USD)", "Actual (USD)"), "money", "right"),
            _col("difference", _l("Diferencia (USD)", "差异 (USD)", "Difference (USD)"), "money", "right"),
        ],
        "by_cashier": [
            _col("operator", _l("Cajero", "收银员", "Cashier"), "text"),
            _col("sessions", _l("Cierres", "关班次数", "Closings"), "int", "right"),
            _col("revenue", _l("Ingresos (USD)", "营收 (USD)", "Revenue (USD)"), "money", "right"),
            _col("system_total", _l("Sistema (USD)", "系统应有 (USD)", "System (USD)"), "money", "right"),
            _col("actual_total", _l("Contado (USD)", "实点 (USD)", "Actual (USD)"), "money", "right"),
            _col("difference", _l("Diferencia (USD)", "差异 (USD)", "Difference (USD)"), "money", "right"),
        ],
        "audit": [
            _col("closed_at", _l("Cierre", "关班时间", "Closed"), "date"),
            _col("operator", _l("Cajero", "收银员", "Cashier"), "text"),
            _col("revenue", _l("Ingresos (USD)", "营收 (USD)", "Revenue (USD)"), "money", "right"),
            _col("system_total", _l("Sistema (USD)", "系统应有 (USD)", "System (USD)"), "money", "right"),
            _col("actual_total", _l("Contado (USD)", "实点 (USD)", "Actual (USD)"), "money", "right"),
            _col("difference", _l("Diferencia (USD)", "差异 (USD)", "Difference (USD)"), "money", "right"),
            _col("notes", _l("Notas", "备注", "Notes"), "text"),
        ],
    },
}

MONEY_KEYS = {
    "products_resumido": ("revenue",),
    "products_detallado": ("revenue", "cost", "profit"),
    "daily": ("revenue_net", "tax", "igtf", "total", "cost", "profit", "refunds"),
    "sellers": ("revenue", "profit", "avg_ticket"),
    "payments": ("amount",),
    "items": ("revenue", "cost", "profit"),
    "refunds": ("refund_amount_usd", "returned_paid_usd", "reversed_debt_usd"),
    "cash_daily": ("revenue", "system_total", "actual_total", "difference"),
    "cash_by_cashier": ("revenue", "system_total", "actual_total", "difference"),
    "cash_audit": ("revenue", "system_total", "actual_total", "difference"),
}

KPI_LABELS = {
    "revenue": _l("Ventas brutas", "销售额", "Gross Sales"),
    "orders": _l("Órdenes", "订单数", "Orders"),
    "units": _l("Unidades", "数量", "Units"),
    "avg_ticket": _l("Ticket promedio", "平均客单价", "Average Ticket"),
    "profit": _l("Utilidad bruta", "毛利润", "Gross Profit"),
    "margin": _l("Margen s/ costo", "成本加成率", "Markup on Cost"),
    "refunds": _l("Devoluciones", "退款", "Refunds"),
    "products": _l("Productos vendidos", "售出商品数", "Products Sold"),
    "sellers": _l("Vendedores", "销售员数", "Sellers"),
    "payment_methods": _l("Métodos de pago", "支付方式数", "Payment Methods"),
    "lines": _l("Líneas vendidas", "销售行数", "Sold Lines"),
    "sessions": _l("Cierres de caja", "关班次数", "Cash Closings"),
    "difference": _l("Diferencia neta", "净差异", "Net Difference"),
    "abs_difference": _l("Diferencia absoluta", "绝对差异", "Absolute Difference"),
    "cashiers": _l("Cajeros", "收银员数", "Cashiers"),
    "refund_count": _l("Devoluciones", "退款笔数", "Refunds"),
    "collected": _l("Cobrado (USD)", "实收 (USD)", "Collected (USD)"),
}


def get_catalog(section: str, lang: str = "es") -> list[dict[str, Any]]:
    lang = normalize_lang(lang)
    if section not in CATALOG:
        return []
    return [
        {
            **report,
            "title": report["title"][lang],
        }
        for report in CATALOG[section]
    ]


def _sales_orders(
    session: Session, start_dt: datetime, end_dt: datetime, operator: str = ""
) -> list[Order]:
    query = select(Order).where(
        Order.created_at >= start_dt,
        Order.created_at < end_dt,
        Order.status.in_(SALES_ORDER_STATUSES),
    )
    if operator:
        query = query.where(Order.operator == operator)
    return session.exec(query).all()


def _order_items(session: Session, orders: list[Order]) -> list[OrderItem]:
    order_ids = [order.id for order in orders if order.id is not None]
    if not order_ids:
        return []
    return session.exec(select(OrderItem).where(OrderItem.order_id.in_(order_ids))).all()


def _refunds(session: Session, start_dt: datetime, end_dt: datetime) -> list[OrderRefundRecord]:
    return session.exec(
        select(OrderRefundRecord).where(
            OrderRefundRecord.created_at >= start_dt,
            OrderRefundRecord.created_at < end_dt,
        )
    ).all()


def _product_index(session: Session) -> dict[int, Product]:
    return {product.id: product for product in session.exec(select(Product)).all() if product.id}


def _base_qty(item: OrderItem) -> Decimal:
    return Decimal(str(item.base_quantity or item.quantity or 0))


def _line_revenue(item: OrderItem) -> float:
    return float(item_base_usd(item))


def _line_cost(item: OrderItem) -> float:
    # cost_price_usd se guarda por unidad de venta (part.cost * base_qty / quantity);
    # multiplicar por base_quantity ampliaba el costo 12–480x en cajas.
    return float(item.cost_price_usd or 0.0) * float(item.quantity or 0.0)


def _margin(revenue: float, cost: float) -> Optional[float]:
    return markup_pct(revenue, cost)


def _cost_incomplete(items: list[OrderItem], revenue: float, cost: float) -> bool:
    """与 compute_profit_summary 相同的缺成本守卫：成本未录全时不产出利润。"""
    return any(float(item.cost_price_usd or 0.0) <= 0 for item in items) or (revenue > 0 and cost <= 0)


def _kpi(key: str, lang: str, value: Any, kind: str = "money") -> dict[str, Any]:
    return {"key": key, "label": KPI_LABELS[key][lang], "value": value, "kind": kind}


def _row_filter(values: list[Any], q: str) -> bool:
    if not q:
        return True
    return any(q in str(value or "").lower() for value in values)


def _paginate(rows: list[dict], page: int, page_size: int, enabled: bool = True) -> tuple[list[dict], int]:
    total = len(rows)
    if not enabled or page_size <= 0:
        return rows, total
    page = max(1, page)
    page_size = max(1, min(page_size, 500))
    start = (page - 1) * page_size
    return rows[start : start + page_size], total


def _response(
    section: str,
    report: str,
    mode: str,
    lang: str,
    start_date: str,
    end_date: str,
    columns: list[dict],
    rows: list[dict],
    total: int,
    totals: dict[str, float],
    kpis: list[dict],
    *,
    top_products: Optional[list[dict]] = None,
    scope_note: str = "",
    cost_incomplete: Optional[bool] = None,
) -> dict[str, Any]:
    payload = {
        "section": section,
        "report": report,
        "mode": mode,
        "title": next(
            (
                item["title"][lang]
                for item in CATALOG.get(section, [])
                if item["key"] == report
            ),
            report,
        ),
        "start_date": start_date,
        "end_date": end_date,
        "scope_note": scope_note,
        "columns": columns,
        "rows": rows,
        "total": total,
        "totals": totals,
        "kpis": kpis,
        "top_products": top_products or [],
        "summary": {},
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    if cost_incomplete is not None:
        payload["cost_incomplete"] = bool(cost_incomplete)
    return payload


def list_report_operators(
    session: Session,
    section: str,
    *,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> list[str]:
    """返回所选期间内实际有单据的操作员，供报表筛选下拉使用。"""
    start_dt, end_dt, _start, _end = parse_range(start_date, end_date)
    if section == "sales":
        values = session.exec(
            select(Order.operator)
            .where(
                Order.created_at >= start_dt,
                Order.created_at < end_dt,
                Order.status.in_(SALES_ORDER_STATUSES),
            )
            .distinct()
        ).all()
    elif section == "cash":
        query = select(CashRegisterSession.operator).where(
            CashRegisterSession.status == "CLOSED"
        )
        if start_date:
            query = query.where(CashRegisterSession.closed_at >= start_date)
        if end_date:
            query = query.where(CashRegisterSession.closed_at <= f"{end_date} 23:59:59")
        values = session.exec(query.distinct()).all()
    else:
        return []
    return sorted({str(value).strip() for value in values if value and str(value).strip()}, key=str.lower)


def collect_analysis(
    session: Session,
    section: str,
    report: str,
    *,
    lang: str = "es",
    mode: str = "",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    all_time: bool = False,
    q: str = "",
    operator: str = "",
    page: int = 1,
    page_size: int = 50,
    actor_permissions: Optional[list[str]] = None,
) -> dict[str, Any]:
    # 权限在路由层按 section 校验；这里只负责数据口径。
    lang = normalize_lang(lang)
    start_dt, end_dt, start, end = parse_range(start_date, end_date, all_time=all_time)
    q = (q or "").strip().lower()
    operator = (operator or "").strip()
    if section not in CATALOG or report not in {entry["key"] for entry in CATALOG[section]}:
        raise ValueError("unknown_report")

    if section == "sales":
        return _collect_sales(session, report, mode, lang, start, end, start_dt, end_dt, q, page, page_size, operator)
    return _collect_cash(session, report, lang, start, end, start_dt, end_dt, q, page, page_size, operator)


def _collect_sales(
    session: Session,
    report: str,
    mode: str,
    lang: str,
    start,
    end,
    start_dt: datetime,
    end_dt: datetime,
    q: str,
    page: int,
    page_size: int,
    operator: str = "",
) -> dict[str, Any]:
    orders = _sales_orders(session, start_dt, end_dt, operator=operator)
    order_map = {order.id: order for order in orders if order.id is not None}
    items = _order_items(session, orders)
    refunds = _refunds(session, start_dt, end_dt)
    if operator:
        order_ids = {order.id for order in orders if order.id is not None}
        refunds = [refund for refund in refunds if refund.order_id in order_ids]
    total_revenue = sum(float(order.base_amount_usd or 0.0) for order in orders)
    total_cost = sum(_line_cost(item) for item in items)
    total_units = sum(_base_qty(item) for item in items)
    refund_total = sum(float(refund.refund_amount_usd or 0.0) for refund in refunds)
    margin = _margin(total_revenue, total_cost)
    cost_incomplete = _cost_incomplete(items, total_revenue, total_cost)

    base_kpis = [
        _kpi("revenue", lang, round(total_revenue, 2)),
        _kpi("orders", lang, len(orders), "int"),
        _kpi("units", lang, float(total_units), "qty"),
        _kpi("avg_ticket", lang, round(sum(float(o.total_usd or 0.0) for o in orders) / len(orders), 2) if orders else 0),
        _kpi("profit", lang, None if cost_incomplete else round(total_revenue - total_cost, 2)),
        _kpi("margin", lang, None if cost_incomplete else margin, "pct"),
    ]

    if report == "overview":
        products = _product_rows(items, session, q="", order_map=order_map, cost_incomplete=cost_incomplete)
        rows, total = [], 0
        return _response(
            "sales",
            report,
            "",
            lang,
            start.isoformat(),
            end.isoformat(),
            [],
            rows,
            total,
            {},
            base_kpis + [_kpi("refunds", lang, round(refund_total, 2)), _kpi("products", lang, len(products), "int")],
            top_products=[
                {
                    "id": row["key"],
                    "name": row["name"],
                    "code": row["code"],
                    "qty": row["units"],
                    "amount": row["revenue"],
                    "share": row["share"],
                }
                for row in products[:5]
            ],
            scope_note=ANALYSIS_SCOPE["sales"][lang],
            cost_incomplete=cost_incomplete,
        )

    if report == "products":
        effective_mode = "detallado" if mode == "detallado" else "resumido"
        rows = _product_rows(items, session, q=q, order_map=order_map, cost_incomplete=cost_incomplete)
        columns = _localized_columns(COLUMNS["sales"][f"products_{effective_mode}"], lang)
        total = len(rows)
        totals = _totals(rows, MONEY_KEYS[f"products_{effective_mode}"])
        if cost_incomplete and "profit" in totals:
            totals["profit"] = None
        kpis = [
            _kpi("products", lang, total, "int"),
            _kpi("units", lang, sum(row["units"] for row in rows), "int"),
            _kpi("revenue", lang, round(sum(row["revenue"] for row in rows), 2)),
            _kpi("profit", lang, None if cost_incomplete else round(sum(row["profit"] for row in rows), 2)),
            _kpi("margin", lang, None if cost_incomplete else _margin(sum(row["revenue"] for row in rows), sum(row["cost"] for row in rows)), "pct"),
        ]
        rows, _ = _paginate(rows, page, page_size, enabled=total > page_size)
        return _response(
            "sales", report, effective_mode, lang, start.isoformat(), end.isoformat(),
            columns, rows, total, totals, kpis, scope_note=ANALYSIS_SCOPE["sales"][lang],
            cost_incomplete=cost_incomplete,
        )

    if report == "daily":
        rows = _daily_rows(orders, items, refunds, order_map, cost_incomplete=cost_incomplete)
        columns = _localized_columns(COLUMNS["sales"]["daily"], lang)
        total = len(rows)
        totals = _totals(rows, MONEY_KEYS["daily"])
        if cost_incomplete:
            totals["profit"] = None
        return _response(
            "sales", report, "", lang, start.isoformat(), end.isoformat(),
            columns, rows, total, totals, base_kpis, scope_note=ANALYSIS_SCOPE["sales"][lang],
            cost_incomplete=cost_incomplete,
        )

    if report == "sellers":
        rows = _seller_rows(orders, items, cost_incomplete=cost_incomplete)
        columns = _localized_columns(COLUMNS["sales"]["sellers"], lang)
        total = len(rows)
        totals = _totals(rows, MONEY_KEYS["sellers"])
        if cost_incomplete:
            totals["profit"] = None
        # avg_ticket 不可相加：用整期订单重算加权值，避免 totals 变成各销售员平均值之和。
        totals["avg_ticket"] = (
            round(sum(float(order.total_usd or 0.0) for order in orders) / len(orders), 2)
            if orders else 0.0
        )
        rows, _ = _paginate(rows, page, page_size, enabled=total > page_size)
        return _response(
            "sales", report, "", lang, start.isoformat(), end.isoformat(),
            columns, rows, total, totals,
            base_kpis + [_kpi("sellers", lang, total, "int")],
            scope_note=ANALYSIS_SCOPE["sales"][lang],
            cost_incomplete=cost_incomplete,
        )

    if report == "payments":
        rows = _payment_rows(orders, refunds, session=session)
        columns = _localized_columns(COLUMNS["sales"]["payments"], lang)
        total = len(rows)
        totals = _totals(rows, MONEY_KEYS["payments"])
        return _response(
            "sales", report, "", lang, start.isoformat(), end.isoformat(),
            columns, rows, total, totals,
            [_kpi("collected", lang, round(totals.get("amount", 0), 2)), _kpi("payment_methods", lang, total, "int")],
            scope_note=ANALYSIS_SCOPE["sales"][lang],
        )

    if report == "items":
        rows = _item_rows(orders, items, q, cost_incomplete=cost_incomplete)
        columns = _localized_columns(COLUMNS["sales"]["items"], lang)
        total = len(rows)
        totals = _totals(rows, MONEY_KEYS["items"])
        if cost_incomplete:
            totals["profit"] = None
        units = sum(row["base_quantity"] for row in rows)
        revenue = round(sum(row["revenue"] for row in rows), 2)
        profit = None if cost_incomplete else round(sum(row["profit"] for row in rows), 2)
        rows, _ = _paginate(rows, page, page_size, enabled=total > page_size)
        return _response(
            "sales", report, "", lang, start.isoformat(), end.isoformat(),
            columns, rows, total, totals,
            [_kpi("lines", lang, total, "int"), _kpi("units", lang, units, "int"),
             _kpi("revenue", lang, revenue),
             _kpi("profit", lang, profit)],
            scope_note=ANALYSIS_SCOPE["sales"][lang],
            cost_incomplete=cost_incomplete,
        )

    if report == "refunds":
        rows = _refund_rows(refunds, session)
        columns = _localized_columns(COLUMNS["sales"]["refunds"], lang)
        total = len(rows)
        totals = _totals(rows, MONEY_KEYS["refunds"])
        rows, _ = _paginate(rows, page, page_size, enabled=total > page_size)
        return _response(
            "sales", report, "", lang, start.isoformat(), end.isoformat(),
            columns, rows, total, totals,
            [_kpi("refund_count", lang, total, "int"), _kpi("refunds", lang, round(totals.get("refund_amount_usd", 0), 2))],
            scope_note=ANALYSIS_SCOPE["sales"][lang],
        )

    # orders / sessions 仍由 report_center.collect_section 处理，这里只兜底。
    raise ValueError("unknown_report")


def _product_rows(
    items: list[OrderItem],
    session: Session,
    q: str = "",
    order_map: Optional[dict[int, Order]] = None,
    cost_incomplete: bool = False,
) -> list[dict]:
    product_map = _product_index(session)
    order_map = order_map or {}
    grouped: dict[str, dict[str, Any]] = {}
    for item in items:
        key = str(item.part_id) if item.part_id else f"{item.code or ''}|{item.name or ''}"
        product = product_map.get(item.part_id) if item.part_id else None
        order = order_map.get(item.order_id)
        bucket = grouped.setdefault(
            key,
            {
                "key": key,
                "code": item.code or "-",
                "name": (product.name if product else item.name) or "-",
                "category": (product.category if product else "") or "-",
                "brand": (product.brand if product else "") or "-",
                "units": Decimal("0"),
                "revenue": 0.0,
                "cost": 0.0,
                "orders": set(),
                "last_sale": None,
            },
        )
        bucket["units"] += _base_qty(item)
        bucket["revenue"] += _line_revenue(item)
        bucket["cost"] += _line_cost(item)
        bucket["orders"].add(item.order_id)
        if order and order.created_at:
            if bucket["last_sale"] is None or order.created_at > bucket["last_sale"]:
                bucket["last_sale"] = order.created_at

    total_revenue = sum(bucket["revenue"] for bucket in grouped.values())
    rows = []
    for bucket in sorted(grouped.values(), key=lambda row: row["revenue"], reverse=True):
        if not _row_filter([bucket["code"], bucket["name"], bucket["category"], bucket["brand"]], q):
            continue
        revenue = round(bucket["revenue"], 2)
        cost = round(bucket["cost"], 2)
        rows.append(
            {
                "id": bucket["key"],
                "key": bucket["key"],
                "code": bucket["code"],
                "name": bucket["name"],
                "category": bucket["category"],
                "brand": bucket["brand"],
                "units": bucket["units"],
                "orders": len(bucket["orders"]),
                "revenue": revenue,
                "cost": cost,
                "profit": None if cost_incomplete else round(revenue - cost, 2),
                "margin": None if cost_incomplete else _margin(revenue, cost),
                "share": round(revenue / total_revenue * 100, 2) if total_revenue else 0.0,
                "last_sale": bucket["last_sale"],
            }
        )
    for index, row in enumerate(rows, 1):
        row["rank"] = index
    return rows


def _daily_rows(
    orders: list[Order],
    items: list[OrderItem],
    refunds: list[OrderRefundRecord],
    order_map: dict[int, Order],
    cost_incomplete: bool = False,
) -> list[dict]:
    grouped: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"orders": 0, "units": 0, "revenue_net": 0.0, "tax": 0.0, "igtf": 0.0, "total": 0.0, "cost": 0.0, "refunds": 0.0}
    )
    order_day = {}
    for order in orders:
        day = (order.created_at or datetime.now()).date().isoformat()
        order_day[order.id] = day
        bucket = grouped[day]
        bucket["orders"] += 1
        bucket["revenue_net"] += float(order.base_amount_usd or 0.0)
        bucket["tax"] += float(order.tax_amount_usd or 0.0)
        bucket["igtf"] += float(order.igtf_amount_usd or 0.0)
        bucket["total"] += float(order.total_usd or 0.0)
    for item in items:
        day = order_day.get(item.order_id)
        if day:
            grouped[day]["units"] += _base_qty(item)
            grouped[day]["cost"] += _line_cost(item)
    for refund in refunds:
        day = (refund.created_at or datetime.now()).date().isoformat()
        grouped[day]["refunds"] += float(refund.refund_amount_usd or 0.0)

    rows = []
    for day in sorted(grouped.keys(), reverse=True):
        bucket = grouped[day]
        revenue = round(bucket["revenue_net"], 2)
        cost = round(bucket["cost"], 2)
        rows.append(
            {
                "id": day,
                "report_date": day,
                "orders": bucket["orders"],
                "units": bucket["units"],
                "revenue_net": revenue,
                "tax": round(bucket["tax"], 2),
                "igtf": round(bucket["igtf"], 2),
                "total": round(bucket["total"], 2),
                "cost": cost,
                "profit": None if cost_incomplete else round(revenue - cost, 2),
                "margin": None if cost_incomplete else _margin(revenue, cost),
                "refunds": round(bucket["refunds"], 2),
            }
        )
    return rows


def _seller_rows(
    orders: list[Order], items: list[OrderItem], *, cost_incomplete: bool = False
) -> list[dict]:
    grouped: dict[str, dict[str, Any]] = {}
    order_operator = {order.id: (order.operator or "—") for order in orders}
    for order in orders:
        bucket = grouped.setdefault(
            order_operator[order.id],
            {"operator": order_operator[order.id], "orders": 0, "units": Decimal("0"), "revenue": 0.0, "ticket": 0.0, "cost": 0.0},
        )
        bucket["orders"] += 1
        bucket["revenue"] += float(order.base_amount_usd or 0.0)
        bucket["ticket"] += float(order.total_usd or 0.0)
    for item in items:
        operator = order_operator.get(item.order_id)
        if operator in grouped:
            grouped[operator]["units"] += _base_qty(item)
            grouped[operator]["cost"] += _line_cost(item)

    total_revenue = sum(bucket["revenue"] for bucket in grouped.values())
    rows = []
    for index, bucket in enumerate(sorted(grouped.values(), key=lambda row: row["revenue"], reverse=True), 1):
        revenue = round(bucket["revenue"], 2)
        cost = round(bucket["cost"], 2)
        rows.append(
            {
                "id": bucket["operator"],
                "rank": index,
                "operator": bucket["operator"],
                "orders": bucket["orders"],
                "units": bucket["units"],
                "revenue": revenue,
                "avg_ticket": round(bucket["ticket"] / bucket["orders"], 2) if bucket["orders"] else 0.0,
                "profit": None if cost_incomplete else round(revenue - cost, 2),
                "margin": None if cost_incomplete else _margin(revenue, cost),
                "share": round(revenue / total_revenue * 100, 2) if total_revenue else 0.0,
            }
        )
    return rows


def _payment_rows(
    orders: list[Order],
    refunds: Optional[list[OrderRefundRecord]] = None,
    session: Optional[Session] = None,
) -> list[dict]:
    # 部分退款的订单仍是 COMPLETED、paid_amount_usd 也不改；已实际退给客户
    # 的 returned_paid_usd 必须从“已收”中扣掉（整单退款已不在 COMPLETED 里）。
    all_order_ids_in_window = {o.id for o in orders if o.id is not None}
    order_ids_in_window = {o.id for o in orders if o.id is not None and o.status == "COMPLETED"}
    refunded_paid: dict[int, float] = {}
    cross_day_refunds: list[OrderRefundRecord] = []
    for refund in refunds or []:
        if refund.order_id in order_ids_in_window:
            refunded_paid[refund.order_id] = refunded_paid.get(refund.order_id, 0.0) + float(
                refund.returned_paid_usd or 0.0
            )
        elif refund.order_id in all_order_ids_in_window:
            # 同日整单退款：原单已是 REFUNDED，下面按订单循环本来就跳过，
            # 不能再按退款扣一次（否则等于 0 − 退款）。
            continue
        elif float(refund.returned_paid_usd or 0.0) > 0:
            cross_day_refunds.append(refund)
    grouped: dict[str, dict[str, Any]] = {}
    for order in orders:
        # 只按实际收到的钱统计：整单退款不在 COMPLETED 里，UNPAID 的实收为 0。
        if order.status != "COMPLETED":
            continue
        collected = float(effective_collected_usd(order) or 0.0)
        collected = round(collected - refunded_paid.get(order.id, 0.0), 2)
        if collected <= 0:
            continue
        splits = None
        if order.payment_splits:
            try:
                parsed = json.loads(order.payment_splits)
                if isinstance(parsed, dict):
                    splits = parsed
            except (TypeError, ValueError):
                splits = None
        has_splits = bool(splits) and any(
            float(splits.get(key) or 0) > 0
            for key in ("cashUsd", "cashBs", "cardPos", "biopago", "pagoMovil", "zelle", "usdt")
        )
        if has_splits:
            rate = float(order.bcv_rate or 1.0) or 1.0
            channels = {
                "CASH_USD": float(splits.get("cashUsd") or 0),
                "CASH_BS": float(splits.get("cashBs") or 0) / rate,
                "CARD_POS": float(splits.get("cardPos") or 0) / rate,
                "BIOPAGO": float(splits.get("biopago") or 0) / rate,
                "PAGO_MOVIL": float(splits.get("pagoMovil") or 0) / rate,
                "ZELLE": float(splits.get("zelle") or 0),
                "USDT": float(splits.get("usdt") or 0),
            }
            split_total = sum(channels.values())
            # 部分收款/找零后 payment_splits 不一定整单等于 total；按实收占比缩放，
            # 否则仍会虚增实收。
            ratio = (collected / split_total) if split_total > 0 else 0.0
            for method, amount in channels.items():
                amount = amount * ratio
                if amount <= 0:
                    continue
                bucket = grouped.setdefault(method, {"method": method, "orders": 0, "amount": 0.0})
                bucket["orders"] += 1
                bucket["amount"] += amount
        else:
            method = (order.payment_method or "OTRO").upper()
            bucket = grouped.setdefault(method, {"method": method, "orders": 0, "amount": 0.0})
            bucket["orders"] += 1
            bucket["amount"] += collected

    # 跨日退款（原单不在当期 orders 里，可能是 COMPLETED 也可能是 REFUNDED）：
    # 直接从实际退款渠道（或原单渠道）扣减，不能因为原单已 REFUNDED 就跳过。
    for refund in cross_day_refunds:
        orig_order = session.get(Order, refund.order_id) if session is not None else None
        if orig_order is not None and orig_order.status in ("CANCELLED", "OPENING"):
            continue
        method = (getattr(refund, "refund_method", None) or (orig_order.payment_method if orig_order else "OTRO") or "OTRO").upper()
        bucket = grouped.setdefault(method, {"method": method, "orders": 0, "amount": 0.0})
        bucket["amount"] -= float(refund.returned_paid_usd or 0.0)

    total_amount = sum(bucket["amount"] for bucket in grouped.values())
    return [
        {
            "id": method,
            "method": method,
            "orders": bucket["orders"],
            "amount": round(bucket["amount"], 2),
            "share": round(bucket["amount"] / total_amount * 100, 2) if total_amount else 0.0,
        }
        for method, bucket in sorted(grouped.items(), key=lambda pair: pair[1]["amount"], reverse=True)
    ]


def _item_rows(
    orders: list[Order], items: list[OrderItem], q: str, *, cost_incomplete: bool = False
) -> list[dict]:
    order_map = {order.id: order for order in orders}
    rows = []
    for item in items:
        order = order_map.get(item.order_id)
        if not order:
            continue
        if not _row_filter([order.order_no, order.client_name, order.operator, item.code, item.name], q):
            continue
        revenue = round(_line_revenue(item), 2)
        cost = round(_line_cost(item), 2)
        rows.append(
            {
                "id": item.id,
                "order_no": order.order_no,
                "created_at": order.created_at,
                "client_name": order.client_name,
                "operator": order.operator,
                "status": order.status,
                "code": item.code,
                "name": item.name,
                "quantity": float(item.quantity or 0),
                "base_quantity": float(_base_qty(item)),
                "unit_code": item.unit_code or "—",
                "revenue": revenue,
                "cost": cost,
                "profit": None if cost_incomplete else round(revenue - cost, 2),
                "margin": None if cost_incomplete else _margin(revenue, cost),
            }
        )
    rows.sort(key=lambda row: row["created_at"] or datetime.min, reverse=True)
    return rows


def _refund_rows(refunds: list[OrderRefundRecord], session: Session) -> list[dict]:
    order_ids = [refund.order_id for refund in refunds if refund.order_id is not None]
    orders = (
        session.exec(select(Order).where(Order.id.in_(order_ids))).all()
        if order_ids
        else []
    )
    order_map = {order.id: order for order in orders}
    rows = []
    for refund in refunds:
        order = order_map.get(refund.order_id)
        rows.append(
            {
                "id": refund.id,
                "created_at": refund.created_at,
                "order_no": order.order_no if order else f"#{refund.order_id}",
                "client_name": order.client_name if order else "—",
                "refund_amount_usd": round(float(refund.refund_amount_usd or 0.0), 2),
                "returned_paid_usd": round(float(refund.returned_paid_usd or 0.0), 2),
                "reversed_debt_usd": round(float(refund.reversed_debt_usd or 0.0), 2),
                "created_by": refund.created_by,
            }
        )
    rows.sort(key=lambda row: row["created_at"] or datetime.min, reverse=True)
    return rows


def _collect_cash(
    session: Session,
    report: str,
    lang: str,
    start,
    end,
    start_dt: datetime,
    end_dt: datetime,
    q: str,
    page: int,
    page_size: int,
    operator: str = "",
) -> dict[str, Any]:
    cash_query = select(CashRegisterSession).where(
        CashRegisterSession.closed_at >= start.isoformat(),
        CashRegisterSession.closed_at < (end + timedelta(days=1)).isoformat(),
        CashRegisterSession.status == "CLOSED",
    )
    if operator:
        cash_query = cash_query.where(CashRegisterSession.operator == operator)
    sessions = session.exec(
        cash_query.order_by(CashRegisterSession.closed_at.desc())
    ).all()
    if report == "sessions":
        raise ValueError("unknown_report")

    if report == "daily":
        grouped = defaultdict(lambda: {"sessions": 0, "revenue": 0.0, "system_total": 0.0, "actual_total": 0.0, "difference": 0.0})
        for cash_session in sessions:
            day = (cash_session.closed_at or "")[:10]
            system, actual, difference = _cash_amounts(cash_session)
            bucket = grouped[day]
            bucket["sessions"] += 1
            bucket["revenue"] += float(cash_session.total_revenue_usd or 0.0)
            bucket["system_total"] += system
            bucket["actual_total"] += actual
            bucket["difference"] += difference
        rows = [
            {
                "id": day,
                "report_date": day,
                "sessions": bucket["sessions"],
                "revenue": round(bucket["revenue"], 2),
                "system_total": round(bucket["system_total"], 2),
                "actual_total": round(bucket["actual_total"], 2),
                "difference": round(bucket["difference"], 2),
            }
            for day, bucket in sorted(grouped.items(), reverse=True)
        ]
        key = "cash_daily"
        kpis = _cash_kpis(sessions, rows, lang)
    elif report == "by_cashier":
        grouped = defaultdict(lambda: {"sessions": 0, "revenue": 0.0, "system_total": 0.0, "actual_total": 0.0, "difference": 0.0})
        for cash_session in sessions:
            operator = cash_session.operator or "—"
            system, actual, difference = _cash_amounts(cash_session)
            bucket = grouped[operator]
            bucket["sessions"] += 1
            bucket["revenue"] += float(cash_session.total_revenue_usd or 0.0)
            bucket["system_total"] += system
            bucket["actual_total"] += actual
            bucket["difference"] += difference
        rows = [
            {
                "id": operator,
                "operator": operator,
                "sessions": bucket["sessions"],
                "revenue": round(bucket["revenue"], 2),
                "system_total": round(bucket["system_total"], 2),
                "actual_total": round(bucket["actual_total"], 2),
                "difference": round(bucket["difference"], 2),
            }
            for operator, bucket in sorted(grouped.items(), key=lambda pair: pair[1]["difference"])
        ]
        key = "cash_by_cashier"
        kpis = _cash_kpis(sessions, rows, lang, cashiers=len(rows))
    elif report == "audit":
        rows = []
        for cash_session in sessions:
            if q and not _row_filter([cash_session.operator, cash_session.notes], q):
                continue
            system, actual, difference = _cash_amounts(cash_session)
            rows.append(
                {
                    "id": cash_session.id,
                    "closed_at": cash_session.closed_at,
                    "operator": cash_session.operator,
                    "revenue": round(float(cash_session.total_revenue_usd or 0.0), 2),
                    "system_total": system,
                    "actual_total": actual,
                    "difference": difference,
                    "notes": cash_session.notes or "",
                }
            )
        key = "cash_audit"
        kpis = _cash_kpis(sessions, rows, lang)
    else:
        raise ValueError("unknown_report")

    total = len(rows)
    totals = _totals(rows, MONEY_KEYS[key])
    rows, _ = _paginate(rows, page, page_size, enabled=total > page_size)
    columns = _localized_columns(COLUMNS["cash"][report], lang)
    return _response(
        "cash", report, "", lang, start.isoformat(), end.isoformat(),
        columns, rows, total, totals, kpis,
    )


def _cash_amounts(cash_session: CashRegisterSession) -> tuple[float, float, float]:
    rate = float(cash_session.bcv_rate_snapshot or 0.0) or 1.0
    system = (
        float(cash_session.system_cash_usd or 0.0)
        + float(cash_session.system_zelle or 0.0)
        + float(cash_session.system_usdt or 0.0)
        + (float(cash_session.system_pago_movil or 0.0) + float(cash_session.system_transfer_bs or 0.0)
           + float(cash_session.system_card_pos or 0.0) + float(cash_session.system_biopago or 0.0)
           + float(cash_session.system_cash_bs or 0.0)) / rate
    )
    actual = (
        float(cash_session.actual_cash_usd or 0.0)
        + float(cash_session.actual_zelle or 0.0)
        + float(cash_session.actual_usdt or 0.0)
        + (float(cash_session.actual_pago_movil or 0.0) + float(cash_session.actual_transfer_bs or 0.0)
           + float(cash_session.actual_card_pos or 0.0) + float(cash_session.actual_biopago or 0.0)
           + float(cash_session.actual_cash_bs or 0.0)) / rate
    )
    return round(system, 2), round(actual, 2), round(actual - system, 2)


def _cash_kpis(sessions: list[CashRegisterSession], rows: list[dict], lang: str, cashiers: int = 0) -> list[dict]:
    system = sum(_cash_amounts(cash_session)[0] for cash_session in sessions)
    actual = sum(_cash_amounts(cash_session)[1] for cash_session in sessions)
    difference = actual - system
    kpis = [
        _kpi("sessions", lang, len(sessions), "int"),
        _kpi("revenue", lang, round(sum(float(cash_session.total_revenue_usd or 0) for cash_session in sessions), 2)),
        _kpi("difference", lang, round(difference, 2)),
        _kpi("abs_difference", lang, round(sum(abs(_cash_amounts(cash_session)[2]) for cash_session in sessions), 2)),
    ]
    if cashiers:
        kpis.append(_kpi("cashiers", lang, cashiers, "int"))
    return kpis


def _totals(rows: list[dict], keys: tuple[str, ...]) -> dict[str, float]:
    return {
        key: round(sum(float(row.get(key) or 0.0) for row in rows), 2)
        for key in keys
    }


def _localized_columns(columns: list[dict], lang: str) -> list[dict]:
    localized = []
    for col in columns:
        mapping = {
            "payment": PAYMENT_METHOD,
            "order_status": ORDER_STATUS,
        }.get(col["kind"])
        item = {**col, "label": col["label"][lang]}
        if mapping:
            item["value_labels"] = {key: value[lang] for key, value in mapping.items()}
        localized.append(item)
    return localized


# 报告标题供 API/导出复用
TITLES_BY_REPORT: dict[str, dict[str, str]] = {}
for section, reports in CATALOG.items():
    for report in reports:
        TITLES_BY_REPORT[report["key"]] = report["title"]
