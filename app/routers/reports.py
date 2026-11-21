"""经营看板与财务：全部口径统一从 orders / order_items 聚合。

财务契约（务必遵守）：
  * 净营收 = Σ Order.base_amount_usd        （不含任何税）
  * 销项税 = Σ Order.tax_amount_usd
  * IGTF    = Σ Order.igtf_amount_usd         （代收代缴，不是收入）
  * 实收    = Σ Order.total_usd
  * 销货成本 = Σ OrderItem.cost_price_usd × quantity（POS 卖出时的快照）
  * 退货：整单置为 REFUNDED，因此聚合只取 status = COMPLETED，天然净额
"""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from app.i18n import t
from sqlmodel import Session, select
from sqlalchemy import func

from app.database import get_session
from app.deps import Actor, RequirePermission, RequireAnyPermission, get_current_actor
from app.models import Product, Client, Expense, Order, OrderItem, ClientPaymentRecord, _VENEZUELA_TZ
from app.services.data_visibility import sanitize_financial_payload
from app.services.fx import get_effective_rate

router = APIRouter(tags=["看板与财务"])

_COMPLETED = "COMPLETED"
LOW_STOCK_THRESHOLD = 5


def _range_for_date(target_date: str) -> tuple[datetime, datetime]:
    try:
        start = datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return start, start + timedelta(days=1)


