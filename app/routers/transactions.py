"""库存出入库流水：列表 / 新增（联动库存）/ 删除（回滚库存）。"""

from typing import Optional
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Header
from app.i18n import t
from pydantic import BaseModel, Field
import re
from sqlalchemy import func
from sqlmodel import Session, select, update

from app.database import get_session
from app.deps import Actor, RequirePermission, can_view_cost # 🌟 引入细粒度权限
from app.models import Product, InventoryTransaction
from app.schemas import PositiveQuantity
from app.services.audit import log_action
from app.services.inventory_kind import classify_inventory_kind
from app.services.stock import StockLine, apply_stock_lines
from app.services.idempotency import (
    commit_idempotent,
    operation_key,
    replay_or_conflict,
)

router = APIRouter(tags=["进销存"])


# 🌟 定义专属的请求载荷（防止因为模型必填字段缺失导致 422 报错）
class ManualTransactionPayload(BaseModel):
    type: str
    part_oem: str
    part_name: str
    quantity: PositiveQuantity = Field(le=10_000_000)
    unit_price: float
    customer_or_supplier: Optional[str] = ""
    # 幂等键：一次手工调整生成一次；双击/网络重试不得产生第二条流水（审计批次2 G3）
    request_id: Optional[str] = Field(default=None, max_length=64)


def _resolve_part_by_oem(session: Session, oem: str) -> Product:
    """手工流水没有 brand 字段：同 OEM 多品牌时必须拒绝，不能任选一行改库存。"""
    matches = session.exec(select(Product).where(Product.oem == oem)).all()
    if not matches:
        raise HTTPException(
            status_code=404,
            detail=t("TX_PART_OEM_NOT_FOUND", oem=oem),
        )
    if len(matches) > 1:
        raise HTTPException(
            status_code=400,
            detail=t("TX_OEM_AMBIGUOUS", oem=oem),
        )
    if not matches[0].is_active:
        raise HTTPException(
            status_code=409,
            detail={"code": "PART_ARCHIVED", "message": t("PART_ARCHIVED", oem=oem)},
        )
    return matches[0]


