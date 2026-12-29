"""POS 退款路由：全额/部分退货，恢复库存并回冲账务。

红线（与 HANDBOOK 一致，改动前必须重读）：
- 岗位权限 pos:refund 是入口，管理员密码是第二道红线（断言在 pos_checkout）；
- 现金退款必须落到当班钱箱；跨营业日的旧班次不允许退现金；
- 退款汇率优先用原单快照，缺快照时取当天有效汇率，陈旧/不可用必须拒绝；
- 退款与幂等记录同一事务提交，重复请求回放首次结果。
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.i18n import t
from app.models import Order
from app.schemas import RefundPayload
from app.services.audit import audit_detail, log_action
from app.utils.formatting import format_money_ve
from app.services.idempotency import commit_idempotent, operation_key, replay_or_conflict
from app.services.receivables import business_today
import app.services.fx as fx
import app.services.pos_checkout as pos_checkout
import app.services.shifts as shifts
from app.services.config_service import is_simple_cash_mode


logger = logging.getLogger(__name__)

router = APIRouter(tags=["POS 收银"])


def _refund_may_pay_cash(order: Order) -> bool:
    """未指定退款渠道时，判断原订单是否可能退回现金。

    有支付拆分时以拆分为准；没有拆分的历史单按支付方式保守判断。
    这直接决定退款是否需要绑定并自动开通当班钱箱。
    """
    raw = getattr(order, "payment_splits", None)
    if raw:
        try:
            splits = json.loads(raw)
        except Exception:
            splits = None
        if isinstance(splits, dict):
            return any(
                float(splits.get(key) or 0) > 0
                for key in ("cashUsd", "cashBs")
            )
    method = (order.payment_method or "").strip().upper()
    if not method:
        return True
    if "FIADO" in method or "CREDIT" in method or "ABONO" in method:
        return False
    return "CASH" in method or "EFECTIVO" in method or "MIXTO" in method


@router.post("/api/pos/orders/{order_id}/refund")
def refund_pos_order(
    order_id: int,
    payload: Optional[RefundPayload] = None,
    # 先验证岗位授权；管理员密码仍是第二道红线（assert_refund_redline）。
    actor: Actor = Depends(RequirePermission("pos:refund")),
    session: Session = Depends(get_session),
):
    req_id = ((payload.request_id if payload else None) or "").strip() or None
    idem_key = operation_key("pos_refund", req_id)
    idem_payload = {
        "order_id": order_id,
        **(payload.model_dump(exclude={"request_id"}, mode="json") if payload else {}),
    }
    replayed = replay_or_conflict(session, idem_key, "pos_refund", idem_payload)
    if replayed is not None:
        return replayed

    # Toma el lock de la orden antes de leer el estado sensible (status, saldo,
    # refunds previos). Si otra solicitud con el mismo request_id ya terminó
    # mientras esperábamos, hay que devolver su resultado, no 400/409.
    order = session.exec(
        select(Order).where(Order.id == order_id).with_for_update()
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail=t("ORDER_NOT_FOUND"))
    replayed = replay_or_conflict(session, idem_key, "pos_refund", idem_payload)
    if replayed is not None:
        return replayed
    order_no = order.order_no

    try:
        # 1. 退款授权：管理员本人放行；其他岗位一律需要管理员密码。
        refund_approver = pos_checkout.assert_refund_redline(
            session, order, actor, payload.approval_pin if payload else None
        )

        # 2. 恢复库存、标记退款并处理账务，所有变更在同一事务提交
        refund_method = (payload.refund_method if payload else None) or None
        refund_reference = (payload.refund_reference if payload else None) or None
        if refund_method:
            refund_method = refund_method.strip()
            if refund_method not in {"Cash_USD", "Cash_BS", "Card_POS", "Biopago", "Pago_Movil", "Transfer_BS", "Zelle", "USDT"}:
                raise HTTPException(status_code=400, detail=t("REFUND_METHOD_INVALID"))

        # 现金退款必须落到当班钱箱；上一营业日未关的钱箱不能继续退现金。
        # 非现金退款原路退回，不动钱箱，也不受旧班次阻塞。
        cash_refund = refund_method in {"Cash_USD", "Cash_BS"} or (
            refund_method is None and _refund_may_pay_cash(order)
        )
        # 不管现金还是非现金，退款记录都要挂发生时的班次。只给现金退款传
        # shift_id 会让 Card_POS/Pago_Movil 退款从班次 summary 里彻底消失。
        # 是否要求有开箱、是否拦“上一营业日的旧箱”只对现金退款生效。
        # 极简模式：只挂当日本人的 OPEN 班次（可为 None），不因未开班/设备未绑定
        # 或昨天遗留的 OPEN 班次拦截现金退款。
        if is_simple_cash_mode(session):
            shift = shifts.simple_mode_shift_for_sale(session, actor.username)
        else:
            shift = shifts.get_open_shift(session, actor.username)
            if cash_refund and shift is not None and (shift.opened_at or "")[:10] != business_today().strftime("%Y-%m-%d"):
                raise HTTPException(
                    status_code=409,
                    detail="Hay una caja abierta de un día anterior. Realice el cierre de esa caja antes de devolver hoy.",
                )
            # 首次现金退款不再自动开班：没有开启的钱箱就直接拒绝，让人先去点钞开班。
            if cash_refund and shift is None:
                shift = shifts.current_shift_for_sale(session, actor.username)
        refund_bcv_rate = None
        order_rate = float(order.bcv_rate or 0.0)
        if refund_method in {"Cash_BS", "Card_POS", "Biopago", "Pago_Movil", "Transfer_BS"}:
            # 优先用原订单汇率快照；老订单没有快照时才取当前有效汇率。
            # 当前汇率不可用或已陈旧时必须拒绝，不能悄悄按另一个汇率退款。
            if order_rate > 0:
                refund_bcv_rate = order_rate
            else:
                rate_snapshot = fx.get_effective_rate(session=session)
                if rate_snapshot.rate <= 0 or rate_snapshot.stale:
                    raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))
                refund_bcv_rate = float(rate_snapshot.rate)
        elif order_rate > 0:
            # 未指定退款渠道时也保留原订单汇率快照，便于后续核对。
            refund_bcv_rate = order_rate
        refund_items = None
        if payload and payload.items is not None:
            if not payload.items:
                raise HTTPException(status_code=400, detail=t("REFUND_NOTHING_SELECTED"))
            refund_items = [
                (row.order_item_id, row.quantity) for row in payload.items
            ]

        refund_record = pos_checkout.process_refund_transactions(
            session,
            order,
            actor.username,
            shift_id=shift.id if shift else None,
            refund_method=refund_method,
            refund_reference=refund_reference,
            refund_bcv_rate=refund_bcv_rate,
            refund_items=refund_items,
        )

        result = {
            "status": "success",
            "message": f"Pedido {order_no} devuelto y stock revertido exitosamente",
            "refund_amount_usd": refund_record.refund_amount_usd,
            "order_status": order.status,
            "refund_status": "FULL" if order.status == "REFUNDED" else "PARTIAL",
        }
        log_action(
            session,
            actor.username,
            actor.role,
            "POS_REFUND",
            audit_detail(
                "Ejecutar devolución POS, N°: {order_no}, monto: ${amount}, motivo: {reason}"
                if payload and payload.reason and payload.reason.strip()
                else "Ejecutar devolución POS, N°: {order_no}, monto: ${amount}",
                order_no=order_no,
                amount=format_money_ve(refund_record.refund_amount_usd),
                reason=payload.reason.strip() if payload and payload.reason else "",
            ),
        )
        if refund_approver:
            log_action(
                session,
                actor.username,
                actor.role,
                "POS_REFUND_HIGH_VALUE_APPROVED",
                audit_detail(
                    'Devolución de alto valor autorizada, N°: {order_no}, autorizado por: {refund_approver}',
                    order_no=order_no,
                    refund_approver=refund_approver,
                ),
            )
        result, replayed = commit_idempotent(
            session, idem_key, "pos_refund", idem_payload, result
        )
        if replayed:
            return result

        return result
        
    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error en devolución: {e}")
        raise HTTPException(status_code=500, detail=t("REFUND_INTERNAL_ERROR"))
