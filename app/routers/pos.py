"""POS 收银：下单（扣库存 + 落订单）/ 历史订单 / 退货回滚 / 云端挂单。"""

from datetime import datetime, timedelta
from typing import Optional
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query
from app.i18n import t
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select, update

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import (
    AutoPart,
    CashRegisterSession,
    Client,
    HeldOrder,
    InventoryTransaction,
    Order,
    OrderItem,
    _VENEZUELA_TZ,
)
from app.schemas import HeldOrderCreatePayload, POSOrderCreatePayload, ShiftHandoverPayload
from app.services.numbering import make_order_no
import app.services.pos_checkout as pos_checkout
from app.services.audit import log_action
from app.plugins.fmcg.services import unit as unit_service
from app.plugins.fmcg.services.exceptions import FmcgError
import json

router = APIRouter(tags=["POS 收银"])

_DEBT_KEYWORDS = ("Fiado", "Debt", "挂账")


def _is_debt_payment(payment_method: str) -> bool:
    return any(k in payment_method for k in _DEBT_KEYWORDS)

def _money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _resolve_part(session: Session, oem: str, brand: Optional[str]) -> AutoPart:
    matches = session.exec(select(AutoPart).where(AutoPart.oem == oem)).all()
    if not matches:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND", oem=oem))
    if len(matches) > 1:
        wanted = (brand or "").strip()
        matches = [p for p in matches if p.brand == wanted]
        if len(matches) != 1:
            raise HTTPException(
                status_code=400,
                detail=t("OEM_AMBIGUOUS_BRAND", oem=oem),
            )
    return matches[0]


def _resolve_base_qty(session: Session, part: AutoPart, item) -> int:
    """把 (unit_code, quantity) 换算成库存扣减的 base 数量。

    规则：
    * unit_code 为空 → 恒等（老路径）
    * 商品未定义任何 unit（纯汽配老数据）→ 恒等，不报错
    * unit_code 存在 → 用 unit_service.resolve_to_base_int 换算
    * code 不存在 → 400
    """
    code = (item.unit_code or "").strip()
    if not code:
        return item.quantity
    if not unit_service.has_any_units(session, part.id):
        return item.quantity
    try:
        return unit_service.resolve_to_base_int(session, part.id, code, item.quantity)
    except FmcgError as e:
        raise HTTPException(status_code=400, detail=t("UNIT_CONVERSION_FAILED", error=str(e)))


def _idempotent_response(session: Session, request_id: Optional[str]):
    if not request_id:
        return None
    existing = session.exec(
        select(Order).where(Order.request_id == request_id)
    ).first()
    if not existing:
        return None
    return {
        "status": "success",
        "order_no": existing.order_no,
        "order_id": existing.id,
        "idempotent": True,
    }


