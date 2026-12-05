"""通用商品单位管理。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select
from app.database import get_session
from app.deps import RequirePermission
from app.models import Unit

router = APIRouter(tags=["单位"])

class UnitPayload(BaseModel):
    name: str

@router.get("/api/units", dependencies=[Depends(RequirePermission("parts:view"))])
def get_units(session: Session = Depends(get_session)):
    return session.exec(select(Unit)).all()

@router.post("/api/units", dependencies=[Depends(RequirePermission("parts:manage"))])
def create_unit(payload: UnitPayload, session: Session = Depends(get_session)):
    u = Unit(name=payload.name)
    session.add(u)
    session.commit()
    session.refresh(u)
    return u

@router.put("/api/units/{unit_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def update_unit(unit_id: int, payload: UnitPayload, session: Session = Depends(get_session)):
    u = session.get(Unit, unit_id)
    if not u: raise HTTPException(404, "Unidad no encontrada")
    u.name = payload.name
    session.add(u)
    session.commit()
    session.refresh(u)
    return u

@router.delete("/api/units/{unit_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def delete_unit(unit_id: int, session: Session = Depends(get_session)):
    u = session.get(Unit, unit_id)
    if u: session.delete(u); session.commit()
    return {"ok": True}
