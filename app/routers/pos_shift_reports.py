"""POS 班次报表路由：班次历史、流水/审计、PDF 与关账记录导出。

只读为主；可见范围由 services/pos_shift_view.can_read_shift 统一判定。
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
import io
import os
import tempfile
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlalchemy import func, or_
from sqlmodel import Session, select

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import (
    DATA_SCOPE_OWN,
    Actor,
    RequireAnyPermission,
    RequirePermission,
    data_scope,
    has_permission,
    scope_matches_store,
)
from app.i18n import t
from app.models import CashRegisterSession, Order
from app.services.config_service import read_system_settings
from app.services.doc_pdf import build_shift_close_pdf, build_shift_flow_pdf
from app.services.print_templates import template_layout
from app.services.pos_shift_view import can_read_shift as _can_read_shift
from app.services.pos_shift_view import shift_payload as _shift_payload
from app.services.pos_shift_view import shift_totals as _shift_totals
import app.services.shift_audit as shift_audit
from app.services.shift_flow import build_shift_flow
import app.services.shifts as shifts


from app.services.daily_flow import build_daily_flow
from app.services.receivables import business_today


router = APIRouter(tags=["POS 收银"])


@router.get("/api/pos/daily-flow")
def get_pos_daily_flow(
    date: Optional[str] = Query(None, description="业务日 YYYY-MM-DD，默认今天"),
    scope: str = Query("all", description="all | presupuesto | detal | mayor | fiscal"),
    operator: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report", "shift:manage", "financial:view")),
):
    """每日收款流水（销售、退款、客户回款与 Mayor 报价单；不含费用）。"""
    if date:
        target = datetime.strptime(_validate_date_str(date), "%Y-%m-%d").date()
    else:
        target = business_today()
    # 与全站 data_scope 同源：own 范围（如收银员即使有 shift:manage）
    # 只能看本人，不能靠这枚“能开关自己的班”的权限翻全店流水。
    can_view_all = scope_matches_store(actor)
    effective_operator = (operator or "").strip() if can_view_all else actor.username
    return build_daily_flow(
        session,
        target_date=target,
        scope=scope,
        operator=effective_operator,
        q=(q or "").strip(),
        can_view_all=can_view_all,
    )


def _sanitize_csv_cell(value):
    """防止 Excel 公式注入：对以 = / + / - / @ 或前导制表符/回车开头的文本加单引号。"""
    if value is None:
        return ""
    if not isinstance(value, str):
        return value
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r")):
        return f"'{value}"
    return value


def _validate_date_str(value: str) -> str:
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return value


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
            func.coalesce(CashRegisterSession.closed_at, CashRegisterSession.opened_at)
            >= start_dt.strftime("%Y-%m-%d 00:00:00")
        )
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        query = query.where(
            func.coalesce(CashRegisterSession.closed_at, CashRegisterSession.opened_at)
            < (end_dt + timedelta(days=1)).strftime("%Y-%m-%d 00:00:00")
        )
    if status:
        query = query.where(CashRegisterSession.status == status.upper())

    # 收银员有 shift:manage（能开关自己的班）但没有 shift:report（不该看别人点钞）。
    # 以前这个判断漏了：只要有 shift:manage 就能翻全店班次和每班现金差异。
    if not has_permission(actor, "shift:report") and data_scope(actor) == DATA_SCOPE_OWN:
        query = query.where(
            or_(
                CashRegisterSession.operator == actor.username,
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
    date_col = func.coalesce(CashRegisterSession.closed_at, CashRegisterSession.opened_at)
    if start_date:
        query = query.where(date_col >= _validate_date_str(start_date))
    if end_date:
        try:
            end_exclusive = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        # 与 list_shifts / _shift_records_query 同口径：跨日关班按 closed_at 归属，
        # 用次日零点做开区间比较，避免当天开着的班次被字符串比较漏掉。
        query = query.where(date_col < end_exclusive.strftime("%Y-%m-%d 00:00:00"))
    if status:
        query = query.where(CashRegisterSession.status == status.upper())
    records = session.exec(query.order_by(CashRegisterSession.id.desc()).limit(limit)).all()
    open_shift_ids = [
        record.id for record in records if record.status == "OPEN" and record.id is not None
    ]
    open_revenues = (
        {
            int(shift_id): float(total or 0)
            for shift_id, total in session.exec(
                select(Order.shift_id, func.coalesce(func.sum(Order.total_usd), 0))
                .where(Order.shift_id.in_(open_shift_ids))
                .where(Order.status != "OPENING")
                .group_by(Order.shift_id)
            ).all()
        }
        if open_shift_ids
        else {}
    )
    rows = []
    for record in records:
        system_total, actual_total, difference = _shift_totals(record)
        # 开着的班次还没写 total_revenue_usd，列表不能一直显示 $0.00；
        # 直接按该班次订单合计算，与点开后的流水合计对齐。
        revenue = (
            open_revenues.get(record.id, 0.0)
            if record.status == "OPEN"
            else float(record.total_revenue_usd or 0)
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
    end_ve = shifts.parse_ve(shift.closed_at) if shift.status == "CLOSED" else None
    return _shift_payload(session, shift, end_ve=end_ve)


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
    source = (
        session.get(CashRegisterSession, record.handover_from_id)
        if getattr(record, "handover_from_id", None)
        else None
    )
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
            "close_reason": getattr(record, "close_reason", "") or "",
            "handover_from_id": getattr(record, "handover_from_id", None),
            "handover_from": (
                {
                    "id": source.id,
                    "terminal_id": source.terminal_id or "",
                    "terminal_label": source.terminal_label or "",
                    "operator": source.operator or source.opened_by or "",
                    "opened_at": source.opened_at,
                    "closed_at": source.closed_at,
                }
                if source
                else None
            ),
        },
        "flow": build_shift_flow(session, record),
    }



@router.get("/api/pos/shifts/{shift_id}/flow.pdf")
def get_shift_flow_pdf(
    shift_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:checkout", "shift:report", "shift:manage")),
):
    """班次流水 A4：销售、退款、回款、开支、现金存取。收银员只能看本人班次。"""
    record = _authorized_shift_flow(shift_id, session, actor)
    flow = build_shift_flow(session, record)
    fd, pdf_path = tempfile.mkstemp(prefix=f"flujo_z_{record.id}_", suffix=".pdf")
    os.close(fd)
    try:
        build_shift_flow_pdf(
            pdf_path=pdf_path,
            record=record,
            flow=flow,
            settings=read_system_settings(session),
            operator_label=actor.username,
        )
    except Exception:
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)
        raise
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"flujo_z_{record.id}.pdf",
        background=BackgroundTask(lambda p: os.path.exists(p) and os.unlink(p), pdf_path),
    )


@router.get("/api/pos/shift-records/{record_id}/pdf")
def get_shift_record_pdf(
    record_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """Acta de cierre de caja (A4) —— 各渠道系统 vs 实盘 + 签字位。"""
    record = _authorized_shift_flow(record_id, session, actor)
    fd, pdf_path = tempfile.mkstemp(prefix=f"cierre_z_{record.id}_", suffix=".pdf")
    os.close(fd)
    try:
        build_shift_close_pdf(
            pdf_path=pdf_path,
            record=record,
            settings=read_system_settings(session),
            operator_label=actor.username,
            movements=shifts.list_movements(session, record),
            layout=template_layout(session, "shift_close", "a4"),
        )
    except Exception:
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)
        raise
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"cierre_z_{record.id}.pdf",
        background=BackgroundTask(lambda p: os.path.exists(p) and os.unlink(p), pdf_path),
    )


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
        filters.append(date_col >= _validate_date_str(start_date))
    if end_date:
        filters.append(date_col <= f"{_validate_date_str(end_date)} 23:59:59")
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
                _sanitize_csv_cell(record.operator),
                record.opened_at or "",
                record.closed_at or "",
                f"{float(record.system_cash_usd or 0):.2f}",
                f"{float(record.actual_cash_usd or 0):.2f}",
                f"{_shift_record_diff(record):.2f}",
                _sanitize_csv_cell(record.difference_reason or record.notes or ""),
            ]
        )
    filename = f"cierres_{start_date or 'inicio'}_{end_date or 'hoy'}.csv"
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
