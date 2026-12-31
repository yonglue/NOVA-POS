"""POS 班次路由：开班、交接、现场点钞、日结与关账。

红线（HANDBOOK 2026-12-04）：
- 关账必须先 CAS 把班次改成 CLOSING 并提交，再汇总；失败走 abort 退回 OPEN；
- 班次汇总只认 shift_id，时间窗只兜底 shift_id IS NULL 的老数据；
- 现金实盘渠道校验与差异必须逐渠道落库，不能只记总额。
"""

from __future__ import annotations

import logging
import os
import tempfile
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse, Response
from starlette.background import BackgroundTask
from sqlalchemy import func, or_
from sqlmodel import Session, select

from app.utils.formatting import format_money_ve
from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import (
    Actor,
    RequireAnyPermission,
    RequirePermission,
    has_permission,
    scope_matches_store,
)
from app.i18n import t
from app.models import (
    AdminUser,
    CashRegisterSession,
    Client,
    Employee,
    StaffUser,
    _VENEZUELA_TZ,
)
from app.schemas import (
    CashMovementPayload,
    DailyCashClosePayload,
    ShiftClosePayload,
    ShiftForceClosePayload,
    ShiftHandoverPayload,
    ShiftOpenPayload,
    ShiftTakeoverPayload,
    ShiftOpeningFloatPayload,
    ShiftProxyOpenPayload,
)
from app.security import verify_password
import app.services.fx as fx
from app.services import shifts
from app.services.audit import audit_detail, log_action
from app.services.config_service import read_system_settings
from app.services.doc_pdf import (
    build_cash_close_summary_pdf,
    build_daily_close_pdf,
)
from app.services.print_templates import template_layout
from app.services.pos_shift_view import can_read_shift as _can_read_shift
from app.services.pos_shift_view import shift_payload as _shift_payload
from app.services.pos_shift_view import shift_totals as _shift_totals
from app.services.ratelimit import SlidingWindowLimiter
from app.services.receivables import business_today
from app.services.shift_summary import compute_period_summary
from app.terminal import current_terminal_id, current_terminal_label


logger = logging.getLogger(__name__)

router = APIRouter(tags=["POS 收银"])

