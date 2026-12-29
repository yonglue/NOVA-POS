"""收银设备身份：注册、绑定、释放与请求上下文解析。

设计约束：
* 设备身份只回答“哪台机器”，不存用户身份；绑定权限由路由层校验。
* `X-Device-Id` 必须和注册时的 `X-Install-Id` 指纹一致，改 URL 不能冒充。
* 老客户端没有 `X-Device-Id` 时完全走原有 `X-Terminal-Id` 路径，升级不阻断。
"""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from app import terminal as terminal_ctx
from app.database import get_session
from app.i18n import t
from app.models import PosDevice, _VENEZUELA_TZ
from app.services import entitlements
from app.services.audit import audit_detail, log_action

DEVICE_PENDING = "PENDING"
DEVICE_BOUND = "BOUND"
DEVICE_DISABLED = "DISABLED"
DEVICE_UNKNOWN = "UNKNOWN"
DEVICE_MISMATCH = "MISMATCH"

_INSTALL_UNSAFE = re.compile(r"[^A-Za-z0-9_.:-]")
_INSTALL_MIN = 8
_INSTALL_MAX = 128
_DEVICE_ID_MAX = 64
DEFAULT_REGISTER_CAPACITY = 20
MAX_PENDING_DEVICES = 50


def _now() -> str:
    return datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def normalize_install_id(raw: str | None) -> str:
    value = _INSTALL_UNSAFE.sub("", (raw or "").strip())
    return value[:_INSTALL_MAX]


def fingerprint_install_id(raw: str | None) -> str:
    value = normalize_install_id(raw)
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def normalize_register_code(raw: str | None) -> str:
    # 终端号沿用现有清洗规则（字母数字、下划线、点、冒号、连字符）
    return terminal_ctx.normalize_terminal_id(raw)


def normalize_alias(raw: str | None) -> str:
    """设备别名只做空白归一化；它是给人看的，不参与身份校验。"""
    return " ".join((raw or "").split())[:80]


def _clear_recovery(device: PosDevice) -> None:
    device.recovery_code = None
    device.recovery_requested_at = None
    device.recovery_requested_by = ""


def _new_device_id() -> str:
    return "DEV-" + uuid.uuid4().hex[:12].upper()


def device_dict(row: PosDevice) -> dict:
    return {
        "device_id": row.device_id,
        "hostname": row.hostname or "",
        "alias": row.alias or "",
        "display_name": row.alias or row.hostname or row.device_id,
        "os_name": row.os_name or "",
        "app_version": row.app_version or "",
        "store_id": row.store_id,
        "register_code": row.register_code or "",
        "status": row.status,
        "first_seen_at": row.first_seen_at or "",
        "last_seen_at": row.last_seen_at or "",
        "bound_by": row.bound_by or "",
        "bound_at": row.bound_at or "",
        "recovery_code": row.recovery_code or "",
        "recovery_requested_at": row.recovery_requested_at or "",
        "recovery_requested_by": row.recovery_requested_by or "",
    }


def enroll_device(
    session: Session,
    *,
    install_id: str,
    hostname: str = "",
    os_name: str = "",
    app_version: str = "",
) -> tuple[PosDevice, bool]:
    """按安装实例幂等注册；同一 install_id 永远返回同一 device_id。"""
    normalized = normalize_install_id(install_id)
    if len(normalized) < _INSTALL_MIN:
        raise HTTPException(status_code=400, detail="install_id inválido")
    fingerprint = fingerprint_install_id(normalized)
    row = session.exec(
        select(PosDevice).where(PosDevice.fingerprint == fingerprint)
    ).first()
    created = row is None
    if row is None:
        pending = session.exec(
            select(func.count()).select_from(PosDevice).where(
                PosDevice.status == DEVICE_PENDING
            )
        ).one()
        if int(pending or 0) >= MAX_PENDING_DEVICES:
            raise HTTPException(
                status_code=429,
                detail="Demasiados equipos pendientes de aprobación. Limpie la lista antes de registrar más.",
            )
        row = PosDevice(
            device_id=_new_device_id(),
            fingerprint=fingerprint,
            hostname=(hostname or "")[:120],
            os_name=(os_name or "")[:80],
            app_version=(app_version or "")[:40],
            status=DEVICE_PENDING,
        )
        session.add(row)
        session.flush()
        log_action(
            session,
            "system",
            "system",
            "DEVICE_ENROLLED",
            audit_detail(
                'Equipo {device_id} registrado ({v})',
                device_id=row.device_id,
                v=row.hostname or 'sin nombre',
            ),
        )
    else:
        # 注册是设备启动的常态，不覆盖管理员已经做过的绑定状态。
        row.hostname = (hostname or row.hostname or "")[:120]
        row.os_name = (os_name or row.os_name or "")[:80]
        row.app_version = (app_version or row.app_version or "")[:40]
        row.last_seen_at = _now()
        session.add(row)
    session.flush()
    return row, created


