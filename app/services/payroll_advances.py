"""工资预支/借支的工资期抵扣。

规则：
- 预支按原币种抵扣：VES 预支只扣 net_ves，USD 预支只扣 net_usd。
- 抵扣不改变工资毛额、法定扣款基数和雇主成本；只减少应付净额。
- 每笔抵扣写 component + detail + application，保留原币金额、期间 BCV 和操作人。
- 同一笔预支可分多个工资期扣完；状态 OPEN / PARTIAL / APPLIED。
"""
from __future__ import annotations

from typing import Optional

from sqlmodel import Session, select

from app.models import (
    PayrollAdvance,
    PayrollAdvanceApplication,
    PayrollItem,
    PayrollItemComponent,
    PayrollItemDetail,
    PayrollPeriod,
)
from app.services.payroll_ve import dec, q2


def serialize_advance(advance: PayrollAdvance) -> dict:
    amount = round(float(advance.amount or 0), 2)
    deducted = round(float(advance.deducted_amount or 0), 2)
    return {
        "id": advance.id,
        "employee_id": advance.employee_id,
        "employee_code": advance.employee_code,
        "employee_name": advance.employee_name,
        "advance_date": advance.advance_date,
        "currency": advance.currency,
        "amount": amount,
        "bcv_rate": float(advance.bcv_rate or 0),
        "amount_ves": float(advance.amount_ves or 0),
        "amount_usd": float(advance.amount_usd or 0),
        "deducted_amount": deducted,
        "outstanding_amount": round(max(amount - deducted, 0), 2),
        "status": advance.status,
        "source": advance.source,
        "payment_method": advance.payment_method,
        "shift_id": advance.shift_id,
        "affects_cash": bool(advance.affects_cash),
        "reference": advance.reference,
        "notes": advance.notes,
        "created_by": advance.created_by,
        "voided_at": advance.voided_at,
        "voided_by": advance.voided_by,
        "void_reason": advance.void_reason,
        "created_at": advance.created_at,
        "updated_at": advance.updated_at,
    }


def apply_advances_to_item(
    session: Session,
    period: PayrollPeriod,
    item: PayrollItem,
    applied_by: Optional[str] = None,
) -> float:
    """把该员工未结预支按同币种抵扣到当前 item；返回本单抵扣原币合计。"""
    if not item.employee_id:
        return 0.0
    rate = float(period.bcv_rate or 0)
    advances = session.exec(
        select(PayrollAdvance)
        .where(
            PayrollAdvance.employee_id == item.employee_id,
            PayrollAdvance.status.in_(["OPEN", "PARTIAL"]),
            PayrollAdvance.advance_date <= period.period_end,
        )
        .order_by(PayrollAdvance.advance_date, PayrollAdvance.id)
    ).all()

    total_deducted = 0.0
    for advance in advances:
        outstanding = q2(float(advance.amount or 0) - float(advance.deducted_amount or 0))
        if outstanding <= 0:
            advance.status = "APPLIED"
            advance.updated_at = period.created_at
            session.add(advance)
            continue

        if advance.currency == "VES":
            available = q2(max(float(item.net_ves or 0), 0))
            amount_ves = q2(min(outstanding, available))
            amount_usd = q2(amount_ves / dec(rate)) if rate > 0 else q2(0)
            if amount_ves <= 0:
                continue
            item.net_ves = q2(dec(item.net_ves or 0) - amount_ves)
            item.advance_deduction_ves = q2(dec(item.advance_deduction_ves or 0) + amount_ves)
        else:
            if rate <= 0:
                raise ValueError("Anticipo en USD requiere tasa BCV del período")
            available = q2(max(float(item.net_usd or 0), 0))
            amount_usd = q2(min(outstanding, available))
            amount_ves = q2(amount_usd * dec(rate))
            if amount_usd <= 0:
                continue
            item.net_usd = q2(dec(item.net_usd or 0) - amount_usd)
            item.advance_deduction_usd = q2(dec(item.advance_deduction_usd or 0) + amount_usd)

        original_amount = amount_ves if advance.currency == "VES" else amount_usd
        item.net_salary = float(item.net_ves or 0)
        code = f"ANTICIPO_{advance.id}"
        session.add(
            PayrollItemComponent(
                item_id=item.id,
                code=code,
                name=f"Anticipo {advance.advance_date}",
                kind="DEDUCTION",
                amount_original=float(original_amount),
                currency=advance.currency,
                bcv_rate=rate,
                amount_ves=float(amount_ves),
                amount_usd=float(amount_usd),
                is_salary=False,
                affects_normal=False,
                affects_integral=False,
                affects_ivss=False,
                affects_rpe=False,
                affects_faov=False,
                affects_inces=False,
                affects_prestaciones=False,
                affects_pension=False,
                legal_ref="Descuento de anticipo autorizado; no afecta bases legales.",
                source="PAYROLL_ADVANCE",
            )
        )
        session.add(
            PayrollItemDetail(
                item_id=item.id,
                concept_id=None,
                concept_code="ANTICIPO",
                concept_name="Anticipo salarial",
                kind="EMPLOYEE_DEDUCTION",
                calculation="FIXED",
                base_type="ADVANCE",
                calc_base="ADVANCE",
                rule_version=None,
                legal_ref="Descuento de anticipo autorizado; no afecta bases legales.",
                weeks=0,
                rate=1.0,
                base_normal_ves=0.0,
                base_integral_ves=0.0,
                base_amount=float(original_amount),
                amount=float(original_amount),
                amount_ves=float(amount_ves),
                amount_usd=float(amount_usd),
                currency=advance.currency,
            )
        )
        session.add(
            PayrollAdvanceApplication(
                advance_id=advance.id,
                payroll_item_id=item.id,
                period_id=period.id,
                employee_id=item.employee_id,
                currency=advance.currency,
                amount=float(original_amount),
                amount_ves=float(amount_ves),
                amount_usd=float(amount_usd),
                bcv_rate=rate,
                applied_by=applied_by,
            )
        )

        advance.deducted_amount = q2(dec(advance.deducted_amount or 0) + original_amount)
        remaining = q2(dec(advance.amount or 0) - dec(advance.deducted_amount or 0))
        advance.status = "APPLIED" if remaining <= 0 else "PARTIAL"
        advance.updated_at = period.created_at
        session.add(advance)
        total_deducted += float(original_amount)

    session.add(item)
    return round(total_deducted, 2)