@router.post("/api/pos/orders")
def create_pos_order(
    payload: POSOrderCreatePayload,
    actor: Actor = Depends(RequirePermission("pos:checkout")),
    session: Session = Depends(get_session),
):
    request_id = (payload.request_id or "").strip() or None
    cached = _idempotent_response(session, request_id)
    if cached is not None:
        return cached

    try:
        # 1. 查客户
        client, client_name = pos_checkout.resolve_client(session, payload)

        # 2. 合并购物车
        deduped_items = pos_checkout.merge_cart_items(payload.items)
        if not deduped_items:
            raise HTTPException(status_code=400, detail=t("ORDER_EMPTY"))

        # 3. 处理明细（扣库存、算税、生成流水）
        total_base, total_tax, items_to_create = pos_checkout.prepare_order_items(
            session, deduped_items, client_name
        )

        # 4. 计算总额并校验 IGTF
        goods_total, igtf_amount = pos_checkout.validate_totals(total_base, total_tax, payload.igtf_amount)
        total_usd = pos_checkout.money(goods_total + igtf_amount)

        is_debt = pos_checkout.is_debt_payment(payload.payment_method)

        # 5. 挂账预校验（防并发超额度）
        if is_debt:
            if client is None:
                raise HTTPException(status_code=400, detail=f"挂账客户不存在: {client_name}，请先在客户档案中建档")
            projected_debt = pos_checkout.money(Decimal(str(client.debt)) + total_usd)
            credit_limit = pos_checkout.money(client.credit_limit)
            if projected_debt > credit_limit:
                raise HTTPException(
                    status_code=400,
                    detail=f"超出客户信用额度：当前欠款 ${pos_checkout.money(client.debt):.2f}，本次 ${total_usd:.2f}，上限 ${credit_limit:.2f}"
                )

        # 6. 汇率校验与计算 Bs 总额
        d_bcv_rate = Decimal(str(payload.bcv_rate))
        if d_bcv_rate <= 0:
            raise HTTPException(status_code=400, detail=t("RATE_POSITIVE"))
        total_bs = pos_checkout.money(total_usd * d_bcv_rate)

        # 7. 生成订单头
        order_no = make_order_no()
        payment_status = "UNPAID" if is_debt else "PAID"
        paid_amount = 0.0 if is_debt else float(total_usd)
        due_date = None
        if is_debt and client and client.payment_terms:
            due_date = datetime.now() + timedelta(days=client.payment_terms)

        new_order = Order(
            order_no=order_no,
            client_name=client_name,
            client_id=client.id if client else None,
            request_id=request_id,
            operator=actor.username,
            base_amount_usd=float(total_base),
            tax_amount_usd=float(total_tax),
            igtf_amount_usd=float(igtf_amount),
            total_usd=float(total_usd),
            total_bs=float(total_bs),
            bcv_rate=float(d_bcv_rate),
            payment_method=payload.payment_method,
            payment_reference=payload.payment_reference,
            payment_splits=json.dumps(payload.payment_splits) if payload.payment_splits else None,
            status="COMPLETED",
            payment_status=payment_status,
            paid_amount_usd=paid_amount,
            due_date=due_date,
        )
        session.add(new_order)
        session.flush() # 获取 new_order.id

        # 8. 批量生成订单明细
        for oi in items_to_create:
            session.add(OrderItem(order_id=new_order.id, **oi))

        # 9. 原子更新客户欠款
        if is_debt:
            debt_updated = session.exec(
                update(Client)
                .where(
                    Client.id == client.id,
                    Client.debt + float(total_usd) <= Client.credit_limit,
                )
                .values(debt=Client.debt + float(total_usd))
            )
            if debt_updated.rowcount != 1:
                raise HTTPException(status_code=400, detail=t("CREDIT_LIMIT_EXCEEDED"))

        order_id = new_order.id
        session.commit()

        log_action(
            session, actor.username, actor.role, "POS_ORDER",
            f"POS开单完成, 单号: {order_no}, Base: ${total_base:.2f}, IVA: ${total_tax:.2f}, IGTF: ${igtf_amount:.2f}, 总计: ${total_usd:.2f}"
        )

        return {"status": "success", "order_no": order_no, "order_id": order_id}

    except IntegrityError:
        session.rollback()
        cached = _idempotent_response(session, request_id)
        if cached is not None:
            return cached
        raise HTTPException(status_code=409, detail=t("ORDER_CREATE_CONFLICT"))
    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        print(f"❌ 结账异常: {e}")
        raise HTTPException(status_code=500, detail="Error interno al procesar el pago")


