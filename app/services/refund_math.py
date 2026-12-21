"""退款金额拆成不含税销售额、IVA、IGTF 三部分。

订单退款记录只保存总额，报表要回答“退了多少货、退了多少税”，
因此统一在这里按退款明细还原，避免各报表各自拍脑袋。
"""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable

from sqlmodel import Session, select

from app.models import Order, OrderItem, OrderRefundLine, OrderRefundRecord


def _dec(value) -> Decimal:
    return Decimal(str(value or 0))


def item_base_usd(item: OrderItem) -> Decimal:
    """订单行不含税小计（统一回退规则，兼容三种历史写法）。

    - 正常新单：base_subtotal_usd > 0（即使 tax=0）→ 直接用 base；
    - 税基为 0 但全额是税（如 0 base + 16 IVA）：base=0、tax>0 → 必须保留 0；
    - 早期订单行没有写 base/tax 两列（默认都是 0）：才回退 subtotal_usd。
    直接用 `base or subtotal` 会把合法 0 税基错当缺失；直接用
    `base if base is not None else subtotal` 又因为模型非空默认 0 导致
    历史行永远回退不了。这里同时看 tax 字段区分后两种。
    """
    base = item.base_subtotal_usd
    tax = getattr(item, "tax_subtotal_usd", None)
    if base is not None and (float(base or 0) != 0 or float(tax or 0) != 0):
        return _dec(max(0.0, float(base or 0)))
    return _dec(max(0.0, float(item.subtotal_usd or 0)))


def refund_breakdown(
    session: Session,
    refunds: Iterable[OrderRefundRecord],
) -> dict[str, Decimal]:
    """返回退款总额在 base / tax / igtf 上的拆分。

    与 compute_profit_summary 原有算法保持一致：
    1. 先按订单商品总额占比扣 IGTF（IGTF 只对现金美元计征，按整单摊）；
    2. 剩余金额再按 base / tax 比例拆分。
    """
    result = {
        "base": Decimal("0.00"),
        "tax": Decimal("0.00"),
        "igtf": Decimal("0.00"),
        "total": Decimal("0.00"),
    }
    refunds = list(refunds)
    if not refunds:
        return result

    refund_ids = [record.id for record in refunds]
    lines = session.exec(
        select(OrderRefundLine).where(OrderRefundLine.refund_id.in_(refund_ids))
    ).all()
    by_refund: dict[int, list[OrderRefundLine]] = {}
    for line in lines:
        by_refund.setdefault(line.refund_id, []).append(line)

    item_ids = [line.order_item_id for line in lines]
    items = {
        item.id: item
        for item in session.exec(
            select(OrderItem).where(OrderItem.id.in_(item_ids))
        ).all()
    } if item_ids else {}
    order_ids = {item.order_id for item in items.values()}
    orders = {
        order.id: order
        for order in session.exec(select(Order).where(Order.id.in_(order_ids))).all()
    } if order_ids else {}

    def _item_base_dec(item: OrderItem) -> Decimal:
        return item_base_usd(item)

    # IGTF 要按“整单商品总额”摊，不能只按被退的那几行摊；
    # 否则退一半货会把整单 IGTF 全退掉。
    all_order_items = session.exec(
        select(OrderItem).where(OrderItem.order_id.in_(order_ids))
    ).all() if order_ids else []
    goods_by_order: dict[int, Decimal] = {}
    for item in all_order_items:
        goods_by_order[item.order_id] = goods_by_order.get(item.order_id, Decimal("0.00")) + (
            _item_base_dec(item) + _dec(max(0.0, float(item.tax_subtotal_usd or 0)))
        )

    for record in refunds:
        result["total"] += _dec(record.refund_amount_usd)
        record_lines = by_refund.get(record.id, [])
        if not record_lines:
            # 历史退款没有明细：无法拆税，按不含税销售额处理，至少不虚增。
            result["base"] += _dec(record.refund_amount_usd)
            continue
        for line in record_lines:
            item = items.get(line.order_item_id)
            if item is None:
                # 明细行丢失时保留总额，避免退款从 cierre 里消失。
                result["base"] += _dec(line.amount_usd)
                continue
            amount = _dec(line.amount_usd)
            line_goods = _item_base_dec(item) + _dec(max(0.0, float(item.tax_subtotal_usd or 0)))
            # 同一行只退部分数量时，IGTF 也只能按退款数量占比退，
            # 不能把整行 IGTF 一次性退掉。
            item_qty = _dec(getattr(item, "quantity", 0))
            line_qty = _dec(getattr(line, "quantity", 0))
            if item_qty > 0:
                line_goods = line_goods * min(Decimal("1"), max(Decimal("0"), line_qty / item_qty))
            total_goods = goods_by_order.get(item.order_id, Decimal("0.00"))
            igtf_total = _dec(orders.get(item.order_id).igtf_amount_usd if orders.get(item.order_id) else 0)
            igtf_share = (
                igtf_total * (line_goods / total_goods)
                if total_goods > 0
                else Decimal("0.00")
            )
            rest = amount - igtf_share
            base = _item_base_dec(item)
            tax = _dec(max(0.0, float(item.tax_subtotal_usd or 0)))
            denom = base + tax
            base_share = rest * (base / denom) if denom > 0 else rest
            result["base"] += base_share
            result["tax"] += rest - base_share
            result["igtf"] += igtf_share

    for key in result:
        result[key] = result[key].quantize(Decimal("0.01"))
    return result