shift_auth_limiter = SlidingWindowLimiter(
    max_attempts=5, window_seconds=60, lockout_seconds=300
)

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
    fd, pdf_path = tempfile.mkstemp(prefix=f"resumen_caja_{record.id}_", suffix=".pdf")
    os.close(fd)
    try:
        build_cash_close_summary_pdf(
            pdf_path=pdf_path,
            record=record,
            summary=summary,
            scope_summary=payload.get("scope_summary") or [],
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
        filename=f"resumen_caja_{record.id}.pdf",
        background=BackgroundTask(lambda p: os.path.exists(p) and os.unlink(p), pdf_path),
    )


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
        if not is_closed:
            # OPEN / CLOSING（正在关）都不能出日结：把 CLOSING 当“既非
            # open 也非 closed”会让 can_close=True，ACTA 漏掉整个班次。
            open_count += 1
        else:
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
    closed = shift.status == "CLOSED"
    end_ve = shifts.parse_ve(shift.closed_at) if closed else None
    # 方案 B：已关班次回读关班时冻结的快照，关班后单据变动不再改变签字数字。
    snapshot = shifts.closed_snapshot(shift) if closed else None
    summary = shifts.closed_snapshot_summary(shift) if snapshot else None
    if summary is None:
        summary = shifts.build_shift_summary(session, shift, end_ve=end_ve)
    channels = summary["expected_cash_drawer"]
    totals = summary["summary"]
    rate = float(summary["bcv_rate"]) or 1.0
    expected_usd = round(float(channels.get("cashUsd", 0) or 0), 2)
    expected_bs = round(float(channels.get("cashBs", 0) or 0), 2)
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
    if snapshot and snapshot.get("receivable_usd") is not None:
        receivable = snapshot.get("receivable_usd")
    else:
        receivable = session.exec(
            select(func.coalesce(func.sum(Client.debt), 0))
        ).one()
    if snapshot and isinstance(snapshot.get("scope_summary"), list):
        scope_summary = snapshot["scope_summary"]
    else:
        scope_summary = shifts.build_scope_summary(session, shift, end_ve=end_ve)
    return {
        "shift": shift,
        "summary": summary,
        "movements": shifts.list_movements(session, shift),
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
        "scope_summary": scope_summary,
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
    try:
        day = datetime.strptime(day, "%Y-%m-%d").strftime("%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    row = daily_settlement.rebuild_terminal_day(session, day, terminal)
    log_action(
        session,
        actor.username,
        actor.role,
        "REBUILD_TERMINAL_DAY",
        audit_detail(
            "Reconstrucción de cierre diario terminal {terminal} fecha {day}: {count} turnos",
            terminal=terminal or "-",
            day=day,
            count=row.shift_count,
        )
        if row is not None
        else audit_detail(
            "Reconstrucción de cierre diario terminal {terminal} fecha {day}: sin turnos",
            terminal=terminal or "-",
            day=day,
        ),
    )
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
        return _daily_cash_payload(
            session,
            record,
            stale=stale,
            blind=not has_permission(actor, "shift:manage"),
        )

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
        session,
        (auth_mode or "").strip().lower(),
        authorization or "",
        rate_key=actor.username,
    )


def _authorize_shift_close(
    session: Session, mode: str, secret: str, *, rate_key: str = "global"
) -> str:
    """用管理员密码或员工条码换取一次 shift:manage 授权，返回授权人。"""
    wait = shift_auth_limiter.retry_after(rate_key)
    if wait > 0:
        raise HTTPException(
            status_code=429,
            detail=f"Demasiados intentos fallidos. Espere {wait} segundos.",
            headers={"Retry-After": str(wait)},
        )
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
                shift_auth_limiter.reset(rate_key)
                return employee.full_name or f"{employee.employee_code} ({staff.username})"
        shift_auth_limiter.record_failure(rate_key)
        raise HTTPException(status_code=403, detail="Código de empleado inválido o sin permiso de cierre")

    for admin in session.exec(select(AdminUser)).all():
        if verify_password(value, admin.password_hash):
            shift_auth_limiter.reset(rate_key)
            return admin.username
    for staff in session.exec(select(StaffUser)).all():
        approver = Actor(username=staff.username, role=staff.role, permissions=staff.permissions)
        if has_permission(approver, "shift:manage") and verify_password(value, staff.password_hash):
            shift_auth_limiter.reset(rate_key)
            return staff.username
    shift_auth_limiter.record_failure(rate_key)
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
            session,
            (payload.auth_mode or "").strip().lower(),
            payload.authorization,
            rate_key=actor.username,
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
        authorized_by=approver or "",
        difference_reason=payload.difference_reason,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_CLOSE_CASH",
        audit_detail(
            "Cierre de caja #{id}: esperado ${expected_usd} + Bs {expected_bs}, "
            "real ${actual_usd} + Bs {actual_bs}, diferencia ${difference}, "
            "motivo: {reason}"
            + (", autorizado por {approver}" if approver else ""),
            id=shift.id,
            expected_usd=format_money_ve(summary["cash_difference"]["expected_usd"]),
            expected_bs=format_money_ve(summary["cash_difference"]["expected_bs"]),
            actual_usd=format_money_ve(summary["cash_difference"]["actual_usd"]),
            actual_bs=format_money_ve(summary["cash_difference"]["actual_bs"]),
            difference=format_money_ve(summary["difference_usd"]),
            reason=payload.difference_reason or "-",
            approver=approver or "",
        ),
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
            audit_detail(
                'Apertura de caja #{id} (terminal {v}), fondo contado ${opening_float_usd} / Bs {opening_float_bs}',
                id=shift.id,
                v=shift.terminal_id or '-',
                opening_float_usd=format_money_ve(float(shift.opening_float_usd)),
                opening_float_bs=format_money_ve(float(shift.opening_float_bs)),
            ),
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
        audit_detail(
            'Apertura de caja #{id} para {target}, fondo ${opening_float_usd} / Bs {opening_float_bs}; ejecutado por {username}',
            id=shift.id,
            target=target,
            opening_float_usd=format_money_ve(float(shift.opening_float_usd)),
            opening_float_bs=format_money_ve(float(shift.opening_float_bs)),
            username=actor.username,
        ),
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
        audit_detail(
            'Caja #{id}: fondo ${opening_float_usd} / Bs {opening_float_bs}',
            id=shift.id,
            opening_float_usd=format_money_ve(float(shift.opening_float_usd)),
            opening_float_bs=format_money_ve(float(shift.opening_float_bs)),
        ),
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
        category=payload.category,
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
        audit_detail(
            'Caja #{id}: {movement_type} {category} {amount} {currency}',
            id=shift.id,
            movement_type=movement.movement_type,
            category=shifts.movement_category_label(movement.category),
            amount=format_money_ve(float(movement.amount)),
            currency=movement.currency,
        ),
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
        audit_detail(
            'Cierre de caja #{id}, sistema ${expected_drawer_usd}, real ${v}, diferencia ${get}',
            id=shift.id,
            expected_drawer_usd=format_money_ve(float(summary['summary']['expected_drawer_usd'])),
            v=format_money_ve(_actual_total_usd(actuals, summary['bcv_rate'])),
            get=format_money_ve(float(summary.get('difference_usd', 0))),
        ),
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
        audit_detail(
            'Caja #{id} de {owner}: fondo ${opening_float_usd} / Bs {opening_float_bs}; ejecutado por {username}',
            id=shift.id,
            owner=owner,
            opening_float_usd=format_money_ve(float(shift.opening_float_usd)),
            opening_float_bs=format_money_ve(float(shift.opening_float_bs)),
            username=actor.username,
        ),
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
        category=payload.category,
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
        audit_detail(
            'Caja #{id} de {owner}: {movement_type} {category} {amount} {currency}; ejecutado por {username}',
            id=shift.id,
            owner=owner,
            movement_type=movement.movement_type,
            category=shifts.movement_category_label(movement.category),
            amount=format_money_ve(float(movement.amount)),
            currency=movement.currency,
            username=actor.username,
        ),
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
        audit_detail(
            'Cierre de caja #{id} de {owner}; sistema ${expected_drawer_usd}, real ${v}, diferencia ${get}; ejecutado por {username}',
            id=shift.id,
            owner=owner,
            expected_drawer_usd=format_money_ve(float(summary['summary']['expected_drawer_usd'])),
            v=format_money_ve(_actual_total_usd(actuals, summary['bcv_rate'])),
            get=format_money_ve(float(summary.get('difference_usd', 0))),
            username=actor.username,
        ),
    )
    session.commit()
    session.refresh(shift)
    return {**_shift_payload(session, shift, end_ve=shifts.parse_ve(shift.closed_at)), "difference_usd": summary["difference_usd"]}


