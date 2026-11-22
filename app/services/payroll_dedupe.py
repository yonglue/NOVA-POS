"""工资期间去重：旧 Gastos 工资费用与新 PayrollCost 同一期间只计一次成本。"""
from sqlmodel import Session, select

from app.models import PayrollCost, PayrollPeriod


def posted_cost_ranges(session: Session) -> list[tuple[str, str]]:
    costs = session.exec(select(PayrollCost).where(PayrollCost.status == "POSTED")).all()
    ranges: list[tuple[str, str]] = []
    for cost in costs:
        period = session.get(PayrollPeriod, cost.period_id)
        if period and period.period_start and period.period_end:
            ranges.append((period.period_start, period.period_end))
    return ranges


def legacy_expense_covered(expense_date: str, ranges: list[tuple[str, str]]) -> bool:
    return bool(expense_date) and any(start <= expense_date <= end for start, end in ranges)
