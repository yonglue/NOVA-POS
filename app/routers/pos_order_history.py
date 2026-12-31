"""POS 订单历史路由：全量列表、移动端分页与明细序列化。

数据范围纪律：
- 没有 sales:history_all 只能看本人开的单（_scope_pos_orders / _scope_condition）；
- 客户账单（client_id）不自动扩大范围：只有具备 fiado:pay、financial:view
  或全店历史权限的岗位才能跨收银员查看；
- 客户 PII（电话/RIF/地址）需要 clients:pii；成本价需要 cost 权限。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
import json
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from sqlalchemy import and_, case, func
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission, has_permission
from app.fiscal.models import FiscalDocument
from app.i18n import t
from app.models import Client, Order, OrderItem, Product
from app.services.data_visibility import can_read_cost
from app.services.quantity import unit_allows_decimal_map
from app.services.receivables import business_today
from app.services.search import order_search_clauses


router = APIRouter(tags=["POS 收银"])


def _serialize_order_items(
    session: Session, orders: list[Order], actor: Actor
) -> dict[int, list[dict]]:
    part_ids = {
        item.part_id
        for order in orders
        for item in order.items
        if item.part_id is not None
    }
    parts_by_id = {}
    if part_ids:
        parts_by_id = {
            part.id: part
            for part in session.exec(
                select(Product).where(Product.id.in_(part_ids))
            ).all()
        }

    unit_decimal_map = unit_allows_decimal_map(session)
    serialized = {}
    for order in orders:
        serialized[order.id] = []
        # 审计批次5 W6：IGTF 分摊按「行商品金额 base+tax」占比，
        # 与 process_refund_transactions 的实退公式一致，多税率混单下
        # 弹窗显示的待退金额才不会和实退金额对不上。
        def _line_base_usd(row: OrderItem) -> Decimal:
            raw = row.base_subtotal_usd if row.base_subtotal_usd is not None else row.subtotal_usd
            return max(Decimal("0.00"), Decimal(str(raw or 0)))

        total_goods = sum(
            (
                _line_base_usd(row) + max(Decimal("0.00"), Decimal(str(row.tax_subtotal_usd or 0)))
                for row in order.items
            ),
            Decimal("0.00"),
        ) or sum(
            (max(Decimal("0.00"), Decimal(str(row.subtotal_usd or 0))) for row in order.items),
            Decimal("0.00"),
        )
        igtf_total = max(Decimal("0.00"), Decimal(str(order.igtf_amount_usd or 0)))
        for item in order.items:
            part = parts_by_id.get(item.part_id)
            unit_code = (item.unit_code or "").strip().casefold()
            base_unit = (part.base_unit if part else "个") or "个"
            packaging_unit = (part.packaging_unit if part else "Unidad") or "Unidad"
            is_packaging = unit_code in {"box", "packaging"} or (
                unit_code
                and unit_code == packaging_unit.strip().casefold()
                and unit_code != base_unit.strip().casefold()
            )
            line_base = _line_base_usd(item)
            line_tax = max(Decimal("0.00"), Decimal(str(item.tax_subtotal_usd or 0)))
            line_goods = line_base + line_tax
            igtf_share = (
                igtf_total * line_goods / total_goods
                if total_goods > Decimal("0.00") else Decimal("0.00")
            )
            refundable_usd = (
                line_goods + igtf_share - Decimal(str(item.refunded_amount_usd or 0))
            )
            serialized[order.id].append({
                "item_id": item.id,
                "code": item.code,
                "name": item.name,
                "quantity": item.quantity,
                "base_quantity": item.base_quantity or item.quantity,
                "unit_code": item.unit_code,
                "unit_label": packaging_unit if is_packaging else base_unit,
                "base_unit_allows_decimal": bool(
                    unit_decimal_map.get(str(base_unit).strip().casefold(), False)
                ),
                "price": item.price_usd,
                "subtotal_usd": item.subtotal_usd,
                "refundable_amount_usd": float(
                    max(Decimal("0.00"), refundable_usd).quantize(Decimal("0.01"))
                ),
                "refunded_quantity": item.refunded_quantity or 0,
                "refundable_quantity": max(
                    0, item.quantity - (item.refunded_quantity or 0)
                ),
                **({"cost_price": item.cost_price_usd} if can_read_cost(actor) else {}),
            })
    return serialized


def _can_view_all_sales(actor: Actor) -> bool:
    """全店销售历史权限；没有它只能看本人开的单。"""
    return has_permission(actor, "sales:history_all")


def _can_view_client_pii(actor: Actor) -> bool:
    """销售历史里的客户电话/RIF/地址等 PII 字段。"""
    return has_permission(actor, "clients:pii")


def _load_fiscal_docs_by_order(
    session: Session, orders: list[Order]
) -> dict[int, FiscalDocument]:
    """批量关联已开票税控凭证，避免前端补打或移动端列表丢票号。"""
    fiscal_by_order: dict[int, FiscalDocument] = {}
    order_ids = [o.id for o in orders if o.id is not None]
    if order_ids:
        fiscal_docs = session.exec(
            select(FiscalDocument)
            .where(FiscalDocument.order_id.in_(order_ids))
            .where(FiscalDocument.status.in_(("ISSUED", "MANUAL_ENTERED")))
            .order_by(FiscalDocument.id.desc())
        ).all()
        for doc in fiscal_docs:
            if doc.order_id is not None and doc.order_id not in fiscal_by_order:
                fiscal_by_order[doc.order_id] = doc
    return fiscal_by_order


def _custom_channel_labels_map(orders) -> dict[int, dict]:
    """每单的自定义支付渠道名称快照：{order_id: {"custom_3": "Cashea"}}。"""
    result: dict[int, dict] = {}
    for order in orders:
        raw = getattr(order, "custom_payment_labels", None)
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if isinstance(data, dict) and data:
            result[order.id] = {str(k): str(v) for k, v in data.items()}
    return result


def _scope_pos_orders(stmt, actor: Actor):
    if _can_view_all_sales(actor):
        return stmt
    return stmt.where(Order.operator == actor.username)


def _scope_condition(actor: Actor):
    """给聚合查询用的 WHERE 条件；None = 全店。"""
    return None if _can_view_all_sales(actor) else Order.operator == actor.username


@router.get("/api/pos/orders")
def get_pos_orders(
    date: Optional[str] = Query(None, description="可选筛选日期，格式 YYYY-MM-DD"),
    q: Optional[str] = Query(None, description="搜索单号或客户名"),
    sale_mode: Optional[str] = None,
    sales_channel: Optional[str] = None,
    include_fiscal: bool = False,
    limit: int = Query(200, ge=1, le=500, description="返回条数限制"),
    offset: int = Query(0, ge=0, description="跳过条数，用于翻页"),
    response: Response = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access"))
):
    stmt = (
        select(Order)
        .where(Order.status != "OPENING")
        .options(selectinload(Order.items))
        .order_by(Order.id.desc())
    )
    # 没有 sales:history_all 时只返回本人开的单，避免收银员看到全店销售。
    stmt = _scope_pos_orders(stmt, actor)
    if sales_channel:
        channels = [sales_channel]
        if include_fiscal and sales_channel != "fiscal":
            channels.append("fiscal")
        stmt = stmt.where(Order.sales_channel.in_(channels))
    elif sale_mode:
        # 兼容旧客户端；新前端统一按 sales_channel 过滤。
        stmt = stmt.where(Order.sale_mode == sale_mode)
    
    if date:
        try:
            start = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        stmt = stmt.where(
            Order.created_at >= start,
            Order.created_at < start + timedelta(days=1),
        )

    # 统一搜索：单号 / 客户名 / 明细商品（词序无关、去重音、忽略横杠）
    if q:
        clauses = order_search_clauses(
            Order, OrderItem, q, regexp=session.get_bind().dialect.name == "postgresql"
        )
        if clauses:
            stmt = stmt.where(and_(*clauses))

    # 统一分页（含搜索场景），避免大库无上限查询拖慢接口。
    # X-Total-Count 让前端知道还有多少页，不用靠「返回不足 limit 条」猜。
    total = session.exec(select(func.count()).select_from(stmt.order_by(None).subquery())).one()
    # 兜底：有的内部调用/测试直接以函数方式调用本路由，不经过 FastAPI 参数解析，
    # offset 会保持默认的 Query 对象。类型不对就按第一页处理。
    page_offset = offset if isinstance(offset, int) else 0
    if response is not None and hasattr(response, "headers"):
        response.headers["X-Total-Count"] = str(int(total or 0))
    stmt = stmt.offset(page_offset).limit(limit)

    orders = session.exec(stmt).all()

    fiscal_by_order = _load_fiscal_docs_by_order(session, orders)

    items_by_order = _serialize_order_items(session, orders, actor)
    custom_labels_by_order = _custom_channel_labels_map(orders)
    can_view_pii = _can_view_client_pii(actor)
    result = []
    for o in orders:
        time_str = o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else ""
        fiscal_doc = fiscal_by_order.get(o.id)

        result.append({
            "orderId": o.order_no,
            "dbId": o.id,
            "clientId": o.client_id,
            "clientName": o.client_name,
            "grossAmountUsd": o.gross_amount_usd,
            "discountAmountUsd": o.discount_amount_usd,
            "clientDiscountPercent": o.client_discount_percent,
            "baseAmountUsd": o.base_amount_usd,
            "taxAmountUsd": o.tax_amount_usd,
            "igtfAmountUsd": o.igtf_amount_usd,
            "totalUsd": o.total_usd,
            "paymentMethod": o.payment_method,
            "sale_mode": o.sale_mode,
            "sales_channel": o.sales_channel,
            "document_kind": o.document_kind,
            "billing_status": o.billing_status,
            "paymentReference": o.payment_reference,
            "pagoMovilReference": o.pago_movil_reference_norm,
            "pagoMovilAmountBs": float(o.pago_movil_amount_bs or 0),
            "pagoMovilVerified": bool(o.pago_movil_verified),
            "pagoMovilVerifiedBy": o.pago_movil_verified_by,
            "pagoMovilVerifiedAt": (
                o.pago_movil_verified_at.strftime("%Y-%m-%d %H:%M:%S")
                if o.pago_movil_verified_at
                else None
            ),
            "paymentSplits": json.loads(o.payment_splits) if o.payment_splits else None,
            "customPaymentChannels": custom_labels_by_order.get(o.id, {}),
            "bcvRate": o.bcv_rate,
            "status": o.status,
            "payment_status": o.payment_status,
            "paid_amount_usd": o.paid_amount_usd,
            "due_date": o.due_date.strftime("%Y-%m-%d") if o.due_date else None,
            "paymentTermsDays": o.payment_terms_days,
            "client_id": o.client_id,
            "payment_terms_days": o.payment_terms_days,
            "delivery_date": o.delivery_date.isoformat() if o.delivery_date else None,
            "delivery_address": o.delivery_address if can_view_pii else None,
            "client_ref": o.client_ref if can_view_pii else None,
            "client_rif": ((fiscal_doc.client_rif if fiscal_doc else None) or o.client_rif) if can_view_pii else None,
            "fiscal_invoice_no": fiscal_doc.fiscal_invoice_no if fiscal_doc else None,
            "fiscal_control_no": fiscal_doc.fiscal_control_no if fiscal_doc else None,
            "fiscal_serial": fiscal_doc.fiscal_serial if fiscal_doc else None,
            "change_usd": o.change_usd,
            "total_usd": o.total_usd,
            "refundedAmountUsd": round(
                sum(float(item.refunded_amount_usd or 0) for item in o.items), 2
            ),
            "refund_status": (
                "FULL" if o.status == "REFUNDED"
                else "PARTIAL" if any(float(item.refunded_amount_usd or 0) > 0 for item in o.items)
                else None
            ),
            "time": time_str,
            "created_at": time_str,
            "operator": o.operator,
            "items": items_by_order[o.id],
        })
    return result


@router.get("/api/pos/orders/paginated")
def get_pos_orders_paginated(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = None,
    status: str = "ALL",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    sale_mode: Optional[str] = None,
    client_id: Optional[int] = Query(None, description="客户账单：只返回该客户全部单据"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """移动端流水列表分页：服务端过滤 + 今日聚合 + 内联 client_phone。"""

    base = select(Order).where(Order.status != "OPENING")
    if x_store_id and str(x_store_id).strip() and str(x_store_id).strip().upper() != "ALL":
        from app.services.store_context import resolve_active_store
        _store = resolve_active_store(session, actor=actor, requested=x_store_id)
        base = base.where(Order.store_id == _store.id)

    if sale_mode:
        base = base.where(Order.sale_mode == sale_mode)

    if start_date:
        try:
            sd = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        base = base.where(Order.created_at >= sd)

    if end_date:
        try:
            ed = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        base = base.where(Order.created_at < ed + timedelta(days=1))

    if q:
        clauses = order_search_clauses(
            Order, OrderItem, q, regexp=session.get_bind().dialect.name == "postgresql"
        )
        if clauses:
            base = base.where(and_(*clauses))

    # 没有 sales:history_all 时只返回本人开的单；客户账单例外，需展示该客户全部单据。
    # 审计批次3 P3：例外仅限有 fiado:pay / 全店历史的岗位；
    # 普通收银员带 client_id 也要叠加本人范围，否则可以按客户 ID 枚举全店流水。
    if client_id is not None:
        base = base.where(Order.client_id == client_id)
        if not (
            has_permission(actor, "fiado:pay")
            or has_permission(actor, "financial:view")
            or _can_view_all_sales(actor)
        ):
            base = base.where(_scope_condition(actor))
    else:
        base = _scope_pos_orders(base, actor)
    # 顶部横幅统计跟随当前日期/搜索范围（不受状态胶囊影响）。
    # 以前这里固定从今天 00:00 开始算，移动端切换日期后横幅金额不会变。
    period_rows = base.order_by(None).subquery()

    # 状态胶囊计数：基于当前日期/搜索/权限范围，但不受当前状态筛选影响。
    def _count_orders(*conditions) -> int:
        query = base
        if conditions:
            query = query.where(*conditions)
        return int(session.exec(
            select(func.count()).select_from(query.subquery())
        ).one() or 0)

    status_counts = {
        "ALL": _count_orders(),
        "UNPAID": _count_orders(
            Order.payment_status == "UNPAID", Order.status != "REFUNDED"
        ),
        "PARTIAL": _count_orders(
            Order.payment_status == "PARTIAL", Order.status != "REFUNDED"
        ),
        "PAID": _count_orders(
            Order.payment_status == "PAID", Order.status != "REFUNDED"
        ),
        "REFUNDED": _count_orders(Order.status == "REFUNDED"),
    }

    if status == "PARTIAL":
        base = base.where(Order.payment_status == "PARTIAL", Order.status != "REFUNDED")
    elif status == "UNPAID":
        base = base.where(Order.payment_status == "UNPAID", Order.status != "REFUNDED")
    elif status == "PAID":
        base = base.where(Order.payment_status == "PAID", Order.status != "REFUNDED")
    elif status == "REFUNDED":
        base = base.where(Order.status == "REFUNDED")

    total = session.exec(select(func.count()).select_from(base.subquery())).one()

    # 顶部销售金额：整单已退款的订单不计入；部分退款的订单按扣除退款后的净额计入。
    refunded_subq = (
        select(
            OrderItem.order_id.label("order_id"),
            func.coalesce(func.sum(OrderItem.refunded_amount_usd), 0.0).label("refunded_usd"),
        )
        .group_by(OrderItem.order_id)
        .subquery()
    )
    net_order_usd = period_rows.c.total_usd - func.coalesce(refunded_subq.c.refunded_usd, 0.0)
    period_count, period_sales = session.exec(
        select(
            func.count(period_rows.c.id),
            func.coalesce(
                func.sum(case((net_order_usd < 0.0, 0.0), else_=net_order_usd)),
                0.0,
            ),
        )
        .select_from(period_rows.outerjoin(refunded_subq, refunded_subq.c.order_id == period_rows.c.id))
        .where(period_rows.c.status != "REFUNDED")
    ).one()
    pending_count = session.exec(
        select(func.count(period_rows.c.id)).where(
            period_rows.c.payment_status != "PAID",
            period_rows.c.status != "REFUNDED",
        )
    ).one()
    period_unpaid = session.exec(
        select(
            period_rows.c.total_usd,
            period_rows.c.paid_amount_usd,
            func.coalesce(refunded_subq.c.refunded_usd, 0.0),
        )
        .select_from(
            period_rows.outerjoin(
                refunded_subq, refunded_subq.c.order_id == period_rows.c.id
            )
        )
        .where(
            period_rows.c.payment_status != "PAID",
            period_rows.c.status != "REFUNDED",
        )
    ).all()
    period_receivable = round(
        sum(
            max(
                0.0,
                float(total_usd or 0.0)
                - float(paid or 0.0)
                - float(refunded or 0.0),
            )
            for total_usd, paid, refunded in period_unpaid
        ),
        2,
    )

    orders = session.exec(
        base.options(selectinload(Order.items))
        .order_by(Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    # 批量补 client_phone（一次 IN 查询，不做 N+1）；无 clients:pii 不下发。
    can_view_pii = _can_view_client_pii(actor)
    client_ids = list({o.client_id for o in orders if o.client_id})
    client_phones: dict[int, Optional[str]] = {}
    if client_ids and can_view_pii:
        rows = session.exec(
            select(Client.id, Client.phone).where(Client.id.in_(client_ids))
        ).all()
        client_phones = {cid: phone for cid, phone in rows}

    fiscal_by_order = _load_fiscal_docs_by_order(session, orders)
    items_by_order = _serialize_order_items(session, orders, actor)
    custom_labels_by_order = _custom_channel_labels_map(orders)
    today_ve = business_today()
    result = []
    for o in orders:
        time_str = o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else ""
        fiscal_doc = fiscal_by_order.get(o.id)
        refunded_usd = round(
            sum(float(item.refunded_amount_usd or 0) for item in o.items), 2
        )
        # 未付金额要扣掉已退款部分；整单全退后不再有任何应收。
        if o.status == "REFUNDED":
            unpaid_usd = 0.0
        else:
            unpaid_usd = round(
                max(
                    0.0,
                    float(o.total_usd or 0.0)
                    - float(o.paid_amount_usd or 0.0)
                    - refunded_usd,
                ),
                2,
            )
        due_date_str = o.due_date.strftime("%Y-%m-%d") if o.due_date else None
        overdue_days = (
            max(0, (today_ve - o.due_date.date()).days)
            if o.due_date and unpaid_usd > 0.009
            else 0
        )
        result.append({
            "orderId": o.order_no,
            "dbId": o.id,
            "clientId": o.client_id,
            "clientName": o.client_name,
            "client_phone": client_phones.get(o.client_id) if o.client_id and can_view_pii else None,
            "client_rif": ((fiscal_doc.client_rif if fiscal_doc else None) or o.client_rif) if can_view_pii else None,
            "fiscal_invoice_no": fiscal_doc.fiscal_invoice_no if fiscal_doc else None,
            "fiscal_control_no": fiscal_doc.fiscal_control_no if fiscal_doc else None,
            "fiscal_serial": fiscal_doc.fiscal_serial if fiscal_doc else None,
            "operator": o.operator,
            "totalBs": o.total_bs,
            "grossAmountUsd": o.gross_amount_usd,
            "discountAmountUsd": o.discount_amount_usd,
            "clientDiscountPercent": o.client_discount_percent,
            "baseAmountUsd": o.base_amount_usd,
            "taxAmountUsd": o.tax_amount_usd,
            "igtfAmountUsd": o.igtf_amount_usd,
            "totalUsd": o.total_usd,
            "paymentMethod": o.payment_method,
            "sale_mode": o.sale_mode,
            "sales_channel": o.sales_channel,
            "document_kind": o.document_kind,
            "billing_status": o.billing_status,
            "paymentReference": o.payment_reference,
            "pagoMovilReference": o.pago_movil_reference_norm,
            "pagoMovilAmountBs": float(o.pago_movil_amount_bs or 0),
            "pagoMovilVerified": bool(o.pago_movil_verified),
            "pagoMovilVerifiedBy": o.pago_movil_verified_by,
            "pagoMovilVerifiedAt": (
                o.pago_movil_verified_at.strftime("%Y-%m-%d %H:%M:%S")
                if o.pago_movil_verified_at
                else None
            ),
            "paymentSplits": json.loads(o.payment_splits) if o.payment_splits else None,
            "customPaymentChannels": custom_labels_by_order.get(o.id, {}),
            "bcvRate": o.bcv_rate,
            "status": o.status,
            "payment_status": o.payment_status,
            "paid_amount_usd": o.paid_amount_usd,
            "unpaid_usd": unpaid_usd,
            "due_date": due_date_str,
            "paymentTermsDays": o.payment_terms_days,
            "overdue_days": overdue_days,
            "change_usd": o.change_usd,
            "total_usd": o.total_usd,
            "refundedAmountUsd": refunded_usd,
            "refund_status": (
                "FULL" if o.status == "REFUNDED"
                else "PARTIAL" if refunded_usd > 0
                else None
            ),
            "time": time_str,
            "created_at": time_str,
            "items": items_by_order[o.id],
        })

    return {
        "items": result,
        "total": int(total),
        "status_counts": status_counts,
        "today_stats": {
            "sales": float(period_sales),
            "count": int(period_count),
            "pending": int(pending_count),
            "receivable": float(period_receivable),
        },
    }
