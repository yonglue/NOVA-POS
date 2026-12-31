"""日常开支管理 (Gastos)"""

from typing import List, Optional
import os
from uuid import uuid4
from datetime import datetime, timezone
import unicodedata
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from app.i18n import t
from pydantic import BaseModel, Field
from sqlmodel import Session, select, desc

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, RequirePermission, RequirePermissionOrRole
from app.models import Expense, _VENEZUELA_TZ
from app.routers.settings import _matches_logo_magic
from app.services.audit import audit_detail, diff_fields, log_action
import app.services.shifts as shifts

router = APIRouter(tags=["日常开支"])

# 开支登记：店长账户直接放行；其他账号仍需 financial:manage。
expense_write_guard = RequirePermissionOrRole("financial:manage", roles=("manager",))

# ──────────────────────────── 入参模型 ────────────────────────────
class ExpenseCreatePayload(BaseModel):
    category: str = Field(..., max_length=50)
    description: str = Field(default="", max_length=255)
    amount: float = Field(..., gt=0) # 金额必须大于 0
    currency: str = Field(default="USD", max_length=10)
    exchange_rate: float = Field(default=1.0, gt=0)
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


EXPENSE_RECEIPT_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
EXPENSE_RECEIPT_MAX_BYTES = 5 * 1024 * 1024
EXPENSE_UPDATABLE_FIELDS = (
    "category",
    "description",
    "amount",
    "currency",
    "exchange_rate",
    "payment_method",
    "receipt_url",
    "expense_date",
)


def _normalize_receipt_url(raw: Optional[str]) -> str:
    """凭证只允许站内 /uploads/ 下单层文件名，拒绝外链或路径穿越。"""
    value = (raw or "").strip()
    if not value:
        return ""
    if not value.startswith("/uploads/"):
        raise HTTPException(status_code=400, detail="Comprobante inválido")
    relative = value[len("/uploads/"):]
    if (
        not relative
        or "/" in relative
        or "\\" in relative
        or relative in (".", "..")
        or "\x00" in relative
    ):
        raise HTTPException(status_code=400, detail="Comprobante inválido")
    return value


@router.post("/api/expenses/receipt")
def upload_expense_receipt(
    file: UploadFile = File(...),
    actor: Actor = Depends(expense_write_guard),
):
    """上传支出凭证图片（JPG/PNG/WebP，最大 5MB），返回站内可访问 URL。"""
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in EXPENSE_RECEIPT_EXTENSIONS:
        raise HTTPException(status_code=400, detail="El comprobante debe ser JPG, PNG o WebP")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_name = f"expense_{uuid4().hex}{ext}"
    path = UPLOAD_DIR / stored_name
    size = 0
    header = b""
    try:
        with open(path, "wb") as buffer:
            while chunk := file.file.read(512 * 1024):
                if len(header) < 16:
                    header += chunk[: 16 - len(header)]
                size += len(chunk)
                if size > EXPENSE_RECEIPT_MAX_BYTES:
                    raise HTTPException(status_code=400, detail="El comprobante supera 5MB")
                buffer.write(chunk)
        if size == 0:
            raise HTTPException(status_code=400, detail="El comprobante está vacío")
        if not _matches_logo_magic(ext, header):
            raise HTTPException(status_code=400, detail="El comprobante debe ser una imagen JPG, PNG o WebP válida")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return {
        "url": f"/uploads/{stored_name}",
        "name": file.filename or stored_name,
    }


# ──────────────────────────── 接口列表 ────────────────────────────

