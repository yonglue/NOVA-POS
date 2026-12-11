"""POS 收银：下单（扣库存 + 落订单）/ 历史订单 / 退货回滚 / 云端挂单。"""

import logging
import re
logger = logging.getLogger(__name__)

from datetime import datetime, timedelta
from typing import Optional
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from app.i18n import t
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy import and_, func, cast, Numeric, Float, or_
from sqlmodel import Session, select, update

from app.database import get_session
from app.services.idempotency import (
    commit_idempotent,
    operation_key,
    payload_fingerprint,
    replay_or_conflict,
)
from app.services.search import order_search_clauses
from app.deps import (
    DATA_SCOPE_OWN,
    Actor,
    RequireAnyPermission,
    RequirePermission,
    data_scope,
    has_permission,
    scope_matches_store,
)
from app.models import (
    Product,
    CashMovement,
    CashRegisterSession,
    Client,
    AdminUser,
    Employee,
    HeldOrder,
    InventoryTransaction,
    Order,
    OrderItem,
    StaffUser,
    _VENEZUELA_TZ,
)
from app.schemas import (
    CashMovementPayload,
    DailyCashClosePayload,
    HeldOrderCreatePayload,
    POSOrderCreatePayload,
    RefundPayload,
    ShiftClosePayload,
    ShiftHandoverPayload,
    ShiftOpenPayload,
    ShiftOpeningFloatPayload,
    ShiftProxyOpenPayload,
)
from app.services.numbering import make_order_no
import app.services.fx as fx
import app.services.pos_checkout as pos_checkout
import app.services.shifts as shifts
from app.services.shift_summary import compute_period_summary
import app.services.shift_audit as shift_audit
from app.services.audit import log_action
from app.terminal import current_terminal_id, current_terminal_label
from app.security import verify_password
from app.services.data_visibility import can_read_cost
from app.fiscal.constants import (
    BILLING_NOT_REQUIRED,
    BILLING_PENDING,
    DOCUMENT_KIND_FISCAL,
)
import json
import os

from app.config import UPLOAD_DIR
from app.services.config_service import read_system_settings
from app.services.quantity import unit_allows_decimal_map
from app.services.doc_pdf import (
    build_cash_close_summary_pdf,
    build_daily_close_pdf,
    build_shift_close_pdf,
    build_shift_flow_pdf,
)
from app.services.shift_flow import build_shift_flow
from app.services.receivables import overdue_summary, business_today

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
        total_goods = sum(
            max(0.0, float(row.base_subtotal_usd or row.subtotal_usd or 0))
            + max(0.0, float(row.tax_subtotal_usd or 0))
            for row in order.items
        ) or sum(max(0.0, float(row.subtotal_usd or 0)) for row in order.items)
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
            line_base = max(0.0, float(item.base_subtotal_usd or item.subtotal_usd or 0))
            line_goods = line_base + max(0.0, float(item.tax_subtotal_usd or 0))
            igtf_share = (
                float(order.igtf_amount_usd or 0) * line_goods / total_goods
                if total_goods > 0 else 0.0
            )
            serialized[order.id].append({
                "item_id": item.id,
                "oem": item.oem,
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
                "refundable_amount_usd": (
                    line_base
                    + max(0.0, float(item.tax_subtotal_usd or 0))
                    + igtf_share
                    - float(item.refunded_amount_usd or 0)
                ),
                "refunded_quantity": item.refunded_quantity or 0,
                "refundable_quantity": max(
                    0, item.quantity - (item.refunded_quantity or 0)
                ),
                **({"cost_price": item.cost_price_usd} if can_read_cost(actor) else {}),
            })
    return serialized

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
    return {
        "status": "success",
        "order_no": existing.order_no,
        "order_id": existing.id,
        "idempotent": True,
        "total_usd": existing.total_usd,
        "total_bs": existing.total_bs,
        "bcv_rate": existing.bcv_rate,
        "base_amount_usd": existing.base_amount_usd,
        "tax_amount_usd": existing.tax_amount_usd,
        "igtf_amount_usd": existing.igtf_amount_usd,
        "paid_amount_usd": existing.paid_amount_usd,
        "change_usd": existing.change_usd,
        "payment_status": existing.payment_status,
        "sale_mode": existing.sale_mode,
        "document_kind": existing.document_kind,
        "billing_status": existing.billing_status,
        "due_date": existing.due_date.strftime("%Y-%m-%d") if existing.due_date else None,
    }