def list_devices(session: Session, *, limit: int = 200) -> list[dict]:
    rows = session.exec(
        select(PosDevice)
        .order_by(PosDevice.status.asc(), PosDevice.last_seen_at.desc())
        .limit(limit)
    ).all()
    return [device_dict(row) for row in rows]


def bound_register_codes(session: Session) -> set[str]:
    """当前被占用（BOUND）的 caja 号。"""
    rows = session.exec(
        select(PosDevice.register_code).where(PosDevice.status == DEVICE_BOUND)
    ).all()
    return {str(code) for code in rows if code}


def bound_register_details(session: Session) -> list[dict]:
    """已占用 caja 的可读列表，只给首次分配/恢复界面识别用。"""
    rows = session.exec(
        select(PosDevice)
        .where(PosDevice.status == DEVICE_BOUND)
        .order_by(PosDevice.register_code.asc())
    ).all()
    return [
        {
            "register_code": row.register_code or "",
            "display_name": row.alias or row.hostname or row.device_id,
            "last_seen_at": row.last_seen_at or "",
        }
        for row in rows
        if row.register_code
    ]


def available_register_codes(
    session: Session, *, capacity: int = DEFAULT_REGISTER_CAPACITY
) -> list[str]:
    """返回 caja1…cajaN 中尚未被占用的号；用完后由前端允许手填新号。"""
    used = bound_register_codes(session)
    return [
        f"caja{index}"
        for index in range(1, max(1, int(capacity)) + 1)
        if f"caja{index}" not in used
    ]


def claim_device(
    session: Session,
    device: PosDevice,
    register_code: str,
    *,
    actor_name: str,
    actor_role: str,
    alias: str | None = None,
) -> PosDevice:
    """现场首次开机自助领号：只允许 PENDING 设备领取一个空闲 caja。

    权限由路由层限制为当前设备的 pos:access 用户；管理员后台的 bind
    仍保留，用于远程改绑、换机和例外处理。
    """
    if device.status != DEVICE_PENDING:
        raise HTTPException(status_code=409, detail=t("DEVICE_CLAIM_NOT_PENDING"))
    _clear_recovery(device)
    return bind_device(
        session,
        device,
        register_code,
        actor_name=actor_name,
        actor_role=actor_role,
        action="DEVICE_CLAIMED",
        alias=alias,
    )


def get_device(session: Session, device_id: str) -> Optional[PosDevice]:
    return session.exec(
        select(PosDevice).where(PosDevice.device_id == (device_id or "").strip())
    ).first()


def bind_device(
    session: Session,
    device: PosDevice,
    register_code: str,
    *,
    actor_name: str,
    actor_role: str,
    action: str = "DEVICE_BOUND",
    alias: str | None = None,
) -> PosDevice:
    code = normalize_register_code(register_code)
    if not code:
        raise HTTPException(status_code=400, detail=t("DEVICE_REGISTER_REQUIRED"))
    other = session.exec(
        select(PosDevice).where(
            PosDevice.register_code == code,
            PosDevice.status == DEVICE_BOUND,
            PosDevice.id != device.id,
        )
    ).first()
    if other is not None:
        raise HTTPException(
            status_code=409,
            detail=t(
                "DEVICE_REGISTER_TAKEN",
                register_code=code,
                hostname=other.alias or other.hostname or other.device_id,
                device_id=other.device_id,
            ),
        )
    clean_alias = normalize_alias(alias) if alias is not None else None
    if (
        device.status == DEVICE_BOUND
        and (device.register_code or "") == code
        and (clean_alias is None or clean_alias == (device.alias or ""))
    ):
        return device
    if device.status != DEVICE_BOUND:
        entitlements.assert_terminal_capacity(session, excluding_device_id=device.device_id)
    before = {
        "status": device.status,
        "register_code": device.register_code or "",
        "alias": device.alias or "",
    }
    device.status = DEVICE_BOUND
    device.register_code = code
    if clean_alias is not None:
        device.alias = clean_alias
    device.bound_by = actor_name
    device.bound_at = _now()
    device.last_seen_at = _now()
    device.disabled_at = None
    _clear_recovery(device)
    session.add(device)
    log_action(
        session,
        actor_name,
        actor_role,
        action,
        audit_detail('Equipo {device_id} vinculado a {code}', device_id=device.device_id, code=code),
        before=before,
        after={
            "status": device.status,
            "register_code": code,
            "alias": device.alias or "",
        },
    )
    session.flush()
    return device