@router.get("/api/expenses")
def get_expenses(
    month: Optional[str] = Query(None, description="按月份过滤，格式 YYYY-MM"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD（含当天）"),
    include_voided: bool = Query(False, description="包含已作废（默认只看有效）"),
    store_id: Optional[int] = Query(None, description="按门店过滤"),
    limit: int = Query(500, ge=1, le=5000, description="单页条数"),
    offset: int = Query(0, ge=0, description="分页偏移"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view"))
):
    """获取开支列表，可按月份筛选。

    默认只返回有效记录：作废的钱不算支出，列表里也不该混进来。
    """
    query = select(Expense).order_by(desc(Expense.expense_date), desc(Expense.id))
    if not include_voided:
        query = query.where(Expense.voided_at.is_(None))
    
    if month:
        # 简单的字符串匹配，假设 expense_date 格式为 YYYY-MM-DD
        query = query.where(Expense.expense_date.like(f"{month}%"))
    if start_date:
        query = query.where(Expense.expense_date >= start_date)
    if end_date:
        query = query.where(Expense.expense_date <= end_date)
    if store_id:
        query = query.where(Expense.store_id == store_id)
        
    return session.exec(query.offset(offset).limit(limit)).all()


@router.post("/api/expenses")
def create_expense(
    payload: ExpenseCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(expense_write_guard),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """新增一条日常开支"""
    from app.services.store_context import attribution_for_store, resolve_active_store

    store = resolve_active_store(session, actor=actor, requested=x_store_id)
    store_id, ledger_id = attribution_for_store(session, store)
    _reject_salary_category(payload.category)
    data = payload.model_dump()
    data.pop("created_by", None)  # 记账人只看登录身份
    data["receipt_url"] = _normalize_receipt_url(data.get("receipt_url"))
    pay_from_shift = bool(data.pop("pay_from_shift", False))
    shift = None
    if pay_from_shift:
        shift = shifts.get_open_shift(session, actor.username)
        if not shift:
            raise HTTPException(
                status_code=400,
                detail="Abre una caja antes de registrar un gasto desde la caja",
            )
    new_expense = Expense(
        **data,
        # 记账人一律取登录身份，不信任前端传的 created_by：
        # 否则任何人都能把开支记到别人名下。
        created_by=actor.username,
        shift_id=shift.id if shift else None,
        store_id=store_id,
        ledger_id=ledger_id,
    )
    session.add(new_expense)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_EXPENSE",
        details=audit_detail(
            'Nuevo gasto: {category} - {amount} {currency} ({description})',
            category=payload.category,
            amount=payload.amount,
            currency=payload.currency,
            description=payload.description,
        )
    )
    session.commit()
    session.refresh(new_expense)

    return {"status": "success", "data": new_expense}


@router.put("/api/expenses/{expense_id}")
def update_expense(
    expense_id: int,
    payload: ExpenseUpdatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(expense_write_guard)
):
    """修改日常开支"""
    expense = session.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail=t("EXPENSE_NOT_FOUND"))
    if expense.voided_at is not None:
        raise HTTPException(status_code=409, detail=t("EXPENSE_ALREADY_VOIDED"))
    if _is_salary_category(payload.category) and not _is_salary_category(expense.category):
        _reject_salary_category(payload.category)

    tracked = ("category", "description", "amount", "currency", "exchange_rate",
               "payment_method", "receipt_url", "expense_date", "shift_id")
    before_snapshot = {k: getattr(expense, k, None) for k in tracked}

    data = payload.model_dump()
    data.pop("created_by", None)  # 编辑时同样不允许篡改记账人归属
    pay_from_shift = data.pop("pay_from_shift", None)
    data["receipt_url"] = _normalize_receipt_url(data.get("receipt_url"))
    for key in EXPENSE_UPDATABLE_FIELDS:
        if key in data:
            setattr(expense, key, data[key])
    # 只在明确传了开关时才动归属，避免老客户端编辑时把已挂的班次清空。
    if pay_from_shift is True and expense.shift_id is None:
        shift = shifts.get_open_shift(session, actor.username)
        if not shift:
            raise HTTPException(
                status_code=400,
                detail="Abre una caja antes de registrar un gasto desde la caja",
            )
        expense.shift_id = shift.id
    elif pay_from_shift is False:
        expense.shift_id = None
    if not _is_salary_category(payload.category):
        expense.is_payroll_legacy = False
    
    session.add(expense)
    session.flush()
    after_snapshot = {k: getattr(expense, k, None) for k in tracked}
    changed_before, changed_after = diff_fields(before_snapshot, after_snapshot)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_EXPENSE",
        details=audit_detail(
            'Gasto actualizado (ID:{expense_id}): {category} - {amount}',
            expense_id=expense_id,
            category=payload.category,
            amount=payload.amount,
        ),
        before=changed_before,
        after=changed_after,
    )
    session.commit()
    session.refresh(expense)

    return {"status": "success", "data": expense}


class ExpenseVoidPayload(BaseModel):
    reason: str = Field(..., min_length=3, max_length=255)


def _shift_is_open(session: Session, shift_id: Optional[int]) -> bool:
    if not shift_id:
        return False
    from app.models import CashRegisterSession

    shift = session.get(CashRegisterSession, shift_id)
    return bool(shift and shift.status == "OPEN")


def _void_expense(session: Session, actor: Actor, expense: Expense, reason: str) -> dict:
    """作废一条开支：打标记、留审计、回报抽屉影响。"""
    if expense.voided_at is not None:
        raise HTTPException(status_code=409, detail=t("EXPENSE_ALREADY_VOIDED"))

    shift_open = _shift_is_open(session, expense.shift_id)
    expense.voided_at = datetime.now(timezone.utc).replace(tzinfo=None)
    expense.voided_by = actor.username
    expense.void_reason = reason
    session.add(expense)
    session.flush()

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="VOID_EXPENSE",
        details=(
            audit_detail(
                'Gasto anulado (ID:{id}): {category} - {amount} {currency}; motivo: {reason}',
                id=expense.id,
                category=expense.category,
                amount=expense.amount,
                currency=expense.currency,
                reason=reason,
            )
        ),
        before={"voided": False},
        after={
            "voided": True,
            "voided_by": actor.username,
            "void_reason": reason,
            "amount": expense.amount,
            "currency": expense.currency,
        },
    )
    session.commit()
    session.refresh(expense)
    return {
        "status": "success",
        "data": expense,
        # 抽屉是否已经真的回滚，取决于原班次还开着没有：
        # 开着 → 汇总实时重算，现金立刻恢复；已关 → 历史签字不改，只在财务口径修正。
        "shift_open": shift_open,
        "shift_id": expense.shift_id,
    }


@router.post("/api/expenses/{expense_id}/void")
def void_expense(
    expense_id: int,
    payload: ExpenseVoidPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(expense_write_guard)
):
    """作废开支（保留记录，汇总口径回滚）。"""
    expense = session.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail=t("EXPENSE_NOT_FOUND"))
    return _void_expense(session, actor, expense, payload.reason.strip())


@router.delete("/api/expenses/{expense_id}")
def delete_expense(
    expense_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(expense_write_guard)
):
    """删除日常开支（保留旧接口：改为作废，不再物理删除）。

    老前端还挂着这个按钮，行为直接换成作废，避免「点一下钱没了还查不到」。
    """
    expense = session.get(Expense, expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail=t("EXPENSE_NOT_FOUND"))
    return _void_expense(session, actor, expense, "Eliminado desde el listado")