@router.get("/api/pos/orders")
def get_pos_orders(
    date: Optional[str] = Query(None, description="可选筛选日期，格式 YYYY-MM-DD"),
    q: Optional[str] = Query(None, description="搜索单号或客户名"),
    limit: int = Query(200, description="返回条数限制"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access"))
):
    stmt = (
        select(Order)
        .options(selectinload(Order.items))
        .order_by(Order.id.desc())
    )
    
    # 🌟 核心修复：全方位智能模糊搜索（单号、客户、商品名、OEM）
    if q:
        import re
        from sqlalchemy import func
        from app.models import OrderItem
        
        # 清洗查询词
        clean_q = re.sub(r'[^A-Z0-9]', '', q.upper())
        search_pattern = f"%{clean_q}%"
        
        # 1. 清洗订单号与客户名
        clean_order_no = func.upper(func.replace(func.replace(Order.order_no, '-', ''), ' ', ''))
        clean_client_name = func.upper(func.replace(func.replace(Order.client_name, '-', ''), ' ', ''))
        
        # 2. 子查询：匹配商品明细的名称和 OEM 号
        item_match_subq = select(OrderItem.order_id).where(
            func.upper(func.replace(func.replace(OrderItem.name, '-', ''), ' ', '')).like(search_pattern) |
            func.upper(func.replace(func.replace(OrderItem.oem, '-', ''), ' ', '')).like(search_pattern)
        ).subquery()

        # 3. 组合所有搜索条件
        stmt = stmt.where(
            clean_order_no.like(search_pattern) | 
            clean_client_name.like(search_pattern) |
            Order.id.in_(select(item_match_subq.c.order_id))
        )
    else:
        # 如果没有搜索词，才限制条数（防止首屏加载 5000 条卡死）
        stmt = stmt.limit(limit)

    if date:
        try:
            start = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        stmt = stmt.where(
            Order.created_at >= start,
            Order.created_at < start + timedelta(days=1),
        )

    orders = session.exec(stmt).all()

    result = []
    for o in orders:
        items_list = [{
            "oem": i.oem,
            "name": i.name,
            "quantity": i.quantity,
            "price": i.price_usd,
            "cost_price": i.cost_price_usd, # 🌟 新增：把进价返回给前端
        } for i in o.items]

        time_str = o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else ""

        result.append({
            "orderId": o.order_no,
            "dbId": o.id,
            "clientId": o.client_id,
            "clientName": o.client_name,
            "baseAmountUsd": o.base_amount_usd,
            "taxAmountUsd": o.tax_amount_usd,
            "igtfAmountUsd": o.igtf_amount_usd,
            "totalUsd": o.total_usd,
            "paymentMethod": o.payment_method,
            "paymentReference": o.payment_reference,
            "bcvRate": o.bcv_rate,
            "status": o.status,
            "payment_status": o.payment_status,
            "paid_amount_usd": o.paid_amount_usd,
            "total_usd": o.total_usd,
            "time": time_str,
            "created_at": time_str,
            "items": items_list,
        })
    return result


@router.post("/api/pos/orders/{order_id}/refund")
def refund_pos_order(
    order_id: int,
    actor: Actor = Depends(RequirePermission("pos:refund")),
    session: Session = Depends(get_session),
):
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail=t("ORDER_NOT_FOUND"))
    order_no = order.order_no

    claimed = session.exec(
        update(Order)
        .where(Order.id == order_id, Order.status != "REFUNDED")
        .values(status="REFUNDED")
    )
    if claimed.rowcount == 0:
        session.rollback()
        raise HTTPException(status_code=400, detail=t("ORDER_ALREADY_REFUNDED"))

    for item in order.items:
        part = session.get(AutoPart, item.part_id) if item.part_id else None
        if part is not None and part.oem != item.oem:
            part = None
        if part is None:
            candidates = session.exec(select(AutoPart).where(AutoPart.oem == item.oem)).all()
            if len(candidates) != 1:
                session.rollback()
                raise HTTPException(
                    status_code=409,
                    detail=t("REFUND_ITEM_AMBIGUOUS", oem=item.oem),
                )
            part = candidates[0]

        # 🌟 修复 P0：兼容旧订单，优先使用 base_quantity 回补真实库存
        refund_base_qty = item.base_quantity if item.base_quantity and item.base_quantity > 0 else item.quantity
        restored = session.exec(
            update(AutoPart)
            .where(AutoPart.id == part.id)
            .values(stock=AutoPart.stock + refund_base_qty)
        )
        if restored.rowcount != 1:
            session.rollback()
            raise HTTPException(status_code=409, detail=t("REFUND_PART_GONE", oem=item.oem))

        session.add(InventoryTransaction(
            part_oem=part.oem,
            part_name=item.name,
            type="REFUND",
            quantity=refund_base_qty,
            unit_price=item.price_usd,
            total_amount=item.subtotal_usd,
            customer_or_supplier=f"退货回滚-{order.client_name}",
        ))

    if _is_debt_payment(order.payment_method):
        if order.client_id is not None:
            client = session.get(Client, order.client_id)
            if client is None:
                session.rollback()
                raise HTTPException(
                    status_code=409,
                    detail=t("REFUND_CLIENT_GONE"),
                )
        else:
            candidates = session.exec(
                select(Client).where(Client.name == order.client_name)
            ).all()
            if len(candidates) != 1:
                session.rollback()
                raise HTTPException(
                    status_code=409,
                    detail=t("REFUND_CLIENT_AMBIGUOUS", client_name=order.client_name),
                )
            client = candidates[0]

        # 🌟 修复 P0：只冲减未支付的欠款，防止客户欠款变成负数
        unpaid_amount = max(0.0, order.total_usd - (order.paid_amount_usd or 0.0))
        print(f"🚨 退货调试: 订单总额={order.total_usd}, 已付={order.paid_amount_usd}, 应扣欠款={unpaid_amount}, 客户当前欠款={client.debt}")
        
        if unpaid_amount > 0:
            reversed_debt = session.exec(
                update(Client)
                .where(Client.id == client.id)
                .values(debt=Client.debt - unpaid_amount)
            )
            if reversed_debt.rowcount != 1:
                session.rollback()
                raise HTTPException(status_code=409, detail=t("REFUND_CLIENT_MISSING"))

    session.commit()

    log_action(session, actor.username, actor.role, "POS_REFUND", f"执行POS退货, 单号: {order_no}")
    return {"status": "success", "message": f"订单 {order_no} 已成功退货并回滚库存！"}


