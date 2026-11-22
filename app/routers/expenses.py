"""日常开支管理 (Gastos)"""

from typing import List, Optional
from datetime import datetime
import unicodedata
from fastapi import APIRouter, Depends, HTTPException, Query
from app.i18n import t
from pydantic import BaseModel, Field
from sqlmodel import Session, select, desc

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import Expense, _VENEZUELA_TZ
from app.services.audit import log_action
import app.services.shifts as shifts

router = APIRouter(tags=["日常开支"])

# ──────────────────────────── 入参模型 ────────────────────────────
class ExpenseCreatePayload(BaseModel):
    category: str = Field(..., max_length=50)
    description: str = Field(default="", max_length=255)
    amount: float = Field(..., gt=0) # 金额必须大于 0
    currency: str = Field(default="USD", max_length=10)
    exchange_rate: float = Field(default=1.0)
    payment_method: str = Field(default="Cash_USD", max_length=50)
    receipt_url: str = Field(default="")
    created_by: str = Field(default="Admin", max_length=50)
    # 业务日期必须用委内瑞拉时区。
    # 这里用 datetime.now()（服务器本地 = CI 的 UTC），并通过 model_dump()
    # 覆盖模型 default_factory，导致当地 20:00 后创建的开支被记成"明天"，
    # 当天财务报表查不到。
    expense_date: str = Field(
        default_factory=lambda: datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d")
    )

class ExpenseUpdatePayload(ExpenseCreatePayload):
    pass


def _is_salary_category(value: str) -> bool:
    normalized = unicodedata.normalize("NFKD", value or "")
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = "".join(ch for ch in normalized.upper() if ch.isalnum())
    return normalized in {
        "NOMINA",
        "NOMINAS",
        "SALARIO",
        "SALARIOS",
        "SUELDO",
        "SUELDOS",
        "工资",
        "薪资",
        "薪水",
    }


def _reject_salary_category(category: str) -> None:
    if _is_salary_category(category):
        raise HTTPException(
            status_code=400,
            detail="La nómina se registra en Nómina; Gastos no acepta categorías de salario",
        )


# ──────────────────────────── 接口列表 ────────────────────────────

@router.get("/api/expenses")
def get_expenses(
    month: Optional[str] = Query(None, description="按月份过滤，格式 YYYY-MM"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD（含当天）"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view"))
):
    """获取开支列表，可按月份筛选"""
    query = select(Expense).order_by(desc(Expense.expense_date), desc(Expense.id))
    
    if month:
        # 简单的字符串匹配，假设 expense_date 格式为 YYYY-MM-DD
        query = query.where(Expense.expense_date.like(f"{month}%"))
    if start_date:
        query = query.where(Expense.expense_date >= start_date)
    if end_date:
        query = query.where(Expense.expense_date <= end_date)
        
    return session.exec(query.limit(500)).all()


@router.post("/api/expenses")
def create_expense(
    payload: ExpenseCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:manage"))
):
    """新增一条日常开支"""
    _reject_salary_category(payload.category)
    shift = shifts.get_open_shift(session, actor.username)
    new_expense = Expense(
        **payload.model_dump(),
        shift_id=shift.id if shift else None,
    )
    session.add(new_expense)
    session.commit()
    session.refresh(new_expense)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_EXPENSE",
        details=f"Nuevo gasto: {payload.category} - {payload.amount} {payload.currency} ({payload.description})"
    )

    return {"status": "success", "data": new_expense}


@router.put("/api/expenses/{expense_id}")
def update_expense(
    expense_id: int,
    payload: ExpenseUpdatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:manage"))
):
    """修改日常开支"""
    expense = session.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail=t("EXPENSE_NOT_FOUND"))
    if _is_salary_category(payload.category) and not _is_salary_category(expense.category):
        _reject_salary_category(payload.category)

    for key, value in payload.model_dump().items():
        setattr(expense, key, value)
    if not _is_salary_category(payload.category):
        expense.is_payroll_legacy = False
    
    session.add(expense)
    session.commit()

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_EXPENSE",
        details=f"Gasto actualizado (ID:{expense_id}): {payload.category} - {payload.amount}"
    )

    return {"status": "success", "data": expense}


@router.delete("/api/expenses/{expense_id}")
def delete_expense(
    expense_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:manage"))
):
    """删除日常开支"""
    expense = session.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail=t("EXPENSE_NOT_FOUND"))

    session.delete(expense)
    session.commit()

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="DELETE_EXPENSE",
        details=f"Gasto eliminado (ID:{expense_id}): {expense.category} - {expense.amount}"
    )

    return {"status": "success"}