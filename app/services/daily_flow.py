"""收银台每日收款流水汇总服务（只读；报价单单独展示）。

设计原则：
- 只记录收款、退款、客户回款，以及 Mayor 已生成的报价单；不混入开支费用
  （费用在 Z 关账 Arqueo/Cierre 里对钱箱核算）。
- 与税控机 Z 报告/关班盘点解耦：点开即看当日流水，不强制先开班或填备用金。
- 单向聚合：Facturación（FISCAL_INVOICE）数据以只读方式并入展示，
  绝不把非税控报价单回写/共享给 Facturación。
- 双口径并列：同时返回含税总额（gross_total_usd）与不含税净额（gross_base_usd），
  渠道 USD 等值使用每笔单据自己的汇率快照，不用当前汇率回算历史。
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import func, or_
from sqlmodel import Session, select

from app.models import (
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
    OrderItem,
    OrderRefundLine,
    OrderRefundRecord,
    QuotationRecord,
)
from app.services.refund_math import item_base_usd, refund_breakdown
import app.services.fx as fx

VALID_SCOPES = ("all", "presupuesto", "detal", "mayor", "fiscal")

CHANNEL_DEFS = (
    ("cashUsd", "USD"),
    ("cashBs", "Bs"),
    ("cardPos", "Bs"),
    ("biopago", "Bs"),
    ("pagoMovil", "Bs"),
    ("transfer", "Bs"),
    ("zelle", "USD"),
    ("usdt", "USD"),
)
BS_CHANNELS = {"cashBs", "cardPos", "biopago", "pagoMovil", "transfer"}


def _source_scope(order: Order) -> str:
    """区分订单来源维度：fiscal（仅税控正单）/ mayor / detal。"""
    channel = (getattr(order, "sales_channel", "") or "").strip().lower()
    doc_kind = (getattr(order, "document_kind", "") or "").strip().upper()
    if channel == "fiscal" and doc_kind == "FISCAL_INVOICE":
        return "fiscal"
    mode = (getattr(order, "sale_mode", "") or "detal").strip().lower()
    if mode == "mayor":
        return "mayor"
    return "detal"


def _matches_scope(source: str, target_scope: str) -> bool:
    if target_scope == "all":
        return True
    if target_scope == "presupuesto":
        return source in ("detal", "mayor")
    return source == target_scope


def _empty_channels() -> dict[str, dict[str, float]]:
    channels = {key: {"amount": 0.0, "amount_usd": 0.0} for key, _ in CHANNEL_DEFS}
    # 兜底桶：只给无法映射到 8 个渠道的旧单/旧退款（如全 0 拆分的 Pago_Mixto）。
    # 有条目时才返回给前端，正常营业日仍固定展示 8 个渠道。
    channels["other"] = {"amount": 0.0, "amount_usd": 0.0}
    return channels


def _order_paid_at_sale(
    order: Order, allocated_by_order: Optional[dict[int, float]] = None
) -> float:
    """订单在成交时实际收到的钱。

    新单直接读取 paid_at_sale_usd；旧单该字段为 0，而 paid_amount_usd 记录的是
    “成交实收 + 后续客户回款核销”。因此必须扣除有效回款核销，否则一笔后来还清
    的赊账会在成交日被当成已收款，又在回款日再算一次。
    """
    paid = float(getattr(order, "paid_at_sale_usd", 0) or 0)
    if abs(paid) >= 0.005:
        return paid
    status = (order.payment_status or "").upper()
    if status not in ("PAID", "PARTIAL"):
        return 0.0
    paid_amount = float(getattr(order, "paid_amount_usd", 0) or 0)
    if paid_amount <= 0.0:
        # 极早期 PAID 单没有 paid_at_sale_usd / paid_amount_usd，只能按整单实收兜底。
        return float(order.total_usd or 0) if status == "PAID" else 0.0
    allocated = float((allocated_by_order or {}).get(order.id or 0, 0.0) or 0.0)
    return max(0.0, paid_amount - allocated)


def _add_channel(
    channels: dict[str, dict[str, float]],
    method: str,
    amount_usd: float,
    amount_bs: float,
    rate: float,
) -> bool:
    m = (method or "").upper()
    safe_rate = rate if rate > 0 else 1.0
    if m in ("BS", "VES") or "CASH_BS" in m:
        key, is_bs = "cashBs", True
    elif "CASH_USD" in m:
        key, is_bs = "cashUsd", False
    elif "CARD" in m or "POS" in m:
        key, is_bs = "cardPos", True
    elif "BIOPAGO" in m:
        key, is_bs = "biopago", True
    elif "PAGO_MOVIL" in m:
        key, is_bs = "pagoMovil", True
    elif "TRANSFER" in m:
        key, is_bs = "transfer", True
    elif "ZELLE" in m:
        key, is_bs = "zelle", False
    elif "USDT" in m:
        key, is_bs = "usdt", False
    else:
        return False
    if is_bs:
        bs_val = amount_bs if amount_bs != 0 else amount_usd * safe_rate
        usd_val = amount_usd if amount_usd != 0 else (bs_val / safe_rate)
        channels[key]["amount"] += bs_val
        channels[key]["amount_usd"] += usd_val
    else:
        channels[key]["amount"] += amount_usd
        channels[key]["amount_usd"] += amount_usd
    return True


def _add_other(
    channels: dict[str, dict[str, float]], amount_usd: float
) -> None:
    channels["other"]["amount"] += amount_usd
    channels["other"]["amount_usd"] += amount_usd


def _apply_order_to_channels(
    channels: dict[str, dict[str, float]],
    order: Order,
    fallback_rate: float,
    allocated_by_order: Optional[dict[int, float]] = None,
) -> None:
    rate = float(order.bcv_rate or 0) or fallback_rate or 1.0
    raw = getattr(order, "payment_splits", None)
    if raw:
        try:
            data = json.loads(raw)
        except Exception:
            data = None
        if isinstance(data, dict):
            has_any = False
            for key, _curr in CHANNEL_DEFS:
                try:
                    value = float(data.get(key, 0) or 0)
                except (TypeError, ValueError):
                    value = 0.0
                if abs(value) < 0.005:
                    continue
                has_any = True
                channels[key]["amount"] += value
                channels[key]["amount_usd"] += (
                    value / rate if key in BS_CHANNELS else value
                )
            if has_any:
                return

    method = (order.payment_method or "").upper()
    if "FIADO" in method or "CREDIT" in method or "ABONO" in method:
        return
    paid_usd = _order_paid_at_sale(order, allocated_by_order)
    if abs(paid_usd) < 0.005:
        return
    if not _add_channel(channels, order.payment_method, paid_usd, paid_usd * rate, rate):
        _add_other(channels, paid_usd)


def _apply_refund_to_channels(
    channels: dict[str, dict[str, float]],
    refund: OrderRefundRecord,
    order: Optional[Order],
    fallback_rate: float,
) -> None:
    paid = float(refund.returned_paid_usd or 0)
    if paid <= 0:
        return
    rate = (
        float(getattr(refund, "refund_bcv_rate", 0) or 0)
        or (float(order.bcv_rate or 0) if order else 0)
        or fallback_rate
        or 1.0
    )
    method = getattr(refund, "refund_method", None)
    if method:
        if not _add_channel(channels, method, -paid, -paid * rate, rate):
            _add_other(channels, -paid)
        return
    if order is None:
        channels["cashUsd"]["amount"] -= paid
        channels["cashUsd"]["amount_usd"] -= paid
        return
    raw = getattr(order, "payment_splits", None)
    if raw:
        try:
            splits = json.loads(raw)
        except Exception:
            splits = None
        if isinstance(splits, dict):
            split_usd = sum(
                (float(splits.get(k, 0) or 0) / rate if k in BS_CHANNELS else float(splits.get(k, 0) or 0))
                for k, _ in CHANNEL_DEFS
            )
            if split_usd > 0:
                ratio = min(1.0, paid / split_usd)
                for k, _ in CHANNEL_DEFS:
                    val = float(splits.get(k, 0) or 0) * ratio
                    if abs(val) < 0.005:
                        continue
                    channels[k]["amount"] -= val
                    channels[k]["amount_usd"] -= (val / rate if k in BS_CHANNELS else val)
                return
    m = (order.payment_method or "").upper()
    if "FIADO" in m or "CREDIT" in m or "ABONO" in m:
        channels["cashUsd"]["amount"] -= paid
        channels["cashUsd"]["amount_usd"] -= paid
        return
    if not _add_channel(channels, order.payment_method, -paid, -paid * rate, rate):
        _add_other(channels, -paid)


def _apply_repayment_to_channels(
    channels: dict[str, dict[str, float]],
    record: ClientPaymentRecord,
    fallback_rate: float,
    scale: float = 1.0,
) -> None:
    if scale <= 0:
        return
    rate = float(record.bcv_rate or 0) or fallback_rate or 1.0
    raw_splits = getattr(record, "payment_splits", None)
    if raw_splits:
        try:
            splits = json.loads(raw_splits)
        except Exception:
            splits = None
        if isinstance(splits, list) and splits:
            mapped_any = False
            for item in splits:
                if not isinstance(item, dict):
                    continue
                method = str(item.get("method") or "")
                try:
                    amount = float(item.get("amount") or 0) * scale
                except (TypeError, ValueError):
                    continue
                if amount <= 0:
                    continue
                declared = str(item.get("currency") or "").upper()
                m = method.upper()
                if declared in ("BS", "VES"):
                    is_bs = True
                elif declared in ("USD", "USDT"):
                    is_bs = False
                else:
                    is_bs = ("BS" in m or "VES" in m or "PAGO_MOVIL" in m or "TRANSFER" in m) and "USD" not in m and "USDT" not in m
                usd_eq = amount / rate if is_bs else amount
                mapped_any = True
                if not _add_channel(
                    channels,
                    method,
                    usd_eq,
                    amount if is_bs else amount * rate,
                    rate,
                ):
                    _add_other(channels, usd_eq)
            if mapped_any:
                return
    currency = (getattr(record, "original_currency", "USD") or "USD").upper()
    original = float(getattr(record, "original_amount", 0) or 0) * scale
    if original > 0 and currency in ("BS", "VES"):
        usd_eq = original / rate
        if not _add_channel(channels, record.payment_method or "", usd_eq, original, rate):
            _add_other(channels, usd_eq)
    elif original > 0 and currency in ("USD", "USDT"):
        if not _add_channel(channels, record.payment_method or "", original, original * rate, rate):
            _add_other(channels, original)
    else:
        amt = float(record.amount_usd or 0) * scale
        if not _add_channel(channels, record.payment_method or "", amt, amt * rate, rate):
            _add_other(channels, amt)


def _utc_to_ve_str(dt: Optional[datetime]) -> str:
    if not dt:
        return ""
    return (dt - timedelta(hours=4)).strftime("%Y-%m-%d %H:%M:%S")


def _ve_str(dt: Optional[datetime]) -> str:
    if not dt:
        return ""
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _q_match(q: str, *values: object) -> bool:
    if not q:
        return True
    needle = q.strip().lower()
    if not needle:
        return True
    return any(needle in str(v or "").lower() for v in values)


def build_daily_flow(
    session: Session,
    *,
    target_date: date,
    scope: str = "all",
    operator: str = "",
    q: str = "",
    can_view_all: bool = False,
) -> dict:
    """构建每日收款流水（销售、退款、回款、报价单；不含费用）。"""
    normalized_scope = (scope or "all").strip().lower()
    if normalized_scope not in VALID_SCOPES:
        normalized_scope = "all"

    start_ve = datetime.combine(target_date, datetime.min.time())
    end_ve = start_ve + timedelta(days=1)
    start_utc = start_ve + timedelta(hours=4)
    end_utc = end_ve + timedelta(hours=4)

    fallback_rate = float(fx.get_effective_rate(session=session).rate) or 1.0

    # 搜索单号/客户/参考号时跨全部日期查找（例如今天补查往日的 M-00001）；
    # 未输入搜索词时严格按所选营业日过滤。
    search_active = bool((q or "").strip())

    order_filters = [Order.status.notin_(["CANCELLED", "OPENING"])]
    refund_filters = []
    repayment_filters = [ClientPaymentRecord.voided_at.is_(None)]
    quote_filters = []
    if not search_active:
        order_filters.extend(
            [Order.created_at >= start_ve, Order.created_at < end_ve]
        )
        refund_filters.extend(
            [
                OrderRefundRecord.created_at >= start_ve,
                OrderRefundRecord.created_at < end_ve,
            ]
        )
        repayment_filters.extend(
            [
                ClientPaymentRecord.timestamp >= start_utc,
                ClientPaymentRecord.timestamp < end_utc,
            ]
        )
        quote_filters.extend(
            [
                QuotationRecord.timestamp >= start_utc,
                QuotationRecord.timestamp < end_utc,
            ]
        )
    else:
        needle = f"%{q.strip()}%"
        order_filters.append(
            or_(
                Order.order_no.ilike(needle),
                Order.client_name.ilike(needle),
                Order.operator.ilike(needle),
                Order.payment_method.ilike(needle),
            )
        )
        matched_order_ids_sq = select(Order.id).where(
            Order.status.notin_(["CANCELLED", "OPENING"]),
            or_(
                Order.order_no.ilike(needle),
                Order.client_name.ilike(needle),
            ),
        )
        refund_filters.append(
            or_(
                OrderRefundRecord.created_by.ilike(needle),
                OrderRefundRecord.refund_method.ilike(needle),
                OrderRefundRecord.refund_reference.ilike(needle),
                OrderRefundRecord.order_id.in_(matched_order_ids_sq),
            )
        )
        repayment_order_alloc_sq = select(ClientPaymentAllocation.payment_id).where(
            ClientPaymentAllocation.order_id.in_(matched_order_ids_sq)
        )
        repayment_filters.append(
            or_(
                ClientPaymentRecord.client_name.ilike(needle),
                ClientPaymentRecord.reference_no.ilike(needle),
                ClientPaymentRecord.operator.ilike(needle),
                ClientPaymentRecord.payment_method.ilike(needle),
                ClientPaymentRecord.notes.ilike(needle),
                ClientPaymentRecord.id.in_(repayment_order_alloc_sq),
            )
        )
        quote_filters.append(
            or_(
                QuotationRecord.quotation_no.ilike(needle),
                QuotationRecord.client_name.ilike(needle),
                QuotationRecord.operator.ilike(needle),
            )
        )

    search_limit = 500 if search_active else None
    order_query = select(Order).where(*order_filters).order_by(Order.created_at.desc(), Order.id.desc())
    refund_query = select(OrderRefundRecord).where(*refund_filters).order_by(OrderRefundRecord.created_at.desc(), OrderRefundRecord.id.desc())
    repayment_query = select(ClientPaymentRecord).where(*repayment_filters).order_by(ClientPaymentRecord.timestamp.desc(), ClientPaymentRecord.id.desc())
    quote_query = select(QuotationRecord).where(*quote_filters).order_by(QuotationRecord.timestamp.desc(), QuotationRecord.id.desc())
    if search_limit is not None:
        order_query = order_query.limit(search_limit)
        refund_query = refund_query.limit(search_limit)
        repayment_query = repayment_query.limit(search_limit)
        quote_query = quote_query.limit(search_limit)

    orders_all = session.exec(order_query).all()
    refunds_all = session.exec(refund_query).all()
    repayments_all = session.exec(repayment_query).all()
    quotes_all = session.exec(quote_query).all()

    # 收集操作员列表（筛选前）
    operator_set = set()
    for o in orders_all:
        if (o.operator or "").strip():
            operator_set.add(o.operator.strip())
    for r in refunds_all:
        if (r.created_by or "").strip():
            operator_set.add(r.created_by.strip())
    for p in repayments_all:
        if (p.operator or "").strip():
            operator_set.add(p.operator.strip())
    for qt in quotes_all:
        if (qt.operator or "").strip():
            operator_set.add(qt.operator.strip())
    operators = sorted(operator_set)

    op_filter = (operator or "").strip()
    if not can_view_all:
        # 仅本人范围的收银员连其他收银员用户名也不暴露。
        operators = [op_filter] if op_filter else []
    if op_filter:
        orders_all = [o for o in orders_all if (o.operator or "").strip() == op_filter]
        refunds_all = [r for r in refunds_all if (r.created_by or "").strip() == op_filter]
        repayments_all = [p for p in repayments_all if (p.operator or "").strip() == op_filter]
        quotes_all = [qt for qt in quotes_all if (qt.operator or "").strip() == op_filter]

    # 预加载关联订单（处理跨日退款）
    order_map: dict[int, Order] = {o.id: o for o in orders_all if o.id is not None}
    missing_order_ids = {
        r.order_id for r in refunds_all if r.order_id and r.order_id not in order_map
    }
    if missing_order_ids:
        for o in session.exec(select(Order).where(Order.id.in_(missing_order_ids))).all():
            order_map[o.id] = o

    # 旧单成交实收兜底时仅对确实缺少 paid_at_sale_usd 的订单查询后续回款核销，避免全表聚合。
    legacy_order_ids = [
        o.id
        for o in orders_all
        if o.id is not None
        and abs(float(getattr(o, "paid_at_sale_usd", 0) or 0)) < 0.005
        and (o.payment_status or "").upper() in ("PAID", "PARTIAL")
    ]
    allocated_by_order: dict[int, float] = {}
    if legacy_order_ids:
        active_alloc_rows = session.exec(
            select(
                ClientPaymentAllocation.order_id,
                func.sum(ClientPaymentAllocation.amount_usd),
            )
            .join(
                ClientPaymentRecord,
                ClientPaymentRecord.id == ClientPaymentAllocation.payment_id,
            )
            .where(
                ClientPaymentRecord.voided_at.is_(None),
                ClientPaymentAllocation.order_id.in_(legacy_order_ids),
            )
            .group_by(ClientPaymentAllocation.order_id)
        ).all()
        allocated_by_order = {
            int(order_id): float(allocated or 0)
            for order_id, allocated in active_alloc_rows
            if order_id is not None
        }
    same_day_order_ids = {o.id for o in orders_all if o.id is not None}

    # 预加载订单商品明细（跨日期搜索时只加载命中当前筛选的订单）
    items_by_order: dict[int, list[dict]] = {}
    if search_active:
        item_order_ids = [
            o.id
            for o in orders_all
            if o.id is not None
            and _matches_scope(_source_scope(o), normalized_scope)
            and _q_match(q, o.order_no, o.client_name, o.operator, o.payment_method)
        ]
    else:
        item_order_ids = [o.id for o in orders_all if o.id is not None]
    if item_order_ids:
        for item in session.exec(
            select(OrderItem).where(OrderItem.order_id.in_(item_order_ids))
        ).all():
            base_sub = item_base_usd(item)
            items_by_order.setdefault(item.order_id, []).append(
                {
                    "id": item.id,
                    "code": item.code,
                    "name": item.name,
                    "quantity": float(item.quantity or 0),
                    "unit_code": item.unit_code or "",
                    "price_usd": round(float(item.price_usd or 0), 2),
                    "base_subtotal_usd": round(float(base_sub or 0), 2),
                    "subtotal_usd": round(float(item.subtotal_usd or 0), 2),
                }
            )

    quotes_visible = normalized_scope in ("all", "presupuesto", "mayor")
    converted_order_ids = {
        qt.converted_order_id
        for qt in quotes_all
        if qt.converted_order_id
        and quotes_visible
        and _q_match(q, qt.quotation_no, qt.client_name, qt.operator)
    }
    converted_order_nos: dict[int, str] = {}
    if converted_order_ids:
        for o in session.exec(
            select(Order).where(Order.id.in_(converted_order_ids))
        ).all():
            converted_order_nos[o.id] = o.order_no or ""

    # 预加载回款核销来源渠道
    repay_ids = [p.id for p in repayments_all if p.id is not None]
    allocs_by_payment: dict[int, list[ClientPaymentAllocation]] = {}
    if repay_ids:
        for alloc in session.exec(
            select(ClientPaymentAllocation).where(
                ClientPaymentAllocation.payment_id.in_(repay_ids)
            )
        ).all():
            allocs_by_payment.setdefault(alloc.payment_id, []).append(alloc)
    alloc_order_ids = {
        a.order_id for lst in allocs_by_payment.values() for a in lst if a.order_id
    }
    alloc_order_info: dict[int, tuple[str, str]] = {}
    if alloc_order_ids:
        for o in session.exec(select(Order).where(Order.id.in_(alloc_order_ids))).all():
            alloc_order_info[o.id] = (_source_scope(o), o.order_no or "")

    # 预加载退款不含税基础金额（跨日期搜索时只计算命中当前筛选的退款，
    # 避免对整段历史退款逐条查明细）
    if search_active:
        refunds_for_base = []
        for r in refunds_all:
            orig = order_map.get(r.order_id)
            src = _source_scope(orig) if orig is not None else "detal"
            if not _matches_scope(src, normalized_scope):
                continue
            order_no = orig.order_no if orig else f"#{r.order_id}"
            client_name = (orig.client_name if orig else "") or ""
            if not _q_match(
                q, order_no, client_name, r.created_by, r.refund_method, r.refund_reference
            ):
                continue
            refunds_for_base.append(r)
    else:
        refunds_for_base = refunds_all
    refund_base_map: dict[int, float] = {}
    for r in refunds_for_base:
        if r.id is not None:
            refund_base_map[r.id] = float(refund_breakdown(session, [r])["base"])

    # 分维度小计（始终基于当天全量，供顶部卡片对照 Facturación vs Detal vs Mayor）
    subtotals_raw = {
        key: {
            "key": key,
            "sales_usd": 0.0,
            "sales_base_usd": 0.0,
            "iva_usd": 0.0,
            "igtf_usd": 0.0,
            "refunds_usd": 0.0,
            "refund_base_usd": 0.0,
            "collected_usd": 0.0,
            "credit_usd": 0.0,
            "tickets": 0,
        }
        for key in ("fiscal", "detal", "mayor", "total")
    }
    for o in orders_all:
        src = _source_scope(o)
        sale_total = float(o.total_usd or 0)
        sale_base = float(o.base_amount_usd or 0)
        iva = float(o.tax_amount_usd or 0)
        igtf = float(o.igtf_amount_usd or 0)
        paid = _order_paid_at_sale(o, allocated_by_order)
        # 纳入当天全额退款原单的初始赊账，确保后续减去同日 r_debt 时正确归零而不误扣其他订单。
        credit = max(0.0, sale_total - paid) if src == "mayor" else 0.0
        for bucket_key in (src, "total"):
            b = subtotals_raw[bucket_key]
            b["sales_usd"] += sale_total
            b["sales_base_usd"] += sale_base
            b["iva_usd"] += iva
            b["igtf_usd"] += igtf
            b["collected_usd"] += paid
            b["credit_usd"] += credit
            if o.status != "REFUNDED":
                b["tickets"] += 1

    for r in refunds_all:
        orig = order_map.get(r.order_id)
        src = _source_scope(orig) if orig is not None else "detal"
        r_total = float(r.refund_amount_usd or 0)
        r_base = float(refund_base_map.get(r.id, r_total))
        r_paid = float(r.returned_paid_usd or 0)
        r_debt = float(getattr(r, "reversed_debt_usd", 0) or 0)
        for bucket_key in (src, "total"):
            b = subtotals_raw[bucket_key]
            b["refunds_usd"] += r_total
            b["refund_base_usd"] += r_base
            b["collected_usd"] -= r_paid
            if src == "mayor" and r.order_id in same_day_order_ids:
                b["credit_usd"] = max(0.0, b["credit_usd"] - r_debt)

    for p in repayments_all:
        amt = float(p.amount_usd or 0)
        subtotals_raw["total"]["collected_usd"] += amt
        allocs = allocs_by_payment.get(p.id, [])
        if allocs:
            for a in allocs:
                src, _ = alloc_order_info.get(a.order_id, ("detal", ""))
                subtotals_raw[src]["collected_usd"] += float(a.amount_usd or 0)
        else:
            subtotals_raw["mayor"]["collected_usd"] += amt

    scope_subtotals = []
    for key in ("fiscal", "detal", "mayor", "total"):
        b = subtotals_raw[key]
        scope_subtotals.append(
            {
                "key": key,
                "sales_usd": round(b["sales_usd"], 2),
                "sales_base_usd": round(b["sales_base_usd"], 2),
                "iva_usd": round(b["iva_usd"], 2),
                "igtf_usd": round(b["igtf_usd"], 2),
                "refunds_usd": round(b["refunds_usd"], 2),
                "refund_base_usd": round(b["refund_base_usd"], 2),
                "net_total_usd": round(b["sales_usd"] - b["refunds_usd"], 2),
                "net_sales_usd": round(b["sales_base_usd"] - b["refund_base_usd"], 2),
                "collected_usd": round(b["collected_usd"], 2),
                "credit_usd": round(b["credit_usd"], 2),
                "tickets": int(b["tickets"]),
            }
        )
    if search_active:
        # 跨日期搜索时不再返回“当日分维度小计”，避免把全历史命中混成某天小计。
        scope_subtotals = []

    # 按当前 scope + 搜索词 q 过滤明细与资金渠道
    channels = _empty_channels()
    order_rows = []
    refund_rows = []
    repayment_rows = []
    quote_rows = []
    timeline = []

    gross_total = 0.0
    gross_base = 0.0
    iva_total = 0.0
    igtf_total = 0.0
    refunds_total = 0.0
    refunds_base = 0.0
    returned_paid_total = 0.0
    paid_at_sale_total = 0.0
    repaid_total = 0.0
    credit_total = 0.0
    tickets_count = 0

    for o in orders_all:
        src = _source_scope(o)
        if not _matches_scope(src, normalized_scope):
            continue
        if not _q_match(q, o.order_no, o.client_name, o.operator, o.payment_method):
            continue
        sale_total = float(o.total_usd or 0)
        sale_base = float(o.base_amount_usd or 0)
        iva = float(o.tax_amount_usd or 0)
        igtf = float(o.igtf_amount_usd or 0)
        paid = _order_paid_at_sale(o, allocated_by_order)
        gross_total += sale_total
        gross_base += sale_base
        iva_total += iva
        igtf_total += igtf
        paid_at_sale_total += paid
        if src == "mayor":
            credit_total += max(0.0, sale_total - paid)
        if o.status != "REFUNDED":
            tickets_count += 1
        _apply_order_to_channels(channels, o, fallback_rate, allocated_by_order)
        ts = _ve_str(o.created_at)
        items = items_by_order.get(o.id, [])
        row = {
            "id": o.id,
            "order_no": o.order_no,
            "created_at": ts,
            "client_name": o.client_name or "",
            "operator": o.operator or "",
            "source_scope": src,
            "is_fiscal_readonly": src == "fiscal",
            "payment_method": o.payment_method or "",
            "status": o.status,
            "payment_status": o.payment_status,
            "bcv_rate": round(float(o.bcv_rate or 0), 4),
            "base_amount_usd": round(sale_base, 2),
            "tax_amount_usd": round(iva, 2),
            "igtf_amount_usd": round(igtf, 2),
            "gross_amount_usd": round(float(o.gross_amount_usd or 0), 2),
            "discount_amount_usd": round(float(o.discount_amount_usd or 0), 2),
            "client_discount_percent": round(float(o.client_discount_percent or 0), 2),
            "total_usd": round(sale_total, 2),
            "paid_at_sale_usd": round(paid, 2),
            "items_count": len(items),
            "items": items,
        }
        order_rows.append(row)
        timeline.append(
            {
                "id": f"sale-{o.id}",
                "type": "SALE",
                "source_scope": src,
                "is_fiscal_readonly": src == "fiscal",
                "created_at": ts,
                "ref": o.order_no,
                "party": o.client_name or "",
                "method": o.payment_method or "",
                "operator": o.operator or "",
                "amount_usd": round(sale_total, 2),
                "base_usd": round(sale_base, 2),
                "order_id": o.id,
                "note": o.status if o.status == "REFUNDED" else "",
            }
        )

    for r in refunds_all:
        orig = order_map.get(r.order_id)
        src = _source_scope(orig) if orig is not None else "detal"
        if not _matches_scope(src, normalized_scope):
            continue
        order_no = orig.order_no if orig else f"#{r.order_id}"
        client_name = (orig.client_name if orig else "") or ""
        if not _q_match(q, order_no, client_name, r.created_by, r.refund_method, r.refund_reference):
            continue
        r_total = float(r.refund_amount_usd or 0)
        r_base = float(refund_base_map.get(r.id, r_total))
        r_paid = float(r.returned_paid_usd or 0)
        r_debt = float(getattr(r, "reversed_debt_usd", 0) or 0)
        refunds_total += r_total
        refunds_base += r_base
        returned_paid_total += r_paid
        if src == "mayor" and r.order_id in same_day_order_ids:
            credit_total = max(0.0, credit_total - r_debt)
        _apply_refund_to_channels(channels, r, orig, fallback_rate)
        ts = _ve_str(r.created_at)
        refund_rows.append(
            {
                "id": r.id,
                "order_id": r.order_id,
                "order_no": order_no,
                "client_name": client_name,
                "created_at": ts,
                "source_scope": src,
                "is_fiscal_readonly": src == "fiscal",
                "refund_amount_usd": round(r_total, 2),
                "refund_base_usd": round(r_base, 2),
                "returned_paid_usd": round(r_paid, 2),
                "reversed_debt_usd": round(r_debt, 2),
                "refund_method": r.refund_method or "",
                "refund_reference": r.refund_reference or "",
                "created_by": r.created_by or "",
            }
        )
        timeline.append(
            {
                "id": f"refund-{r.id}",
                "refund_id": r.id,
                "type": "REFUND",
                "source_scope": src,
                "is_fiscal_readonly": src == "fiscal",
                "created_at": ts,
                "ref": order_no,
                "party": client_name,
                "method": r.refund_method or "",
                "operator": r.created_by or "",
                "amount_usd": round(-r_total, 2),
                "base_usd": round(-r_base, 2),
                "order_id": r.order_id,
                "note": r.refund_reference or "",
            }
        )

    # 回款与支出在 scope="all" 或 "presupuesto" 下展示（按核销单据归属过滤）
    for p in repayments_all:
        allocs = allocs_by_payment.get(p.id, [])
        p_total = float(p.amount_usd or 0)
        amt = p_total
        applied_order_nos = []
        if allocs:
            matched_allocs = [
                (a, alloc_order_info.get(a.order_id, ("detal", ""))[0])
                for a in allocs
                if _matches_scope(
                    alloc_order_info.get(a.order_id, ("detal", ""))[0], normalized_scope
                )
            ]
            if not matched_allocs:
                continue
            primary_scope = next(
                (src for _, src in matched_allocs if src == normalized_scope),
                matched_allocs[0][1],
            )
            applied_order_nos = [
                alloc_order_info.get(a.order_id, ("", ""))[1]
                for a, _ in matched_allocs
                if alloc_order_info.get(a.order_id, ("", ""))[1]
            ]
            # 单维度（Fiscal / Detal / Mayor / Presupuesto）只计入核销到该维度
            # 单据的部分，不能把一笔跨维度回款整笔塞给小计。
            if normalized_scope != "all":
                amt = sum(float(a.amount_usd or 0) for a, _ in matched_allocs)
        else:
            primary_scope = "mayor"
            if normalized_scope not in ("all", "presupuesto", "mayor"):
                continue
        if amt <= 0.004:
            continue
        if not _q_match(
            q,
            p.client_name,
            p.reference_no,
            p.operator,
            p.payment_method,
            p.notes,
            ", ".join(applied_order_nos),
        ):
            continue
        scaled = (amt / p_total) if p_total > 0 else 1.0
        repaid_total += amt
        _apply_repayment_to_channels(channels, p, fallback_rate, scale=scaled)
        ts = _utc_to_ve_str(p.timestamp)
        repayment_rows.append(
            {
                "id": p.id,
                "created_at": ts,
                "client_name": p.client_name or "",
                "amount_usd": round(amt, 2),
                "original_currency": (p.original_currency or "USD").upper(),
                "original_amount": round(float(p.original_amount or 0) * scaled, 2),
                "bcv_rate": round(float(p.bcv_rate or 0), 4),
                "payment_method": p.payment_method or "",
                "reference_no": p.reference_no or "",
                "operator": p.operator or "",
                "notes": p.notes or "",
                "orders": applied_order_nos,
            }
        )
        timeline.append(
            {
                "id": f"repay-{p.id}",
                "payment_id": p.id,
                "type": "REPAYMENT",
                "source_scope": primary_scope,
                "is_fiscal_readonly": False,
                "created_at": ts,
                "ref": p.reference_no or f"AB-{p.id}",
                "party": p.client_name or "",
                "method": p.payment_method or "",
                "operator": p.operator or "",
                "amount_usd": round(amt, 2),
                "base_usd": round(amt, 2),
                "order_id": None,
                "note": ", ".join(applied_order_nos),
            }
        )

    # Cotizaciones (报价单) 只是报价动作，不产生收款/库存/应收，不进销售与渠道合计；
    # 单独列在 quotes 中供日结查看。当前系统报价只从 Mayor 生成，
    # 因此在 fiscal / detal 维度下不出现。
    if normalized_scope in ("all", "presupuesto", "mayor"):
        for qt in quotes_all:
            if not _q_match(q, qt.quotation_no, qt.client_name, qt.operator):
                continue
            try:
                raw_items = json.loads(qt.items_json or "[]")
            except (TypeError, ValueError):
                raw_items = []
            if not isinstance(raw_items, list):
                raw_items = []
            items = []
            for it in raw_items:
                if not isinstance(it, dict):
                    continue
                items.append(
                    {
                        "code": str(it.get("code") or ""),
                        "name": str(it.get("name") or ""),
                        "quantity": float(it.get("quantity") or 0),
                        "unit_code": it.get("unit_code") or None,
                        "price_usd": round(float(it.get("price") or 0), 4),
                        "subtotal_usd": round(float(it.get("subtotal") or 0), 2),
                    }
                )
            quote_rows.append(
                {
                    "id": qt.id,
                    "created_at": _utc_to_ve_str(qt.timestamp),
                    "quotation_no": qt.quotation_no or "",
                    "client_name": qt.client_name or "",
                    "operator": qt.operator or "",
                    "total_usd": round(float(qt.total_usd or 0), 2),
                    "total_bs": round(float(qt.total_bs or 0), 2),
                    "bcv_rate": round(float(qt.bcv_rate or 0), 4),
                    "items_count": len(items),
                    "items": items,
                    "status": "CONVERTED" if qt.converted_order_id else "QUOTE",
                    "converted_order_id": qt.converted_order_id,
                    "converted_order_no": converted_order_nos.get(qt.converted_order_id, ""),
                }
            )

    timeline.sort(key=lambda row: row["created_at"], reverse=True)

    channel_list = []
    for key, currency in CHANNEL_DEFS:
        amt = round(channels[key]["amount"], 2)
        amt_usd = round(channels[key]["amount_usd"], 2)
        channel_list.append(
            {
                "key": key,
                "currency": currency,
                "amount": amt,
                "amount_usd": amt_usd,
                "has_movement": abs(amt) >= 0.005 or abs(amt_usd) >= 0.005,
            }
        )
    other_amt = round(channels["other"]["amount"], 2)
    other_usd = round(channels["other"]["amount_usd"], 2)
    if abs(other_amt) >= 0.005 or abs(other_usd) >= 0.005:
        # 只在旧数据确实存在无法归类的实收时展示，正常营业日保持 8 个固定渠道。
        channel_list.append(
            {
                "key": "other",
                "currency": "USD",
                "amount": other_amt,
                "amount_usd": other_usd,
                "has_movement": True,
            }
        )

    collected_total = paid_at_sale_total + repaid_total - returned_paid_total
    return {
        "date": target_date.isoformat(),
        "scope": normalized_scope,
        "operator": op_filter,
        "bcv_rate": round(fallback_rate, 4),
        "can_view_all": bool(can_view_all),
        "search_all_dates": search_active,
        "operators": operators,
        "scope_subtotals": scope_subtotals,
        "summary": {
            "gross_total_usd": round(gross_total, 2),
            "gross_base_usd": round(gross_base, 2),
            "iva_usd": round(iva_total, 2),
            "igtf_usd": round(igtf_total, 2),
            "refunds_total_usd": round(refunds_total, 2),
            "refunds_base_usd": round(refunds_base, 2),
            "net_total_usd": round(gross_total - refunds_total, 2),
            "net_base_usd": round(gross_base - refunds_base, 2),
            "collected_usd": round(collected_total, 2),
            "paid_at_sale_usd": round(paid_at_sale_total, 2),
            "repaid_usd": round(repaid_total, 2),
            "wholesale_credit_usd": round(credit_total, 2),
            "quotes_count": len(quote_rows),
            "tickets": tickets_count,
            # 整单退款的订单仍按毛额计入 gross/refunds 但不计票数，
            # 客单价必须用净额，否则会把已退订单的金额摊到剩余票上。
            "avg_ticket_total_usd": (
                round((gross_total - refunds_total) / tickets_count, 2)
                if tickets_count
                else 0.0
            ),
            "avg_ticket_base_usd": (
                round((gross_base - refunds_base) / tickets_count, 2)
                if tickets_count
                else 0.0
            ),
        },
        "channels": channel_list,
        "timeline": timeline,
        "orders": order_rows,
        "refunds": refund_rows,
        "repayments": repayment_rows,
        "quotes": quote_rows,
    }
