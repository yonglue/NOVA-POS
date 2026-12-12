"""工资福利路由：福利汇总、福利台账与季度 prestaciones 计提。"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import PayrollBenefitLedger
from app.services.payroll_benefits import (
    benefit_summary,
    create_prestaciones_quarter,
    serialize_benefit,
)
from app.services.payroll_format import optional_date as _optional_date, text as _text
from app.utils.timezone import VENEZUELA_TZ


router = APIRouter(tags=["工资 Nómina"])


class BenefitQuarterPayload(BaseModel):
    period_start: str
    period_end: str
    deposit_date: Optional[str] = None
    notes: Optional[str] = None


def _benefit_today() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d")


@router.get("/api/payroll/benefits")
def list_benefits(
    as_of: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    on_date = _optional_date(as_of, "as_of") or _benefit_today()
    try:
        return benefit_summary(session, as_of=on_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/payroll/benefits/ledger")
def list_benefit_ledger(
    employee_id: Optional[int] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    query = select(PayrollBenefitLedger)
    if employee_id:
        query = query.where(PayrollBenefitLedger.employee_id == employee_id)
    rows = session.exec(query.order_by(PayrollBenefitLedger.period_end.desc(), PayrollBenefitLedger.id.desc())).all()
    return [serialize_benefit(row) for row in rows]


@router.post("/api/payroll/benefits/prestaciones")
def create_prestaciones(
    payload: BenefitQuarterPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    period_start = _optional_date(payload.period_start, "Desde")
    period_end = _optional_date(payload.period_end, "Hasta")
    if not period_start or not period_end:
        raise HTTPException(status_code=400, detail="Indique el trimestre completo")
    try:
        created = create_prestaciones_quarter(
            session,
            period_start=period_start,
            period_end=period_end,
            deposit_date=_optional_date(payload.deposit_date, "Fecha de depósito"),
            actor=actor.username,
            notes=_text(payload.notes, 2000),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    session.flush()
    rows = [serialize_benefit(row) for row in created]
    session.commit()
    return {"created": len(rows), "rows": rows}
