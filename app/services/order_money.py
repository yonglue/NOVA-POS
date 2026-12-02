"""订单“已收”统一口径：实收优先，老 PAID 单回退应收总额。"""

from sqlalchemy import case, func

from app.models import Order


def order_collected_expr():
    """SQL 聚合用：已收金额表达式。

    - paid_amount_usd > 0：按订单实际已付；
    - paid_at_sale_usd > 0：兼容只记录了当场实收的老单；
    - payment_status = PAID 且两者都为 0：兼容迁移前的老单，按应收总额。
    """
    paid = func.coalesce(Order.paid_amount_usd, 0.0)
    paid_at_sale = func.coalesce(Order.paid_at_sale_usd, 0.0)
    return case(
        (paid > 0, paid),
        (paid_at_sale > 0, paid_at_sale),
        (func.upper(func.coalesce(Order.payment_status, "")) == "PAID", Order.total_usd),
        else_=0.0,
    )


def effective_collected_usd(order) -> float:
    """Python 侧同一口径，避免逐单聚合时与 SQL 结果不一致。"""
    paid = float(getattr(order, "paid_amount_usd", 0) or 0)
    if paid > 0:
        return paid
    paid_at_sale = float(getattr(order, "paid_at_sale_usd", 0) or 0)
    if paid_at_sale > 0:
        return paid_at_sale
    if (getattr(order, "payment_status", "") or "").upper() == "PAID":
        return float(getattr(order, "total_usd", 0) or 0)
    return 0.0