def _order_totals(
    session: Session,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> tuple[float, float, float, float, int]:
    """返回 (净营收, 销项税, IGTF, 实收, 订单数)。只统计 COMPLETED。"""
    stmt = select(
        func.coalesce(func.sum(Order.base_amount_usd), 0.0),
        func.coalesce(func.sum(Order.tax_amount_usd), 0.0),
        func.coalesce(func.sum(Order.igtf_amount_usd), 0.0),
        func.coalesce(func.sum(Order.total_usd), 0.0),
        func.count(Order.id),
    ).where(Order.status == _COMPLETED)
    if start is not None:
        stmt = stmt.where(Order.created_at >= start)
    if end is not None:
        stmt = stmt.where(Order.created_at < end)

    base, tax, igtf, total, count = session.execute(stmt).one()
    return float(base), float(tax), float(igtf), float(total), int(count)


def _sales_cost(
    session: Session,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> float:
    """销货成本：直接读 POS 卖出时写入的成本快照，不再用 70% 估算。"""
    stmt = (
        select(func.coalesce(func.sum(OrderItem.cost_price_usd * OrderItem.quantity), 0.0))
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == _COMPLETED)
    )
    if start is not None:
        stmt = stmt.where(Order.created_at >= start)
    if end is not None:
        stmt = stmt.where(Order.created_at < end)
    return float(session.execute(stmt).scalar_one() or 0.0)


@router.get("/api/dashboard/stats")
def get_dashboard_stats(
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    bcv = float(get_effective_rate().rate)

    # 🌟 新增：获取今日的起止时间
    from datetime import datetime, timedelta
    # Order.created_at 用 _VENEZUELA_TZ 存储；「今天」必须按同一时区算零点，
    # 否则部署在 UTC-4 以外的服务器上，报表会错 4 小时。
    today_start = datetime.now(_VENEZUELA_TZ).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=None
    )
    today_end = today_start + timedelta(days=1)

    # 1. 库存资产
    inventory_cost, inventory_retail = session.execute(
        select(
            func.coalesce(func.sum(Product.stock * Product.cost_price), 0.0),
            func.coalesce(func.sum(Product.stock * Product.price), 0.0),
        )
    ).one()

    sku_count = session.execute(select(func.count(Product.id))).scalar_one()
    low_stock_count = session.execute(
        select(func.count(Product.id)).where(Product.stock <= LOW_STOCK_THRESHOLD)
    ).scalar_one()

    # 2. 全局订单统计
    base, tax, igtf, total, order_count = _order_totals(session)

    # 3. 🌟 今日业绩统计
    today_orders = session.exec(
        select(Order).where(
            Order.created_at >= today_start,
            Order.created_at < today_end,
            Order.status.notin_(["REFUNDED", "OPENING", "CANCELLED"])
        )
    ).all()
    
    today_sales = sum(float(o.total_usd) for o in today_orders)
    today_order_count = len(today_orders)
    today_profit = 0.0

    # 计算今日利润 (收入 - 成本)
    if today_order_count > 0:
        order_ids = [o.id for o in today_orders]
        items = session.exec(select(OrderItem).where(OrderItem.order_id.in_(order_ids))).all()
        for item in items:
            today_profit += (float(item.price_usd) - float(item.cost_price_usd)) * item.quantity

    today_avg_ticket = today_sales / today_order_count if today_order_count > 0 else 0.0

    payload = {
        # 🌟 今日指标
        "todaySalesUSD": round(today_sales, 2),
        "todayProfitUSD": round(today_profit, 2),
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
        "totalCollectedUSD": round(total, 2),
        "totalSKUs": int(sku_count),
        "lowStockCount": int(low_stock_count),
        "orderCount": int(order_count),
        "bcv_rate": bcv,
    }
    return sanitize_financial_payload(payload, actor)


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
        .where(Order.paid_at_sale_usd > 0, Order.status != "REFUNDED")
        .order_by(Order.created_at.desc())
        .limit(limit)
    ).all()
    payments = session.exec(
        select(ClientPaymentRecord)
        .order_by(ClientPaymentRecord.timestamp.desc())
        .limit(limit)
    ).all()

    rows = []
    for order in orders:
        rows.append({
            "id": f"pos-{order.id}",
            "source": "POS",
            "client_name": order.client_name,
            "amount_usd": float(order.paid_at_sale_usd or 0.0),
            "payment_method": order.payment_method or "",
            "reference_no": order.payment_reference or order.order_no,
            "timestamp": order.created_at,
            "_ts": order.created_at,
        })
    for payment in payments:
        rows.append({
            "id": f"cobro-{payment.id}",
            "source": "COBRO",
            "client_name": payment.client_name,
            "amount_usd": float(payment.amount_usd or 0.0),
            "payment_method": payment.payment_method or "",
            "reference_no": payment.reference_no or "",
            "timestamp": payment.timestamp,
            "_ts": payment.timestamp,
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
    bcv = float(get_effective_rate().rate)

    base, tax, igtf, total, order_count = _order_totals(session)
    cost = _sales_cost(session)

    inventory_cost = float(session.execute(
        select(func.coalesce(func.sum(Product.stock * Product.cost_price), 0.0))
    ).scalar_one())
    debt = float(session.execute(
        select(func.coalesce(func.sum(Client.debt), 0.0))
    ).scalar_one())

    expenses_usd = float(session.execute(
        select(func.coalesce(func.sum(Expense.amount), 0.0))
        .where(Expense.currency == "USD")
    ).scalar_one())
    expenses_bs = float(session.execute(
        select(func.coalesce(
            func.sum(Expense.amount / func.nullif(Expense.exchange_rate, 0)), 0.0
        )).where(Expense.currency != "USD")
    ).scalar_one())
    expenses = expenses_usd + expenses_bs

    gross = base - cost
    net = gross - expenses
    margin = (gross / base * 100.0) if base > 0 else 0.0

    payload = {
        "total_revenue_usd": round(base, 2),
        "total_sales_usd": round(base + tax, 2),
        "total_sales_bs": round((base + tax) * bcv, 2),
        "total_tax_usd": round(tax, 2),
        "total_igtf_usd": round(igtf, 2),
        "total_collected_usd": round(total, 2),
        "total_cost_usd": round(cost, 2),
        "gross_profit_usd": round(gross, 2),
        "profit_margin": round(margin, 2),
        "total_inventory_usd": round(inventory_cost, 2),
        "total_inventory_bs": round(inventory_cost * bcv, 2),
        "total_debt_usd": round(debt, 2),
        "total_debt_bs": round(debt * bcv, 2),
        "total_expenses_usd": round(expenses, 2),
        "net_profit_usd": round(net, 2),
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
    bcv = float(get_effective_rate().rate)

    start = end = None
    if target_date:
        start, end = _range_for_date(target_date)

    base, tax, igtf, total, count = _order_totals(session, start, end)
    hist_base, hist_tax, _, hist_total, hist_count = _order_totals(session)
    day_cost = _sales_cost(session, start, end)

    pay_stmt = (
        select(Order.payment_method, func.coalesce(func.sum(Order.total_usd), 0.0))
        .where(Order.status == _COMPLETED)
        .group_by(Order.payment_method)
    )
    if start is not None:
        pay_stmt = pay_stmt.where(Order.created_at >= start, Order.created_at < end)

    payment_breakdown = {
        key: 0.0 for key in ("Cash_USD", "Zelle", "Pago_Movil", "Transfer_Bs", "USDT")
    }
    for method, amount in session.execute(pay_stmt).all():
        key = method or "Unknown"
        payment_breakdown[key] = round(payment_breakdown.get(key, 0.0) + float(amount), 2)

    item_stmt = (
        select(
            OrderItem.oem,
            func.min(OrderItem.name),
            func.coalesce(func.sum(OrderItem.quantity), 0),
            func.coalesce(func.sum(OrderItem.subtotal_usd), 0.0),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == _COMPLETED)
        .group_by(OrderItem.oem)
    )
    if start is not None:
        item_stmt = item_stmt.where(Order.created_at >= start, Order.created_at < end)

    product_sales_items = [
        {
            "oem": oem,
            "name": name,
            "total_qty": int(qty),
            "total_amount": round(float(amount), 2),
        }
        for oem, name, qty, amount in session.execute(item_stmt).all()
    ]
    product_sales_items.sort(key=lambda item: item["total_amount"], reverse=True)

    skus_sold = session.execute(
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status == _COMPLETED)
    ).scalar_one()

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
            "oem": order_item.oem,
            "name": order_item.name,
            "quantity": order_item.quantity,
            "unit_price": order_item.price_usd,
            "total_amount": order_item.subtotal_usd,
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
        "daily_gross_profit_usd": round(base - day_cost, 2),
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
    actor: Actor = Depends(get_current_actor),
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

    base, tax, _igtf, total, count = _order_totals(session, start, end)
    cost = _sales_cost(session, start, end)
    sales = base + tax
    profit = base - cost
    avg_ticket = total / count if count else 0.0

    prev_base, prev_tax, _prev_igtf, prev_total, prev_count = _order_totals(
        session, prev_start, prev_end
    )
    prev_cost = _sales_cost(session, prev_start, prev_end)
    prev_sales = prev_base + prev_tax
    prev_profit = prev_base - prev_cost
    prev_avg_ticket = prev_total / prev_count if prev_count else 0.0

    def _delta(current: float, previous: float):
        if previous == 0:
            return None
        return round((current - previous) / previous * 100, 1)

    bcv = float(get_effective_rate().rate)
    payload = {
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end_inclusive.strftime("%Y-%m-%d"),
        "days": days,
        "sales_usd": round(sales, 2),
        "sales_bs": round(sales * bcv, 2),
        "net_sales_usd": round(base, 2),
        "profit_usd": round(profit, 2),
        "profit_margin_pct": round(profit / base * 100, 1) if base else 0.0,
        "order_count": int(count),
        "avg_ticket_usd": round(avg_ticket, 2),
        "prev_sales_usd": round(prev_sales, 2),
        "prev_profit_usd": round(prev_profit, 2),
        "prev_order_count": int(prev_count),
        "prev_avg_ticket_usd": round(prev_avg_ticket, 2),
        "sales_delta_pct": _delta(sales, prev_sales),
        "profit_delta_pct": _delta(profit, prev_profit),
        "order_delta_pct": _delta(float(count), float(prev_count)),
        "avg_ticket_delta_pct": _delta(avg_ticket, prev_avg_ticket),
        "bcv_rate": bcv,
    }
    return sanitize_financial_payload(payload, actor)


@router.get("/api/reports/trend-7days")
def get_7day_trend(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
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
        select(Order.created_at, Order.total_usd)
        .where(Order.status == _COMPLETED)
        .where(Order.created_at >= start)
        .where(Order.created_at < end + timedelta(days=1))
    )
    rows = session.execute(stmt).all()

    trend_dict = {}
    days = (end - start).days + 1
    for i in range(days):
        d = start + timedelta(days=i)
        trend_dict[d.strftime("%Y-%m-%d")] = 0.0

    for created_at, total_usd in rows:
        if created_at:
            date_str = created_at.strftime("%Y-%m-%d")
            if date_str in trend_dict:
                trend_dict[date_str] += float(total_usd or 0.0)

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
    actor: Actor = Depends(RequirePermission("financial:view"))
):
    """获取指定日期的日结对账数据（包含各渠道的收支明细）"""
    try:
        # date 参数代表「VE 时区的这一天」。
        # Order.created_at 是 VE naive；Expense.expense_date 是 VE 业务日期字符串。
        # ClientPaymentRecord.timestamp 是 UTC naive，需要把 VE 零点换算成 UTC。
        start_ve = datetime.strptime(date, "%Y-%m-%d")
        end_ve = start_ve + timedelta(days=1)
        # VE = UTC-4，VE 零点 = UTC 同日 04:00
        start_utc = start_ve + timedelta(hours=4)
        end_utc = end_ve + timedelta(hours=4)
        start_expense_date = start_ve.strftime("%Y-%m-%d")
        end_expense_date = end_ve.strftime("%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))

    # 初始化各渠道的累计器
    channels = {
        "cashUsd": 0.0,
        "cashBs": 0.0,
        "cardPos": 0.0,
        "pagoMovil": 0.0,
        "transfer": 0.0,
        "zelle": 0.0,
        "usdt": 0.0,
        "other": 0.0
    }

    def _effective_rate() -> float:
        """汇率兜底：订单/开支自身汇率缺失时用当前权威汇率（比硬编码 36.5 准）。"""
        return float(get_effective_rate().rate)

    def add_to_channel(method: str, amount_usd: float, amount_bs: float = 0.0):
        """将金额累加到对应渠道"""
        m = method.upper()
        if "CASH_USD" in m: channels["cashUsd"] += amount_usd
        elif "CASH_BS" in m: channels["cashBs"] += amount_bs or (amount_usd * _effective_rate())
        elif "CARD" in m or "POS" in m: channels["cardPos"] += amount_bs or (amount_usd * _effective_rate())
        elif "PAGO_MOVIL" in m: channels["pagoMovil"] += amount_bs or (amount_usd * _effective_rate())
        elif "TRANSFER" in m: channels["transfer"] += amount_bs or (amount_usd * _effective_rate())
        elif "ZELLE" in m: channels["zelle"] += amount_usd
        elif "USDT" in m: channels["usdt"] += amount_usd
        else: channels["other"] += amount_usd

    SPLIT_FIELDS = ("cashUsd", "cashBs", "cardPos", "pagoMovil", "transfer", "zelle", "usdt")

    def _split_amounts(o) -> dict:
        """解析订单收款拆分；全为 0（旧版整单挂账/批发赊销）视为没有拆分。"""
        raw = getattr(o, "payment_splits", None)
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except Exception:
            return {}
        if not isinstance(data, dict):
            return {}
        amounts = {}
        for key in SPLIT_FIELDS:
            try:
                value = float(data.get(key, 0) or 0)
            except (TypeError, ValueError):
                value = 0.0
            if value:
                amounts[key] = value
        return amounts

    def apply_order_channels(o, sign: int):
        """把一张订单的实收金额记到对应渠道。

        优先级：真实拆分 > 订单支付方式推断。
        推断只按「本单实收」入账（paid_at_sale_usd），整单挂账的赊销不会虚增现金箱。
        """
        splits = _split_amounts(o)
        if splits:
            for key, value in splits.items():
                channels[key] += sign * value
            return

        method = (o.payment_method or "").upper()
        # 赊销（Fiado / 挂账）卖货时不进现金箱，回款在 ClientPaymentRecord 段体现
        if "FIADO" in method or "CREDIT" in method or "ABONO" in method:
            return

        if o.status == "REFUNDED":
            paid_usd = float(o.total_usd or 0)
        else:
            paid_usd = float(getattr(o, "paid_at_sale_usd", 0) or 0)
            # 老单据没有 paid_at_sale 字段（默认 0），按「已付款」全额兜底
            if abs(paid_usd) < 0.005 and (o.payment_status or "").upper() == "PAID":
                paid_usd = float(getattr(o, "paid_amount_usd", 0) or o.total_usd or 0)
        if abs(paid_usd) < 0.005:
            return  # 全额挂账：现金箱没有流入/流出
        rate = float(o.bcv_rate or 0) or _effective_rate()
        add_to_channel(o.payment_method, sign * paid_usd, sign * paid_usd * rate)

    # 1. 汇总销售 (正向)
    # 毛销售额口径：包含已退款订单（status=REFUNDED），仅排除 CANCELLED。
    # 修复 bug：原条件 `status == "COMPLETED"` 会让"卖了再退"的订单从 sales 段消失（-金额），
    # 同时 refund 段又扣一次渠道（-金额），导致现金箱被扣两次
    # （实测：现金卖 30 后退款，cashUsd 变化 -60，应为 -30）。
    # 毛额法下：卖出时 +金额，退款后 sales 段保留 +金额、refund 段扣 -金额，净 -金额（正确）。
    # 与计划书手工记账口径一致（sales 含已退款挂账单，refund 单独计负项）。
    sales_orders = session.exec(
        select(Order).where(Order.created_at >= start_ve, Order.created_at < end_ve, Order.status.notin_(["CANCELLED", "OPENING"]))
    ).all()
    
    total_sales_usd = 0.0
    total_iva_usd = 0.0
    total_igtf_usd = 0.0
    ticket_count = 0
    for o in sales_orders:
        total_sales_usd += o.total_usd
        total_iva_usd += float(o.tax_amount_usd or 0)
        total_igtf_usd += float(o.igtf_amount_usd or 0)
        if o.status != "REFUNDED":
            ticket_count += 1
        apply_order_channels(o, +1)

    # 2. 汇总退款 (负向)
    refund_orders = session.exec(
        select(Order).where(Order.created_at >= start_ve, Order.created_at < end_ve, Order.status == "REFUNDED")
    ).all()
    
    total_refund_usd = 0.0
    for o in refund_orders:
        total_refund_usd += o.total_usd
        # 退款是从现金箱里拿钱出去，按原收款渠道扣减
        apply_order_channels(o, -1)

    # 3. 汇总客户还款 (正向)
    repayments = session.exec(
        select(ClientPaymentRecord).where(ClientPaymentRecord.timestamp >= start_utc, ClientPaymentRecord.timestamp < end_utc)
    ).all()
    
    total_repaid_usd = 0.0
    for r in repayments:
        total_repaid_usd += r.amount_usd
        # 还款的 notes 里通常包含原币种信息，这里简化处理，用总额兜底
        add_to_channel(r.payment_method, r.amount_usd)

    # 4. 汇总日常开支 (负向)
    expenses = session.exec(
        select(Expense).where(
            Expense.expense_date >= start_expense_date,
            Expense.expense_date < end_expense_date,
        )
    ).all()
    
    total_expenses_usd = 0.0
    for e in expenses:
        # 开支记录统一转成 USD 计算
        rate = float(e.exchange_rate or 0) or _effective_rate()
        expense_usd = e.amount if e.currency == "USD" else e.amount / rate
        total_expenses_usd += expense_usd
        # Bs 开支按原始 Bs 金额扣对应渠道，避免用当日汇率二次换算产生尾差
        expense_bs = -e.amount if e.currency != "USD" else -expense_usd * rate
        add_to_channel(e.payment_method, -expense_usd, expense_bs)

    # 5. 计算理论净利润
    net_revenue = total_sales_usd - total_refund_usd + total_repaid_usd - total_expenses_usd

    # 四舍五入清理浮点尾巴
    for k in channels:
        channels[k] = round(channels[k], 2)

    return {
        "date": date,
        "bcv_rate": _effective_rate(),
        "summary": {
            "total_sales_usd": round(total_sales_usd, 2),
            "total_refund_usd": round(total_refund_usd, 2),
            "total_repaid_usd": round(total_repaid_usd, 2),
            "total_expenses_usd": round(total_expenses_usd, 2),
            "net_cash_flow_usd": round(net_revenue, 2),
            "total_iva_usd": round(total_iva_usd, 2),
            "total_igtf_usd": round(total_igtf_usd, 2),
            "ticket_count": ticket_count,
        },
        "expected_cash_drawer": channels  # 理论现金箱应有多少钱（各渠道）
    }
