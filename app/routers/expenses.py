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
    # 是否从当前收银班次的抽屉里付出去。
    # 默认 False：房租、水电、服务费这类公司账户支出不应挂到收银员班次上，
    # 否则关班对账会把公司开支当成抽屉少了钱。
    # 收银员代垫的零星采购（胶带、包装袋）才勾 True，此时记 shift_id。
    # None（不传）= 新建时按 False 处理、编辑时保持原归属不变。
    pay_from_shift: Optional[bool] = Field(default=None)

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
    data = payload.model_dump()
    data.pop("created_by", None)  # 记账人只看登录身份
    pay_from_shift = bool(data.pop("pay_from_shift", False))
    shift = shifts.get_open_shift(session, actor.username) if pay_from_shift else None
    new_expense = Expense(
        **data,
        # 记账人一律取登录身份，不信任前端传的 created_by：
        # 否则任何人都能把开支记到别人名下。
        created_by=actor.username,
        shift_id=shift.id if shift else None,
    )
    session.add(new_expense)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_EXPENSE",
        details=f"Nuevo gasto: {payload.category} - {payload.amount} {payload.currency} ({payload.description})"
    )
    session.commit()
    session.refresh(new_expense)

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

    data = payload.model_dump()
    pay_from_shift = data.pop("pay_from_shift", None)
    for key, value in data.items():
        setattr(expense, key, value)
    # 只在明确传了开关时才动归属，避免老客户端编辑时把已挂的班次清空。
    if pay_from_shift is True and expense.shift_id is None:
        shift = shifts.get_open_shift(session, actor.username)
        expense.shift_id = shift.id if shift else None
    elif pay_from_shift is False:
        expense.shift_id = None
    if not _is_salary_category(payload.category):
        expense.is_payroll_legacy = False
    
    session.add(expense)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_EXPENSE",
        details=f"Gasto actualizado (ID:{expense_id}): {payload.category} - {payload.amount}"
    )
    session.commit()
    session.refresh(expense)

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

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="DELETE_EXPENSE",
        details=f"Gasto eliminado (ID:{expense_id}): {expense.category} - {expense.amount}"
    )
    session.commit()

    return {"status": "success"}