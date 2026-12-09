"""POS 设备身份接口：公开注册 + 管理员绑定/释放。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequireAnyPermission, require_admin
from app.models import PosDevice
from app.services import devices

router = APIRouter(tags=["POS 设备"])


class DeviceEnrollPayload(BaseModel):
    install_id: str = Field(min_length=8, max_length=128)
    hostname: str = Field(default="", max_length=120)
    os_name: str = Field(default="", max_length=80)
    app_version: str = Field(default="", max_length=40)


class DeviceBindPayload(BaseModel):
    register_code: str = Field(min_length=1, max_length=64)


def _device_payload(row: PosDevice, *, created: bool | None = None) -> dict:
    data = devices.device_dict(row)
    if created is not None:
        data["created"] = created
    return data


def _require_device(session: Session, device_id: str) -> PosDevice:
    row = devices.get_device(session, device_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Equipo no encontrado")
    return row


@router.post("/api/pos/device/enroll")
def enroll_device(
    payload: DeviceEnrollPayload,
    session: Session = Depends(get_session),
):
    """首次启动注册；同一 install_id 幂等返回同一 device_id。"""
    try:
        row, created = devices.enroll_device(
            session,
            install_id=payload.install_id,
            hostname=payload.hostname,
            os_name=payload.os_name,
            app_version=payload.app_version,
        )
    except IntegrityError:
        # 两个标签页同时首次启动：唯一指纹只会让一个插入成功，另一个回读同一行。
        session.rollback()
        fingerprint = devices.fingerprint_install_id(payload.install_id)
        row = session.exec(
            select(PosDevice).where(PosDevice.fingerprint == fingerprint)
        ).first()
        if row is None:
            raise
        created = False
    session.commit()
    session.refresh(row)
    return _device_payload(row, created=created)


@router.get("/api/pos/devices")
def list_devices(
    actor: Actor = Depends(RequireAnyPermission("settings:manage", "users:manage")),
    session: Session = Depends(get_session),
):
    rows = devices.list_devices(session)
    bound_codes = sorted(
        {row["register_code"] for row in rows if row["status"] == devices.DEVICE_BOUND and row["register_code"]}
    )
    return {
        "devices": rows,
        "bound_codes": bound_codes,
        "pending_count": sum(1 for row in rows if row["status"] == devices.DEVICE_PENDING),
    }


@router.post("/api/pos/devices/{device_id}/bind")
def bind_device(
    device_id: str,
    payload: DeviceBindPayload,
    actor: Actor = Depends(require_admin),
    session: Session = Depends(get_session),
):
    row = _require_device(session, device_id)
    devices.bind_device(
        session,
        row,
        payload.register_code,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(row)
    return _device_payload(row)


@router.post("/api/pos/devices/{device_id}/release")
def release_device(
    device_id: str,
    actor: Actor = Depends(require_admin),
    session: Session = Depends(get_session),
):
    row = _require_device(session, device_id)
    devices.release_device(
        session,
        row,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(row)
    return _device_payload(row)


@router.post("/api/pos/devices/{device_id}/disable")
def disable_device(
    device_id: str,
    actor: Actor = Depends(require_admin),
    session: Session = Depends(get_session),
):
    row = _require_device(session, device_id)
    devices.disable_device(
        session,
        row,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(row)
    return _device_payload(row)
