"""采购收货解析和金额计算纯规则。"""

from decimal import Decimal, ROUND_HALF_UP
import json
from typing import Dict, List, Tuple

from fastapi import HTTPException

from app.i18n import t
from app.services.code_normalize import normalize_brand, normalize_product_code


def parse_po_items(items_json: str) -> Tuple[List[Dict], Decimal]:
    """解析采购明细并返回归一化行与分为单位的总金额。"""
    try:
        items_data = json.loads(items_json) if items_json else []
    except Exception as exc:
        raise HTTPException(status_code=500, detail=t("PO_PARSE_FAILED", error=str(exc)))

    parsed_items = []
    total_order_amount_cents = 0

    for item_dict in items_data:
        code = normalize_product_code(item_dict.get("code"))
        name = (item_dict.get("name") or "").strip() or code
        if not code:
            raise HTTPException(status_code=400, detail=t("PO_MISSING_CODE"))

        try:
            quantity = Decimal(str(item_dict.get("quantity")))
            unit_price = Decimal(str(item_dict.get("unit_price")))
        except (ArithmeticError, TypeError, ValueError):
            raise HTTPException(status_code=400, detail=t("PO_INVALID_NUMBER", code=code))

        if quantity <= 0:
            raise HTTPException(status_code=400, detail=t("PO_QTY_POSITIVE_INT", code=code))
        if unit_price <= 0:
            raise HTTPException(status_code=400, detail=t("PO_PRICE_POSITIVE", code=code))

        quantity = quantity.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        line_total = (unit_price * quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_order_amount_cents += int(line_total * 100)

        parsed_items.append(
            {
                "code": code,
                "name": name,
                "brand": normalize_brand(item_dict.get("brand")),
                "quantity": quantity,
                "unit_price": float(unit_price),
                "line_total": float(line_total),
            }
        )

    total_order_amount = Decimal(total_order_amount_cents) / Decimal("100")
    return parsed_items, total_order_amount
