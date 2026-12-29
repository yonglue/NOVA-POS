"""经营看板与财务：全部口径统一从 orders / order_items 聚合。

财务契约（务必遵守）：
  * 净营收 = Σ Order.base_amount_usd        （不含任何税）
  * 销项税 = Σ Order.tax_amount_usd
  * IGTF    = Σ Order.igtf_amount_usd         （代收代缴，不是收入）
  * 实收    = Σ Order.total_usd
  * 销货成本 = Σ OrderItem.cost_price_usd × quantity（POS 卖出时的快照）
  * 退货：整单退款置 REFUNDED，直接从营收中剔除；部分退款订单仍是
    COMPLETED，必须按退款明细冲减 base / IVA / IGTF，否则净销售额虚高。
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from app.i18n import t
from sqlmodel import Session, select
from sqlalchemy import case as sa_case, func

from app.database import get_session
from app.services.payroll_dedupe import legacy_expense_covered, posted_cost_ranges
from app.deps import (
    Actor,
    RequirePermission,
    RequireAnyPermission,
    get_current_actor,
    has_permission,
)
from app.models import (
    Product,
    Client,
    Expense,
    Order,
    OrderItem,
    ClientPaymentRecord,
    OrderRefundRecord,
    OrderRefundLine,
    PayrollCost,
    _VENEZUELA_TZ,
)
from app.services.data_visibility import sanitize_financial_payload, strip_sales
from app.services.margin import markup_pct
from app.services.fx import get_effective_rate
from app.services.profit_summary import compute_profit_summary
from app.services.refund_math import item_base_usd, refund_breakdown
from app.services.order_money import effective_collected_usd, order_collected_expr
from app.services.shift_summary import compute_period_summary
from app.services.receivables import overdue_summary
from app.services.report_filters import LOW_STOCK_THRESHOLD

router = APIRouter(tags=["看板与财务"])

_COMPLETED = "COMPLETED"


def _range_for_date(target_date: str) -> tuple[datetime, datetime]:
    try:
        start = datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return start, start + timedelta(days=1)


def _active_sales_filter():
    has_refund_record = select(OrderRefundRecord.id).where(
        OrderRefundRecord.order_id == Order.id
    ).exists()
    return (
        (Order.status == _COMPLETED)
        | ((Order.status == "REFUNDED") & has_refund_record)
    )


def _order_totals(
    session: Session,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> tuple[float, float, float, float, int]:
    """返回 (净营收, 销项税, IGTF, 实收, 订单数)。

    计入 COMPLETED 以及存在退款记录的 REFUNDED 订单，并按退款发生时间
    冲减全部退款记录，确保同日整单退款不双扣、跨日整单退款不回溯改写历史。
    """
    stmt = select(
        func.coalesce(func.sum(Order.base_amount_usd), 0.0),
        func.coalesce(func.sum(Order.tax_amount_usd), 0.0),
        func.coalesce(func.sum(Order.igtf_amount_usd), 0.0),
        func.coalesce(func.sum(Order.total_usd), 0.0),
        func.coalesce(func.sum(sa_case((Order.status == _COMPLETED, 1), else_=0)), 0),
    ).where(_active_sales_filter())
    if start is not None:
        stmt = stmt.where(Order.created_at >= start)
    if end is not None:
        stmt = stmt.where(Order.created_at < end)

    base, tax, igtf, total, count = session.execute(stmt).one()

    refund_stmt = select(OrderRefundRecord)
    if start is not None:
        refund_stmt = refund_stmt.where(OrderRefundRecord.created_at >= start)
    if end is not None:
        refund_stmt = refund_stmt.where(OrderRefundRecord.created_at < end)
    refunds = session.exec(refund_stmt).all()
    if refunds:
        refund = refund_breakdown(session, refunds)
        base = float(base) - float(refund["base"])
        tax = float(tax) - float(refund["tax"])
        igtf = float(igtf) - float(refund["igtf"])
        total = float(total) - float(refund["total"])

    return round(float(base), 2), round(float(tax), 2), round(float(igtf), 2), round(float(total), 2), int(count)


def _order_collected_total(session: Session) -> float:
    """已完成及已记退款记录订单的实际已收合计；扣掉已退现金。"""
    collected = float(
        session.exec(
            select(func.coalesce(func.sum(order_collected_expr()), 0.0))
            .where(_active_sales_filter())
        ).one()
        or 0.0
    )
    refunded = float(
        session.exec(
            select(func.coalesce(func.sum(OrderRefundRecord.returned_paid_usd), 0.0))
        ).one()
        or 0.0
    )
    return round(collected - refunded, 2)


def _missing_cost_count(
    session: Session,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> int:
    """统计缺少成本快照的已完成销售行；用于提示汇总毛利不可信。"""
    stmt = (
        select(func.count(OrderItem.id))
        .join(Order, Order.id == OrderItem.order_id)
        .where(
            Order.status == _COMPLETED,
            OrderItem.quantity > 0,
            func.coalesce(OrderItem.cost_price_usd, 0.0) <= 0,
        )
    )
    if start is not None:
        stmt = stmt.where(Order.created_at >= start)
    if end is not None:
        stmt = stmt.where(Order.created_at < end)
    return int(session.execute(stmt).scalar_one() or 0)


def _sales_cost(
    session: Session,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> float:
    """销货成本：直接读 POS 卖出时写入的成本快照，不再用 70% 估算。

    计入 COMPLETED 与有退款记录的 REFUNDED 订单，并按退款发生时间冲减成本。
    """
    stmt = (
        select(func.coalesce(func.sum(OrderItem.cost_price_usd * OrderItem.quantity), 0.0))
        .join(Order, Order.id == OrderItem.order_id)
        .where(_active_sales_filter())
    )
    if start is not None:
        stmt = stmt.where(Order.created_at >= start)
    if end is not None:
        stmt = stmt.where(Order.created_at < end)
    cost = float(session.execute(stmt).scalar_one() or 0.0)

    refund_stmt = (
        select(OrderItem.cost_price_usd, OrderRefundLine.quantity)
        .join(OrderItem, OrderItem.id == OrderRefundLine.order_item_id)
        .join(OrderRefundRecord, OrderRefundRecord.id == OrderRefundLine.refund_id)
    )
    if start is not None:
        refund_stmt = refund_stmt.where(OrderRefundRecord.created_at >= start)
    if end is not None:
        refund_stmt = refund_stmt.where(OrderRefundRecord.created_at < end)
    for unit_cost, quantity in session.execute(refund_stmt).all():
        cost -= float(unit_cost or 0.0) * float(quantity or 0.0)
    # 与 _order_totals 一样按退款发生日净额化，跨日退款日可为负成本，
    # 不能用 max(0) 吞掉冲减。
    return round(cost, 2)


@router.get("/api/dashboard/stats")
def get_dashboard_stats(
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    bcv = float(get_effective_rate(session=session).rate)

    # 🌟 新增：获取今日的起止时间
    from datetime import datetime, timedelta
    # Order.created_at 用 _VENEZUELA_TZ 存储；「今天」必须按同一时区算零点，
    # 否则部署在 UTC-4 以外的服务器上，报表会错 4 小时。
    today_start = datetime.now(_VENEZUELA_TZ).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None
    )
    today_end = today_start + timedelta(days=1)

    # 1. 库存资产（归档商品不计入，否则删除后 Resumen 里价值还在）
    active_only = Product.is_active == True  # noqa: E712
    inventory_cost, inventory_retail = session.execute(
        select(
            func.coalesce(func.sum(Product.stock * Product.cost_price), 0.0),
            func.coalesce(func.sum(Product.stock * Product.price), 0.0),
        ).where(active_only)
    ).one()

    sku_count = session.execute(
        select(func.count(Product.id)).where(active_only)
    ).scalar_one()
    # 低库存 = 有库存且 <= max(min_stock, 5)；售罄（stock <= 0）单独归类，不重复计入。
    low_stock_count = session.execute(
        select(func.count(Product.id)).where(
            Product.stock > 0,
            Product.stock <= sa_case(
                (Product.min_stock > LOW_STOCK_THRESHOLD, Product.min_stock),
                else_=LOW_STOCK_THRESHOLD,
            ),
            active_only,
        )
    ).scalar_one()

    # 2. 全局订单统计
    base, tax, igtf, _total, order_count = _order_totals(session)

    total_collected = _order_collected_total(session)

    # 3. 🌟 今日业绩统计
    today_orders = session.exec(
        select(Order).where(
            Order.created_at >= today_start,
            Order.created_at < today_end,
            _active_sales_filter(),
        )
    ).all()

    today_sales_gross = sum(float(o.total_usd or 0.0) for o in today_orders)
    today_collected = sum(effective_collected_usd(o) for o in today_orders)
    today_sales = sum(float(o.base_amount_usd or 0.0) for o in today_orders)
    today_order_count = sum(1 for o in today_orders if o.status == _COMPLETED)
    today_profit = 0.0
    today_cost = 0.0
    today_cost_missing = _missing_cost_count(session, today_start, today_end)

    # 今日净销售按“销售 − 当日退货（不含税）”口径，与班次汇总一致。
    today_refunds = session.exec(
        select(OrderRefundRecord).where(
            OrderRefundRecord.created_at >= today_start,
            OrderRefundRecord.created_at < today_end,
        )
    ).all()
    today_refund_base = 0.0
    today_refund_cost = 0.0
    if today_refunds:
        today_refund_base = float(refund_breakdown(session, today_refunds)["base"])
        today_sales -= today_refund_base
        today_collected -= sum(float(r.returned_paid_usd or 0) for r in today_refunds)
        refund_ids = [r.id for r in today_refunds]
        refund_cost_rows = session.execute(
            select(OrderItem.cost_price_usd, OrderRefundLine.quantity)
            .join(OrderItem, OrderItem.id == OrderRefundLine.order_item_id)
            .where(OrderRefundLine.refund_id.in_(refund_ids))
        ).all()
        today_refund_cost = sum(
            float(uc or 0.0) * float(q or 0.0) for uc, q in refund_cost_rows
        )

    # 计算今日利润 (收入 - 成本)
    # 同日整单退款的订单状态是 REFUNDED、不计入 today_order_count，
    # 但它的成本必须先加回再被退款成本冲减；否则退款只扣了收入没扣成本，
    # 今日利润会残留一笔虚假亏损。
    if today_orders:
        order_ids = [o.id for o in today_orders]
        items = session.exec(select(OrderItem).where(OrderItem.order_id.in_(order_ids))).all()
        for item in items:
            # 折扣已经落在 subtotal_usd（折后净额）；不能再用 price×qty 重复计算。
            # 但 subtotal_usd 是含税行总额，利润口径必须和 todayNetSalesUSD
            # 一样用不含税的 base_subtotal_usd（老数据无该字段才回退 subtotal）。
            item_cost = float(item.cost_price_usd or 0.0) * float(item.quantity or 0)
            item_base = item_base_usd(item)
            today_cost += item_cost
            today_profit += float(item_base) - item_cost

    if today_refunds:
        today_cost = max(0.0, today_cost - today_refund_cost)
        today_profit -= (today_refund_base - today_refund_cost)

    today_cost_incomplete = today_cost_missing > 0 or (
        today_sales > 0 and today_cost <= 0
    )

    today_avg_ticket = today_sales / today_order_count if today_order_count > 0 else 0.0

    payload = {
        # 🌟 今日指标
        "todaySalesUSD": round(today_sales_gross, 2),
        "todayNetSalesUSD": round(today_sales, 2),
        "todayCollectedUSD": round(today_collected, 2),
        "todayProfitUSD": None if today_cost_incomplete else round(today_profit, 2),
        "today_cost_incomplete": today_cost_incomplete,
        "today_cost_missing_count": today_cost_missing,
        "todayOrderCount": today_order_count,
        "todayAvgTicketUSD": round(today_avg_ticket, 2),
        "totalAssetUSD": round(float(inventory_cost), 2),
        "total_inventory_usd": round(float(inventory_cost), 2),
        "total_inventory_bs": round(float(inventory_cost) * bcv, 2),
        "total_retail_usd": round(float(inventory_retail), 2),
        "total_sales_usd": round(base + tax, 2),
        "total_sales_bs": round((base + tax) * bcv, 2),
        "total_skus": int(sku_count),
        "low_stock_count": int(low_stock_count),
        "totalAssetBs": round(float(inventory_cost) * bcv, 2),
        "totalRetailUSD": round(float(inventory_retail), 2),
        "totalSalesUSD": round(base + tax, 2),
        "totalSalesBs": round((base + tax) * bcv, 2),
        "totalNetSalesUSD": round(base, 2),
        "totalTaxUSD": round(tax, 2),
        "totalIgtfUSD": round(igtf, 2),
        "totalCollectedUSD": round(total_collected, 2),
        "totalSKUs": int(sku_count),
        "lowStockCount": int(low_stock_count),
        "orderCount": int(order_count),
        "bcv_rate": bcv,
    }
    payload = sanitize_financial_payload(payload, actor)
    if not has_permission(actor, "financial:view"):
        payload = strip_sales(payload)
    return payload


@router.get("/api/dashboard/collections")
def get_recent_collections(
    limit: int = 20,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view")),
):
    """统一收款流水：POS 当场实收 + 客户后续回款。

    口径：
      * POS 当场实收 = Order.paid_at_sale_usd（下单时实际收到的钱，赊账部分为 0）
      * 客户后续回款 = ClientPaymentRecord.amount_usd
    两者是不同时间点的现金流入，因此不会把同一笔赊账回款重复计算。
    已整单退款的订单不计入当前收款流水。
    """
    limit = max(1, min(int(limit), 50))

    orders = session.exec(
        select(Order)
        .where(Order.paid_at_sale_usd > 0, Order.status.notin_(["REFUNDED", "OPENING", "CANCELLED"]))
        .order_by(Order.created_at.desc())
        .limit(limit)
    ).all()
    payments = session.exec(
        select(ClientPaymentRecord)
        .where(ClientPaymentRecord.voided_at.is_(None))
        .order_by(ClientPaymentRecord.timestamp.desc())
        .limit(limit)
    ).all()

    def _to_ve_aware(value: Optional[datetime], naive_tz) -> Optional[datetime]:
        """把 naive 时间按其存储口径补上时区，再统一成委内瑞拉时间。"""
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=naive_tz)
        return value.astimezone(_VENEZUELA_TZ)

    rows = []
    for order in orders:
        created_at = _to_ve_aware(order.created_at, _VENEZUELA_TZ)
        rows.append({
            "id": f"pos-{order.id}",
            "source": "POS",
            "client_name": order.client_name,
            "amount_usd": float(order.paid_at_sale_usd or 0.0),
            "payment_method": order.payment_method or "",
            "reference_no": order.payment_reference or order.order_no,
            "timestamp": created_at,
            "_ts": created_at,
        })
    for payment in payments:
        paid_at = _to_ve_aware(payment.timestamp, timezone.utc)
        rows.append({
            "id": f"cobro-{payment.id}",
            "source": "COBRO",
            "client_name": payment.client_name,
            "amount_usd": float(payment.amount_usd or 0.0),
            "payment_method": payment.payment_method or "",
            "reference_no": payment.reference_no or "",
            "timestamp": paid_at,
            "_ts": paid_at,
        })

    rows.sort(key=lambda row: row["_ts"], reverse=True)
    rows = rows[:limit]
    for row in rows:
        row.pop("_ts", None)
        row["timestamp"] = row["timestamp"].isoformat() if row["timestamp"] else None

    return {"items": rows, "total": len(rows)}


@router.get("/api/financial/analytics")
def get_financial_analytics(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("financial:view", "data:profit_view")),
):
    bcv = float(get_effective_rate(session=session).rate)

    base, tax, igtf, _total, order_count = _order_totals(session)
    collected_total = _order_collected_total(session)
    cost = _sales_cost(session)
    cost_missing_count = _missing_cost_count(session)

    inventory_cost = float(session.execute(
        select(func.coalesce(func.sum(Product.stock * Product.cost_price), 0.0))
        .where(Product.is_active == True)  # noqa: E712
    ).scalar_one())
    debt = float(session.execute(
        select(func.coalesce(func.sum(Client.debt), 0.0))
    ).scalar_one())

    expenses_usd = float(session.execute(
        select(func.coalesce(func.sum(Expense.amount), 0.0))
        .where(
            Expense.currency == "USD",
            Expense.is_payroll_legacy == False,  # noqa: E712
            Expense.voided_at.is_(None),
        )
    ).scalar_one())
    expenses_bs = float(session.execute(
        select(func.coalesce(
            func.sum(Expense.amount / func.nullif(Expense.exchange_rate, 0)), 0.0
        )).where(
            Expense.currency != "USD",
            Expense.is_payroll_legacy == False,  # noqa: E712
            Expense.voided_at.is_(None),
        )
    ).scalar_one())
    expenses = expenses_usd + expenses_bs
    legacy_payroll = 0.0
    covered_ranges = posted_cost_ranges(session)
    legacy_rows = session.exec(
        select(Expense).where(
            Expense.is_payroll_legacy == True,  # noqa: E712
            Expense.voided_at.is_(None),
        )
    ).all()
    for row in legacy_rows:
        if legacy_expense_covered(row.expense_date, covered_ranges):
            continue
        if (row.currency or "USD").upper() == "USD":
            legacy_payroll += float(row.amount or 0)
        else:
            legacy_payroll += float(row.amount or 0) / float(row.exchange_rate or 1)
    payroll_cost = float(session.execute(
        select(func.coalesce(func.sum(PayrollCost.total_cost_usd), 0.0))
        .where(PayrollCost.status == "POSTED")
    ).scalar_one())

    # 有销售而成本未录全时，和 compute_profit_summary 一样不产出利润数字。
    # 无销售但有费用（base=0/cost=0）仍应显示 -费用，不能当作“缺成本”。
    cost_incomplete = cost_missing_count > 0 or (base > 0 and cost <= 0)
    gross = None if cost_incomplete else base - cost
    net = (
        None
        if cost_incomplete
        else gross - expenses - payroll_cost - legacy_payroll
    )
    margin = (
        0.0
        if base <= 0
        else None
        if cost_incomplete
        else markup_pct(base, cost)
    )

    payload = {
        "total_revenue_usd": round(base, 2),
        "total_sales_usd": round(base + tax, 2),
        "total_sales_with_igtf_usd": round(base + tax + igtf, 2),
        "total_sales_bs": round((base + tax) * bcv, 2),
        "total_tax_usd": round(tax, 2),
        "total_igtf_usd": round(igtf, 2),
        "total_collected_usd": round(collected_total, 2),
        "total_cost_usd": round(cost, 2),
        "gross_profit_usd": round(gross, 2) if gross is not None else None,
        "profit_margin": round(margin, 2) if margin is not None else None,
        "cost_missing_count": cost_missing_count,
        "cost_incomplete": cost_incomplete,
        "total_inventory_usd": round(inventory_cost, 2),
        "total_inventory_bs": round(inventory_cost * bcv, 2),
        "total_debt_usd": round(debt, 2),
        "total_debt_bs": round(debt * bcv, 2),
        "total_expenses_usd": round(expenses, 2),
        "total_payroll_cost_usd": round(payroll_cost + legacy_payroll, 2),
        "total_legacy_payroll_usd": round(legacy_payroll, 2),
        "net_profit_usd": round(net, 2) if net is not None else None,
        "order_count": int(order_count),
        "bcv_rate": bcv,
    }
    return sanitize_financial_payload(payload, actor)


@router.get("/api/sales/overview")
def get_sales_overview(
    target_date: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("financial:view", "data:profit_view")),
):
    bcv = float(get_effective_rate(session=session).rate)

    start = end = None
    if target_date:
        start, end = _range_for_date(target_date)

    base, tax, igtf, total, count = _order_totals(session, start, end)
    hist_base, hist_tax, _, hist_total, hist_count = _order_totals(session)
    day_cost = _sales_cost(session, start, end)
    day_cost_missing = _missing_cost_count(session, start, end)
    day_cost_incomplete = day_cost_missing > 0 or (base > 0 and day_cost <= 0)

    pay_stmt = (
        select(Order.payment_method, func.coalesce(func.sum(Order.total_usd), 0.0))
        .where(Order.status == _COMPLETED)
        .group_by(Order.payment_method)
    )
    if start is not None:
        pay_stmt = pay_stmt.where(Order.created_at >= start, Order.created_at < end)

    payment_breakdown = {
        key: 0.0
        for key in ("Cash_USD", "Zelle", "Pago_Movil", "Biopago", "Transfer_Bs", "USDT")
    }
    for method, amount in session.execute(pay_stmt).all():
        key = method or "Unknown"
        payment_breakdown[key] = round(payment_breakdown.get(key, 0.0) + float(amount), 2)

    refund_pay_stmt = (
        select(
            func.coalesce(OrderRefundRecord.refund_method, Order.payment_method),
            func.coalesce(func.sum(OrderRefundRecord.refund_amount_usd), 0.0),
        )
        .join(Order, Order.id == OrderRefundRecord.order_id)
        .where(Order.status == _COMPLETED)
        .group_by(func.coalesce(OrderRefundRecord.refund_method, Order.payment_method))
    )
    if start is not None:
        refund_pay_stmt = refund_pay_stmt.where(
            OrderRefundRecord.created_at >= start, OrderRefundRecord.created_at < end
        )
    for method, amount in session.execute(refund_pay_stmt).all():
        key = method or "Unknown"
        if key in payment_breakdown:
            payment_breakdown[key] = round(max(0.0, payment_breakdown[key] - float(amount)), 2)

    item_stmt = (
        select(
            OrderItem.code,
            func.min(OrderItem.name),
            func.coalesce(func.sum(OrderItem.quantity), 0),
            func.coalesce(func.sum(
                func.coalesce(func.nullif(OrderItem.base_subtotal_usd, 0), OrderItem.subtotal_usd)
            ), 0.0),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == _COMPLETED)
        .group_by(OrderItem.code)
    )
    if start is not None:
        item_stmt = item_stmt.where(Order.created_at >= start, Order.created_at < end)

    refund_item_stmt = (
        select(
            OrderItem.code,
            func.coalesce(func.sum(OrderRefundLine.quantity), 0),
            func.coalesce(func.sum(OrderRefundLine.amount_usd), 0.0),
        )
        .join(OrderItem, OrderItem.id == OrderRefundLine.order_item_id)
        .join(OrderRefundRecord, OrderRefundRecord.id == OrderRefundLine.refund_id)
        .join(Order, Order.id == OrderRefundRecord.order_id)
        .where(Order.status == _COMPLETED)
        .group_by(OrderItem.code)
    )
    if start is not None:
        refund_item_stmt = refund_item_stmt.where(
            OrderRefundRecord.created_at >= start, OrderRefundRecord.created_at < end
        )
    refunded_by_code = {
        code: (float(rq or 0), float(ra or 0.0))
        for code, rq, ra in session.execute(refund_item_stmt).all()
    }

    product_sales_items = []
    for code, name, qty, amount in session.execute(item_stmt).all():
        rq, ra = refunded_by_code.get(code, (0.0, 0.0))
        net_qty = max(0.0, float(qty or 0) - rq)
        net_amt = max(0.0, float(amount) - ra)
        if net_qty <= 0 and net_amt <= 0:
            continue
        product_sales_items.append({
            "code": code,
            "name": name,
            "total_qty": round(net_qty, 4),
            "total_amount": round(net_amt, 2),
        })
    product_sales_items.sort(key=lambda item: item["total_amount"], reverse=True)

    skus_sold_raw = float(
        session.execute(
            select(func.coalesce(func.sum(OrderItem.quantity), 0))
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.status == _COMPLETED)
        ).scalar_one()
        or 0
    )
    skus_refunded = float(
        session.execute(
            select(func.coalesce(func.sum(OrderRefundLine.quantity), 0))
            .join(OrderRefundRecord, OrderRefundRecord.id == OrderRefundLine.refund_id)
            .join(Order, Order.id == OrderRefundRecord.order_id)
            .where(Order.status == _COMPLETED)
        ).scalar_one()
        or 0
    )
    skus_sold = max(0.0, skus_sold_raw - skus_refunded)

    raw_stmt = (
        select(OrderItem, Order)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == _COMPLETED)
        .order_by(Order.id.desc(), OrderItem.id.asc())
        .limit(500)
    )
    raw_transactions = [
        {
            "id": order_item.id,
            "code": order_item.code,
            "name": order_item.name,
            "quantity": order_item.quantity,
            "unit_price": order_item.price_usd,
            "total_amount": float(item_base_usd(order_item)),
            "type": "OUT",
            "customer": order.client_name,
            "timestamp": (
                order.created_at.strftime("%Y-%m-%d %H:%M:%S")
                if order.created_at else ""
            ),
        }
        for order_item, order in session.execute(raw_stmt).all()
    ]

    payload = {
        "daily_total_usd": round(base + tax, 2),
        "daily_net_usd": round(base, 2),
        "daily_tax_usd": round(tax, 2),
        "daily_cost_usd": round(day_cost, 2),
        "daily_gross_profit_usd": None if day_cost_incomplete else round(base - day_cost, 2),
        "daily_cost_incomplete": day_cost_incomplete,
        "daily_cost_missing_count": day_cost_missing,
        "daily_total_bs": round((base + tax) * bcv, 2),
        "history_total_usd": round(hist_base + hist_tax, 2),
        "history_net_usd": round(hist_base, 2),
        "history_total_transactions": int(hist_count),
        "history_total_skus_sold": int(skus_sold),
        "payment_breakdown": payment_breakdown,
        "product_sales_items": product_sales_items,
        "raw_transactions": raw_transactions,
        "bcv_rate": bcv,
    }
    return sanitize_financial_payload(payload, actor)


@router.get("/api/reports/dashboard-summary")
def get_dashboard_summary(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """Dashboard 周期汇总：销售、利润、订单、客单价，并返回上一个等长周期对比。

    日期口径为委内瑞拉业务日；end_date 含当天。
    """
    today = datetime.now(_VENEZUELA_TZ).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None
    )
    end_inclusive = today
    if end_date:
        try:
            end_inclusive = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    start = end_inclusive - timedelta(days=6)
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    if start > end_inclusive:
        start, end_inclusive = end_inclusive, start
    if (end_inclusive - start).days > 366:
        raise HTTPException(status_code=400, detail="Date range too large (max 366 days)")

    end = end_inclusive + timedelta(days=1)
    days = (end_inclusive - start).days + 1
    prev_end = start
    prev_start = start - timedelta(days=days)

    current = compute_profit_summary(session, start.date(), end_inclusive.date())
    previous = compute_profit_summary(
        session, prev_start.date(), (prev_end - timedelta(days=1)).date()
    )

    def _delta(current_value: float, previous_value: float):
        if current_value is None or previous_value in (None, 0):
            return None
        return round((current_value - previous_value) / previous_value * 100, 1)

    bcv = float(get_effective_rate(session=session).rate)
    receivables = overdue_summary(session)
    payload = {
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end_inclusive.strftime("%Y-%m-%d"),
        "days": days,
        # 含税销售额保留给需要“开票总额”的场景；Resumen 主卡走 net_sales_usd。
        "sales_usd": current["revenue_total"],
        "sales_with_igtf_usd": current["revenue_total_with_igtf"],
        "sales_bs": round(current["revenue_total"] * bcv, 2),
        "net_sales_usd": current["revenue_net"],
        "net_sales_bs": round(current["revenue_net"] * bcv, 2),
        "collected_usd": current["collected"],
        "collected_bs": round(current["collected"] * bcv, 2),
        "profit_usd": current["gross_profit"],
        "profit_margin_pct": current["margin"],
        "cost_missing_count": current["cost_missing_count"],
        "order_count": current["orders"],
        "avg_ticket_usd": current["avg_ticket"],
        "receivable_usd": receivables["total_receivable_usd"],
        "overdue_usd": receivables["total_overdue_usd"],
        "overdue_clients": receivables["clients_count"],
        "expenses_usd": current["operating_expenses"],
        "payroll_usd": current["payroll"],
        "net_profit_usd": current["net_profit"],
        "prev_sales_usd": previous["revenue_total"],
        "prev_net_sales_usd": previous["revenue_net"],
        "prev_collected_usd": previous["collected"],
        "prev_profit_usd": previous["gross_profit"],
        "prev_order_count": previous["orders"],
        "prev_avg_ticket_usd": previous["avg_ticket"],
        "sales_delta_pct": _delta(current["revenue_total"], previous["revenue_total"]),
        "net_sales_delta_pct": _delta(current["revenue_net"], previous["revenue_net"]),
        "collected_delta_pct": _delta(current["collected"], previous["collected"]),
        "profit_delta_pct": _delta(current["gross_profit"], previous["gross_profit"]),
        "order_delta_pct": _delta(float(current["orders"]), float(previous["orders"])),
        "avg_ticket_delta_pct": _delta(current["avg_ticket"], previous["avg_ticket"]),
        "bcv_rate": bcv,
    }
    return sanitize_financial_payload(payload, actor)


@router.get("/api/reports/trend-7days")
def get_7day_trend(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """销售趋势（含补零处理）。默认近 7 天；Dashboard 可传自定义区间。"""
    today = datetime.now(_VENEZUELA_TZ).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None
    )
    end = today
    if end_date:
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    start = end - timedelta(days=6)
    if start_date:
        try:
            start = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    if start > end:
        start, end = end, start
    if (end - start).days > 366:
        raise HTTPException(status_code=400, detail="Date range too large (max 366 days)")

    stmt = (
        select(Order.created_at, Order.base_amount_usd)
        .where(_active_sales_filter())
        .where(Order.created_at >= start)
        .where(Order.created_at < end + timedelta(days=1))
    )
    rows = session.execute(stmt).all()

    # 趋势图按退款发生日冲减全部退款记录；配合 _active_sales_filter()，
    # 同日整单退款不双扣，跨日整单退款也不会篡改历史日期。
    refund_stmt = (
        select(OrderRefundRecord)
        .where(OrderRefundRecord.created_at >= start)
        .where(OrderRefundRecord.created_at < end + timedelta(days=1))
    )
    refunds_by_day: dict[str, list[OrderRefundRecord]] = {}
    for refund in session.execute(refund_stmt).scalars().all():
        if refund.created_at:
            key = refund.created_at.strftime("%Y-%m-%d")
            refunds_by_day.setdefault(key, []).append(refund)

    trend_dict = {}
    days = (end - start).days + 1
    for i in range(days):
        d = start + timedelta(days=i)
        trend_dict[d.strftime("%Y-%m-%d")] = 0.0

    for created_at, base_amount_usd in rows:
        if created_at:
            date_str = created_at.strftime("%Y-%m-%d")
            if date_str in trend_dict:
                trend_dict[date_str] += float(base_amount_usd or 0.0)

    for date_str, refunds in refunds_by_day.items():
        if date_str in trend_dict:
            trend_dict[date_str] -= float(refund_breakdown(session, refunds)["base"])

    result = []
    for i in range(days):
        d = start + timedelta(days=i)
        date_str = d.strftime("%Y-%m-%d")
        result.append({
            "date": date_str,
            "display_date": d.strftime("%m-%d"),
            "weekday": d.strftime("%a"),
            "amount": round(trend_dict[date_str], 2),
        })

    return result






# ══════════════════════════ 日结对账 (Daily Close) ══════════════════════════
import json
from app.models import ClientPaymentRecord

@router.get("/api/reports/daily-close")
def get_daily_close(
    date: str,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """指定自然日的对账数据（兼容旧版；新版班次请用 /api/pos/shifts）。"""
    try:
        start_ve = datetime.strptime(date, "%Y-%m-%d")
        end_ve = start_ve + timedelta(days=1)
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))

    rate = float(get_effective_rate(session=session).rate)
    return compute_period_summary(
        session,
        start_ve=start_ve,
        end_ve=end_ve,
        fallback_rate=rate,
        expense_window="date",
        refund_mode="order_status",
    )
