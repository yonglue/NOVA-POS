"""审计日志查询（服务端筛选 + 服务端分页）。"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlmodel import Session, select

from app.database import get_session
from app.models import AuditLog, _VENEZUELA_TZ
from app.deps import Actor, require_super_admin
from app.services.audit import apply_audit_log_filters

router = APIRouter(tags=["审计"])


@router.get("/api/audit-logs")
def get_audit_logs(
    skip: int = Query(0, ge=0, description="跳过条数"),
    limit: int = Query(100, ge=1, le=500, description="每页数量"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD（含当天）"),
    q: Optional[str] = Query(None, description="按用户/动作/详情关键字搜索"),
    role: Optional[str] = Query(None, description="角色精确筛选"),
    action: Optional[str] = Query(None, description="动作代码精确筛选"),
    actor: Actor = Depends(require_super_admin),
    session: Session = Depends(get_session),
):
    filters = {
        "start_date": start_date,
        "end_date": end_date,
        "q": q,
        "role": role,
        "action": action,
    }

    count_query = apply_audit_log_filters(
        select(func.count()).select_from(AuditLog), **filters
    )
    total = int(session.exec(count_query).one() or 0)

    query = apply_audit_log_filters(select(AuditLog), **filters)
    logs = session.exec(
        query.order_by(AuditLog.id.desc()).offset(skip).limit(limit)
    ).all()

    return {
        "total": total,
        "data": logs,
        "skip": skip,
        "limit": limit,
    }


# ──────────────────────────── 审计随机抽查 ────────────────────────────
import json
from datetime import datetime, timedelta
from pydantic import BaseModel, Field

from app.models import AuditSpotCheck, CashRegisterSession, Order
from app.services.audit import log_action, audit_detail


class SpotCheckCreatePayload(BaseModel):
    target_type: str = Field(default="ORDER", pattern="^(ORDER|SHIFT)$")
    target_id: int
    result: str = Field(default="OK", pattern="^(OK|ISSUE)$")
    notes: str = Field(default="", max_length=500)


def _spot_check_order(record: Order) -> dict:
    try:
        splits = json.loads(record.payment_splits or "{}")
    except (TypeError, ValueError):
        splits = {}
    active_splits = [k for k, v in (splits or {}).items() if abs(float(v or 0)) > 0.004]
    flags = []
    if float(record.client_discount_percent or 0) > 0 or float(record.discount_amount_usd or 0) > 0:
        flags.append("DISCOUNT")
    if len(active_splits) > 1:
        flags.append("MIXED_PAYMENT")
    if str(record.status or "").upper() == "REFUNDED":
        flags.append("REFUNDED")
    if str(record.payment_status or "").upper() not in ("", "PAID"):
        flags.append("NOT_PAID")
    if getattr(record, "pago_movil_reference_norm", None) and not bool(
        getattr(record, "pago_movil_verified", False)
    ):
        flags.append("PM_UNVERIFIED")
    return {
        "target_type": "ORDER",
        "id": record.id,
        "order_no": record.order_no,
        "created_at": str(record.created_at or ""),
        "operator": record.operator or "",
        "client_name": record.client_name or "",
        "total_usd": round(float(record.total_usd or 0), 2),
        "payment_method": record.payment_method or "",
        "payment_status": record.payment_status or "",
        "status": record.status or "",
        "client_discount_percent": float(record.client_discount_percent or 0),
        "discount_amount_usd": round(float(record.discount_amount_usd or 0), 2),
        "payment_splits": splits,
        "flags": flags,
    }


def _spot_check_shift(record: CashRegisterSession) -> dict:
    rate = float(record.bcv_rate_snapshot or 0) or 1.0
    difference = round(
        float(record.actual_cash_usd or 0)
        - float(record.system_cash_usd or 0)
        + (float(record.actual_cash_bs or 0) - float(record.system_cash_bs or 0)) / rate,
        2,
    )
    flags = []
    if (getattr(record, "close_reason", "") or "") == "TRASPASO":
        flags.append("TRASPASO")
    if abs(difference) > 0.01:
        flags.append("DIFFERENCE")
    if record.status == "OPEN":
        flags.append("OPEN")
    if record.opening_float_pending:
        flags.append("FLOAT_PENDING")
    return {
        "target_type": "SHIFT",
        "id": record.id,
        "order_no": f"T-{record.id}",
        "created_at": str(record.opened_at or ""),
        "operator": record.operator or record.opened_by or "",
        "client_name": "",
        "total_usd": round(float(record.total_revenue_usd or 0), 2),
        "payment_method": "",
        "payment_status": record.status or "",
        "status": record.status or "",
        "difference_usd": difference,
        "close_reason": getattr(record, "close_reason", "") or "",
        "closed_by": record.closed_by or "",
        "authorized_by": record.authorized_by or "",
        "flags": flags,
    }


class SpotCheckRequest(BaseModel):
    target_type: str = "ORDER"
    count: int = 5
    days: int = 30


@router.get("/api/audit/spot-checks/sample")
def sample_spot_checks(
    target_type: str = Query("ORDER", pattern="^(ORDER|SHIFT)$"),
    count: int = Query(5, ge=1, le=20),
    days: int = Query(30, ge=1, le=365),
    actor: Actor = Depends(require_super_admin),
    session: Session = Depends(get_session),
):
    """随机抽样本期订单/班次供审计复核；使用数据库随机排序，不按固定序号抽。"""
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    cutoff_dt = now_ve - timedelta(days=days)
    cutoff = cutoff_dt.strftime("%Y-%m-%d %H:%M:%S")
    if target_type == "SHIFT":
        rows = session.exec(
            select(CashRegisterSession)
            .where(CashRegisterSession.opened_at >= cutoff)
            .order_by(func.random())
            .limit(count)
        ).all()
        items = [_spot_check_shift(row) for row in rows]
    else:
        rows = session.exec(
            select(Order)
            .where(Order.created_at >= cutoff_dt)
            .order_by(func.random())
            .limit(count)
        ).all()
        items = [_spot_check_order(row) for row in rows]
    return {"target_type": target_type, "count": len(items), "items": items}


@router.post("/api/audit/spot-checks")
def create_spot_check(
    payload: SpotCheckCreatePayload,
    actor: Actor = Depends(require_super_admin),
    session: Session = Depends(get_session),
):
    """记录一次抽查结果：OK 或 ISSUE，并保留当时的数据快照。"""
    notes = (payload.notes or "").strip()
    if payload.result == "ISSUE" and not notes:
        raise HTTPException(status_code=400, detail="Explique la observación encontrada.")
    if payload.target_type == "SHIFT":
        record = session.get(CashRegisterSession, payload.target_id)
        if not record:
            raise HTTPException(status_code=404, detail="Turno no encontrado")
        snapshot = _spot_check_shift(record)
        target_no = snapshot["order_no"]
    else:
        record = session.get(Order, payload.target_id)
        if not record:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
        snapshot = _spot_check_order(record)
        target_no = record.order_no or f"#{record.id}"

    check = AuditSpotCheck(
        created_by=actor.username,
        target_type=payload.target_type,
        target_id=payload.target_id,
        target_no=target_no,
        result=payload.result,
        notes=notes,
        snapshot_json=json.dumps(snapshot, ensure_ascii=False, default=str),
    )
    session.add(check)
    session.flush()
    log_action(
        session,
        actor.username,
        actor.role,
        "AUDIT_SPOT_CHECK",
        audit_detail(
            'Muestra aleatoria {target_type} {target_no}: {result}; notas: {notes}',
            target_type=payload.target_type,
            target_no=target_no,
            result=payload.result,
            notes=notes or "-",
        ),
    )
    session.commit()
    session.refresh(check)
    return check


@router.get("/api/audit/spot-checks")
def list_spot_checks(
    limit: int = Query(50, ge=1, le=200),
    actor: Actor = Depends(require_super_admin),
    session: Session = Depends(get_session),
):
    rows = session.exec(
        select(AuditSpotCheck).order_by(AuditSpotCheck.id.desc()).limit(limit)
    ).all()
    return {"items": rows, "total": len(rows)}