def _locked_device(session: Session, device_id: str) -> Optional[PosDevice]:
    """换机/恢复必须锁住两台设备，避免两个请求同时抢同一个 caja。"""
    return session.exec(
        select(PosDevice)
        .where(PosDevice.device_id == (device_id or "").strip())
        .with_for_update()
    ).first()


def rename_device(
    session: Session,
    device: PosDevice,
    alias: str,
    *,
    actor_name: str,
    actor_role: str,
) -> PosDevice:
    clean_alias = normalize_alias(alias)
    if clean_alias == (device.alias or ""):
        return device
    before = {"alias": device.alias or ""}
    device.alias = clean_alias
    session.add(device)
    log_action(
        session,
        actor_name,
        actor_role,
        "DEVICE_RENAMED",
        audit_detail(
            'Equipo {device_id} renombrado a {v}',
            device_id=device.device_id,
            v=clean_alias or '(sin nombre)',
        ),
        before=before,
        after={"alias": clean_alias},
    )
    session.flush()
    return device


def transfer_register(
    session: Session,
    *,
    source: PosDevice,
    target: PosDevice,
    actor_name: str,
    actor_role: str,
    action: str = "DEVICE_REPLACED",
) -> PosDevice:
    """把 source 的 caja 转给 target，并停用 source。

    这是“换机/清缓存恢复”的唯一写路径：source 必须仍处于 BOUND，
    target 必须仍是 PENDING。两人同时操作时，行锁 + 二次状态校验保证
    只有一个请求能成功。
    """
    if source.id == target.id:
        raise HTTPException(status_code=409, detail=t("DEVICE_TRANSFER_SAME"))
    if source.status != DEVICE_BOUND or not (source.register_code or ""):
        raise HTTPException(status_code=409, detail=t("DEVICE_TRANSFER_SOURCE_NOT_BOUND"))
    if target.status != DEVICE_PENDING:
        raise HTTPException(status_code=409, detail=t("DEVICE_TRANSFER_TARGET_NOT_PENDING"))

    code = normalize_register_code(source.register_code)
    if not code:
        raise HTTPException(status_code=409, detail=t("DEVICE_TRANSFER_SOURCE_NOT_BOUND"))

    other = session.exec(
        select(PosDevice).where(
            PosDevice.register_code == code,
            PosDevice.status == DEVICE_BOUND,
            PosDevice.id != source.id,
        )
    ).first()
    if other is not None:
        raise HTTPException(
            status_code=409,
            detail=t(
                "DEVICE_REGISTER_TAKEN",
                register_code=code,
                hostname=other.alias or other.hostname or other.device_id,
                device_id=other.device_id,
            ),
        )

    source_before = {
        "status": source.status,
        "register_code": source.register_code or "",
        "alias": source.alias or "",
    }
    target_before = {
        "status": target.status,
        "register_code": target.register_code or "",
        "alias": target.alias or "",
    }

    source.status = DEVICE_DISABLED
    source.register_code = None
    source.disabled_at = _now()
    source.last_seen_at = _now()
    _clear_recovery(source)

    target.status = DEVICE_BOUND
    target.register_code = code
    target.bound_by = actor_name
    target.bound_at = _now()
    target.last_seen_at = _now()
    target.disabled_at = None
    # 新机器没起名时继承旧机器的可读名，避免后台出现两台 “macOS · Chrome”。
    if not (target.alias or "") and (source.alias or ""):
        target.alias = source.alias
    _clear_recovery(target)

    session.add(source)
    session.add(target)
    log_action(
        session,
        actor_name,
        actor_role,
        action,
        audit_detail(
            'Equipo {device_id} tomó {code} de {device_id2}',
            device_id=target.device_id,
            code=code,
            device_id2=source.device_id,
        ),
        before={"source": source_before, "target": target_before},
        after={
            "source": {"status": source.status, "register_code": ""},
            "target": {
                "status": target.status,
                "register_code": code,
                "alias": target.alias or "",
            },
        },
    )
    session.flush()
    return target


def replace_device(
    session: Session,
    *,
    old_device_id: str,
    new_device_id: str,
    actor_name: str,
    actor_role: str,
) -> PosDevice:
    source = _locked_device(session, old_device_id)
    target = _locked_device(session, new_device_id)
    if source is None or target is None:
        raise HTTPException(status_code=404, detail=t("DEVICE_TRANSFER_NOT_FOUND"))
    return transfer_register(
        session,
        source=source,
        target=target,
        actor_name=actor_name,
        actor_role=actor_role,
        action="DEVICE_REPLACED",
    )


