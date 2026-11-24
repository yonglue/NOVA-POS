"""统一商品成本加成口径：Markup = (售价 - 成本) / 成本。

成本 <= 0 视为“成本未录入”，返回 None；避免默认 0 被当成无限大加成。
"""

from typing import Optional


def markup_pct(price: float, cost: float) -> Optional[float]:
    p = float(price or 0)
    c = float(cost or 0)
    if p <= 0 or c <= 0:
        return None
    return round((p - c) / c * 100, 2)


def gross_profit_usd(price: float, cost: float) -> Optional[float]:
    """单件毛利金额；成本或售价未录入时返回 None，避免把缺成本算成全额利润。"""
    p = float(price or 0)
    c = float(cost or 0)
    if p <= 0 or c <= 0:
        return None
    return round(p - c, 2)
