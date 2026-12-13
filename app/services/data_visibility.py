"""敏感数据可见性：按 Actor 裁剪成本、进货价与利润字段。

原则：
* 页面权限决定“能否进入”，data:cost_view / data:profit_view 决定“能看见什么”。
* 裁剪发生在响应序列化层，不能依赖前端隐藏。
* 未授权字段直接移除，不以 0 / null 伪装。
"""

from __future__ import annotations

import json
from typing import Any, Mapping

from app.deps import Actor, can_view_cost, can_view_profit, can_view_supplier_debt, has_permission
from app.services.margin import markup_pct, gross_profit_usd

COST_KEYS = {
    "cost_price",
    "cost_price_usd",
    "estimated_cost",
    "total_cost_usd",
    "daily_cost_usd",
    "total_inventory_usd",
    "total_inventory_bs",
    "totalAssetUSD",
    "totalAssetBs",
    "received_amount_usd",
    "paid_amount_usd",
    "payable_amount_usd",
}

PROFIT_KEYS = {
    "todayProfitUSD",
    "gross_profit_usd",
    "net_profit_usd",
    "profit_margin",
    "profit_usd",
    "profit_margin_pct",
    "prev_profit_usd",
    "profit_delta_pct",
    "daily_gross_profit_usd",
}

# 营业额/客单价/应收金额：只给 financial:view。没有权限时连“卖了多少钱”
# 都不下发，但保留 order_count 这类业务量，避免把 0 当成真实营业额。
SALES_KEYS = {
    "todaySalesUSD",
    "todayNetSalesUSD",
    "todayCollectedUSD",
    "todayAvgTicketUSD",
    "total_sales_usd",
    "total_sales_bs",
    "totalSalesUSD",
    "totalSalesBs",
    "totalNetSalesUSD",
    "totalTaxUSD",
    "totalIgtfUSD",
    "totalCollectedUSD",
    "totalRetailUSD",
    "sales_usd",
    "sales_bs",
    "net_sales_usd",
    "net_sales_bs",
    "collected_usd",
    "collected_bs",
    "avg_ticket_usd",
    "prev_sales_usd",
    "prev_net_sales_usd",
    "prev_collected_usd",
    "prev_avg_ticket_usd",
    "sales_delta_pct",
    "net_sales_delta_pct",
    "collected_delta_pct",
    "avg_ticket_delta_pct",
    "amount",
}

PO_COST_KEYS = {
    "base_amount_usd",
    "iva_amount_usd",
    "igtf_amount_usd",
    "total_amount_usd",
    "received_amount_usd",
    "paid_amount_usd",
    "payable_amount_usd",
}

PO_ITEM_COST_KEYS = {
    "unit_price",
    "cost_price",
    "baseline_cost",
    "subtotal",
    "total",
    "amount",
    "total_amount",
}


def can_read_cost(actor: Actor) -> bool:
    return can_view_cost(actor)


def can_read_profit(actor: Actor) -> bool:
    return can_view_profit(actor)


def strip_cost(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in payload.items() if key not in COST_KEYS}


def strip_profit(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in payload.items() if key not in PROFIT_KEYS}


def strip_sales(payload: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in payload.items() if key not in SALES_KEYS}


# 利润接口里同时含成本聚合时，按两个权限分别裁剪。
def sanitize_financial_payload(payload: Mapping[str, Any], actor: Actor) -> dict[str, Any]:
    result = dict(payload)
    if not can_read_profit(actor):
        result = strip_profit(result)
    if not can_read_cost(actor):
        result = strip_cost(result)
    return result


def serialize_product(
    product: Any,
    actor: Actor,
    unit_allows_decimal: Mapping[str, bool] | None = None,
) -> dict[str, Any]:
    """商品基础字段 + 仅在授权时保留 cost_price。

    只有利润权限、没有成本权限时，服务端计算单件毛利与成本加成后返回，
    避免为了显示利润而把 cost_price 下发。
    """
    payload = product.model_dump()
    # 通用命名：code 与历史字段 oem 同值并存，外部集成可只依赖 code。
    payload["code"] = payload.get("oem")
    # 让前端按 Unit.allows_decimal 决定输入步进/格式，而不是硬编码 Litro/Metro。
    base_unit = str(getattr(product, "base_unit", "") or "").strip().casefold()
    payload["base_unit_allows_decimal"] = bool(
        (unit_allows_decimal or {}).get(base_unit, False)
    )
    if can_read_profit(actor):
        price = float(getattr(product, "price", 0) or 0)
        cost = float(getattr(product, "cost_price", 0) or 0)
        payload["profit_usd"] = gross_profit_usd(price, cost)
        # 兼容旧字段名，实际口径为成本加成 Markup。
        payload["profit_margin_pct"] = markup_pct(price, cost)
    if not can_read_cost(actor):
        payload.pop("cost_price", None)
    return payload


