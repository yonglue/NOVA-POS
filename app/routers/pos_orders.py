"""POS 下单路由：扣库存、算价、收款拆分、挂账与落单。

算钱部分已下沉到 app/services/pos_order_calculation（纯函数），这里只做：
幂等回放、客户/价格解析、班次校验、订单与明细落库、审计与响应装配。
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import cast, func, Numeric, Float, or_, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.utils.formatting import format_money_ve
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.fiscal.constants import (
    BILLING_NOT_REQUIRED,
    BILLING_PENDING,
    DOCUMENT_KIND_FISCAL,
)
from app.i18n import t
from app.models import CashRegisterSession, Client, HeldOrder, Order, OrderItem, _VENEZUELA_TZ
from app.schemas import POSOrderCreatePayload
from app.services.audit import audit_detail, log_action
from app.services.idempotency import payload_fingerprint
from app.services.numbering import make_order_no
from app.services.pago_movil import (
    is_pago_movil_method,
    normalize_pago_movil_reference,
    validate_pago_movil_reference,
)
from app.services.payment_channels import resolve_custom_payment_channels
from app.services.pos_order_calculation import compute_order_totals
from app.services.receivables import business_today
from app.terminal import current_terminal_id
import app.services.fx as fx
import app.services.pos_checkout as pos_checkout
import app.services.shifts as shifts
from app.services import config_service
from app.services import bs_pricing
from app.services import payment_methods as payment_methods_service
from app.services import held_order_lock as hold_lock
from app import terminal as terminal_ctx


logger = logging.getLogger(__name__)

router = APIRouter(tags=["POS 收银"])


def _order_success_response(
    session: Session,
    order: Order,
    *,
    idempotent: bool = False,
) -> dict:
    """POS 下单成功响应统一装配：首次响应与幂等回放必须同构。

    回放以前只返回 16 个字段，缺 gross/discount/client_debt_after/
    payment_terms/shift 等，前端用 `|| 0` 兜底会把挂账余额显示成 0。
    """
    client_debt_after = None
    if order.client_id is not None:
        client_debt_after = session.exec(
            select(Client.debt).where(Client.id == order.client_id)
        ).first()
    shift = (
        session.get(CashRegisterSession, order.shift_id)
        if order.shift_id
        else None
    )
    tendered_usd = Decimal(str(order.paid_amount_usd or 0)) + Decimal(
        str(order.change_usd or 0)
    )
    response = {
        "status": "success",
        "order_no": order.order_no,
        "order_id": order.id,
        "total_usd": order.total_usd,
        "total_bs": order.total_bs,
        "bcv_rate": order.bcv_rate,
        "gross_amount_usd": order.gross_amount_usd,
        "discount_amount_usd": order.discount_amount_usd,
        "client_discount_percent": order.client_discount_percent,
        "has_manual_price": bool(order.has_manual_price),
        "manual_price_approved_by": order.manual_price_approved_by,
        "manual_price_reason": order.manual_price_reason,
        "base_amount_usd": order.base_amount_usd,
        "tax_amount_usd": order.tax_amount_usd,
        "igtf_amount_usd": order.igtf_amount_usd,
        "paid_amount_usd": order.paid_amount_usd,
        "tendered_usd": float(tendered_usd),
        "change_usd": order.change_usd,
        "payment_status": order.payment_status,
        "sale_mode": order.sale_mode,
        "document_kind": order.document_kind,
        "billing_status": order.billing_status,
        "due_date": order.due_date.strftime("%Y-%m-%d") if order.due_date else None,
        "payment_terms": int(order.payment_terms_days or 0),
        "client_debt_after": float(client_debt_after or 0),
        "delivery_date": (
            order.delivery_date.isoformat() if order.delivery_date else None
        ),
        "delivery_address": order.delivery_address,
        "client_ref": order.client_ref,
        "client_rif": order.client_rif,
        "operator": order.operator,
        "salesperson": order.salesperson or order.operator,
        "payment_reference": order.payment_reference,
        "pago_movil_reference": order.pago_movil_reference_norm,
        "pago_movil_amount_bs": float(order.pago_movil_amount_bs or 0),
        "pago_movil_verified": bool(order.pago_movil_verified),
        "pago_movil_verified_by": order.pago_movil_verified_by,
        "pago_movil_verified_at": (
            order.pago_movil_verified_at.strftime("%Y-%m-%d %H:%M:%S")
            if order.pago_movil_verified_at
            else None
        ),
        "custom_payment_channels": (
            json.loads(order.custom_payment_labels)
            if order.custom_payment_labels
            else {}
        ),
        "shift_id": order.shift_id,
        "shift_opened_automatically": bool(shift.opened_automatically) if shift else False,
        "shift_opening_float_pending": bool(shift.opening_float_pending) if shift else False,
    }
    if idempotent:
        response["idempotent"] = True
    return response


def _idempotent_response(
    session: Session,
    request_id: Optional[str],
    fingerprint: Optional[str] = None,
):
    if not request_id:
        return None
    existing = session.exec(
        select(Order).where(Order.request_id == request_id)
    ).first()
    if not existing:
        return None
    stored_fingerprint = getattr(existing, "request_fingerprint", None)
    if fingerprint and stored_fingerprint and stored_fingerprint != fingerprint:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "IDEMPOTENCY_CONFLICT",
                "message": "请求号已被使用，且购物车/金额与首次提交不同",
            },
        )
    return _order_success_response(session, existing, idempotent=True)


def _pago_movil_duplicate_detail(existing: Order) -> dict:
    return {
        "code": "PAGO_MOVIL_REFERENCE_DUPLICATE",
        "message": t("PAGO_MOVIL_REFERENCE_DUPLICATE", order_no=existing.order_no),
        "order_no": existing.order_no,
        "order_id": existing.id,
    }


@router.get("/api/pos/pago-movil/check-reference")
def check_pago_movil_reference(
    reference: str = "",
    actor: Actor = Depends(RequirePermission("pos:checkout")),
    session: Session = Depends(get_session),
):
    """Pago Móvil 参考号预检（只读）：格式校验 + 本地防重。

    NOVA POS 不接银行接口，因此这里只能确认参考号是否已被本机订单使用；
    银行到账仍需收银员在银行 App 里人工核对。
    """
    raw, normalized = "", ""
    try:
        raw, normalized = validate_pago_movil_reference(reference)
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, dict) else {}
        return {
            "valid": False,
            "normalized": normalize_pago_movil_reference(reference),
            "duplicate": False,
            "code": detail.get("code") or "PAGO_MOVIL_REFERENCE_INVALID",
            "message": detail.get("message") or str(exc.detail),
            "order": None,
        }

    existing = session.exec(
        select(Order).where(Order.pago_movil_reference_norm == normalized)
    ).first()
    if existing is None:
        return {
            "valid": True,
            "normalized": normalized,
            "duplicate": False,
            "code": None,
            "message": None,
            "order": None,
        }
    return {
        "valid": True,
        "normalized": normalized,
        "duplicate": True,
        "code": "PAGO_MOVIL_REFERENCE_DUPLICATE",
        "message": t("PAGO_MOVIL_REFERENCE_DUPLICATE", order_no=existing.order_no),
        "order": {
            "id": existing.id,
            "order_no": existing.order_no,
            "created_at": (
                existing.created_at.strftime("%Y-%m-%d %H:%M:%S")
                if existing.created_at
                else None
            ),
            "operator": existing.operator,
            "status": existing.status,
            "payment_status": existing.payment_status,
            "pago_movil_verified": bool(existing.pago_movil_verified),
        },
    }


@router.post("/api/pos/orders")
def create_pos_order(
    payload: POSOrderCreatePayload,
    actor: Actor = Depends(RequirePermission("pos:checkout")),
    session: Session = Depends(get_session),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    from app.services import store_context

    store = store_context.resolve_active_store(
        session, actor=actor, requested=x_store_id
    )
    request_id = (payload.request_id or "").strip() or None
    request_fingerprint = payload_fingerprint(payload) if request_id else None
    cached = _idempotent_response(session, request_id, request_fingerprint)
    if cached is not None:
        return cached

    # 税票必须按零售 Normal 计价：document_kind 是比 sale_mode 更硬的口径，
    # 即使旧客户端/接口把 sale_mode 传成 mayor，也不能让税票走批发档位和客户折扣。
    sale_mode = (
        "detal"
        if payload.document_kind == DOCUMENT_KIND_FISCAL
        else payload.sale_mode
    )

    consumed_held = None
    salesperson = actor.username
    payment_reference_value = str(payload.payment_reference or "").strip() or None
    pago_movil_reference_norm: Optional[str] = None
    pago_movil_amount_bs = 0.0
    pago_movil_verified = False
    pago_movil_verified_by: Optional[str] = None
    pago_movil_verified_at = None
    custom_payment_labels: dict[str, str] = {}
    custom_reference_required = False

    # 税控口径 v5：Detal / Mayor 只是内部销售，不再因 fiscal_mode_enabled 被拦截；
    # 税控票只在 Facturación（document_kind=FISCAL_INVOICE）出。
    try:
        # 1. 查客户
        client, client_name = pos_checkout.resolve_client(session, payload)
        # 税控正单必须落到建档客户：散客（Consumidor final）不再允许开税务单。
        if payload.document_kind == DOCUMENT_KIND_FISCAL and client is None:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "CLIENT_REQUIRED_FOR_FISCAL",
                    "message": "Seleccione un cliente registrado antes de facturar.",
                },
            )

        # 2. 合并购物车
        deduped_items = pos_checkout.merge_cart_items(payload.items)
        if not deduped_items:
            raise HTTPException(status_code=400, detail=t("ORDER_EMPTY"))

        # 2.1 客户折扣：档案折扣为默认，临时覆盖仅授权岗位可用。
        discount_percent = pos_checkout.resolve_discount_percent(
            actor,
            client,
            payload.discount_override_percent,
            sale_mode=sale_mode,
        )

        # 2.2 手工改价：以服务端目录价为唯一真相，整单一次管理员确认。
        client_type = getattr(client, "client_type", None) or "Normal"
        manual_price_approver, manual_price_reason, manual_price_overrides = (
            pos_checkout.assert_manual_price_approval(
                session,
                deduped_items,
                client_type,
                payload.price_override_pin,
                payload.price_override_reason,
                sale_mode,
                store_id=store.id,
            )
        )

        # 2.5 价格红线：折后价低于成本必须有授权岗位确认，或提供店长/管理员密码。
        # 这一步只读校验，不扣库存；先拦掉，避免先扣库存再回滚。
        price_approver = pos_checkout.assert_price_redlines(
            session,
            deduped_items,
            payload.force_override_pin,
            actor,
            discount_percent=discount_percent,
        )

        # 3. 校验并定价明细（只读，不扣库存；扣库存放到汇率/总额/班次校验之后）
        prepared_items = pos_checkout.quote_order_items(
            session,
            deduped_items,
            client_name,
            actor.username,
            discount_percent=discount_percent,
            client_type=client_type,
            sale_mode=sale_mode,
            price_approver=manual_price_approver,
            price_override_reason=manual_price_reason,
            store_id=store.id,
        )
        total_base = prepared_items.total_base
        total_tax = prepared_items.total_tax
        total_gross = prepared_items.total_gross
        total_discount = prepared_items.total_discount
        items_to_create = prepared_items.items

        # 4. 计算总额；IGTF 仅适用于税控财政发票，内部销售/送货单不计。
        # 规则本体在 app/services/pos_order_calculation.compute_order_totals，
        # 这里只做装配——拆分/IGTF/挂账门禁的边界条件由该模块的单测覆盖。
        goods_total = pos_checkout.money(total_base + total_tax)

        # 5. 汇率校验
        rate_snapshot = fx.get_effective_rate(session=session)
        d_bcv_rate = rate_snapshot.rate
        if d_bcv_rate <= 0 or getattr(rate_snapshot, "stale", False):
            raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))

        credit_control_enabled = config_service.get_client_credit_control_enabled(session)
        # 分类级 Bs 汇率与取整：按行换算取整后求和，作为非税控单的 Bs 应收总额。
        bs_goods_total = bs_pricing.goods_bs_total(session, items_to_create, d_bcv_rate)
        totals = compute_order_totals(
            sale_mode=sale_mode,
            client=client,
            client_name=client_name,
            bcv_rate=d_bcv_rate,
            goods_total=goods_total,
            payment_method=payload.payment_method,
            payment_splits=payload.payment_splits,
            document_kind=payload.document_kind,
            declared_igtf=payload.igtf_amount,
            payment_terms_days=payload.payment_terms_days,
            credit_control_enabled=credit_control_enabled,
            bs_goods_total=bs_goods_total,
            cash_usd_igtf_enabled=payment_methods_service.cash_usd_igtf_enabled(session),
        )
        igtf_amount = totals.igtf_amount
        total_usd = totals.total_usd
        total_bs = totals.total_bs
        collected_usd = totals.collected_usd
        change_usd = totals.change_usd
        tendered_usd = totals.tendered_usd
        debt_amount = totals.debt_amount
        normalized_splits = totals.normalized_splits
        terms_days = totals.terms_days
        payment_status = totals.payment_status

        # 6.5 Pago Móvil 本地防重与人工核验：只对实际走 Pago Móvil 渠道的订单生效。
        # 不接银行接口，核验是收银员对照银行 App 后的手动确认；其他支付方式
        # 仍保持"参考号选填"，不影响旧客户端与既有测试口径。
        pago_movil_split_bs = float(
            (normalized_splits or {}).get("pagoMovil", 0) or 0
        )
        uses_pago_movil = (
            pago_movil_split_bs > 0.005
            or is_pago_movil_method(payload.payment_method)
        )
        # 6.4 自定义支付渠道（Cashea 等）：键 custom_<id>，按 Bs 计入实收；
        # 未知渠道 id 直接拒绝；渠道要求参考号时参考号必填（与 Pago Móvil 互不影响）。
        custom_payment_labels, custom_reference_required = (
            resolve_custom_payment_channels(session, normalized_splits)
        )
        if custom_reference_required and not payment_reference_value:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "PAYMENT_CHANNEL_REFERENCE_REQUIRED",
                    "message": t("PAYMENT_CHANNEL_REFERENCE_REQUIRED"),
                },
            )

        if uses_pago_movil:
            payment_reference_value, pago_movil_reference_norm = (
                validate_pago_movil_reference(payload.payment_reference)
            )
            existing_pm = session.exec(
                select(Order).where(
                    Order.pago_movil_reference_norm == pago_movil_reference_norm
                )
            ).first()
            if existing_pm is not None:
                raise HTTPException(
                    status_code=409,
                    detail=_pago_movil_duplicate_detail(existing_pm),
                )
            if not payload.pago_movil_verified:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "PAGO_MOVIL_VERIFICATION_REQUIRED",
                        "message": t("PAGO_MOVIL_VERIFICATION_REQUIRED"),
                    },
                )
            pago_movil_amount_bs = pago_movil_split_bs
            pago_movil_verified = True
            pago_movil_verified_by = actor.username
            pago_movil_verified_at = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)


        # 7. 生成订单头（内控 strict 模式必须先开班；极简 simple 模式允许无班次）
        simple_cash = config_service.is_simple_cash_mode(session)
        if simple_cash:
            # 极简：有当日本人的 OPEN 班次就挂上，没有就 shift_id=None；
            # 不因昨天遗留班次或设备未绑定拦截。
            shift = shifts.simple_mode_shift_for_sale(session, actor.username)
        else:
            open_shift = shifts.get_open_shift(session, actor.username)
            if open_shift is not None and (open_shift.opened_at or "")[:10] != business_today().strftime("%Y-%m-%d"):
                raise HTTPException(
                    status_code=409,
                    detail="Hay una caja abierta de un día anterior. Realice el cierre de esa caja antes de vender hoy.",
                )
            # 关账会先把班次置 CLOSING；这里复检一次，别把单挂到已关的班次上。
            shift = shifts.current_shift_for_sale(session, actor.username)
            # release_stale_closing 可能在此刻刚把上一营业日的 CLOSING 退回 OPEN；
            # 释放前读到的 open_shift 是 None，旧日禁售校验必须对复检后的班次再做一次。
            if (shift.opened_at or "")[:10] != business_today().strftime("%Y-%m-%d"):
                raise HTTPException(
                    status_code=409,
                    detail="Hay una caja abierta de un día anterior. Realice el cierre de esa caja antes de vender hoy.",
                )

        # 7.1 所有只读校验和汇率外呼都通过后，才锁挂单并扣库存。
        if payload.held_order_id is not None:
            consumed_held = session.exec(
                select(HeldOrder)
                .where(HeldOrder.id == payload.held_order_id)
                .with_for_update()
            ).first()
            if consumed_held is None:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "HELD_ORDER_ALREADY_USED",
                        "message": "El pedido en espera ya fue tomado o eliminado.",
                    },
                )
            # 跨终端同单互斥：挂单被另一台终端有效占用时拒绝结账，
            # 避免一台正在收款、另一台也把同一张单卖掉。
            if hold_lock.lock_blocked_by_other(
                consumed_held,
                terminal_ctx.current_terminal_id(),
                actor.username,
            ):
                raise HTTPException(status_code=409, detail=hold_lock.locked_detail(consumed_held))
            salesperson = (consumed_held.created_by or "").strip() or actor.username

        pos_checkout.apply_order_stock(
            session, prepared_items, client_name, actor.username, store_id=store.id
        )

        order_no = make_order_no(
            session,
            sale_mode,
            payload.sales_channel,
            payload.document_kind == DOCUMENT_KIND_FISCAL,
            store_code=store.code,
        )
        # 账期已在上面按“单据级优先，否则客户档案”解析
        due_date = None
        if credit_control_enabled and debt_amount > 0 and terms_days and terms_days > 0:
            # 与 Order.created_at 同口径（VE naive），否则逾期计算会差 4 小时
            due_date = (
                datetime.now(_VENEZUELA_TZ) + timedelta(days=int(terms_days))
            ).replace(tzinfo=None)

        # 批发单据的送货信息（格式不合法直接拒绝）
        delivery_day = None
        if payload.delivery_date:
            try:
                delivery_day = datetime.strptime(payload.delivery_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))

        # 单据性质：内部销售单一律 NOT_REQUIRED，结账不产生“待开票”。
        # 需要开票时在 Facturación 按单号拉单，或调用 /api/fiscal/orders/{id}/request
        # 人工打标（口径 v5 §0.2）；正单入口仍先落 PENDING，回传发票号后转 INVOICED。
        document_kind = payload.document_kind
        billing_status = (
            BILLING_PENDING
            if document_kind == DOCUMENT_KIND_FISCAL
            else BILLING_NOT_REQUIRED
        )

        # 税控正单必须带客户 RIF；已有客户档案时优先用档案里的 RIF，
        # 避免前端漏传或旧客户端把 RIF 塞进 client_ref。
        client_rif = (payload.client_rif or "").strip()
        if not client_rif and client is not None:
            client_rif = (client.rif_or_cedula or "").strip()
        if document_kind == DOCUMENT_KIND_FISCAL:
            if client is not None and not client_rif:
                raise HTTPException(
                    status_code=400,
                    detail="La factura fiscal requiere RIF del cliente.",
                )
            if client_rif and not re.match(r"^[JGVEPjgvep]-?\d{8,9}(-\d)?$", client_rif):
                raise HTTPException(
                    status_code=400,
                    detail="RIF inválido para factura fiscal.",
                )

        sales_channel = (
            "fiscal"
            if document_kind == DOCUMENT_KIND_FISCAL
            else (payload.sales_channel or sale_mode)
        )
        new_order = Order(
            order_no=order_no,
            store_id=store.id,
            ledger_id=store.ledger_id,
            warehouse_id=store.default_warehouse_id,
            client_name=client_name,
            client_id=client.id if client else None,
            request_id=request_id,
            request_fingerprint=request_fingerprint,
            operator=actor.username,
            salesperson=salesperson,
            gross_amount_usd=float(total_gross),
            discount_amount_usd=float(total_discount),
            client_discount_percent=float(discount_percent),
            has_manual_price=bool(manual_price_overrides),
            manual_price_approved_by=manual_price_approver,
            manual_price_reason=manual_price_reason,
            base_amount_usd=float(total_base),
            tax_amount_usd=float(total_tax),
            igtf_amount_usd=float(igtf_amount),
            total_usd=float(total_usd),
            total_bs=float(total_bs),
            bcv_rate=float(d_bcv_rate),
            # 付款方式按实际净拆分推导，不照抄客户端标签：
            # Mayor 单原来恒写 Pago_Mixto，纯现金/纯 Bs/纯赊销的统计全都失真。
            payment_method=pos_checkout.derive_payment_method(
                normalized_splits,
                d_bcv_rate,
                payload.payment_method,
                custom_names=custom_payment_labels,
            ),
            sale_mode=sale_mode,
            sales_channel=sales_channel,
            document_kind=document_kind,
            billing_status=billing_status,
            payment_reference=payment_reference_value,
            pago_movil_reference_norm=pago_movil_reference_norm,
            pago_movil_amount_bs=pago_movil_amount_bs,
            pago_movil_verified=pago_movil_verified,
            pago_movil_verified_by=pago_movil_verified_by,
            pago_movil_verified_at=pago_movil_verified_at,
            custom_payment_labels=(
                json.dumps(custom_payment_labels, ensure_ascii=False)
                if custom_payment_labels
                else None
            ),
            # 落库的是扣掉找零后的净渠道金额，报表按渠道汇总不会虚增现金
            payment_splits=(
                json.dumps(normalized_splits, ensure_ascii=False)
                if normalized_splits is not None
                else None
            ),
            status="COMPLETED",
            payment_status=payment_status,
            paid_at_sale_usd=float(collected_usd),
            paid_amount_usd=float(collected_usd),
            change_usd=float(change_usd),
            due_date=due_date,
            payment_terms_days=int(terms_days) if terms_days else None,
            delivery_date=delivery_day,
            delivery_address=(payload.delivery_address or "").strip() or None,
            client_ref=(payload.client_ref or "").strip() or None,
            client_rif=client_rif or None,
            shift_id=shift.id if shift else None,
            # 归属与钱箱解耦：terminal_id / business_date 始终落库，
            # 班次只记现金抽屉，不承担"这单是谁在哪台机开的"。
            terminal_id=current_terminal_id(),
            business_date=business_today().strftime("%Y-%m-%d"),
        )
        session.add(new_order)
        if consumed_held is not None:
            session.delete(consumed_held)
        session.flush() # 获取 new_order.id

        # 8. 批量生成订单明细
        for oi in items_to_create:
            session.add(OrderItem(order_id=new_order.id, **oi))

        # 9. 原子更新客户欠款
        if debt_amount > 0:
            # 先在 SQL 层把新欠款 round 到 2 位，避免浮点尾差写进客户欠款。
            rounded_debt = cast(
                func.round(cast(Client.debt + float(debt_amount), Numeric), 2),
                Float,
            )
            debt_conditions = [Client.id == client.id]
            if credit_control_enabled:
                debt_conditions.append(
                    or_(
                        Client.credit_limit <= 0,
                        Client.debt + float(debt_amount) <= Client.credit_limit + 0.009,
                    )
                )
            debt_updated = session.exec(
                update(Client)
                .where(*debt_conditions)
                .values(debt=rounded_debt)
            )
            if debt_updated.rowcount != 1:
                raise HTTPException(status_code=400, detail=t("CREDIT_LIMIT_EXCEEDED"))

        order_id = new_order.id

        log_action(
            session, actor.username, actor.role, "POS_ORDER",
            audit_detail(
                'POS venta completada, N°: {order_no}, Bruto: ${total_gross}, Descuento: {discount_percent}% / ${total_discount}, Base: ${total_base}, IVA: ${total_tax}, IGTF: ${igtf_amount}, Total: ${total_usd}',
                order_no=order_no,
                total_gross=format_money_ve(total_gross),
                discount_percent=discount_percent,
                total_discount=format_money_ve(total_discount),
                total_base=format_money_ve(total_base),
                total_tax=format_money_ve(total_tax),
                igtf_amount=format_money_ve(igtf_amount),
                total_usd=format_money_ve(total_usd),
            )
        )
        if pago_movil_reference_norm:
            log_action(
                session, actor.username, actor.role, "POS_PAGO_MOVIL_VERIFIED",
                audit_detail(
                    'Pago Móvil verificado manualmente, N°: {order_no}, Ref: {reference}, Monto Bs: {amount_bs}, verificado por: {verified_by}',
                    order_no=order_no,
                    reference=pago_movil_reference_norm,
                    amount_bs=format_money_ve(pago_movil_amount_bs),
                    verified_by=pago_movil_verified_by or actor.username,
                )
            )
        if price_approver:
            log_action(
                session, actor.username, actor.role, "POS_BELOW_COST_APPROVED",
                audit_detail(
                    'Venta bajo costo autorizada, N°: {order_no}, autorizado por: {price_approver}',
                    order_no=order_no,
                    price_approver=price_approver,
                )
            )

        if manual_price_approver:
            price_lines = "; ".join(
                f"{row['code']}: {format_money_ve(row['catalog_price'])}->{format_money_ve(row['submitted_price'])}"
                for row in manual_price_overrides
            )
            log_action(
                session, actor.username, actor.role, "POS_MANUAL_PRICE_APPROVED",
                audit_detail(
                    'Precio manual autorizado, N°: {order_no}, autorizado por: {manual_price_approver}, motivo: {v}, líneas: {price_lines}',
                    order_no=order_no,
                    manual_price_approver=manual_price_approver,
                    v=manual_price_reason or '-',
                    price_lines=price_lines,
                ),
            )

        session.commit()

        return _order_success_response(session, new_order)

    except IntegrityError:
        session.rollback()
        cached = _idempotent_response(session, request_id, request_fingerprint)
        if cached is not None:
            return cached
        # 并发结账撞上 pago_movil_reference_norm 唯一索引时，同样回友好的重复参考号错误。
        if pago_movil_reference_norm:
            existing_pm = session.exec(
                select(Order).where(
                    Order.pago_movil_reference_norm == pago_movil_reference_norm
                )
            ).first()
            if existing_pm is not None:
                raise HTTPException(
                    status_code=409,
                    detail=_pago_movil_duplicate_detail(existing_pm),
                )
        raise HTTPException(status_code=409, detail=t("ORDER_CREATE_CONFLICT"))
    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error en cobro: {e}")
        raise HTTPException(status_code=500, detail=t("PAYMENT_INTERNAL_ERROR"))
