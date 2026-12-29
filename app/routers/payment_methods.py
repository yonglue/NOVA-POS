"""支付方式级配置与 Pago Móvil 核验接口。

- GET  /api/payment-methods                任意登录用户可读（收银端/后台）
- PUT  /api/payment-methods/{code}         需要 settings:manage
- POST /api/pos/pago-movil/verify          收银端核验参考号（可插拔网关）
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor
from app.services import pago_movil, payment_methods

router = APIRouter(prefix="/api/payment-methods", tags=["payment-methods"])
pos_router = APIRouter(prefix="/api/pos/pago-movil", tags=["payment-methods"])


class PaymentMethodUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    currency: Optional[str] = Field(default=None, max_length=8)
    igtf_enabled: Optional[bool] = None
    enabled: Optional[bool] = None
    sort_order: Optional[int] = None


class PagoMovilVerifyRequest(BaseModel):
    reference: str = Field(default="", max_length=60)
    amount_bs: float = Field(default=0)
    phone: str = Field(default="", max_length=40)
    bank: str = Field(default="", max_length=60)


@router.get("")
def list_payment_methods(
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    rows = payment_methods.list_methods(session)
    return {"methods": [payment_methods.serialize(row) for row in rows]}


@router.put("/{code}")
def update_payment_method(
    code: str,
    payload: PaymentMethodUpdate,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    changes = payload.model_dump(exclude_unset=True)
    try:
        updated = payment_methods.update_method(session, code, changes)
    except KeyError:
        raise HTTPException(status_code=404, detail="PAYMENT_METHOD_NOT_FOUND")
    except ValueError:
        raise HTTPException(status_code=400, detail="INVALID_CURRENCY")
    return {"method": payment_methods.serialize(updated)}


@pos_router.post("/verify")
def verify_pago_movil(
    payload: PagoMovilVerifyRequest,
    actor: Actor = Depends(get_current_actor),
):
    result = pago_movil.verify_payment(
        reference=payload.reference,
        amount_bs=payload.amount_bs,
        phone=payload.phone,
        bank=payload.bank,
    )
    return result.to_dict()