def serialize_products(
    products: list[Any],
    actor: Actor,
    unit_allows_decimal: Mapping[str, bool] | None = None,
) -> list[dict[str, Any]]:
    return [
        serialize_product(product, actor, unit_allows_decimal)
        for product in products
    ]


def _sanitize_po_items(raw: str | None, actor: Actor) -> str | None:
    if raw is None:
        return None
    try:
        items = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return "[]" if not raw else raw
    if not isinstance(items, list):
        return "[]"
    if can_read_cost(actor):
        return json.dumps(items, ensure_ascii=False)
    cleaned = []
    for item in items:
        if not isinstance(item, Mapping):
            continue
        cleaned.append(
            {key: value for key, value in item.items() if key not in PO_ITEM_COST_KEYS}
        )
    return json.dumps(cleaned, ensure_ascii=False)


def serialize_purchase_order(po: Any, actor: Actor) -> dict[str, Any]:
    """采购单：无成本权限时移除金额与单价，但保留数量、状态与收货进度。"""
    payload = po.model_dump()
    payload.pop("supplier", None)
    try:
        items = json.loads(po.items_json or "[]")
    except (TypeError, ValueError):
        items = []
    payload["items_count"] = len(items) if isinstance(items, list) else 0
    payload["items_json"] = _sanitize_po_items(po.items_json, actor)
    payload["received_items_json"] = _sanitize_po_items(po.received_items_json, actor)
    if not can_read_cost(actor):
        for key in PO_COST_KEYS:
            payload.pop(key, None)
    return payload


def serialize_purchase_orders(orders: list[Any], actor: Actor) -> list[dict[str, Any]]:
    return [serialize_purchase_order(po, actor) for po in orders]


def serialize_procurement_suggestion(item: Mapping[str, Any], actor: Actor) -> dict[str, Any]:
    result = dict(item)
    if not can_read_cost(actor):
        result.pop("cost_price", None)
        result.pop("estimated_cost", None)
    return result


def serialize_procurement_suggestions(
    items: list[Mapping[str, Any]], actor: Actor
) -> list[dict[str, Any]]:
    return [serialize_procurement_suggestion(item, actor) for item in items]


# ── 报表中心：列 / 行 / 汇总卡片 / KPI 统一裁剪 ───────────────────────────
_COST_FIELDS = {
    "cost",
    "cost_price",
    "cost_value",
    "cost_usd",
    "cost_price_usd",
    "inventory_cost",
    "total_cost_usd",
    "daily_cost_usd",
    "estimated_cost",
    "baseline_cost",
    "unit_cost",
    "purchase_total",
    "purchase_payable",
}
_PROFIT_FIELDS = {
    "profit",
    "profit_usd",
    "gross_profit",
    "gross_profit_usd",
    "net_profit",
    "net_profit_usd",
    "profit_margin",
    "profit_margin_pct",
    "margin",
    "gross_margin",
    "todayProfitUSD",
    "prev_profit_usd",
    "profit_delta_pct",
}
_PURCHASE_AMOUNT_FIELDS = {
    "total_amount_usd",
    "received_amount_usd",
    "paid_amount_usd",
    "payable_amount_usd",
}


def can_view_client_pii(actor: Actor) -> bool:
    """客户电话/地址/RIF 等 PII；clients:manage 通过权限蕴含视为有权限。"""
    return has_permission(actor, "clients:pii")


def _hidden_report_fields(actor: Actor, section: str) -> set[str]:
    hidden: set[str] = set()
    if not can_read_profit(actor):
        hidden |= _PROFIT_FIELDS
    if not can_read_cost(actor):
        hidden |= _COST_FIELDS
        if section in ("purchases", "summary"):
            hidden |= _PURCHASE_AMOUNT_FIELDS
    if section == "clients" and not can_view_client_pii(actor):
        hidden |= {"phone"}
    if section == "suppliers" and not can_view_supplier_debt(actor):
        hidden |= {"debt_usd", "credit_limit", "over_limit", "payment_terms"}
    return hidden


def _strip_mapping(row: dict, hidden: set[str]) -> None:
    for key in list(row.keys()):
        if key in hidden:
            row.pop(key, None)


def sanitize_report_payload(
    payload: dict, actor: Actor, section: str
) -> dict:
    """裁剪报表中心的列定义、数据行、合计、汇总卡片和 KPI。"""
    hidden = _hidden_report_fields(actor, section)
    if not hidden:
        return payload

    for key in ("columns", "kpis"):
        items = payload.get(key)
        if isinstance(items, list):
            payload[key] = [
                item
                for item in items
                if not (isinstance(item, dict) and item.get("key") in hidden)
            ]

    for key in ("rows", "totals", "summary"):
        value = payload.get(key)
        if isinstance(value, list):
            for row in value:
                if isinstance(row, dict):
                    _strip_mapping(row, hidden)
        elif isinstance(value, dict):
            _strip_mapping(value, hidden)

    for row in payload.get("top_products") or []:
        if isinstance(row, dict):
            _strip_mapping(row, hidden)
    return payload
