"""库存出入库流水：列表 / 新增（联动库存）/ 删除（回滚库存）。"""

from typing import List, Optional
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from app.i18n import t
from pydantic import BaseModel, Field
import re
from sqlalchemy import func
from sqlmodel import Session, select, update

from app.database import get_session
from app.deps import Actor, RequirePermission, can_view_cost # 🌟 引入细粒度权限
from app.models import Product, InventoryTransaction
from app.services.audit import log_action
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
    quantity: int = Field(gt=0, le=10_000_000)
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
):
    # 🌟 校验类型合法性
    if payload.type not in ("IN", "OUT"):
        raise HTTPException(status_code=400, detail=t("TX_INVALID_TYPE"))
    if payload.quantity <= 0:
        raise HTTPException(status_code=400, detail=t("TX_QTY_POSITIVE"))

    # 幂等：双击/网络重试同一 request_id 只落一条流水（审计批次2 G3）。
    idem_key = operation_key("manual_transaction", payload.request_id)
    replayed = replay_or_conflict(session, idem_key, "manual_transaction", payload)
    if replayed is not None:
        return replayed

    part = _resolve_part_by_oem(session, payload.part_oem)

    if payload.type == "IN":
        # 原子自增，按主键精确命中一行
        changed = session.exec(
            update(Product)
            .where(Product.id == part.id)
            .values(stock=Product.stock + payload.quantity)
        )
        if changed.rowcount != 1:
            session.rollback()
            raise HTTPException(status_code=409, detail=t("TX_PART_CHANGED"))
    elif payload.type == "OUT":
        # 原子条件扣减：并发时只有一个能扣成功，避免超卖
        changed = session.exec(
            update(Product)
            .where(Product.id == part.id, Product.stock >= payload.quantity)
            .values(stock=Product.stock - payload.quantity)
        )
        if changed.rowcount != 1:
            session.rollback()
            raise HTTPException(status_code=400, detail=t("TX_STOCK_INSUFFICIENT"))

    session.refresh(part)
    new_stock = part.stock

    # 🌟 精度保护：使用 Decimal 计算流水总额，并组装数据库模型
    d_price = Decimal(str(payload.unit_price))
    d_qty = Decimal(str(payload.quantity))
    calculated_total = float((d_price * d_qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    
    new_tx = InventoryTransaction(
        # 手工调库也要写 part_id 和结余，否则台账与库存对不上
        part_id=part.id,
        type=payload.type,
        part_oem=payload.part_oem,
        part_name=payload.part_name,
        quantity=payload.quantity,
        balance_after=new_stock,
        unit_price=payload.unit_price,
        total_amount=calculated_total,
        customer_or_supplier=payload.customer_or_supplier,
        operator=actor.username,
        timestamp=datetime.now(timezone.utc).replace(tzinfo=None) # 明确 UTC，与模型默认同口径
    )
    
    session.add(new_tx)
    session.flush()

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_STOCK",
        details=(
            f"Movimiento de inventario por transacción: {part.name} (Código: {new_tx.part_oem}), "
            f"stock nuevo: {new_stock} "
            f"(tipo: {new_tx.type}, cantidad: {new_tx.quantity})"
        ),
    )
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

    matches = session.exec(select(Product).where(Product.oem == tx.part_oem)).all()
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