@router.post("/api/pos/shifts/{shift_id}/takeover")
def takeover_shift(
    shift_id: int,
    payload: ShiftTakeoverPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """坏机接管：源班次截账（TRASPASO，不做 arqueo），目标终端为同一收银员续开新班。"""
    _require_store_scope(actor)
    source = _open_shift_for_management(session, shift_id)
    target_tid = (current_terminal_id() or "").strip()
    if not target_tid:
        raise HTTPException(
            status_code=400,
            detail="No se pudo identificar este terminal. Vincule este equipo antes de tomar la caja.",
        )
    if source.terminal_id and source.terminal_id == target_tid:
        raise HTTPException(
            status_code=400,
            detail="La caja ya está abierta en este terminal; use el cierre normal si desea cerrarla.",
        )
    float_usd = float(payload.opening_float_usd or 0)
    float_bs = float(payload.opening_float_bs or 0)
    if not payload.opening_empty and float_usd <= 0 and float_bs <= 0:
        raise HTTPException(
            status_code=400,
            detail="Indique el fondo de caja contado en el nuevo terminal, o marque caja vacía.",
        )
    if payload.opening_empty:
        float_usd = 0.0
        float_bs = 0.0
    source_before = {
        "id": source.id,
        "operator": source.operator or source.opened_by,
        "terminal_id": source.terminal_id or "",
    }
    source_closed, new_shift, summary = shifts.takeover_shift(
        session,
        source,
        actor_name=actor.username,
        actor_role=actor.role,
        terminal_id=target_tid,
        terminal_label=current_terminal_label(),
        opening_float_usd=float_usd,
        opening_float_bs=float_bs,
        notes=payload.notes,
    )
    session.commit()
    session.refresh(source_closed)
    session.refresh(new_shift)
    out = _shift_payload(session, new_shift)
    out["shift"] = jsonable_encoder(new_shift)
    out["created"] = True
    out["takeover"] = {
        "source_shift_id": source_before["id"],
        "source_terminal_id": source_before["terminal_id"],
        "source_operator": source_before["operator"],
        "closed_source": jsonable_encoder(source_closed),
        "source_summary": {
            k: summary.get(k)
            for k in ("summary", "expected_cash_drawer", "bcv_rate", "close_reason", "no_arqueo")
        },
    }
    session.commit()
    return out


@router.post("/api/pos/shifts/{shift_id}/force-close")
def force_close_shift(
    shift_id: int,
    payload: ShiftForceClosePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("shift:manage")),
):
    """后台远程强制关班（坏机彻底无法开机）：走同一条 TRASPASO 截账路径，不开新班。"""
    _require_store_scope(actor)
    source = _open_shift_for_management(session, shift_id)
    operator_name = source.operator or source.opened_by
    source_terminal = source.terminal_id or ""
    closed, summary = shifts.force_close_shift(
        session,
        source,
        actor_name=actor.username,
        reason=payload.reason or "Cierre forzado desde administración",
        operator_name=operator_name,
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "SHIFT_FORCE_CLOSE",
        audit_detail(
            'Cierre forzado de caja #{id} ({tid}) de {operator}; motivo: {reason}; ejecutado por {username}',
            id=closed.id,
            tid=source_terminal or "-",
            operator=operator_name,
            reason=(payload.reason or "-"),
            username=actor.username,
        ),
    )
    session.commit()
    session.refresh(closed)
    out = _shift_payload(session, closed, end_ve=shifts.parse_ve(closed.closed_at))
    out["shift"] = jsonable_encoder(closed)
    out["difference_usd"] = None
    out["close_reason"] = shifts.CLOSE_REASON_TAKEOVER
    session.commit()
    return out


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
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    pdf_path = _daily_close_pdf_path(day)
    build_daily_close_pdf(
        pdf_path=pdf_path,
        date=day,
        rows=payload["shifts"],
        totals=payload,
        settings=read_system_settings(session),
        generated_by=actor.username,
        layout=template_layout(session, "daily_close", "a4"),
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
        audit_detail(
            'Cierre diario {normalized}: {closed_shift_count} turnos, ventas ${total_revenue_usd}, sistema ${system_total_usd}, real ${actual_total_usd}, diferencia ${difference_usd}; archivo {basename}',
            normalized=normalized,
            closed_shift_count=payload['closed_shift_count'],
            total_revenue_usd=format_money_ve(payload['total_revenue_usd']),
            system_total_usd=format_money_ve(payload['system_total_usd']),
            actual_total_usd=format_money_ve(payload['actual_total_usd']),
            difference_usd=format_money_ve(payload['difference_usd']),
            basename=os.path.basename(pdf_path),
        ),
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
        audit_detail(
            'Cierre de caja archivado, efectivo real: ${actual_cash_usd}, ventas totales: ${system_total_usd}',
            actual_cash_usd=format_money_ve(float(payload.actual_cash_usd)),
            system_total_usd=format_money_ve(float(payload.system_total_usd)),
        ),
    )
    session.commit()
    session.refresh(session_record)

    return {
        "status": "success",
        "message": "Cierre de caja archivado exitosamente",
        "id": session_record.id,
    }


