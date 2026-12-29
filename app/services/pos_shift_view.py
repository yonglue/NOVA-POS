"""POS 班次读模型：汇总金额与班次可见范围。

被「日结/交接」路由和「班次报表」路由同时使用，放在服务层避免两个路由互相导入。
"""

from __future__ import annotations

from sqlmodel import Session

from app.deps import Actor, scope_matches_store
from app.models import CashRegisterSession
from app.services import shifts


def shift_totals(shift: CashRegisterSession) -> tuple[float, float, float]:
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


def can_read_shift(actor: Actor, record: CashRegisterSession) -> bool:
    """全店数据范围可读任意班次；own 范围只能读本人经手的班次。"""
    if scope_matches_store(actor):
        return True
    return actor.username in {
        record.opened_by,
        record.closed_by,
        record.operator,
    }


def shift_payload(session: Session, shift: CashRegisterSession, end_ve=None) -> dict:
    # 已关班次回读关班时冻结的快照；只有旧数据没有快照时才按单据重算兜底。
    summary = shifts.closed_snapshot_summary(shift) if shift.status == "CLOSED" else None
    if summary is None:
        summary = shifts.build_shift_summary(session, shift, end_ve=end_ve)
    return {
        "shift": shift,
        "summary": summary,
        "movements": shifts.list_movements(session, shift),
    }