@router.post("/api/pos/orders")
def create_pos_order(
    payload: POSOrderCreatePayload,
    actor: Actor = Depends(RequirePermission("pos:checkout")),
    session: Session = Depends(get_session),
):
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

        # 3. 处理明细（扣库存、按客户折扣算净额/税费、生成流水）
        total_base, total_tax, total_gross, total_discount, items_to_create = (
            pos_checkout.prepare_order_items(
                session,
                deduped_items,
                client_name,
                actor.username,
                discount_percent=discount_percent,
                client_type=client_type,
                sale_mode=sale_mode,
                price_approver=manual_price_approver,
                price_override_reason=manual_price_reason,
            )
        )

        # 4. 计算总额；IGTF 仅适用于税控财政发票，内部销售/送货单不计。
        # IGTF 仍由服务端按外币现金部分重算，客户端值只做一致性校验。
        goods_total = pos_checkout.money(total_base + total_tax)
        is_legacy_debt_payment = pos_checkout.is_debt_payment(payload.payment_method)

        # 5. 汇率校验
        rate_snapshot = fx.get_effective_rate(session=session)
        d_bcv_rate = rate_snapshot.rate
        if d_bcv_rate <= 0 or getattr(rate_snapshot, "stale", False):
            raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))

        # 5.1 先用客户端拆分算一个临时总额，用于拆分校验（IGTF 会进入 total_usd）。
        provisional_igtf = (
            pos_checkout.calculate_igtf(
                goods_total, payload.payment_method, payload.payment_splits
            )
            if payload.document_kind == DOCUMENT_KIND_FISCAL
            else Decimal("0.00")
        )
        provisional_total = pos_checkout.money(goods_total + provisional_igtf)

        # 旧版 Fiado 请求即使携带默认支付拆分也必须按零实收处理。
        if is_legacy_debt_payment:
            collected_usd = Decimal("0.00")
            change_usd = Decimal("0.00")
            normalized_splits = {
                "cashUsd": 0,
                "cardPos": 0,
                "biopago": 0,
                "pagoMovil": 0,
                "cashBs": 0,
            }
        else:
            collected_usd, change_usd, normalized_splits = (
                pos_checkout.validate_and_sum_payment_splits(
                    payload.payment_splits, provisional_total, d_bcv_rate
                )
            )

        # 5.2 IGTF 以服务端归一化后的「净外币现金」（扣掉找零后真正入箱的部分）为税基，
        # 不再信任客户端报的拆分毛值（审计批次1 F9）。
        expected_igtf = (
            pos_checkout.calculate_igtf(
                goods_total, payload.payment_method, normalized_splits
            )
            if payload.document_kind == DOCUMENT_KIND_FISCAL
            else Decimal("0.00")
        )
        if payload.document_kind == DOCUMENT_KIND_FISCAL and normalized_splits is not None:
            declared_method = (
                (payload.payment_method or "").strip().lower().replace("-", "_")
            )
            net_cash_usd = Decimal(str(normalized_splits.get("cashUsd", 0) or 0))
            net_cash_bs = Decimal(str(normalized_splits.get("cashBs", 0) or 0))
            declares_cash = (
                "cash" in declared_method
                or "efectivo" in declared_method
                or "billete" in declared_method
            )
            # 通道一致性门禁只负责拦“声明了现金、拆分里却没有对应现金”，
            # 不负责判断该不该计 IGTF——计税口径归 calculate_igtf（只认 Cash_USD）。
            # 2026-12-05 修正：判据原来只看 "cash" 子串，把 Cash_Bs 也当成外币现金，
            # 玻利瓦尔现金开税控票被误拦成 400。Bs 现金不计 IGTF，也不该被拒。
            declares_usd_cash = any(
                token in declared_method for token in ("usd", "divisa", "dolar", "dólar")
            )
            if declares_cash:
                if declares_usd_cash and net_cash_usd <= 0:
                    raise HTTPException(
                        status_code=400,
                        detail={
                            "code": "IGTF_CASH_CHANNEL_MISMATCH",
                            "message": (
                                "Factura fiscal declara pago en efectivo en divisas "
                                "pero el desglose no contiene efectivo en divisas."
                            ),
                        },
                    )
                if (
                    not declares_usd_cash
                    and net_cash_usd <= 0
                    and net_cash_bs <= 0
                ):
                    raise HTTPException(
                        status_code=400,
                        detail={
                            "code": "IGTF_CASH_CHANNEL_MISMATCH",
                            "message": (
                                "Factura fiscal declara pago en efectivo pero el "
                                "desglose no contiene efectivo."
                            ),
                        },
                    )
        igtf_amount = pos_checkout.validate_igtf(payload.igtf_amount, expected_igtf)
        total_usd = pos_checkout.money(goods_total + igtf_amount)
        total_bs = pos_checkout.money(total_usd * d_bcv_rate)
        tendered_usd = pos_checkout.money(collected_usd + change_usd)
        # 参考号统一改为选填：电子支付不再强制，收银员可按客户提供的凭证填写。
        debt_amount = pos_checkout.money(total_usd - collected_usd)

        # 分币舍入残差（≤0.009）不能留成欠款，否则客户档案里冒出 1 分钱永远清不掉。
        # 直接并入最大现金渠道，票据、钱箱、收入三者对得上。
        residual = debt_amount
        if Decimal("0.00") < residual <= Decimal("0.009"):
            debt_amount = Decimal("0.00")
            collected_usd = total_usd
            if normalized_splits:
                bs_part = float(normalized_splits.get("cashBs", 0) or 0)
                usd_part = float(normalized_splits.get("cashUsd", 0) or 0)
                key = "cashBs" if bs_part >= usd_part else "cashUsd"
                normalized_splits[key] = float(
                    pos_checkout.money(Decimal(str(normalized_splits[key] or 0)) + residual)
                )

        # 6. 销售模式门禁：零售 Detal 不允许任何未结清余额；
        #    批发 Mayor 才能挂账，且必须有客户账期，避免绕过前端直接造欠条。
        terms_days = payload.payment_terms_days
        if terms_days is None and client and client.payment_terms:
            terms_days = int(client.payment_terms)

        # 业务口径：税控正单必须全额收清。挂账部分留在内部单/待开票队列，
        # 客户还清后再补开；否则钱没到账票已开，IVA 等于店里先垫。
        # 注意：税票已强制 sale_mode=detal，所以这条必须排在 Detal 未结清之前，
        # 否则只会返回通用的 POS_DETAL_PAYMENT_REQUIRED，丢掉税票专属错误码。
        if payload.document_kind == DOCUMENT_KIND_FISCAL and debt_amount > Decimal("0.009"):
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "FISCAL_CREDIT_NOT_ALLOWED",
                    "message": (
                        "Modo fiscal: la factura exige cobro total. "
                        "Para venta a crédito use un recibo interno y facture "
                        "cuando el saldo esté cobrado."
                    ),
                },
            )
        # 零售 Detal 不允许任何未结清余额；批发 Mayor 才能挂账。
        if sale_mode == "detal" and debt_amount > Decimal("0.009"):
            raise HTTPException(
                status_code=400,
                detail=t("POS_DETAL_PAYMENT_REQUIRED"),
            )
        if sale_mode == "mayor" and debt_amount > Decimal("0.009"):
            if client is None:
                raise HTTPException(
                    status_code=400,
                    detail=t("POS_DEBT_CLIENT_MISSING", client_name=client_name),
                )
            if not terms_days or int(terms_days) <= 0:
                raise HTTPException(
                    status_code=400,
                    detail=t("POS_MAYOR_TERMS_REQUIRED", client_name=client_name),
                )

        # 6.1 挂账预校验（防并发超额度）
        if debt_amount > 0:
            if client is None:
                raise HTTPException(status_code=400, detail=t("POS_DEBT_CLIENT_MISSING", client_name=client_name))
            projected_debt = pos_checkout.money(Decimal(str(client.debt)) + debt_amount)
            credit_limit = pos_checkout.money(client.credit_limit)
            if projected_debt > credit_limit:
                raise HTTPException(
                    status_code=400,
                    detail=t("POS_CREDIT_LIMIT_EXCEEDED",
                             debt=pos_checkout.money(client.debt),
                             total_usd=debt_amount,
                             credit_limit=credit_limit),
                )

        # 7. 生成订单头（必须先开班：没有已开启的钱箱不开单）
        open_shift = shifts.get_open_shift(session, actor.username)
        if open_shift is not None and (open_shift.opened_at or "")[:10] != business_today().strftime("%Y-%m-%d"):
            raise HTTPException(
                status_code=409,
                detail="Hay una caja abierta de un día anterior. Realice el cierre de esa caja antes de vender hoy.",
            )
        auto_opening = False
        # 关账会先把班次置 CLOSING；这里复检一次，别把单挂到已关的班次上。
        shift = shifts.current_shift_for_sale(session, actor.username)
        order_no = make_order_no(
            sale_mode,
            payload.sales_channel,
            payload.document_kind == DOCUMENT_KIND_FISCAL,
        )
        if collected_usd == 0:
            payment_status = "UNPAID"
        elif debt_amount > 0:
            payment_status = "PARTIAL"
        else:
            payment_status = "PAID"
        # 账期已在上面按“单据级优先，否则客户档案”解析
        due_date = None
        if debt_amount > 0 and terms_days and terms_days > 0:
            # 与 Order.created_at 同口径（VE naive），否则逾期计算会差 4 小时
            due_date = (
                datetime.now(_VENEZUELA_TZ) + timedelta(days=int(terms_days))
            ).replace(tzinfo=None)

        # 批发单据的送货信息（格式不合法就不落库，不阻断下单）
        delivery_day = None
        if payload.delivery_date:
            try:
                delivery_day = datetime.strptime(payload.delivery_date, "%Y-%m-%d").date()
            except ValueError:
                delivery_day = None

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
            client_name=client_name,
            client_id=client.id if client else None,
            request_id=request_id,
            request_fingerprint=request_fingerprint,
            operator=actor.username,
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
                normalized_splits, d_bcv_rate, payload.payment_method
            ),
            sale_mode=sale_mode,
            sales_channel=sales_channel,
            document_kind=document_kind,
            billing_status=billing_status,
            payment_reference=(str(payload.payment_reference or "").strip() or None),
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
            shift_id=shift.id,
            # 归属与钱箱解耦：terminal_id / business_date 始终落库，
            # 班次只记现金抽屉，不承担"这单是谁在哪台机开的"。
            terminal_id=current_terminal_id(),
            business_date=business_today().strftime("%Y-%m-%d"),
        )
        session.add(new_order)
        session.flush() # 获取 new_order.id

        # 8. 批量生成订单明细
        for oi in items_to_create:
            session.add(OrderItem(order_id=new_order.id, **oi))

        # 9. 原子更新客户欠款
        if debt_amount > 0:
            # 先在 SQL 层把新欠款 round 到 2 位再比较，避免 0.1 + 0.2 <= 0.3
            # 因 float 表示成 0.30000000000000004 被误判超额度。
            rounded_debt = cast(
                func.round(cast(Client.debt + float(debt_amount), Numeric), 2),
                Float,
            )
            debt_updated = session.exec(
                update(Client)
                .where(
                    Client.id == client.id,
                    rounded_debt <= Client.credit_limit,
                )
                .values(debt=rounded_debt)
            )
            if debt_updated.rowcount != 1:
                raise HTTPException(status_code=400, detail=t("CREDIT_LIMIT_EXCEEDED"))

        order_id = new_order.id

        log_action(
            session, actor.username, actor.role, "POS_ORDER",
            f"POS venta completada, N°: {order_no}, Bruto: ${total_gross:.2f}, "
            f"Descuento: {discount_percent}% / ${total_discount:.2f}, "
            f"Base: ${total_base:.2f}, IVA: ${total_tax:.2f}, "
            f"IGTF: ${igtf_amount:.2f}, Total: ${total_usd:.2f}"
        )
        if auto_opening:
            log_action(
                session, actor.username, actor.role, "SHIFT_AUTO_OPEN",
                f"Caja #{shift.id} abierta automáticamente por la primera venta; "
                f"fondo continuado ${float(shift.opening_float_usd):.2f} / Bs {float(shift.opening_float_bs):.2f}",
            )

        if price_approver:
            log_action(
                session, actor.username, actor.role, "POS_BELOW_COST_APPROVED",
                f"Venta bajo costo autorizada, N°: {order_no}, autorizado por: {price_approver}"
            )

        if manual_price_approver:
            price_lines = "; ".join(
                f"{row['oem']}: {row['catalog_price']:.2f}->{row['submitted_price']:.2f}"
                for row in manual_price_overrides
            )
            log_action(
                session, actor.username, actor.role, "POS_MANUAL_PRICE_APPROVED",
                f"Precio manual autorizado, N°: {order_no}, "
                f"autorizado por: {manual_price_approver}, "
                f"motivo: {manual_price_reason or '-'}, líneas: {price_lines}",
            )

        session.commit()

        # 赊账信息：到期日、账期与挂账后的客户累计欠款（小票/前端要显示）
        client_debt_after = None
        if client is not None:
            client_debt_after = session.exec(
                select(Client.debt).where(Client.id == client.id)
            ).one()

        return {
            "status": "success",
            "order_no": order_no,
            "order_id": order_id,
            "total_usd": float(total_usd),
            "total_bs": float(total_bs),
            "bcv_rate": float(d_bcv_rate),
            "gross_amount_usd": float(total_gross),
            "discount_amount_usd": float(total_discount),
            "client_discount_percent": float(discount_percent),
            "has_manual_price": bool(manual_price_overrides),
            "manual_price_approved_by": manual_price_approver,
            "manual_price_reason": manual_price_reason,
            "base_amount_usd": float(total_base),
            "tax_amount_usd": float(total_tax),
            "igtf_amount_usd": float(igtf_amount),
            "paid_amount_usd": float(collected_usd),
            "tendered_usd": float(tendered_usd),
            "change_usd": float(change_usd),
            "payment_status": payment_status,
            "sale_mode": sale_mode,
            "document_kind": document_kind,
            "billing_status": billing_status,
            "due_date": due_date.strftime("%Y-%m-%d") if due_date else None,
            "payment_terms": int(terms_days) if terms_days else 0,
            "client_debt_after": float(client_debt_after or 0),
            "delivery_date": delivery_day.isoformat() if delivery_day else None,
            "delivery_address": (payload.delivery_address or "").strip() or None,
            "client_ref": (payload.client_ref or "").strip() or None,
            "client_rif": client_rif or None,
            "shift_id": shift.id,
            "shift_opened_automatically": bool(shift.opened_automatically),
            "shift_opening_float_pending": bool(shift.opening_float_pending),
        }

    except IntegrityError:
        session.rollback()
        cached = _idempotent_response(session, request_id, request_fingerprint)
        if cached is not None:
            return cached
        raise HTTPException(status_code=409, detail=t("ORDER_CREATE_CONFLICT"))
    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error en cobro: {e}")
        raise HTTPException(status_code=500, detail=t("PAYMENT_INTERNAL_ERROR"))


def _can_view_all_sales(actor: Actor) -> bool:
    """全店销售历史权限；没有它只能看本人开的单。"""
    return has_permission(actor, "sales:history_all")


