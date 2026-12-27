"""POS 设备身份接口：公开注册 + 管理员绑定/释放。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequireAnyPermission, RequirePermission, require_admin
from app.i18n import t
from app.models import PosDevice
from app.services import devices
from app.services.audit import request_client_ip
from app.services.ratelimit import SlidingWindowLimiter
from app import terminal as terminal_ctx

router = APIRouter(tags=["POS 设备"])

# 公开注册接口按 IP 限流：只统计真正新建 PENDING 设备的请求，幂等重试不消耗额度。
device_enroll_limiter = SlidingWindowLimiter(
    max_attempts=30, window_seconds=300, lockout_seconds=900
)


class DeviceEnrollPayload(BaseModel):
    install_id: str = Field(min_length=8, max_length=128)
    hostname: str = Field(default="", max_length=120)
    os_name: str = Field(default="", max_length=80)
    app_version: str = Field(default="", max_length=40)


class DeviceBindPayload(BaseModel):
    register_code: str = Field(min_length=1, max_length=64)


class DeviceClaimPayload(DeviceBindPayload):
    alias: str = Field(default="", max_length=80)


class DeviceRenamePayload(BaseModel):
    alias: str = Field(default="", max_length=80)


class DeviceReplacePayload(BaseModel):
    new_device_id: str = Field(min_length=1, max_length=64)


class DeviceRecoveryRequestPayload(BaseModel):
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
    request: Request,
    session: Session = Depends(get_session),
):
    """首次启动注册；同一 install_id 幂等返回同一 device_id。"""
    fingerprint = devices.fingerprint_install_id(payload.install_id)
    existing = session.exec(
        select(PosDevice).where(PosDevice.fingerprint == fingerprint)
    ).first()
    client_ip = request_client_ip(request) or "unknown"
    if existing is None:
        wait = device_enroll_limiter.retry_after(client_ip)
        if wait > 0:
            raise HTTPException(
                status_code=429,
                detail=f"Demasiados registros de equipos desde esta dirección. Espere {wait}s.",
                headers={"Retry-After": str(wait)},
            )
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
        row = session.exec(
            select(PosDevice).where(PosDevice.fingerprint == fingerprint)
        ).first()
        if row is None:
            raise
        created = False
    session.commit()
    session.refresh(row)
    if created:
        device_enroll_limiter.record_failure(client_ip)
    return _device_payload(row, created=created)


@router.get("/api/pos/devices/options")
def device_options(
    actor: Actor = Depends(RequirePermission("pos:access")),
    session: Session = Depends(get_session),
):
    """当前设备的首次启用信息：状态 + 可领取的空闲 caja。

    只返回“本机”身份，不暴露其它设备的 hostname / 指纹；caja 列表
    是收银员完成首次分配所需的唯一共享信息。
    """
    current_id = terminal_ctx.current_device_id()
    if not current_id:
        raise HTTPException(status_code=409, detail=t("DEVICE_UNKNOWN"))
    row = _require_device(session, current_id)
    available = (
        devices.available_register_codes(session)
        if row.status == devices.DEVICE_PENDING
        else []
    )
    bound_registers = (
        devices.bound_register_details(session)
        if row.status == devices.DEVICE_PENDING
        else []
    )
    return {
        "device": _device_payload(row),
        "available_codes": available,
        "bound_registers": bound_registers,
    }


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


@router.post("/api/pos/devices/{device_id}/claim")
def claim_device(
    device_id: str,
    payload: DeviceClaimPayload,
    actor: Actor = Depends(RequirePermission("pos:access")),
    session: Session = Depends(get_session),
):
    """当前收银员给本机领取一个空闲 caja；不能操作其它设备。"""
    if terminal_ctx.current_device_id() != device_id:
        raise HTTPException(status_code=403, detail=t("DEVICE_CLAIM_WRONG_DEVICE"))
    row = _require_device(session, device_id)
    devices.claim_device(
        session,
        row,
        payload.register_code,
        actor_name=actor.username,
        actor_role=actor.role,
        alias=payload.alias,
    )
    session.commit()
    session.refresh(row)
    return _device_payload(row)


@router.patch("/api/pos/devices/{device_id}")
def rename_device(
    device_id: str,
    payload: DeviceRenamePayload,
    actor: Actor = Depends(require_admin),
    session: Session = Depends(get_session),
):
    row = _require_device(session, device_id)
    devices.rename_device(
        session,
        row,
        payload.alias,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(row)
    return _device_payload(row)


@router.post("/api/pos/devices/{device_id}/replace")
def replace_device(
    device_id: str,
    payload: DeviceReplacePayload,
    actor: Actor = Depends(require_admin),
    session: Session = Depends(get_session),
):
    """换机：把旧设备的 caja 转给一台待分配的新设备，旧设备停用。"""
    old_row = _require_device(session, device_id)
    new_row = _require_device(session, payload.new_device_id)
    devices.replace_device(
        session,
        old_device_id=old_row.device_id,
        new_device_id=new_row.device_id,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(old_row)
    session.refresh(new_row)
    return {
        "old_device": _device_payload(old_row),
        "new_device": _device_payload(new_row),
    }


@router.post("/api/pos/devices/{device_id}/recovery-request")
def request_recovery(
    device_id: str,
    payload: DeviceRecoveryRequestPayload,
    actor: Actor = Depends(RequirePermission("pos:access")),
    session: Session = Depends(get_session),
):
    """新设备申请接管一个仍被旧设备占用的 caja；管理员批准后才生效。"""
    if terminal_ctx.current_device_id() != device_id:
        raise HTTPException(status_code=403, detail=t("DEVICE_CLAIM_WRONG_DEVICE"))
    row = _require_device(session, device_id)
    devices.request_recovery(
        session,
        row,
        payload.register_code,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(row)
    return _device_payload(row)


@router.post("/api/pos/devices/{device_id}/recovery-approve")
def approve_recovery(
    device_id: str,
    actor: Actor = Depends(require_admin),
    session: Session = Depends(get_session),
):
    target = _require_device(session, device_id)
    old_code = target.recovery_code or ""
    source = None
    if old_code:
        source = session.exec(
            select(PosDevice).where(
                PosDevice.register_code == old_code,
                PosDevice.status == devices.DEVICE_BOUND,
            )
        ).first()
    devices.approve_recovery(
        session,
        target,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(target)
    if source is not None:
        session.refresh(source)
    return {
        "old_device": _device_payload(source) if source is not None else None,
        "new_device": _device_payload(target),
    }


@router.post("/api/pos/devices/{device_id}/recovery-cancel")
def cancel_recovery(
    device_id: str,
    actor: Actor = Depends(require_admin),
    session: Session = Depends(get_session),
):
    row = _require_device(session, device_id)
    devices.cancel_recovery(
        session,
        row,
        actor_name=actor.username,
        actor_role=actor.role,
    )
    session.commit()
    session.refresh(row)
    return _device_payload(row)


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