@router.get("/api/held-orders")
def get_held_orders(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    return session.exec(select(HeldOrder).order_by(HeldOrder.id.desc())).all()


@router.post("/api/held-orders")
def create_held_order(
    payload: HeldOrderCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    if not payload.items:
        raise HTTPException(status_code=400, detail=t("HELD_ORDER_EMPTY"))

    now = datetime.now(_VENEZUELA_TZ)
    items_payload = [
        {
            "oem": item.oem,
            "name": item.name,
            "brand": item.brand,
            "quantity": item.quantity,
            "price": float(item.price),
        }
        for item in payload.items
    ]
    total_amount = _money(
        sum(Decimal(str(item.price)) * item.quantity for item in payload.items)
    )

    held = HeldOrder(
        hold_no=f"HOLD-{now.strftime('%Y%m%d-%H%M%S%f')}",
        client_name=payload.client_name.strip() or "Cliente General",
        payment_method=payload.payment_method,
        items_json=json.dumps(items_payload, ensure_ascii=False),
        total_amount=float(total_amount),
        timestamp=now.strftime("%Y-%m-%d %H:%M:%S"),
    )
    session.add(held)
    session.commit()
    session.refresh(held)
    return {"status": "success", "held_order": held}


@router.delete("/api/held-orders/{order_id}")
def delete_held_order(
    order_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    held = session.get(HeldOrder, order_id)
    if not held:
        raise HTTPException(status_code=404, detail=t("HELD_ORDER_NOT_FOUND"))
    session.delete(held)
    session.commit()
    return {"status": "success", "message": "挂单已成功清除"}


@router.post("/api/pos/shift-handover")
def create_shift_handover(
    payload: ShiftHandoverPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:report"))
):
    session_record = CashRegisterSession(
        closed_at=datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        operator=actor.username,
        bcv_rate_snapshot=float(payload.bcv_rate),
        total_base_amount_usd=float(payload.system_base_amount_usd),
        total_iva_amount_usd=float(payload.system_tax_amount_usd),
        total_igtf_amount_usd=float(payload.system_igtf_amount_usd),
        system_card_pos=float(payload.system_card_pos_bs),
        system_pago_movil=float(payload.system_pago_movil_bs),
        system_cash_bs=float(payload.system_cash_bs),
        system_cash_usd=float(payload.system_cash_usd),
        system_zelle=float(payload.system_zelle_usd),
        system_transfer_bs=float(payload.system_transfer_bs),
        system_usdt=float(payload.system_usdt_usd),
        actual_card_pos=float(payload.actual_card_pos_bs),
        actual_pago_movil=float(payload.actual_pago_movil_bs),
        actual_cash_bs=float(payload.actual_cash_bs),
        actual_cash_usd=float(payload.actual_cash_usd),
        actual_zelle=float(payload.actual_zelle_usd),
        actual_transfer_bs=float(payload.actual_transfer_bs),
        actual_usdt=float(payload.actual_usdt_usd),
        total_revenue_usd=float(payload.system_total_usd),
        notes=payload.notes,
    )
    session.add(session_record)
    session.commit()
    session.refresh(session_record)

    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_HANDOVER",
        f"完成收银交接班归档, 实盘现金: ${float(payload.actual_cash_usd):.2f}, "
        f"总计营业额: ${float(payload.system_total_usd):.2f}",
    )

    return {"status": "success", "message": "交接班归档成功"}


@router.get("/api/pos/shift-records")
def get_shift_records(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:report"))
):
    records = session.exec(select(CashRegisterSession).order_by(CashRegisterSession.id.desc())).all()
    return records

# ══════════════════════════ 移动端流水分页接口 ══════════════════════════
@router.get("/api/pos/orders/paginated")
def get_pos_orders_paginated(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = None,
    status: str = "ALL",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """移动端流水列表分页：服务端过滤 + 今日聚合 + 内联 client_phone。"""
    import re
    from sqlalchemy import func

    base = select(Order)

    if status == "UNPAID":
        base = base.where(Order.payment_status != "PAID")
    elif status == "PAID":
        base = base.where(Order.payment_status == "PAID")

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
        clean_q = re.sub(r"[^A-Z0-9]", "", q.upper())
        search_pattern = f"%{clean_q}%"
        clean_order_no = func.upper(func.replace(func.replace(Order.order_no, "-", ""), " ", ""))
        clean_client_name = func.upper(func.replace(func.replace(Order.client_name, "-", ""), " ", ""))
        item_match_subq = select(OrderItem.order_id).where(
            func.upper(func.replace(func.replace(OrderItem.name, "-", ""), " ", "")).like(search_pattern) |
            func.upper(func.replace(func.replace(OrderItem.oem, "-", ""), " ", "")).like(search_pattern)
        ).subquery()
        base = base.where(
            clean_order_no.like(search_pattern) |
            clean_client_name.like(search_pattern) |
            Order.id.in_(select(item_match_subq.c.order_id))
        )

    total = session.exec(select(func.count()).select_from(base.subquery())).one()

    # 全局今日聚合（不受过滤影响，供顶部看板用）
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    today_start = now_ve.replace(hour=0, minute=0, second=0, microsecond=0)
    today_count, today_sales = session.exec(select(
        func.count(Order.id),
        func.coalesce(func.sum(Order.total_usd), 0.0),
    ).where(Order.created_at >= today_start)).one()
    pending_count = session.exec(
        select(func.count(Order.id)).where(Order.payment_status != "PAID")
    ).one()

    orders = session.exec(
        base.options(selectinload(Order.items))
        .order_by(Order.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    # 批量补 client_phone（一次 IN 查询，不做 N+1）
    client_ids = list({o.client_id for o in orders if o.client_id})
    client_phones: dict[int, Optional[str]] = {}
    if client_ids:
        rows = session.exec(
            select(Client.id, Client.phone).where(Client.id.in_(client_ids))
        ).all()
        client_phones = {cid: phone for cid, phone in rows}

    result = []
    for o in orders:
        items_list = [{
            "oem": i.oem,
            "name": i.name,
            "quantity": i.quantity,
            "price": i.price_usd,
            "cost_price": i.cost_price_usd,
        } for i in o.items]
        time_str = o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else ""
        result.append({
            "orderId": o.order_no,
            "dbId": o.id,
            "clientId": o.client_id,
            "clientName": o.client_name,
            "client_phone": client_phones.get(o.client_id) if o.client_id else None,
            "baseAmountUsd": o.base_amount_usd,
            "taxAmountUsd": o.tax_amount_usd,
            "igtfAmountUsd": o.igtf_amount_usd,
            "totalUsd": o.total_usd,
            "paymentMethod": o.payment_method,
            "paymentReference": o.payment_reference,
            "bcvRate": o.bcv_rate,
            "status": o.status,
            "payment_status": o.payment_status,
            "paid_amount_usd": o.paid_amount_usd,
            "total_usd": o.total_usd,
            "time": time_str,
            "created_at": time_str,
            "items": items_list,
        })

    return {
        "items": result,
        "total": int(total),
        "today_stats": {
            "sales": float(today_sales),
            "count": int(today_count),
            "pending": int(pending_count),
        },
    }