def _can_view_client_pii(actor: Actor) -> bool:
    """销售历史里的客户电话/RIF/地址等 PII 字段。"""
    return has_permission(actor, "clients:pii")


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
    limit: int = Query(200, description="返回条数限制"),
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
    
    # 统一搜索：单号 / 客户名 / 明细商品（词序无关、去重音、忽略横杠）
    if q:
        from app.models import OrderItem

        clauses = order_search_clauses(
            Order, OrderItem, q, regexp=session.get_bind().dialect.name == "postgresql"
        )
        if clauses:
            stmt = stmt.where(and_(*clauses))
    else:
        # 无搜索词时才分页：搜索走「返回全部匹配」，避免结果被页边界截断。
        # X-Total-Count 让前端知道还有多少页，不用靠「返回不足 limit 条」猜。
        total = session.exec(select(func.count()).select_from(stmt.order_by(None).subquery())).one()
        # 兜底：有的内部调用/测试直接以函数方式调用本路由，不经过 FastAPI 参数解析，
        # offset 会保持默认的 Query 对象。类型不对就按第一页处理。
        page_offset = offset if isinstance(offset, int) else 0
        if response is not None and hasattr(response, "headers"):
            response.headers["X-Total-Count"] = str(int(total or 0))
        stmt = stmt.offset(page_offset).limit(limit)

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

    items_by_order = _serialize_order_items(session, orders, actor)
    can_view_pii = _can_view_client_pii(actor)
    result = []
    for o in orders:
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
            "sale_mode": o.sale_mode,
            "sales_channel": o.sales_channel,
            "document_kind": o.document_kind,
            "billing_status": o.billing_status,
            "paymentReference": o.payment_reference,
            "paymentSplits": json.loads(o.payment_splits) if o.payment_splits else None,
            "bcvRate": o.bcv_rate,
            "status": o.status,
            "payment_status": o.payment_status,
            "paid_amount_usd": o.paid_amount_usd,
            "due_date": o.due_date.strftime("%Y-%m-%d") if o.due_date else None,
            "client_id": o.client_id,
            "payment_terms_days": o.payment_terms_days,
            "delivery_date": o.delivery_date.isoformat() if o.delivery_date else None,
            "delivery_address": o.delivery_address if can_view_pii else None,
            "client_ref": o.client_ref if can_view_pii else None,
            "client_rif": o.client_rif if can_view_pii else None,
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

    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail=t("ORDER_NOT_FOUND"))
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
            if refund_method not in {"Cash_USD", "Cash_BS", "Card_POS", "Biopago", "Pago_Movil"}:
                raise HTTPException(status_code=400, detail=t("REFUND_METHOD_INVALID"))

        # 现金退款必须落到当班钱箱；上一营业日未关的钱箱不能继续退现金。
        # 非现金退款原路退回，不动钱箱，也不受旧班次阻塞。
        cash_refund = refund_method in {"Cash_USD", "Cash_BS"} or (
            refund_method is None and _refund_may_pay_cash(order)
        )
        shift = shifts.get_open_shift(session, actor.username) if cash_refund else None
        if shift is not None and (shift.opened_at or "")[:10] != business_today().strftime("%Y-%m-%d"):
            raise HTTPException(
                status_code=409,
                detail="Hay una caja abierta de un día anterior. Realice el cierre de esa caja antes de devolver hoy.",
            )
        # 首次现金退款不再自动开班：没有开启的钱箱就直接拒绝，让人先去点钞开班。
        if cash_refund and shift is None:
            shift = shifts.current_shift_for_sale(session, actor.username)
        refund_bcv_rate = None
        if refund_method in {"Cash_BS", "Card_POS", "Biopago", "Pago_Movil"}:
            # 优先用原订单汇率快照；老订单没有快照时才取当前有效汇率。
            # 当前汇率不可用或已陈旧时必须拒绝，不能悄悄按另一个汇率退款。
            order_rate = float(order.bcv_rate or 0.0)
            if order_rate > 0:
                refund_bcv_rate = order_rate
            else:
                rate_snapshot = fx.get_effective_rate(session=session)
                if rate_snapshot.rate <= 0 or rate_snapshot.stale:
                    raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))
                refund_bcv_rate = float(rate_snapshot.rate)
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
            f"Ejecutar devolución POS, N°: {order_no}, monto: ${refund_record.refund_amount_usd:.2f}"
            + (f", motivo: {payload.reason.strip()}" if payload and payload.reason and payload.reason.strip() else ""),
        )
        if refund_approver:
            log_action(
                session,
                actor.username,
                actor.role,
                "POS_REFUND_HIGH_VALUE_APPROVED",
                f"Devolución de alto valor autorizada, N°: {order_no}, autorizado por: {refund_approver}",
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


@router.get("/api/held-orders")
def get_held_orders(
    sale_mode: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    # Detal / Mayor 各自独立挂单池；sale_mode 传了就按来源隔离，
    # 不传时保留旧客户端“全店可见”的兼容行为。
    stmt = select(HeldOrder)
    if sale_mode:
        stmt = stmt.where(HeldOrder.sale_mode == sale_mode)
    stmt = stmt.order_by(HeldOrder.id.desc())
    return session.exec(stmt).all()


@router.post("/api/held-orders")
def create_held_order(
    payload: HeldOrderCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    if not payload.items:
        raise HTTPException(status_code=400, detail=t("HELD_ORDER_EMPTY"))

    now = datetime.now(_VENEZUELA_TZ)
    unit_decimal_map = unit_allows_decimal_map(session)
    base_unit_by_oem = {
        str(product.oem or "").strip(): str(product.base_unit or "").strip()
        for product in session.exec(
            select(Product).where(
                Product.oem.in_({item.oem for item in payload.items})
            )
        ).all()
    }
    items_payload = [
        {
            "oem": item.oem,
            "name": item.name,
            "brand": item.brand,
            "quantity": float(item.quantity),
            "price": float(item.price),
            # 审计批次5 W3：挂单必须保留销售单位与换算数量快照，
            # 取回结账才不丢包装换算（箱装线少扣库存）与税额口径。
            "unit_code": item.unit_code,
            # 同模式取回时保留手选档位；不同模式已由 sale_mode 隔离。
            "price_tier": item.price_tier,
            "base_quantity": float(item.base_quantity) if item.base_quantity is not None else None,
            "base_unit_allows_decimal": bool(
                unit_decimal_map.get(
                    base_unit_by_oem.get(
                        str(item.oem or "").strip(),
                        str(item.unit_code or ""),
                    )
                    .strip()
                    .casefold(),
                    False,
                )
            ),
        }
        for item in payload.items
    ]
    total_amount = sum(
        Decimal(str(item.price)) * item.quantity for item in payload.items
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    held = HeldOrder(
        hold_no=f"HOLD-{now.strftime('%Y%m%d-%H%M%S%f')}",
        client_name=payload.client_name.strip() or "Cliente general",
        payment_method=payload.payment_method,
        sale_mode=payload.sale_mode,
        sales_channel=payload.sales_channel or payload.sale_mode,
        created_by=actor.username,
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
    return {"status": "success", "message": "Pedido en espera eliminado"}


def _shift_totals(shift: CashRegisterSession) -> tuple[float, float, float]:
    rate = float(shift.bcv_rate_snapshot or 0.0) or 1.0
    system = (
        float(shift.system_cash_usd or 0.0)
        + float(shift.system_zelle or 0.0)
        + float(shift.system_usdt or 0.0)
        + (
            float(shift.system_pago_movil or 0.0)
            + float(shift.system_transfer_bs or 0.0)
            + float(shift.system_card_pos or 0.0)
            + float(shift.system_biopago or 0.0)
            + float(shift.system_cash_bs or 0.0)
        ) / rate
    )
    actual = (
        float(shift.actual_cash_usd or 0.0)
        + float(shift.actual_zelle or 0.0)
        + float(shift.actual_usdt or 0.0)
        + (
            float(shift.actual_pago_movil or 0.0)
            + float(shift.actual_transfer_bs or 0.0)
            + float(shift.actual_card_pos or 0.0)
            + float(shift.actual_biopago or 0.0)
            + float(shift.actual_cash_bs or 0.0)
        ) / rate
    )
    return round(system, 2), round(actual, 2), round(actual - system, 2)


def _staff_can_checkout(user: StaffUser) -> bool:
    """能否作为收银员使用 POS；admin/super_admin 仍按角色旁路。"""
    if (user.role or "") in ("admin", "super_admin"):
        return True
    permissions = user.permissions or []
    return "*" in permissions or "pos:checkout" in permissions


def _require_store_scope(actor: Actor) -> None:
    """跨人/跨钱箱管理只允许 store/all 数据范围；收银员只能操作自己的班次。"""
    if not scope_matches_store(actor):
        raise HTTPException(
            status_code=403,
            detail="No autorizado para gestionar cajas de otros operadores",
        )


def _daily_close_records(
    session: Session, date_str: str
) -> tuple[str, list[CashRegisterSession]]:
    try:
        start = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    end = start + timedelta(days=1)
    start_s = start.strftime("%Y-%m-%d 00:00:00")
    end_s = end.strftime("%Y-%m-%d 00:00:00")
    records = session.exec(
        select(CashRegisterSession)
        .where(
            CashRegisterSession.opened_at >= start_s,
            CashRegisterSession.opened_at < end_s,
        )
        .order_by(CashRegisterSession.id.asc())
    ).all()
    return start.strftime("%Y-%m-%d"), records


def _daily_close_payload(date_str: str, records: list[CashRegisterSession]) -> dict:
    rows = []
    open_count = 0
    closed_count = 0
    total_revenue = total_base = total_iva = total_igtf = 0.0
    system_total = actual_total = difference_total = 0.0
    for record in records:
        system, actual, difference = _shift_totals(record)
        is_closed = record.status == "CLOSED"
        if record.status == "OPEN":
            open_count += 1
        elif is_closed:
            closed_count += 1
            total_revenue += float(record.total_revenue_usd or 0)
            total_base += float(record.total_base_amount_usd or 0)
            total_iva += float(record.total_iva_amount_usd or 0)
            total_igtf += float(record.total_igtf_amount_usd or 0)
            system_total += system
            actual_total += actual
            difference_total += difference
        rows.append(
            {
                "id": record.id,
                "operator": record.operator or record.opened_by,
                "opened_by": record.opened_by,
                "closed_by": record.closed_by,
                "status": record.status,
                "opened_at": record.opened_at,
                "closed_at": record.closed_at,
                "opening_float_usd": round(float(record.opening_float_usd or 0), 2),
                "opening_float_bs": round(float(record.opening_float_bs or 0), 2),
                "total_revenue_usd": round(float(record.total_revenue_usd or 0), 2),
                "system_total_usd": system if is_closed else None,
                "actual_total_usd": actual if is_closed else None,
                "difference_usd": difference if is_closed else None,
            }
        )
    reason = ""
    if open_count:
        reason = f"Cierre los {open_count} turnos abiertos antes del resumen diario"
    elif not closed_count:
        reason = "No hay turnos cerrados en la fecha"
    return {
        "date": date_str,
        "shift_count": len(records),
        "closed_shift_count": closed_count,
        "open_shift_count": open_count,
        "total_revenue_usd": round(total_revenue, 2),
        "total_base_amount_usd": round(total_base, 2),
        "total_iva_amount_usd": round(total_iva, 2),
        "total_igtf_amount_usd": round(total_igtf, 2),
        "system_total_usd": round(system_total, 2),
        "actual_total_usd": round(actual_total, 2),
        "difference_usd": round(difference_total, 2),
        "can_close": open_count == 0 and closed_count > 0,
        "reason": reason,
        "shifts": rows,
    }


def _shift_payload(session: Session, shift: CashRegisterSession, end_ve=None) -> dict:
    return {
        "shift": shift,
        "summary": shifts.build_shift_summary(session, shift, end_ve=end_ve),
        "movements": shifts.list_movements(session, shift),
    }


def _empty_daily_cash_payload() -> dict:
    """当天还没开班时的空壳：金额全空，前端据此显示“Abrir caja”。"""
    return {
        "shift": None,
        "summary": None,
        "cash": {
            "expected_usd": 0.0,
            "expected_bs": 0.0,
            "actual_usd": None,
            "actual_bs": None,
            "difference_usd": None,
            "bcv_rate": 0.0,
        },
        "channels": {},
        "day": {},
        "scope_summary": None,
        "closed": False,
        "stale": False,
        "created": False,
        "blind": False,
        "day_preview": False,
    }


def _other_terminal_shift(session: Session, operator: str) -> Optional[dict]:
    """本账号的 OPEN 抽屉若开在「别的终端」上，返回它的摘要；否则 None。

    审计 4.12：终端号漂移后 POS 会判定未开班、管理列表却显示在班，
    这里把另一终端的抽屉信息带回前端，给出「认领」入口而不是笼统提示。
    """
    current = (current_terminal_id() or "").strip()
    if not current:
        return None
    other = shifts.get_open_shift_for_operator(session, operator)
    if other is None or other.status != "OPEN":
        return None
    other_tid = (other.terminal_id or "").strip()
    if not other_tid or other_tid == current:
        return None
    return {
        "shift_id": other.id,
        "operator": other.operator,
        "terminal_id": other_tid,
        "terminal_label": other.terminal_label or "",
        "opened_at": other.opened_at or "",
        "opening_float_usd": round(float(other.opening_float_usd or 0), 2),
        "opening_float_bs": round(float(other.opening_float_bs or 0), 2),
    }


def _day_preview_payload(session: Session, operator: Optional[str] = None) -> dict:
    """没开班时的只读当日流水。

    管理员（shift:report / shift:manage）经常只是查账，不该为了看一眼当日
    收了多少现金就去点钞开班。这里按“自然日 + 全店”汇总一遍，字段与开班后
    的日结保持一致，但明确标记 day_preview=True：这不是某个抽屉的对账数，
    不参与任何关账计算。
    """
    payload = _empty_daily_cash_payload()
    payload["day_preview"] = True
    payload["other_terminal"] = _other_terminal_shift(session, operator) if operator else None
    day = business_today()
    start_ve = datetime.combine(day, datetime.min.time())
    end_ve = start_ve + timedelta(days=1)
    try:
        rate = float(fx.get_effective_rate(session=session).rate)
        summary = compute_period_summary(
            session,
            start_ve=start_ve,
            end_ve=end_ve,
            fallback_rate=rate,
            expense_window="created_at",
            refund_mode="refund_records",
        )
    except Exception as exc:  # 汇总失败不能把“查流水”整页打成 500
        logger.warning("当日流水预览计算失败: %s", exc)
        return payload

    totals = summary.get("summary", {}) or {}
    channels = summary.get("expected_cash_drawer", {}) or {}
    payload["cash"]["bcv_rate"] = round(float(summary.get("bcv_rate") or 0), 4)
    payload["channels"] = {
        key: {"expected": None, "actual": round(float(value or 0), 2), "currency": currency}
        for key, value, currency in (
            ("cashUsd", channels.get("cashUsd"), "USD"),
            ("cashBs", channels.get("cashBs"), "Bs"),
            ("cardPos", channels.get("cardPos"), "Bs"),
            ("biopago", channels.get("biopago"), "Bs"),
            ("pagoMovil", channels.get("pagoMovil"), "Bs"),
            ("transfer", channels.get("transfer"), "Bs"),
            ("zelle", channels.get("zelle"), "USD"),
            ("usdt", channels.get("usdt"), "USD"),
        )
    }
    receivable = session.exec(select(func.coalesce(func.sum(Client.debt), 0))).one()
    payload["day"] = {
        "retail_sales_usd": round(float(totals.get("total_retail_sales_usd", 0) or 0), 2),
        "wholesale_sales_usd": round(float(totals.get("total_wholesale_sales_usd", 0) or 0), 2),
        "wholesale_credit_usd": round(float(totals.get("total_wholesale_credit_usd", 0) or 0), 2),
        "collections_usd": round(float(totals.get("total_repaid_usd", 0) or 0), 2),
        "receivables_usd": round(float(receivable or 0), 2),
        "expenses_usd": round(float(totals.get("total_expenses_usd", 0) or 0), 2),
        "refunds_usd": round(float(totals.get("total_refund_usd", 0) or 0), 2),
        "refund_base_usd": round(float(totals.get("total_refund_base_usd", 0) or 0), 2),
        "total_sales_usd": round(float(totals.get("total_sales_usd", 0) or 0), 2),
        "net_sales_usd": round(float(totals.get("total_net_sales_usd", 0) or 0), 2),
    }
    return payload


def _daily_cash_payload(
    session: Session,
    shift: CashRegisterSession,
    *,
    stale: bool = False,
    created: bool = False,
    blind: bool = False,
) -> dict:
    end_ve = shifts.parse_ve(shift.closed_at) if shift.status == "CLOSED" else None
    summary = shifts.build_shift_summary(session, shift, end_ve=end_ve)
    channels = summary["expected_cash_drawer"]
    totals = summary["summary"]
    rate = float(summary["bcv_rate"]) or 1.0
    expected_usd = round(float(channels.get("cashUsd", 0) or 0), 2)
    expected_bs = round(float(channels.get("cashBs", 0) or 0), 2)
    closed = shift.status == "CLOSED"
    actual_usd = round(float(shift.actual_cash_usd or 0), 2) if closed else None
    actual_bs = round(float(shift.actual_cash_bs or 0), 2) if closed else None
    channel_defs = (
        ("cashUsd", "USD", "actual_cash_usd"),
        ("cashBs", "Bs", "actual_cash_bs"),
        ("cardPos", "Bs", "actual_card_pos"),
        ("biopago", "Bs", "actual_biopago"),
        ("pagoMovil", "Bs", "actual_pago_movil"),
        ("transfer", "Bs", "actual_transfer_bs"),
        ("zelle", "USD", "actual_zelle"),
        ("usdt", "USD", "actual_usdt"),
    )
    channel_payload = {}
    for key, currency, actual_attr in channel_defs:
        expected = round(float(channels.get(key, 0) or 0), 2)
        actual = round(float(getattr(shift, actual_attr, 0) or 0), 2) if closed else None
        channel_payload[key] = {
            # 盲点关班：收银员一边数钱一边能看到“系统应该有多少”，
            # 等于把差额直接凑平。未关账且无 shift:manage 时不返回应收数。
            "expected": None if (blind and not closed) else expected,
            "actual": actual,
            "currency": currency,
            # 只暴露“这个渠道本班有没有流水”，不暴露金额：前端据此把
            # 没动过的渠道折起来一键记 0，减少每天固定 5 次抄数。
            # 盲点模式下也只泄露 0/非 0，不泄露应收数。
            "has_movement": abs(expected) >= 0.005 or bool(actual and abs(actual) >= 0.005),
        }
    difference = (
        round(
            sum(
                (channel["actual"] - channel["expected"])
                / (rate if channel["currency"] == "Bs" else 1)
                for channel in channel_payload.values()
            ),
            2,
        )
        if closed
        else None
    )
    receivable = session.exec(
        select(func.coalesce(func.sum(Client.debt), 0))
    ).one()
    return {
        "shift": shift,
        "summary": summary,
        "cash": {
            "expected_usd": None if (blind and not closed) else expected_usd,
            "expected_bs": None if (blind and not closed) else expected_bs,
            "actual_usd": actual_usd,
            "actual_bs": actual_bs,
            "difference_usd": difference,
            "bcv_rate": round(rate, 4),
        },
        "channels": channel_payload,
        "day": {
            "retail_sales_usd": round(float(totals.get("total_retail_sales_usd", 0) or 0), 2),
            "wholesale_sales_usd": round(float(totals.get("total_wholesale_sales_usd", 0) or 0), 2),
            "wholesale_credit_usd": round(float(totals.get("total_wholesale_credit_usd", 0) or 0), 2),
            "collections_usd": round(float(totals.get("total_repaid_usd", 0) or 0), 2),
            "receivables_usd": round(float(receivable or 0), 2),
            "expenses_usd": round(float(totals.get("total_expenses_usd", 0) or 0), 2),
            "refunds_usd": round(float(totals.get("total_refund_usd", 0) or 0), 2),
            "refund_base_usd": round(float(totals.get("total_refund_base_usd", 0) or 0), 2),
            "total_sales_usd": round(float(totals.get("total_sales_usd", 0) or 0), 2),
            "net_sales_usd": round(float(totals.get("total_net_sales_usd", 0) or 0), 2),
        },
        "scope_summary": shifts.build_scope_summary(session, shift, end_ve=end_ve),
        "closed": closed,
        "stale": stale,
        "created": created,
        "blind": bool(blind and not closed),
    }


@router.get("/api/pos/terminal-day")
def get_terminal_day_settlement(
    business_date: Optional[str] = Query(None),
    terminal_id: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """某终端某营业日的终端日结（只读）。

    不给 business_date 就取今天；不给 terminal_id 就取当前终端。
    没有班次时返回 settled=False，不伪造空行。
    """
    import app.services.daily_settlement as daily_settlement

    day = (business_date or "").strip() or business_today().strftime("%Y-%m-%d")
    terminal = (terminal_id or "").strip() or current_terminal_id()
    row = session.exec(
        select(daily_settlement.CashDailySettlement).where(
            daily_settlement.CashDailySettlement.business_date == day,
            daily_settlement.CashDailySettlement.terminal_id == terminal,
        )
    ).first()
    orders = daily_settlement.order_totals_for_terminal_day(session, day, terminal)
    if row is None:
        return {
            "business_date": day,
            "terminal_id": terminal,
            "settled": False,
            "orders": orders,
        }
    return {
        "business_date": row.business_date,
        "terminal_id": row.terminal_id,
        "terminal_label": row.terminal_label,
        "settled": True,
        "expected_usd": row.expected_usd,
        "expected_bs": row.expected_bs,
        "counted_usd": row.counted_usd,
        "counted_bs": row.counted_bs,
        "difference_usd": row.difference_usd,
        "difference_bs": row.difference_bs,
        "shift_count": row.shift_count,
        "status": row.status,
        "orders": orders,
    }


@router.post("/api/pos/terminal-day/rebuild")
def rebuild_terminal_day_settlement(
    payload: dict,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """管理员手动重算终端日结（历史数据补算用，幂等）。"""
    _require_store_scope(actor)
    import app.services.daily_settlement as daily_settlement

    day = str(payload.get("business_date") or "").strip()
    terminal = str(payload.get("terminal_id") or "").strip() or current_terminal_id()
    if not day:
        raise HTTPException(status_code=400, detail="Falta la fecha de negocio")
    row = daily_settlement.rebuild_terminal_day(session, day, terminal)
    session.commit()
    if row is None:
        return {"status": "no_shifts", "business_date": day, "terminal_id": terminal}
    return {
        "status": "ok",
        "business_date": row.business_date,
        "terminal_id": row.terminal_id,
        "shift_count": row.shift_count,
        "difference_usd": row.difference_usd,
        "difference_bs": row.difference_bs,
    }


@router.get("/api/pos/cash-close")
def get_daily_cash_close(
    shift_id: Optional[int] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage", "pos:checkout")),
):
    """当前营业日的唯一钱箱。

    当天还没有开班时返回空壳（shift=None），由前端引导点钞开班；
    不再为了“看日结”而自动创建一个没收过钞的钱箱。

    shift_id 仅供有 shift:manage 的管理员查看指定收银员的钱箱；
    收银员只能看自己的，传了也拒绝，避免越权。
    """
    if shift_id is not None:
        record = session.get(CashRegisterSession, shift_id)
        if not record:
            raise HTTPException(status_code=404, detail="Cierre no encontrado")
        if not _can_read_shift(actor, record):
            raise HTTPException(status_code=403, detail="No puede ver el turno de otro operador")
        day = business_today().strftime("%Y-%m-%d")
        stale = (record.opened_at or "")[:10] != day and record.status == "OPEN"
        return _daily_cash_payload(session, record, stale=stale)

    day = business_today().strftime("%Y-%m-%d")
    start_s = f"{day} 00:00:00"
    end_s = f"{(business_today() + timedelta(days=1)).strftime('%Y-%m-%d')} 00:00:00"
    terminal = current_terminal_id()
    query = select(CashRegisterSession).where(
        CashRegisterSession.operator == actor.username,
        CashRegisterSession.opened_at >= start_s,
        CashRegisterSession.opened_at < end_s,
    )
    if terminal:
        query = query.where(
            or_(
                CashRegisterSession.terminal_id == terminal,
                CashRegisterSession.terminal_id == "",
            )
        )
    record = session.exec(query.order_by(CashRegisterSession.id.desc())).first()
    if record is None:
        existing = shifts.get_open_shift(session, actor.username)
        if existing is not None:
            record = existing
        else:
            # 不再自动开班：没有开启的钱箱就返回当日流水预览，
            # 前端据此显示“未开班”提示 + 当日流水，开班做成显式按钮。
            return _day_preview_payload(session, operator=actor.username)
    stale = (record.opened_at or "")[:10] != day
    return _daily_cash_payload(
        session, record, stale=stale, blind=not has_permission(actor, "shift:manage")
    )


def _verify_close_authorization(
    session: Session,
    actor: Actor,
    shift: CashRegisterSession,
    actuals: dict,
    auth_mode: str = "",
    authorization: str = "",
) -> str:
    """关班差异授权（审计批次4.12 #4）。

    差异 ≤ 0.01：返回空串，authorized_by 文本只作备注。
    差异 > 0.01：
      - shift:manage 岗位 = 其本人即授权人；
      - 其余角色必须给管理员密码或员工条码，经 _authorize_shift_close 验证，
        返回的是验证过的授权人，而不是客户端自填的名字。
    """
    summary = shifts.build_shift_summary(session, shift)
    channels = summary["expected_cash_drawer"]
    rate = float(summary["bcv_rate"]) or 1.0
    difference_usd = 0.0
    for key, actual in actuals.items():
        system = float(channels.get(key, 0) or 0)
        diff = float(actual or 0) - system
        difference_usd += (
            diff / rate
            if key in ("cashBs", "cardPos", "biopago", "pagoMovil", "transfer")
            else diff
        )
    if abs(difference_usd) <= 0.01:
        return ""
    if has_permission(actor, "shift:manage"):
        return actor.username
    return _authorize_shift_close(
        session, (auth_mode or "").strip().lower(), authorization or ""
    )


def _authorize_shift_close(session: Session, mode: str, secret: str) -> str:
    """用管理员密码或员工条码换取一次 shift:manage 授权，返回授权人。"""
    value = (secret or "").strip()
    if not value:
        raise HTTPException(status_code=403, detail="Cierre requiere contraseña o código de empleado")

    if mode == "barcode":
        employee = session.exec(
            select(Employee).where(Employee.employee_code == value, Employee.status == "ACTIVE")
        ).first()
        staff = session.get(StaffUser, employee.user_id) if employee and employee.user_id else None
        if staff:
            approver = Actor(username=staff.username, role=staff.role, permissions=staff.permissions)
            if has_permission(approver, "shift:manage"):
                return employee.full_name or f"{employee.employee_code} ({staff.username})"
        raise HTTPException(status_code=403, detail="Código de empleado inválido o sin permiso de cierre")

    for admin in session.exec(select(AdminUser)).all():
        if verify_password(value, admin.password_hash):
            return admin.username
    for staff in session.exec(select(StaffUser)).all():
        approver = Actor(username=staff.username, role=staff.role, permissions=staff.permissions)
        if has_permission(approver, "shift:manage") and verify_password(value, staff.password_hash):
            return staff.username
    raise HTTPException(status_code=403, detail="Contraseña inválida o sin permiso de cierre")


@router.post("/api/pos/cash-close/close")
def close_daily_cash(
    payload: DailyCashClosePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage", "pos:checkout")),
):
    """日终关账：只核对 Efectivo USD / Bs，保存后锁定当天钱箱。

    管理员可通过 shift_id 代关指定收银员的钱箱；收银员只能关自己的，
    且在无 shift:manage 时必须提供管理员密码或员工条码授权。
    """
    approver = None
    if not has_permission(actor, "shift:manage"):
        approver = _authorize_shift_close(
            session, (payload.auth_mode or "").strip().lower(), payload.authorization
        )
    if payload.shift_id is not None:
        if not has_permission(actor, "shift:manage"):
            raise HTTPException(status_code=403, detail="No tiene permiso para cerrar otra caja")
        shift = session.get(CashRegisterSession, payload.shift_id)
        if not shift:
            raise HTTPException(status_code=404, detail="Cierre no encontrado")
        if shift.status != "OPEN":
            raise HTTPException(status_code=409, detail="La caja ya está cerrada")
    else:
        shift = shifts.get_open_shift(session, actor.username)
    if not shift:
        raise HTTPException(status_code=404, detail="No hay una caja abierta")

    shift, summary = shifts.close_cash_shift(
        session,
        shift,
        actor_name=actor.username,
        actual_cash_usd=float(payload.actual_cash_usd),
        actual_cash_bs=float(payload.actual_cash_bs),
        actual_card_pos=None if payload.actual_card_pos is None else float(payload.actual_card_pos),
        actual_biopago=None if payload.actual_biopago is None else float(payload.actual_biopago),
        actual_pago_movil=None if payload.actual_pago_movil is None else float(payload.actual_pago_movil),
        notes=payload.notes,
        difference_reason=payload.difference_reason,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_CLOSE_CASH",
        f"Cierre de caja #{shift.id}: esperado ${float(summary['cash_difference']['expected_usd']):.2f} "
        f"+ Bs {float(summary['cash_difference']['expected_bs']):.2f}, "
        f"real ${float(summary['cash_difference']['actual_usd']):.2f} "
        f"+ Bs {float(summary['cash_difference']['actual_bs']):.2f}, "
        f"diferencia ${float(summary['difference_usd']):.2f}, "
        f"motivo: {payload.difference_reason or '-'}"
        + (f", autorizado por {approver}" if approver else ""),
    )
    session.commit()
    session.refresh(shift)
    return _daily_cash_payload(session, shift)


def _actual_map(payload: ShiftClosePayload) -> dict:
    return {
        "cashUsd": payload.actual_cash_usd,
        "cashBs": payload.actual_cash_bs,
        "cardPos": payload.actual_card_pos_bs,
        "biopago": payload.actual_biopago_bs,
        "pagoMovil": payload.actual_pago_movil_bs,
        "transfer": payload.actual_transfer_bs,
        "zelle": payload.actual_zelle_usd,
        "usdt": payload.actual_usdt_usd,
    }


def _actual_total_usd(actuals: dict, rate: float) -> float:
    """实盘全渠道折合 USD，与日汇总口径一致。"""
    rate = float(rate or 1.0)
    return round(
        float(actuals.get("cashUsd", 0) or 0)
        + float(actuals.get("zelle", 0) or 0)
        + float(actuals.get("usdt", 0) or 0)
        + (
            float(actuals.get("cashBs", 0) or 0)
            + float(actuals.get("cardPos", 0) or 0)
            + float(actuals.get("biopago", 0) or 0)
            + float(actuals.get("pagoMovil", 0) or 0)
            + float(actuals.get("transfer", 0) or 0)
        ) / rate,
        2,
    )


def _validate_actual_channels(session: Session, shift: CashRegisterSession, actual_map: dict) -> dict:
    """校验关班实盘；返回已经填写的渠道金额。"""
    preview = shifts.build_shift_summary(session, shift)
    expected = preview["expected_cash_drawer"]
    missing = []
    for key, value in actual_map.items():
        if value is not None:
            continue
        if key in ("cashUsd", "cashBs") or abs(float(expected.get(key, 0) or 0)) > 0.005:
            missing.append(key)
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Faltan canales por contar: {', '.join(missing)}",
        )
    return {key: float(value or 0) for key, value in actual_map.items()}


@router.get("/api/pos/shifts/current")
def get_current_shift(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    shift = shifts.get_open_shift(session, actor.username)
    if not shift:
        return {
            "shift": None,
            "other_terminal": _other_terminal_shift(session, actor.username),
        }
    payload = _shift_payload(session, shift)
    if not has_permission(actor, "shift:manage"):
        # 盲点关班：应收金额只在主管那边可见，收银员先数后提交。
        payload["summary"] = None
        payload["blind"] = True
    return payload


@router.post("/api/pos/shifts/current/reclaim")
def reclaim_current_shift(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """把本账号开在别的终端上的 OPEN 抽屉认领到当前终端（审计 4.12）。

    终端号存在浏览器 localStorage；换源/清缓存后新终端号找不到旧抽屉，
    POS 会误判「未开班」而管理列表仍显示在班。收银员在本终端显式点「认领」
    即可把抽屉改绑到当前终端，避免卡在「需开班 ↔ 已开班」死循环。
    """
    current = (current_terminal_id() or "").strip()
    if not current:
        raise HTTPException(status_code=400, detail="No se pudo identificar este terminal.")
    own = shifts.get_open_shift(session, actor.username)
    if own is not None:
        return _shift_payload(session, own)
    other = shifts.get_open_shift_for_operator(session, actor.username)
    if other is None:
        raise HTTPException(status_code=404, detail="No hay caja abierta para este usuario.")
    shift = shifts.reclaim_shift_terminal(
        session,
        other,
        terminal_id=current,
        terminal_label=current_terminal_label(),
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(shift)
    return _shift_payload(session, shift)


@router.post("/api/pos/shifts/open")
def open_shift(
    payload: ShiftOpenPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    shift, created = shifts.open_shift(
        session,
        actor.username,
        opening_float_usd=float(payload.opening_float_usd),
        opening_float_bs=float(payload.opening_float_bs),
        notes=payload.notes,
    )
    if created:
        log_action(
            session,
            actor.username,
            actor.role,
            "SHIFT_OPEN",
            f"Apertura de caja #{shift.id} (terminal {shift.terminal_id or '-'}), "
            f"fondo contado ${float(shift.opening_float_usd):.2f} / Bs {float(shift.opening_float_bs):.2f}",
        )
    session.commit()
    session.refresh(shift)
    payload_out = _shift_payload(session, shift)
    # 先把 shift 序列化成普通 dict，再结束 _shift_payload 打开的只读事务。
    # 否则请求 Session 会带着 idle-in-transaction 回到连接池，PG 测试里
    # 下一次 TRUNCATE 会等锁；直接 commit 又会让 ORM 对象过期，响应丢字段。
    payload_out["shift"] = jsonable_encoder(shift)
    session.commit()
    # created=False：同一终端重复点开班，钱箱没新建，前端别再提示“已开班”。
    payload_out["created"] = created
    payload_out["already_open"] = not created
    return payload_out


@router.get("/api/pos/shifts/cashiers")
def list_shift_cashiers(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """可被管理员代开钱箱的收银员名单，并标出谁已有 OPEN 班次。"""
    _require_store_scope(actor)
    users = session.exec(select(StaffUser).order_by(StaffUser.username.asc())).all()
    rows = []
    for user in users:
        if not _staff_can_checkout(user):
            continue
        opened = shifts.get_open_shift(session, user.username)
        rows.append(
            {
                "username": user.username,
                "full_name": user.full_name or "",
                "role": user.role,
                "open_shift_id": opened.id if opened else None,
            }
        )
    return {"cashiers": rows}


@router.post("/api/pos/shifts/open-proxy")
def proxy_open_shift(
    payload: ShiftProxyOpenPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """管理员代指定收银员开钱箱；归属该收银员，期初由执行管理员录入。"""
    _require_store_scope(actor)
    target = (payload.operator or "").strip()
    user = session.exec(select(StaffUser).where(StaffUser.username == target)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Cajero no encontrado")
    if not _staff_can_checkout(user):
        raise HTTPException(status_code=400, detail="El usuario no tiene permiso de caja")

    shift, created = shifts.open_shift_for_operator(
        session,
        target,
        actor.username,
        opening_float_usd=float(payload.opening_float_usd),
        opening_float_bs=float(payload.opening_float_bs),
        notes=payload.notes,
        terminal_id=(payload.terminal_id or current_terminal_id()),
        terminal_label=payload.terminal_label or None,
    )
    if not created:
        raise HTTPException(
            status_code=409,
            detail=f"El cajero ya tiene una caja abierta (#{shift.id})",
        )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_OPEN_PROXY",
        f"Apertura de caja #{shift.id} para {target}, fondo ${float(shift.opening_float_usd):.2f} / "
        f"Bs {float(shift.opening_float_bs):.2f}; ejecutado por {actor.username}",
    )
    session.commit()
    session.refresh(shift)
    return _shift_payload(session, shift)


@router.post("/api/pos/shifts/current/opening-float")
def set_shift_opening_float(
    payload: ShiftOpeningFloatPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report")),
):
    shift = shifts.get_open_shift(session, actor.username)
    if not shift:
        raise HTTPException(status_code=404, detail="No hay una caja abierta")
    shifts.update_opening_float(
        session,
        shift,
        float(payload.opening_float_usd) if payload.opening_float_usd is not None else None,
        float(payload.opening_float_bs) if payload.opening_float_bs is not None else None,
        payload.notes,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_OPENING_FLOAT",
        f"Caja #{shift.id}: fondo ${float(shift.opening_float_usd):.2f} / Bs {float(shift.opening_float_bs):.2f}",
    )
    session.commit()
    session.refresh(shift)
    return _shift_payload(session, shift)


@router.get("/api/pos/shifts/current/movements")
def get_shift_movements(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report")),
):
    shift = shifts.get_open_shift(session, actor.username)
    if not shift:
        return []
    return shifts.list_movements(session, shift)


@router.post("/api/pos/shifts/current/movements")
def create_shift_movement(
    payload: CashMovementPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    shift = shifts.get_open_shift(session, actor.username)
    if not shift:
        raise HTTPException(status_code=409, detail="Abra la caja antes de registrar movimientos")
    movement = shifts.add_movement(
        session,
        shift,
        movement_type=payload.movement_type,
        amount=float(payload.amount),
        currency=payload.currency,
        exchange_rate=float(payload.exchange_rate or shift.bcv_rate_snapshot),
        reference=payload.reference,
        notes=payload.notes,
        created_by=actor.username,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_CASH_MOVEMENT",
        f"Caja #{shift.id}: {movement.movement_type} {float(movement.amount):.2f} {movement.currency}",
    )
    session.commit()
    session.refresh(movement)
    return movement


@router.post("/api/pos/shifts/current/close")
def close_current_shift(
    payload: ShiftClosePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report")),
):
    shift = shifts.get_open_shift(session, actor.username)
    if not shift:
        raise HTTPException(status_code=404, detail="No hay una caja abierta")

    actuals = _validate_actual_channels(session, shift, _actual_map(payload))
    verified_by = _verify_close_authorization(
        session, actor, shift, actuals,
        payload.auth_mode or "", payload.authorization or "",
    )
    shift, summary = shifts.close_shift(
        session,
        shift,
        actor_name=actor.username,
        actuals=actuals,
        notes=payload.notes,
        authorized_by=verified_by or (payload.authorized_by or "").strip(),
        difference_reason=payload.difference_reason,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_CLOSE",
        f"Cierre de caja #{shift.id}, sistema ${float(summary['summary']['expected_drawer_usd']):.2f}, "
        f"real ${_actual_total_usd(actuals, summary['bcv_rate']):.2f}, diferencia ${float(summary.get('difference_usd', 0)):.2f}",
    )
    session.commit()
    session.refresh(shift)
    return {**_shift_payload(session, shift, end_ve=shifts.parse_ve(shift.closed_at)), "difference_usd": summary["difference_usd"]}


def _open_shift_for_management(session: Session, shift_id: int) -> CashRegisterSession:
    shift = session.get(CashRegisterSession, shift_id)
    if not shift:
        raise HTTPException(status_code=404, detail="Turno no encontrado")
    if shift.status != "OPEN":
        raise HTTPException(status_code=409, detail="El turno ya está cerrado")
    return shift


@router.get("/api/pos/shifts/open")
def list_open_shifts(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """后台查看进行中的收银钱箱；收银员只能看到本人在班。"""
    query = select(CashRegisterSession).where(
        CashRegisterSession.status == "OPEN"
    )
    if not scope_matches_store(actor):
        query = query.where(
            or_(
                CashRegisterSession.opened_by == actor.username,
                CashRegisterSession.closed_by == actor.username,
                CashRegisterSession.operator == actor.username,
            )
        )
    records = session.exec(
        query.order_by(CashRegisterSession.id.asc())
    ).all()
    return {
        "shifts": [
            {
                "id": record.id,
                "operator": record.operator,
                "opened_by": record.opened_by,
                "opened_at": record.opened_at,
                "opening_float_usd": round(float(record.opening_float_usd or 0), 2),
                "opening_float_bs": round(float(record.opening_float_bs or 0), 2),
                "opened_automatically": bool(record.opened_automatically),
                "opening_float_pending": bool(record.opening_float_pending),
                "opening_counted": bool(record.opening_counted),
                "terminal_id": record.terminal_id or "",
                "terminal_label": record.terminal_label or "",
            }
            for record in records
        ],
    }


@router.post("/api/pos/shifts/{shift_id}/opening-float")
def proxy_set_shift_opening_float(
    shift_id: int,
    payload: ShiftOpeningFloatPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """管理员代收银员补录/修改期初备用金，钱箱归属不变。"""
    _require_store_scope(actor)
    shift = _open_shift_for_management(session, shift_id)
    owner = shift.operator or shift.opened_by
    shifts.update_opening_float(
        session,
        shift,
        float(payload.opening_float_usd) if payload.opening_float_usd is not None else None,
        float(payload.opening_float_bs) if payload.opening_float_bs is not None else None,
        payload.notes,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_OPENING_FLOAT_PROXY",
        f"Caja #{shift.id} de {owner}: fondo ${float(shift.opening_float_usd):.2f} / Bs {float(shift.opening_float_bs):.2f}; "
        f"ejecutado por {actor.username}",
    )
    session.commit()
    session.refresh(shift)
    return _shift_payload(session, shift)


@router.post("/api/pos/shifts/{shift_id}/movements")
def proxy_create_shift_movement(
    shift_id: int,
    payload: CashMovementPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """管理员代收银员登记现金流动，钱箱归属不变。"""
    _require_store_scope(actor)
    shift = _open_shift_for_management(session, shift_id)
    owner = shift.operator or shift.opened_by
    movement = shifts.add_movement(
        session,
        shift,
        movement_type=payload.movement_type,
        amount=float(payload.amount),
        currency=payload.currency,
        exchange_rate=float(payload.exchange_rate or shift.bcv_rate_snapshot),
        reference=payload.reference,
        notes=payload.notes,
        created_by=actor.username,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_CASH_MOVEMENT_PROXY",
        f"Caja #{shift.id} de {owner}: {movement.movement_type} {float(movement.amount):.2f} {movement.currency}; "
        f"ejecutado por {actor.username}",
    )
    session.commit()
    session.refresh(movement)
    return movement


@router.post("/api/pos/shifts/{shift_id}/close")
def proxy_close_shift(
    shift_id: int,
    payload: ShiftClosePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """管理员代收银员关班；closed_by 记实际操作人，operator 保持原收银员。"""
    _require_store_scope(actor)
    shift = _open_shift_for_management(session, shift_id)
    owner = shift.operator or shift.opened_by
    actuals = _validate_actual_channels(session, shift, _actual_map(payload))
    shift, summary = shifts.close_shift(
        session,
        shift,
        actor_name=actor.username,
        operator_name=owner,
        actuals=actuals,
        notes=payload.notes,
        # 代关人经 shift:manage 依赖验证，其本人即授权人（审计批次4.12 #4）。
        authorized_by=actor.username,
        difference_reason=payload.difference_reason,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_CLOSE_PROXY",
        f"Cierre de caja #{shift.id} de {owner}; sistema ${float(summary['summary']['expected_drawer_usd']):.2f}, "
        f"real ${_actual_total_usd(actuals, summary['bcv_rate']):.2f}, diferencia ${float(summary.get('difference_usd', 0)):.2f}; "
        f"ejecutado por {actor.username}",
    )
    session.commit()
    session.refresh(shift)
    return {**_shift_payload(session, shift, end_ve=shifts.parse_ve(shift.closed_at)), "difference_usd": summary["difference_usd"]}


@router.get("/api/pos/day-close")
def get_day_close(
    date: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """按营业日读取班次汇总；有 OPEN 班次时只返回待处理状态。"""
    _require_store_scope(actor)
    day = date or business_today().strftime("%Y-%m-%d")
    normalized, records = _daily_close_records(session, day)
    return _daily_close_payload(normalized, records)


def _daily_close_pdf_path(day: str) -> str:
    return os.path.join(UPLOAD_DIR, f"cierre_diario_{day.replace('-', '')}.pdf")


def _daily_close_file(
    session: Session, actor: Actor, day: str, records: list[CashRegisterSession]
) -> tuple[str, dict]:
    payload = _daily_close_payload(day, records)
    if payload["open_shift_count"]:
        raise HTTPException(status_code=409, detail=payload["reason"])
    if payload["closed_shift_count"] == 0:
        raise HTTPException(status_code=409, detail=payload["reason"])
    pdf_path = _daily_close_pdf_path(day)
    build_daily_close_pdf(
        pdf_path=pdf_path,
        date=day,
        rows=payload["shifts"],
        totals=payload,
        settings=read_system_settings(session),
        generated_by=actor.username,
    )
    return pdf_path, payload


@router.post("/api/pos/day-close")
def create_day_close(
    date: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """生成一张日汇总 ACTA；要求当天所有班次已关闭。"""
    _require_store_scope(actor)
    day = date or business_today().strftime("%Y-%m-%d")
    normalized, records = _daily_close_records(session, day)
    pdf_path, payload = _daily_close_file(session, actor, normalized, records)
    log_action(
        session,
        actor.username,
        actor.role,
        "DAILY_CLOSE",
        f"Cierre diario {normalized}: {payload['closed_shift_count']} turnos, "
        f"ventas ${payload['total_revenue_usd']:.2f}, sistema ${payload['system_total_usd']:.2f}, "
        f"real ${payload['actual_total_usd']:.2f}, diferencia ${payload['difference_usd']:.2f}; "
        f"archivo {os.path.basename(pdf_path)}",
    )
    session.commit()
    return {**payload, "pdf_ready": True}


@router.get("/api/pos/day-close/pdf")
def get_day_close_pdf(
    date: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    _require_store_scope(actor)
    day = date or business_today().strftime("%Y-%m-%d")
    normalized, records = _daily_close_records(session, day)
    pdf_path, _ = _daily_close_file(session, actor, normalized, records)
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"cierre_diario_{normalized}.pdf",
    )


@router.get("/api/pos/shifts")
def list_shifts(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(500, ge=1, le=1000, description="返回条数限制"),
    offset: int = Query(0, ge=0, description="跳过条数，用于翻页"),
    response: Response = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    query = select(CashRegisterSession).order_by(CashRegisterSession.id.desc())
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        query = query.where(
            CashRegisterSession.closed_at >= start_dt.strftime("%Y-%m-%d 00:00:00")
        )
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        query = query.where(
            CashRegisterSession.closed_at
            < (end_dt + timedelta(days=1)).strftime("%Y-%m-%d 00:00:00")
        )
    if status:
        query = query.where(CashRegisterSession.status == status.upper())

    # 收银员有 shift:manage（能开关自己的班）但没有 shift:report（不该看别人点钞）。
    # 以前这个判断漏了：只要有 shift:manage 就能翻全店班次和每班现金差异。
    if not has_permission(actor, "shift:report") and data_scope(actor) == DATA_SCOPE_OWN:
        query = query.where(
            or_(
                CashRegisterSession.opened_by == actor.username,
                CashRegisterSession.closed_by == actor.username,
            )
        )

    total = session.exec(
        select(func.count()).select_from(query.order_by(None).subquery())
    ).one()
    page_offset = offset if isinstance(offset, int) else 0
    if response is not None and hasattr(response, "headers"):
        response.headers["X-Total-Count"] = str(int(total or 0))
    return session.exec(query.offset(page_offset).limit(limit)).all()


@router.get("/api/pos/shifts/mine")
def list_my_shifts(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=200),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """收银员本人班次历史；只按当前登录账号过滤，不暴露其他收银员。"""
    query = select(CashRegisterSession).where(
        or_(
            CashRegisterSession.operator == actor.username,
            CashRegisterSession.opened_by == actor.username,
            CashRegisterSession.closed_by == actor.username,
        )
    )
    if start_date:
        query = query.where(CashRegisterSession.opened_at >= start_date)
    if end_date:
        try:
            end_exclusive = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        # opened_at 既可能是 "YYYY-MM-DD HH:MM:SS"，也可能是 ISO 的 "T" 分隔；
        # 用次日零点做开区间比较，避免当天开着的班次被字符串比较漏掉。
        query = query.where(
            CashRegisterSession.opened_at < end_exclusive.strftime("%Y-%m-%d 00:00:00")
        )
    if status:
        query = query.where(CashRegisterSession.status == status.upper())
    records = session.exec(query.order_by(CashRegisterSession.id.desc()).limit(limit)).all()
    rows = []
    for record in records:
        system_total, actual_total, difference = _shift_totals(record)
        # 开着的班次还没写 total_revenue_usd，列表不能一直显示 $0.00；
        # 直接按该班次订单合计算，与点开后的流水合计对齐。
        revenue = float(record.total_revenue_usd or 0)
        if record.status == "OPEN":
            revenue = float(
                session.exec(
                    select(func.coalesce(func.sum(Order.total_usd), 0))
                    .where(Order.shift_id == record.id)
                    .where(Order.status != "OPENING")
                ).one()
                or 0
            )
        rows.append(
            {
                "id": record.id,
                "status": record.status,
                "opened_at": record.opened_at,
                "closed_at": record.closed_at,
                "opened_by": record.opened_by,
                "closed_by": record.closed_by,
                "operator": record.operator,
                "opening_float_usd": round(float(record.opening_float_usd or 0), 2),
                "opening_float_bs": round(float(record.opening_float_bs or 0), 2),
                "opened_automatically": bool(record.opened_automatically),
                "opening_float_pending": bool(record.opening_float_pending),
                "total_revenue_usd": round(revenue, 2),
                "system_total_usd": system_total,
                "actual_total_usd": actual_total if record.status == "CLOSED" else None,
                "difference_usd": difference if record.status == "CLOSED" else None,
            }
        )
    return rows


@router.get("/api/pos/shifts/{shift_id}/summary")
def get_shift_summary(
    shift_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    shift = _authorized_shift_flow(shift_id, session, actor)
    return _shift_payload(session, shift, end_ve=shifts.parse_ve(shift.closed_at))


@router.get("/api/pos/shifts/{shift_id}/audit")
def get_shift_audit(
    shift_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report", "shift:manage")),
):
    """班次只读审计：签账值、重算值、实盘值并排，并标出归属异常的单据。

    回答的是「差的钱从哪来」，不改任何数据。收银员只能看本人班次。
    """
    record = _authorized_shift_flow(shift_id, session, actor)
    return shift_audit.build_shift_audit(session, record)


@router.post("/api/pos/shift-handover", deprecated=True)
def create_shift_handover(
    payload: ShiftHandoverPayload,
    session: Session = Depends(get_session),
    # 审计批次3 P1：这是写接口（落一条 CLOSED 钱箱记录），
    # 只读的 shift:report 权限不能伪造关账台账。
    actor: Actor = Depends(RequirePermission("shift:manage"))
):
    """兼容旧客户端归档已关班记录；有 OPEN 班次时必须走新版关班接口。"""
    _require_store_scope(actor)
    if shifts.get_open_shift(session):
        raise HTTPException(
            status_code=409,
            detail="Hay una caja abierta: use POST /api/pos/shifts/current/close",
        )
    closed_at = datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")
    session_record = CashRegisterSession(
        opened_at=closed_at,
        closed_at=closed_at,
        status="CLOSED",
        operator=actor.username,
        bcv_rate_snapshot=float(payload.bcv_rate),
        total_base_amount_usd=float(payload.system_base_amount_usd),
        total_iva_amount_usd=float(payload.system_tax_amount_usd),
        total_igtf_amount_usd=float(payload.system_igtf_amount_usd),
        system_card_pos=float(payload.system_card_pos_bs),
        system_biopago=float(payload.system_biopago_bs),
        system_pago_movil=float(payload.system_pago_movil_bs),
        system_cash_bs=float(payload.system_cash_bs),
        system_cash_usd=float(payload.system_cash_usd),
        system_zelle=float(payload.system_zelle_usd),
        system_transfer_bs=float(payload.system_transfer_bs),
        system_usdt=float(payload.system_usdt_usd),
        actual_card_pos=float(payload.actual_card_pos_bs),
        actual_biopago=float(payload.actual_biopago_bs),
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
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_HANDOVER",
        f"Cierre de caja archivado, efectivo real: ${float(payload.actual_cash_usd):.2f}, "
        f"ventas totales: ${float(payload.system_total_usd):.2f}",
    )
    session.commit()
    session.refresh(session_record)

    return {
        "status": "success",
        "message": "Cierre de caja archivado exitosamente",
        "id": session_record.id,
    }


def _can_read_shift(actor: Actor, record: CashRegisterSession) -> bool:
    """全店数据范围可读任意班次；own 范围只能读本人经手的班次。"""
    if scope_matches_store(actor):
        return True
    return actor.username in {
        record.opened_by,
        record.closed_by,
        record.operator,
    }


def _authorized_shift_flow(
    shift_id: int, session: Session, actor: Actor
) -> CashRegisterSession:
    record = session.get(CashRegisterSession, shift_id)
    if not record:
        raise HTTPException(status_code=404, detail="Cierre no encontrado")
    if not _can_read_shift(actor, record):
        raise HTTPException(status_code=403, detail="No puede ver el turno de otro operador")
    return record


@router.get("/api/pos/shifts/{shift_id}/flow")
def get_shift_flow(
    shift_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report", "shift:manage")),
):
    """班次逐笔流水 JSON，供后台报表钻取。收银员只能看本人班次。"""
    record = _authorized_shift_flow(shift_id, session, actor)
    return {
        "shift": {
            "id": record.id,
            "status": record.status,
            "opened_at": record.opened_at,
            "closed_at": record.closed_at,
            "opened_by": record.opened_by,
            "closed_by": record.closed_by,
            "operator": record.operator,
            "opening_float_usd": float(record.opening_float_usd or 0),
            "opening_float_bs": float(record.opening_float_bs or 0),
            "opened_automatically": bool(record.opened_automatically),
            "opening_float_pending": bool(record.opening_float_pending),
        },
        "flow": build_shift_flow(session, record),
    }


@router.get("/api/pos/cash-close/summary.pdf")
def get_cash_close_summary_pdf(
    shift_id: Optional[int] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage", "pos:checkout")),
):
    """Resumen de caja imprimible: sirve con el turno abierto o cerrado."""
    payload = get_daily_cash_close(shift_id=shift_id, session=session, actor=actor)
    record = payload.get("shift") if isinstance(payload, dict) else None
    if not record:
        raise HTTPException(status_code=404, detail="No hay caja abierta para imprimir")
    summary = payload.get("summary") or {}
    pdf_path = os.path.join(UPLOAD_DIR, f"resumen_caja_{record.id}.pdf")
    build_cash_close_summary_pdf(
        pdf_path=pdf_path,
        record=record,
        summary=summary,
        scope_summary=payload.get("scope_summary") or [],
        settings=read_system_settings(session),
        operator_label=actor.username,
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"resumen_caja_{record.id}.pdf",
    )


@router.get("/api/pos/shifts/{shift_id}/flow.pdf")
def get_shift_flow_pdf(
    shift_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report", "shift:manage")),
):
    """班次流水 A4：销售、退款、回款、开支、现金存取。收银员只能看本人班次。"""
    record = _authorized_shift_flow(shift_id, session, actor)
    flow = build_shift_flow(session, record)
    pdf_path = os.path.join(UPLOAD_DIR, f"flujo_z_{record.id}.pdf")
    build_shift_flow_pdf(
        pdf_path=pdf_path,
        record=record,
        flow=flow,
        settings=read_system_settings(session),
        operator_label=actor.username,
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"flujo_z_{record.id}.pdf")


@router.get("/api/pos/shift-records/{record_id}/pdf")
def get_shift_record_pdf(
    record_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """Acta de cierre de caja (A4) —— 各渠道系统 vs 实盘 + 签字位。"""
    record = _authorized_shift_flow(record_id, session, actor)
    pdf_path = os.path.join(UPLOAD_DIR, f"cierre_z_{record.id}.pdf")
    build_shift_close_pdf(
        pdf_path=pdf_path,
        record=record,
        settings=read_system_settings(session),
        operator_label=actor.username,
        movements=shifts.list_movements(session, record),
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    return FileResponse(pdf_path, media_type="application/pdf")


def _shift_records_query(
    *,
    start_date: Optional[str],
    end_date: Optional[str],
    status: Optional[str],
    q: Optional[str],
):
    """后台 Cierre 历史/导出的共用过滤条件。"""
    filters = []
    # OPEN 记录没有 closed_at，日期筛选按 opened_at 计入，避免选了日期就看不到进行中的钱箱。
    date_col = func.coalesce(CashRegisterSession.closed_at, CashRegisterSession.opened_at)
    if start_date:
        filters.append(date_col >= start_date)
    if end_date:
        filters.append(date_col <= f"{end_date} 23:59:59")
    if status:
        filters.append(CashRegisterSession.status == status.upper())
    if q and q.strip():
        needle = f"%{q.strip()}%"
        filters.append(
            or_(
                CashRegisterSession.operator.ilike(needle),
                CashRegisterSession.opened_by.ilike(needle),
                CashRegisterSession.closed_by.ilike(needle),
                CashRegisterSession.notes.ilike(needle),
                CashRegisterSession.difference_reason.ilike(needle),
            )
        )
    return select(CashRegisterSession).where(*filters)


def _scope_shift_records(actor: Actor, query):
    """Cierre 历史：store/all 看全店，own 只看本人经手的班次。"""
    if scope_matches_store(actor):
        return query
    return query.where(
        or_(
            CashRegisterSession.opened_by == actor.username,
            CashRegisterSession.closed_by == actor.username,
            CashRegisterSession.operator == actor.username,
        )
    )


def _shift_record_diff(record: CashRegisterSession) -> float:
    record_rate = float(record.bcv_rate_snapshot or 0) or 1.0
    return round(
        float(record.actual_cash_usd or 0)
        - float(record.system_cash_usd or 0)
        + (float(record.actual_cash_bs or 0) - float(record.system_cash_bs or 0)) / record_rate,
        2,
    )


def _shift_records_summary(records: list[CashRegisterSession]) -> dict:
    closed = [r for r in records if r.status == "CLOSED"]
    return {
        "count": len(records),
        "closed_count": len(closed),
        "expected_usd": round(sum(float(r.system_cash_usd or 0) for r in closed), 2),
        "actual_usd": round(sum(float(r.actual_cash_usd or 0) for r in closed), 2),
        "difference_usd": round(sum(_shift_record_diff(r) for r in closed), 2),
    }


@router.get("/api/pos/shift-records")
def get_shift_records(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """后台 Cierre 历史：日期、状态、收银员/备注搜索 + 分页 + 合计。

    未传 status 时返回全部（含进行中的 OPEN），供管理员找到要代关的钱箱。
    """
    query = _scope_shift_records(
        actor,
        _shift_records_query(
            start_date=start_date, end_date=end_date, status=status, q=q
        ),
    )
    records = session.exec(query.order_by(CashRegisterSession.id.desc()).limit(5000)).all()
    total = len(records)
    start = (page - 1) * page_size
    return {
        "items": records[start : start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "summary": _shift_records_summary(records),
    }


@router.get("/api/pos/shift-records/export")
def export_shift_records(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """按当前筛选导出 Cierre CSV；用分号分隔，Excel 西语环境直接打开。"""
    import csv
    import io

    query = _scope_shift_records(
        actor,
        _shift_records_query(
            start_date=start_date, end_date=end_date, status=status, q=q
        ),
    )
    records = session.exec(query.order_by(CashRegisterSession.id.desc()).limit(5000)).all()
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "ID",
            "Estado",
            "Operador",
            "Abierto",
            "Cerrado",
            "Esperado USD",
            "Real USD",
            "Diferencia USD",
            "Notas",
        ]
    )
    for record in records:
        writer.writerow(
            [
                record.id,
                record.status,
                record.operator,
                record.opened_at or "",
                record.closed_at or "",
                f"{float(record.system_cash_usd or 0):.2f}",
                f"{float(record.actual_cash_usd or 0):.2f}",
                f"{_shift_record_diff(record):.2f}",
                record.difference_reason or record.notes or "",
            ]
        )
    filename = f"cierres_{start_date or 'inicio'}_{end_date or 'hoy'}.csv"
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ══════════════════════════ 移动端流水分页接口 ══════════════════════════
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
):
    """移动端流水列表分页：服务端过滤 + 今日聚合 + 内联 client_phone。"""
    import re
    from sqlalchemy import func

    base = select(Order).where(Order.status != "OPENING")

    if sale_mode:
        base = base.where(Order.sale_mode == sale_mode)

    if status == "PARTIAL":
        base = base.where(Order.payment_status == "PARTIAL")
    elif status == "UNPAID":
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
    scope = _scope_condition(actor)

    total = session.exec(select(func.count()).select_from(base.subquery())).one()

    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    today_start = now_ve.replace(hour=0, minute=0, second=0, microsecond=0)
    today_where = [Order.created_at >= today_start]
    pending_where = [Order.payment_status != "PAID"]
    unpaid_where = [
        Order.created_at >= today_start,
        Order.payment_status != "PAID",
        Order.status != "REFUNDED",
    ]
    if scope is not None:
        today_where.append(scope)
        pending_where.append(scope)
        unpaid_where.append(scope)

    today_count, today_sales = session.exec(select(
        func.count(Order.id),
        func.coalesce(func.sum(Order.total_usd), 0.0),
    ).where(*today_where)).one()
    pending_count = session.exec(
        select(func.count(Order.id)).where(*pending_where)
    ).one()
    today_unpaid = session.exec(
        select(Order.total_usd, Order.paid_amount_usd).where(*unpaid_where)
    ).all()
    today_receivable = round(
        sum(max(0.0, float(total or 0.0) - float(paid or 0.0)) for total, paid in today_unpaid),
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

    items_by_order = _serialize_order_items(session, orders, actor)
    today_ve = business_today()
    result = []
    for o in orders:
        time_str = o.created_at.strftime("%Y-%m-%d %H:%M:%S") if o.created_at else ""
        unpaid_usd = round(
            max(0.0, float(o.total_usd or 0.0) - float(o.paid_amount_usd or 0.0)), 2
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
            "client_rif": o.client_rif if can_view_pii else None,
            "operator": o.operator,
            "totalBs": o.total_bs,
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
            "paymentSplits": json.loads(o.payment_splits) if o.payment_splits else None,
            "bcvRate": o.bcv_rate,
            "status": o.status,
            "payment_status": o.payment_status,
            "paid_amount_usd": o.paid_amount_usd,
            "unpaid_usd": unpaid_usd,
            "due_date": due_date_str,
            "overdue_days": overdue_days,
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

    return {
        "items": result,
        "total": int(total),
        "today_stats": {
            "sales": float(today_sales),
            "count": int(today_count),
            "pending": int(pending_count),
            "receivable": float(today_receivable),
        },
    }


@router.get("/api/pos/receivables/overdue")
def get_overdue_receivables(
    as_of: Optional[str] = Query(None, description="业务截止日 YYYY-MM-DD，缺省今天（委内瑞拉）"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(
        RequireAnyPermission("fiado:pay", "financial:view", "sales:history_all")
    ),
):
    """应收逾期看板：按客户聚合已过期未结清的销售单。"""
    target = business_today()
    if as_of:
        try:
            target = datetime.strptime(as_of, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return overdue_summary(session, target)