@router.get("/api/pos/cash-ledger")
def get_cash_ledger(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    terminal_id: Optional[str] = Query(None),
    operator: Optional[str] = Query(None),
    movement_type: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    currency: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    only_difference: bool = Query(False),
    q: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """Gaveta 全局钱箱流水看板：跨班次/终端/收银员查询现金动作与关班差异。"""
    from app.services.cash_ledger import build_cash_ledger

    return build_cash_ledger(
        session,
        actor,
        start_date=start_date,
        end_date=end_date,
        terminal_id=terminal_id,
        operator=operator,
        movement_type=movement_type,
        category=category,
        currency=currency,
        status=status,
        only_difference=only_difference,
        q=q,
    )


@router.get("/api/pos/cash-ledger/export")
def export_cash_ledger(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    terminal_id: Optional[str] = Query(None),
    operator: Optional[str] = Query(None),
    movement_type: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    currency: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    only_difference: bool = Query(False),
    q: Optional[str] = Query(None),
    view: str = Query("shifts"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("shift:report", "shift:manage")),
):
    """按看板当前筛选导出 CSV：view=shifts 导出当班钱箱，view=movements 导出流水。"""
    from app.services.cash_ledger import build_cash_ledger, export_cash_ledger_csv

    target = (view or "shifts").strip().lower()
    ledger = build_cash_ledger(
        session,
        actor,
        start_date=start_date,
        end_date=end_date,
        terminal_id=terminal_id,
        operator=operator,
        movement_type=movement_type,
        category=category,
        currency=currency,
        status=status,
        only_difference=only_difference,
        q=q,
    )
    content = export_cash_ledger_csv(ledger, target)
    filename = (
        f"gaveta_{target}_{ledger['range']['start_date']}_{ledger['range']['end_date']}.csv"
    )
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
