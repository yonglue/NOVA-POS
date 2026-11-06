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

    client_name = payload.client_name.strip() if payload.client_name else "Cliente General"

    client = None
    if payload.client_id is not None:
        client = session.get(Client, payload.client_id)
        if not client:
            raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
        client_name = client.name
    else:
        matches = session.exec(select(Client).where(Client.name == client_name)).all()
        if len(matches) == 1:
            client = matches[0]
        elif len(matches) > 1 and _is_debt_payment(payload.payment_method):
            raise HTTPException(
                status_code=400,
                detail=t("DUPLICATE_CLIENT_NAME", client_name=client_name),
            )

    merged_items_map = {}
    for item in payload.items:
        unit_key = (item.unit_code or "").strip().lower() or None
        merge_key = (
            item.oem,
            (item.brand or "GENERAL").strip(),
            str(_money(item.price)),
            unit_key,
        )
        if merge_key in merged_items_map:
            merged_items_map[merge_key].quantity += item.quantity
        else:
            merged_items_map[merge_key] = type(item)(
                oem=item.oem,
                name=item.name,
                brand=merge_key[1],
                price=item.price,
                quantity=item.quantity,
                unit_code=item.unit_code,
            )
    deduped_items = list(merged_items_map.values())

    if not deduped_items:
        raise HTTPException(status_code=400, detail=t("ORDER_EMPTY"))

    total_base_amount = Decimal("0.00")
    total_tax_amount = Decimal("0.00")
    order_items_to_create = []

    for item in deduped_items:
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail=t("ITEM_QTY_POSITIVE", oem=item.oem))

        part = _resolve_part(session, item.oem, item.brand)
        part_id = part.id
        part_name = part.name

        # 🌟 大段3.A：销售单位 → base 单位库存扣减量
        base_qty = _resolve_base_qty(session, part, item)
        

        # 🌟 新增：从数据库获取真实进价
        part_cost_price = Decimal(str(getattr(part, "cost_price", 0.0)))

        result = session.exec(
            update(AutoPart)
            .where(AutoPart.id == part_id, AutoPart.stock >= base_qty)
            .values(stock=AutoPart.stock - base_qty)
        )
        if result.rowcount != 1:
            session.rollback()
            current = session.get(AutoPart, part_id)
            available = current.stock if current else 0
            raise HTTPException(status_code=400, detail=t("INSUFFICIENT_STOCK", part_name=part_name, available=available))

        d_price = Decimal(str(item.price))
        if d_price <= 0:
            session.rollback()
            raise HTTPException(status_code=400, detail=t("ITEM_PRICE_POSITIVE", oem=item.oem))
        d_quantity = Decimal(str(item.quantity))
        line_total = _money(d_price * d_quantity)

        session.add(InventoryTransaction(
            part_oem=item.oem,
            part_name=item.name,
            type="OUT",
            quantity=base_qty,  # 库存流水记录真实移动量
            unit_price=float(d_price),
            total_amount=float(line_total),
            customer_or_supplier=client_name,
        ))

        item_tax_rate = Decimal(str(getattr(part, "tax_rate", 0.16)))
        
        if item_tax_rate > 0:
            base_sub = _money(line_total / (Decimal("1.0") + item_tax_rate))
            tax_sub = _money(line_total - base_sub)
        else:
            base_sub = line_total
            tax_sub = Decimal("0.00")

        total_base_amount += base_sub
        total_tax_amount += tax_sub

        order_items_to_create.append({
            "part_id": part_id,
            "oem": item.oem,
            "name": item.name,
            "quantity": item.quantity,
            "base_quantity": base_qty,
            "unit_code": (item.unit_code or None),
            "price_usd": float(d_price),
            "subtotal_usd": float(line_total),
            "cost_price_usd": float(part_cost_price), # 🌟 新增：把进价带上
            "tax_rate": float(item_tax_rate),
            "base_subtotal_usd": float(base_sub),
            "tax_subtotal_usd": float(tax_sub),
        })

    goods_total_usd = _money(total_base_amount + total_tax_amount)

    igtf_amount = _money(payload.igtf_amount)
    if igtf_amount < 0:
        session.rollback()
        raise HTTPException(status_code=400, detail=t("IGTF_NEGATIVE"))
    max_igtf = _money(goods_total_usd * Decimal("0.03")) + Decimal("0.01")
    if igtf_amount > max_igtf:
        session.rollback()
        raise HTTPException(status_code=400, detail=t("IGTF_EXCEEDED", max_igtf=max_igtf))

    total_usd = _money(goods_total_usd + igtf_amount)

    if _is_debt_payment(payload.payment_method):
        if client is None:
            session.rollback()
            raise HTTPException(
                status_code=400,
                detail=f"挂账客户不存在: {client_name}，请先在客户档案中建档",
            )
        projected_debt = _money(Decimal(str(client.debt)) + total_usd)
        credit_limit = _money(client.credit_limit)
        if projected_debt > credit_limit:
            session.rollback()
            raise HTTPException(
                status_code=400,
                detail=(
                    f"超出客户信用额度：当前欠款 ${_money(client.debt):.2f}，"
                    f"本次 ${total_usd:.2f}，上限 ${credit_limit:.2f}"
                ),
            )
    
    d_bcv_rate = Decimal(str(payload.bcv_rate))
    if d_bcv_rate <= 0:
        session.rollback()
        raise HTTPException(status_code=400, detail=t("RATE_POSITIVE"))
    total_bs = _money(total_usd * d_bcv_rate)
    
    order_no = make_order_no()

    is_debt = _is_debt_payment(payload.payment_method)
    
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
        base_amount_usd=float(total_base_amount),
        tax_amount_usd=float(total_tax_amount),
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
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        cached = _idempotent_response(session, request_id)
        if cached is not None:
            return cached
        raise HTTPException(status_code=409, detail=t("ORDER_CREATE_CONFLICT"))

    for oi in order_items_to_create:
        session.add(OrderItem(
            order_id=new_order.id,
            part_id=oi["part_id"],
            oem=oi["oem"],
            name=oi["name"],
            quantity=oi["quantity"],
            base_quantity=oi["base_quantity"],
            unit_code=oi["unit_code"],
            price_usd=oi["price_usd"],
            subtotal_usd=oi["subtotal_usd"],
            cost_price_usd=oi["cost_price_usd"], # 🌟 新增：把进价写入数据库
            tax_rate=oi["tax_rate"],
            base_subtotal_usd=oi["base_subtotal_usd"],
            tax_subtotal_usd=oi["tax_subtotal_usd"],
        ))

    if _is_debt_payment(payload.payment_method):
        debt_updated = session.exec(
            update(Client)
            .where(
                Client.id == client.id,
                Client.debt + float(total_usd) <= Client.credit_limit,
            )
            .values(debt=Client.debt + float(total_usd))
        )
        if debt_updated.rowcount != 1:
            session.rollback()
            raise HTTPException(
                status_code=400,
                detail=t("CREDIT_LIMIT_EXCEEDED"),
            )

    order_id = new_order.id
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        cached = _idempotent_response(session, request_id)
        if cached is not None:
            return cached
        raise HTTPException(status_code=409, detail=t("ORDER_SAVE_CONFLICT"))

    log_action(session, actor.username, actor.role, "POS_ORDER", f"POS开单完成, 单号: {order_no}, Base: ${total_base_amount:.2f}, IVA: ${total_tax_amount:.2f}, IGTF: ${igtf_amount:.2f}, 总计: ${total_usd:.2f}")

    return {"status": "success", "order_no": order_no, "order_id": order_id}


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