# 🌟 加锁：必须拥有查看历史流水的权限
@router.get("/api/transactions")
def get_transactions(
    page: int = 1,
    page_size: int = 20,
    tx_type: Optional[str] = None,
    q: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_amount: Optional[float] = None,
    category: Optional[str] = None,
    max_amount: Optional[float] = None,
    session: Session = Depends(get_session),
    # 4.12 #18 用户拍板：流水读取恢复 transactions:history（不再放宽到 parts:view）。
    actor: Actor = Depends(RequirePermission("transactions:history")),
):
    if not can_view_cost(actor) and (min_amount is not None or max_amount is not None):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="data:cost_view"),
        )
    # 1) 基础过滤（ALL / OUT / IN）
    base = select(InventoryTransaction)
    if category and category != "ALL":
        base = base.join(Product, Product.id == InventoryTransaction.part_id).where(Product.category == category)
    if tx_type == "OUT":
        base = base.where(
            InventoryTransaction.type.notin_(["IN", "PURCHASE_RECEIVE"])
        )
    elif tx_type == "IN":
        base = base.where(
            InventoryTransaction.type.in_(["IN", "PURCHASE_RECEIVE"])
        )
        
    # 2) 智能模糊搜索（忽略特殊字符如 - 和空格）
    if q:
        # 清洗查询词：去除非字母数字字符，转大写
        clean_q = re.sub(r'[^A-Z0-9]', '', q.upper())
        search = f"%{clean_q}%"
        
        # 在 SQL 层面清洗字段：去 - 去空格，并转大写
        clean_oem = func.upper(func.replace(func.replace(InventoryTransaction.part_oem, '-', ''), ' ', ''))
        clean_name = func.upper(func.replace(func.replace(InventoryTransaction.part_name, '-', ''), ' ', ''))
        clean_cust = func.upper(func.replace(func.replace(InventoryTransaction.customer_or_supplier, '-', ''), ' ', ''))
        
        base = base.where(
            clean_oem.like(search) |
            clean_name.like(search) |
            clean_cust.like(search)
        )

    # 3) 日期范围过滤
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            base = base.where(InventoryTransaction.timestamp >= start_dt)
        except ValueError:
            pass
    if end_date:
        base = base.where(InventoryTransaction.timestamp <= f"{end_date} 23:59:59")

    # 4) 金额区间过滤
    if min_amount is not None:
        base = base.where(InventoryTransaction.total_amount >= min_amount)
    if max_amount is not None:
        base = base.where(InventoryTransaction.total_amount <= max_amount)

    # 2) 总数（用于分页）
    total = session.exec(
        select(func.count()).select_from(base.subquery())
    ).one()

    # 3) 全量汇总（不受分页/过滤影响，始终返回全部数据的进出总额）
    summary_rows = session.exec(
        select(InventoryTransaction.type, func.sum(InventoryTransaction.total_amount))
        .group_by(InventoryTransaction.type)
    ).all()
    summary = {"in_total": 0.0, "out_total": 0.0}
    for t, s in summary_rows:
        s = float(s or 0)
        if t in ("IN", "PURCHASE_RECEIVE"):
            summary["in_total"] += s
        else:
            summary["out_total"] += s

    # 4) 当前页
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    items = session.exec(
        base.order_by(InventoryTransaction.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
    ).all()

    item_payloads = [item.model_dump() for item in items]
    if not can_view_cost(actor):
        for item in item_payloads:
            item.pop("unit_price", None)
            item.pop("total_amount", None)
        summary = {}
    return {
        "items": item_payloads,
        "total": total,
        "page": page,
        "page_size": page_size,
        "summary": summary,
    }


# 🌟 加锁：必须拥有管理库存的权限
@router.post("/api/transactions")
def create_transaction(
    payload: ManualTransactionPayload, # 🌟 改为接收自定义载荷
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
    session: Session = Depends(get_session),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
):
    # 🌟 校验类型合法性
    if payload.type not in ("IN", "OUT"):
        raise HTTPException(status_code=400, detail=t("TX_INVALID_TYPE"))
    if payload.quantity <= 0:
        raise HTTPException(status_code=400, detail=t("TX_QTY_POSITIVE"))

    # 幂等：双击/网络重试同一 request_id 只落一条流水（审计批次2 G3）。
    idem_key = operation_key("manual_transaction", payload.request_id or x_request_id)
    replayed = replay_or_conflict(session, idem_key, "manual_transaction", payload)
    if replayed is not None:
        return replayed

    part = _resolve_part_by_oem(session, payload.part_oem)

    try:
        # D1：锁行、负库存校验、结余、流水与审计统一交给 stock service。
        applied = apply_stock_lines(
            session,
            actor=actor,
            lines=[
                StockLine(
                    part_id=part.id,
                    quantity=payload.quantity,
                    direction=payload.type,
                    unit_price=payload.unit_price,
                    customer_or_supplier=payload.customer_or_supplier or "",
                    batch_no=f"MANUAL-{uuid4().hex[:12].upper()}",
                    audit_label="Movimiento manual",
                )
            ],
            require_active=True,
        )
        new_tx = applied.transactions[0]

        if idem_key:
            result, replayed = commit_idempotent(
                session, idem_key, "manual_transaction", payload,
                {"status": "success", "id": new_tx.id},
            )
            if replayed:
                return result
        else:
            session.commit()
        session.refresh(new_tx)
        return new_tx
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise


# 🌟 加锁：必须拥有管理库存的权限（流水删除是非常敏感的操作）
@router.delete("/api/transactions/{tx_id}")
def delete_transaction(
    tx_id: int,
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
    session: Session = Depends(get_session),
):
    tx = session.get(InventoryTransaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail=t("TX_NOT_FOUND"))

    if tx.type not in ("IN", "OUT"):
        raise HTTPException(
            status_code=400,
            detail=t("TX_DELETE_ONLY_MANUAL"),
        )

    # 只有真正的手工流水可 Anular。盘点/批量/导入/商品编辑都有各自单据，
    # 单行反冲会把批次拆散；反向流水也不能再反向，避免无尽链条。
    kind = tx.kind or classify_inventory_kind(
        tx.type, tx.customer_or_supplier, tx.batch_no, tx.reason
    )
    system_prefixes = (
        "Ajuste de inventario",
        "Edición de producto",
        "Importación",
        "Carga inicial",
        "REVERSAL",
        "Ingreso rápido móvil",
    )
    counterparty = (tx.customer_or_supplier or "").strip()
    batch_no = (tx.batch_no or "").strip()
    # D1 起手工流水也带 MANUAL- 批次号；其他批次仍只能走各自单据流程。
    if (
        kind not in ("in", "out")
        or (batch_no and not batch_no.startswith("MANUAL-"))
        or counterparty.startswith(system_prefixes)
    ):
        raise HTTPException(
            status_code=400,
            detail=t("TX_DELETE_ONLY_MANUAL"),
        )

    # 审计批次4.12 #15：先锁行再读 stock，反冲流水的 balance_after
    # 才不会被并发销售/收货夹在读取与更新之间造成结余漂移。
    matches = session.exec(
        select(Product).where(Product.oem == tx.part_oem).with_for_update()
    ).all()
    if len(matches) > 1:
        raise HTTPException(
            status_code=400,
            detail=t("TX_ROLLBACK_AMBIGUOUS", oem=tx.part_oem),
        )
    part = matches[0] if matches else None
    old_stock = new_stock = None

    if part:
        old_stock = part.stock
        if tx.type == "OUT":
            # 删除出库单，意味着把货退回来，库存增加
            changed = session.exec(
                update(Product)
                .where(Product.id == part.id)
                .values(stock=Product.stock + tx.quantity)
            )
            if changed.rowcount != 1:
                session.rollback()
                raise HTTPException(status_code=409, detail=t("TX_PART_CHANGED"))
            new_stock = old_stock + tx.quantity
        elif tx.type == "IN":
            # 删除入库单意味着把货拿走；库存不足时整单拒绝，不能悄悄扣成 0。
            if old_stock < tx.quantity:
                session.rollback()
                raise HTTPException(
                    status_code=409,
                    detail=t("TX_ROLLBACK_INSUFFICIENT_STOCK", stock=old_stock, qty=tx.quantity),
                )
            changed = session.exec(
                update(Product)
                .where(Product.id == part.id, Product.stock >= tx.quantity)
                .values(stock=Product.stock - tx.quantity)
            )
            if changed.rowcount != 1:
                session.rollback()
                raise HTTPException(status_code=409, detail=t("TX_ROLLBACK_INSUFFICIENT_STOCK", stock=old_stock, qty=tx.quantity))
            new_stock = old_stock - tx.quantity

        # 审计批次2 G4：不再物理删除流水（kardex 出现空洞、审计链断裂），
        # 而是保留原行并写一条等额反向流水，账本连续且可追责。
        session.add(
            InventoryTransaction(
                part_id=part.id,
                part_oem=tx.part_oem,
                part_name=tx.part_name,
                type="OUT" if tx.type == "IN" else "IN",
                quantity=tx.quantity,
                balance_after=new_stock,
                unit_price=tx.unit_price,
                total_amount=tx.total_amount,
                customer_or_supplier=f"REVERSAL de transacción #{tx.id}",
                operator=actor.username,
                reason=f"Anulación de transacción #{tx.id}",
                timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="UPDATE_STOCK",
            details=(
                f"Inventario revertido al anular transacción: {part.name} (Código: {tx.part_oem}), "
                f"stock anterior: {old_stock} -> stock nuevo: {new_stock} "
                f"(transacción #{tx.id} anulada con contrapartida)"
            ),
        )
    session.commit()
    return {"status": "success", "message": "Transaction reversed and stock rolled back."}