def request_recovery(
    session: Session,
    device: PosDevice,
    register_code: str,
    *,
    actor_name: str,
    actor_role: str,
) -> PosDevice:
    """PENDING 设备申请接管一个仍被 BOUND 占用的 caja，等待管理员批准。"""
    if device.status != DEVICE_PENDING:
        raise HTTPException(status_code=409, detail=t("DEVICE_RECOVERY_NOT_PENDING"))
    code = normalize_register_code(register_code)
    if not code:
        raise HTTPException(status_code=400, detail=t("DEVICE_REGISTER_REQUIRED"))
    source = session.exec(
        select(PosDevice).where(
            PosDevice.register_code == code,
            PosDevice.status == DEVICE_BOUND,
        )
    ).first()
    if source is None:
        raise HTTPException(status_code=409, detail=t("DEVICE_RECOVERY_NOT_BOUND"))
    if source.device_id == device.device_id:
        raise HTTPException(status_code=409, detail=t("DEVICE_TRANSFER_SAME"))

    device.recovery_code = code
    device.recovery_requested_at = _now()
    device.recovery_requested_by = actor_name
    device.last_seen_at = _now()
    session.add(device)
    log_action(
        session,
        actor_name,
        actor_role,
        "DEVICE_RECOVERY_REQUESTED",
        audit_detail(
            'Equipo {device_id} solicita recuperar {code} de {device_id2}',
            device_id=device.device_id,
            code=code,
            device_id2=source.device_id,
        ),
        before={"recovery_code": ""},
        after={"recovery_code": code},
    )
    session.flush()
    return device


def approve_recovery(
    session: Session,
    device: PosDevice,
    *,
    actor_name: str,
    actor_role: str,
) -> PosDevice:
    """管理员批准恢复申请：旧设备停用，新设备接管同一个 caja。"""
    if device.status != DEVICE_PENDING or not (device.recovery_code or ""):
        raise HTTPException(status_code=409, detail=t("DEVICE_RECOVERY_NOT_REQUESTED"))
    source = session.exec(
        select(PosDevice)
        .where(
            PosDevice.register_code == device.recovery_code,
            PosDevice.status == DEVICE_BOUND,
        )
        .with_for_update()
    ).first()
    if source is None:
        raise HTTPException(status_code=409, detail=t("DEVICE_RECOVERY_NOT_BOUND"))
    locked_target = _locked_device(session, device.device_id)
    if locked_target is None:
        raise HTTPException(status_code=404, detail=t("DEVICE_TRANSFER_NOT_FOUND"))
    return transfer_register(
        session,
        source=source,
        target=locked_target,
        actor_name=actor_name,
        actor_role=actor_role,
        action="DEVICE_RECOVERY_APPROVED",
    )


def cancel_recovery(
    session: Session,
    device: PosDevice,
    *,
    actor_name: str,
    actor_role: str,
) -> PosDevice:
    if not (device.recovery_code or ""):
        return device
    old_code = device.recovery_code or ""
    _clear_recovery(device)
    session.add(device)
    log_action(
        session,
        actor_name,
        actor_role,
        "DEVICE_RECOVERY_CANCELLED",
        audit_detail(
            'Equipo {device_id} canceló la recuperación de {old_code}',
            device_id=device.device_id,
            old_code=old_code,
        ),
        before={"recovery_code": old_code},
        after={"recovery_code": ""},
    )
    session.flush()
    return device


def release_device(
    session: Session,
    device: PosDevice,
    *,
    actor_name: str,
    actor_role: str,
) -> PosDevice:
    old_code = device.register_code or ""
    old_status = device.status
    if device.status == DEVICE_PENDING and not old_code:
        return device
    device.status = DEVICE_PENDING
    device.register_code = None
    device.bound_by = actor_name
    device.bound_at = None
    device.last_seen_at = _now()
    _clear_recovery(device)
    session.add(device)
    log_action(
        session,
        actor_name,
        actor_role,
        "DEVICE_UNBOUND",
        audit_detail('Equipo {device_id} liberado de {v}', device_id=device.device_id, v=old_code or '-'),
        before={"status": old_status, "register_code": old_code},
        after={"status": DEVICE_PENDING, "register_code": ""},
    )
    session.flush()
    return device


