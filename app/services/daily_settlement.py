"""终端日结：按「营业日 + 终端」汇总当天所有班次，落到 cash_daily_settlements。

为什么需要这张表
----------------
班次（cashregistersession）是「一个人一次点钞开班到关班」的单元，一天换三次人
就有三行。老板实际想看的是「这台机器今天一共收了多少、盘了多少、差多少」，
那是一个终端一个营业日一行——就是本表。

口径
----
* expected_*：当天该终端所有班次的 system_* 合计（渠道到账口径，不含期初备用金）
* counted_* ：当天该终端所有班次的 actual_* 合计（关班实盘口径）
* difference_*：counted - expected，正数=多，负数=少
* shift_count / first_shift_id / last_shift_id：当天涉及几个班次
* status：全部班次 CLOSED → CONFIRMED；还有 OPEN/CLOSING → DRAFT

什么时候写
----------
关班成功后重算该终端当日一行（幂等 upsert）。不做「每单增量累加」——退款、
作废、跨日都会让增量算错，重算永远是对的。

跨日班次
--------
按班次 opened_at 的日期归属。昨天开班、今天关班的，算在昨天。
这样与「营业日以开单时刻为准」保持一致。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, func, or_
from sqlmodel import Session, select

from app.models import CashDailySettlement, CashRegisterSession


_USD_CHANNELS = ("cash_usd", "zelle", "usdt")
_BS_CHANNELS = ("cash_bs", "card_pos", "biopago", "pago_movil", "transfer_bs")


def _shift_sum(shifts: list[CashRegisterSession], prefix: str, field: str) -> float:
    return round(sum(float(getattr(s, f"{prefix}_{field}", 0.0) or 0.0) for s in shifts), 2)


def shifts_for_terminal_day(
    session: Session, business_date: str, terminal_id: str
) -> list[CashRegisterSession]:
    """取某终端某营业日的全部班次。

    opened_at 是 "YYYY-MM-DD HH:MM:SS" 字符串，截前 10 位即营业日，
    不依赖数据库方言的日期函数。
    """
    stmt = select(CashRegisterSession).where(
        CashRegisterSession.terminal_id == (terminal_id or ""),
        func.substr(CashRegisterSession.opened_at, 1, 10) == business_date,
    )
    return list(session.exec(stmt).all())


def rebuild_terminal_day(
    session: Session, business_date: str, terminal_id: str
) -> CashDailySettlement | None:
    """重算并写回一行日结。没有任何班次时返回 None（不建空行）。"""
    shifts = shifts_for_terminal_day(session, business_date, terminal_id)
    if not shifts:
        return None

    expected_usd = _shift_sum(shifts, "system", "cash_usd") + _shift_sum(shifts, "system", "zelle") + _shift_sum(
        shifts, "system", "usdt"
    )
    expected_bs = (
        _shift_sum(shifts, "system", "cash_bs")
        + _shift_sum(shifts, "system", "card_pos")
        + _shift_sum(shifts, "system", "biopago")
        + _shift_sum(shifts, "system", "pago_movil")
        + _shift_sum(shifts, "system", "transfer_bs")
    )
    counted_usd = _shift_sum(shifts, "actual", "cash_usd") + _shift_sum(shifts, "actual", "zelle") + _shift_sum(
        shifts, "actual", "usdt"
    )
    counted_bs = (
        _shift_sum(shifts, "actual", "cash_bs")
        + _shift_sum(shifts, "actual", "card_pos")
        + _shift_sum(shifts, "actual", "biopago")
        + _shift_sum(shifts, "actual", "pago_movil")
        + _shift_sum(shifts, "actual", "transfer_bs")
    )

    ordered = sorted(shifts, key=lambda s: (s.opened_at or "", s.id or 0))
    all_closed = all((s.status or "").upper() == "CLOSED" for s in shifts)
    label = next((s.terminal_label for s in shifts if s.terminal_label), "")

    row = session.exec(
        select(CashDailySettlement).where(
            CashDailySettlement.business_date == business_date,
            CashDailySettlement.terminal_id == (terminal_id or ""),
        )
    ).first()
    if row is None:
        row = CashDailySettlement(business_date=business_date, terminal_id=terminal_id or "")
        session.add(row)
    if not row.store_id:
        from app.services.store_context import safe_terminal_attribution

        first_store_id = next((s.store_id for s in ordered if getattr(s, "store_id", None)), None)
        if first_store_id:
            first_ledger_id = next(
                (s.ledger_id for s in ordered if getattr(s, "store_id", None) == first_store_id), None
            )
            row.store_id = first_store_id
            row.ledger_id = first_ledger_id
        else:
            row.store_id, row.ledger_id = safe_terminal_attribution(session)

    row.terminal_label = label
    row.expected_usd = round(expected_usd, 2)
    row.expected_bs = round(expected_bs, 2)
    row.counted_usd = round(counted_usd, 2)
    row.counted_bs = round(counted_bs, 2)
    row.difference_usd = round(counted_usd - expected_usd, 2)
    row.difference_bs = round(counted_bs - expected_bs, 2)
    row.shift_count = len(shifts)
    row.first_shift_id = ordered[0].id
    row.last_shift_id = ordered[-1].id
    if all_closed:
        row.status = "CONFIRMED"
        row.confirmed_at = (
            ordered[-1].closed_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
    else:
        row.status = "DRAFT"
        row.confirmed_at = None
    session.add(row)
    session.flush()
    return row


def order_totals_for_terminal_day(
    session: Session, business_date: str, terminal_id: str
) -> dict:
    """按订单归属字段算当日该终端的成交汇总，用于和班次口径交叉校验。

    这里只统计真实销售：排除 CANCELLED 与 OPENING（期初不是收银动作）。
    挂了班次的单跟随班次的 terminal_id（reclaim 会改它，订单自己的
    terminal_id 是历史值）；没有班次的历史单才用 Order.terminal_id。
    """
    from app.models import Order

    target_terminal = terminal_id or ""
    stmt = (
        select(
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_usd), 0.0),
        )
        .outerjoin(CashRegisterSession, CashRegisterSession.id == Order.shift_id)
        .where(
            Order.business_date == business_date,
            Order.status.notin_(["CANCELLED", "OPENING"]),
            or_(
                CashRegisterSession.terminal_id == target_terminal,
                and_(Order.shift_id.is_(None), Order.terminal_id == target_terminal),
            ),
        )
    )
    count, total = session.exec(stmt).one()
    return {"order_count": int(count or 0), "total_usd": round(float(total or 0.0), 2)}