def disable_device(
    session: Session,
    device: PosDevice,
    *,
    actor_name: str,
    actor_role: str,
) -> PosDevice:
    old_code = device.register_code or ""
    old_status = device.status
    device.status = DEVICE_DISABLED
    device.register_code = None
    device.disabled_at = _now()
    device.last_seen_at = _now()
    _clear_recovery(device)
    session.add(device)
    log_action(
        session,
        actor_name,
        actor_role,
        "DEVICE_DISABLED",
        audit_detail(
            'Equipo {device_id} deshabilitado (antes {v})',
            device_id=device.device_id,
            v=old_code or '-',
        ),
        before={"status": old_status, "register_code": old_code},
        after={"status": DEVICE_DISABLED, "register_code": ""},
    )
    session.flush()
    return device


def _block_code(status: str) -> tuple[str, str]:
    if status == DEVICE_UNKNOWN:
        return "DEVICE_UNKNOWN", "DEVICE_UNKNOWN"
    if status == DEVICE_MISMATCH:
        return "DEVICE_FINGERPRINT_MISMATCH", "DEVICE_FINGERPRINT_MISMATCH"
    if status == DEVICE_DISABLED:
        return "DEVICE_DISABLED", "DEVICE_DISABLED"
    return "DEVICE_NOT_BOUND", "DEVICE_NOT_BOUND"


def resolve_identity(
    session: Session,
    *,
    device_id: str | None,
    terminal_id: str | None,
    label: str | None,
    install_id: str | None,
    terminal_override: bool = False,
) -> dict:
    """把请求头解析成终端上下文，不直接写 ContextVar。

    调用方（HTTP 中间件）负责把结果写入 ContextVar；这样测试可以替换
    session，而不用让中间件依赖 FastAPI 的依赖注入。
    """
    raw_device = terminal_ctx.normalize_device_id(device_id)
    raw_terminal = terminal_ctx.normalize_terminal_id(terminal_id)
    raw_label = terminal_ctx.normalize_terminal_label(label)
    raw_install = install_id or ""

    if not raw_device:
        return {
            "terminal_id": raw_terminal,
            "label": raw_label,
            "device_id": "",
            "status": "",
            "register_code": "",
            "override": False,
            "block_code": "",
        }

    device = get_device(session, raw_device)
    if device is None:
        return {
            "terminal_id": raw_terminal,
            "label": raw_label,
            "device_id": raw_device,
            "status": DEVICE_UNKNOWN,
            "register_code": "",
            "override": False,
            "block_code": "DEVICE_UNKNOWN",
        }

    bound_code = terminal_ctx.normalize_terminal_id(device.register_code)
    resolved_label = raw_label or device.alias or device.hostname or bound_code
    if not raw_install or fingerprint_install_id(raw_install) != device.fingerprint:
        status = DEVICE_MISMATCH
    elif device.status == DEVICE_DISABLED:
        status = DEVICE_DISABLED
    elif device.status == DEVICE_BOUND and bound_code:
        status = DEVICE_BOUND
    else:
        status = DEVICE_PENDING

    if status == DEVICE_BOUND:
        # 只有 URL 明确带 ?t= 的旧快捷方式/临时排障才允许覆盖；
        # 浏览器 localStorage 里的旧终端号不能把已绑定设备带走。
        override = bool(terminal_override and raw_terminal and raw_terminal != bound_code)
        return {
            "terminal_id": raw_terminal if override else bound_code,
            "label": resolved_label,
            "device_id": device.device_id,
            "status": status,
            "register_code": bound_code,
            "override": override,
            "block_code": "",
        }
    return {
        # 未绑定/停用/指纹不符：终端号不落地，避免挂到任何真实钱箱上
        "terminal_id": "",
        "label": resolved_label,
        "device_id": device.device_id,
        "status": status,
        "register_code": bound_code,
        "override": False,
        "block_code": _block_code(status)[0],
    }


def block_message(status: str) -> str:
    _code, message_key = _block_code(status)
    return t(message_key)


def assert_device_ready() -> None:
    """给非 /api/pos 路由（客户收款等）复用的写操作闸门。

    极简模式（cash_control_mode=simple）下不强制设备绑定：中间件已按请求
    写入模式，模式读取失败时默认 strict 保持拦截。
    """
    if terminal_ctx.is_simple_cash_mode():
        return
    status = terminal_ctx.current_device_status()
    if not status:
        return
    if status == DEVICE_BOUND and terminal_ctx.current_device_register_code():
        return
    code, message_key = _block_code(status)
    raise HTTPException(
        status_code=403,
        detail={"code": code, "message": t(message_key)},
    )
