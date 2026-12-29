"""税控报表与支付方式编程：支付方式写入、X/Z 报表、编程报告与报表事件。"""

from __future__ import annotations

import json
import time
from collections import deque
from datetime import datetime
from threading import Lock
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission, has_permission
from app.fiscal.drivers.base import FiscalDriverError
from app.fiscal.drivers.factory import build_driver
from app.fiscal.models import FiscalEvent, FiscalTerminal
from app.fiscal.service import (
    FiscalDomainError,
    get_binding,
    get_terminal,
    terminal_config,
)
from app.models import AdminUser
from app.security import verify_password
from app.terminal import current_terminal_id
from app.services.audit import audit_detail, log_action
from app.utils.timezone import VENEZUELA_TZ


router = APIRouter(tags=["税控"])

class FiscalPaymentMethodItem(BaseModel):
    code: str = Field(min_length=1, max_length=2)
    name: str = Field(min_length=1, max_length=14)


class FiscalPaymentMethodsPayload(BaseModel):
    methods: list[FiscalPaymentMethodItem] = Field(default_factory=list, max_length=19)
    print_report: bool = True


@router.post("/api/fiscal/terminals/{terminal_id}/payment-methods")
def program_fiscal_payment_methods(
    terminal_id: int,
    payload: FiscalPaymentMethodsPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """把支付方式名称写进机器（PE 命令），写完可打印编程报告核对。"""
    try:
        terminal = get_terminal(session, terminal_id)
        if terminal.driver_key != "pp9":
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "PAYMENT_METHODS_UNSUPPORTED",
                    "message": "La programación de medios de pago solo está implementada para PP9.",
                },
            )
        if not payload.methods and not payload.print_report:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "NOTHING_TO_DO",
                    "message": "No hay medios de pago ni reporte solicitado.",
                },
            )
        driver = build_driver(terminal)
        try:
            results = []
            if payload.methods:
                results = driver.program_payment_methods(
                    [{"code": item.code, "name": item.name} for item in payload.methods]
                )
            report_error = ""
            if payload.print_report:
                try:
                    driver.print_programming_report()
                except FiscalDriverError as exc:
                    report_error = exc.message
        finally:
            driver.close()
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    except FiscalDriverError as exc:
        session.rollback()
        raise HTTPException(
            status_code=502,
            detail={"code": exc.code, "message": exc.message},
        )

    methods = {item.code.zfill(2): item.name.upper() for item in payload.methods}
    config = terminal_config(terminal)
    config["payment_method_names"] = methods
    terminal.connection_config = json.dumps(config, ensure_ascii=False)
    terminal.updated_at = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
    session.add(terminal)
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_PAYMENT_METHODS_PROGRAMMED",
        audit_detail(
            "{code} / {methods}",
            code=terminal.code,
            methods=", ".join(f"{code}={name}" for code, name in methods.items()),
        ),
    )
    session.commit()
    return {
        "status": "success",
        "terminal_id": terminal.id,
        "methods": results,
        "report_error": report_error,
    }


@router.post("/api/fiscal/terminals/{terminal_id}/report-x")
def print_fiscal_x_report(
    terminal_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """打 X 报表：只读累计，不关账、不重置计数，随时可以打。"""
    try:
        terminal = get_terminal(session, terminal_id)
        if terminal.driver_key != "pp9":
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "X_REPORT_UNSUPPORTED",
                    "message": "El reporte X solo está implementado para PP9.",
                },
            )
        driver = build_driver(terminal)
        try:
            result = driver.report_x()
            wait = getattr(driver, "wait_until_ready", None)
            if callable(wait):
                wait(60)
        finally:
            driver.close()
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    except FiscalDriverError as exc:
        session.rollback()
        raise HTTPException(
            status_code=502,
            detail={"code": exc.code, "message": exc.message},
        )

    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            event_type=REPORT_EVENT_TYPES["X"],
            payload=json.dumps(
                {
                    "report_type": "X",
                    "terminal_code": terminal.code,
                    "warnings": list(result.capability_warnings or ()),
                },
                ensure_ascii=False,
            ),
            actor=actor.username,
        )
    )
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_X_REPORT_PRINTED",
        audit_detail('{code}', code=terminal.code),
    )
    session.commit()
    return {
        "status": "success",
        "terminal_id": terminal.id,
        "warnings": list(result.capability_warnings),
    }


REPORT_EVENT_TYPES = {
    "X": "FISCAL_REPORT_X_PRINTED",
    "Z": "FISCAL_REPORT_Z_PRINTED",
}

class FiscalReportPrintPayload(BaseModel):
    """X / Z 报表打印授权：收银员可以点，但必须由管理员密码放行。"""

    report_type: Literal["X", "Z"]
    approval_pin: Optional[str] = Field(default=None, max_length=120)
    terminal_id: Optional[int] = Field(default=None, ge=1)


_PIN_MAX_FAILURES = 5
_PIN_WINDOW_SECONDS = 300
_pin_failures_lock = Lock()
_pin_failures: dict[tuple[str, str], deque[float]] = {}


def _pin_rate_limit_key(actor: Actor) -> tuple[str, str]:
    return (actor.username or "", current_terminal_id() or "")


def _check_pin_rate_limit(actor: Actor) -> None:
    key = _pin_rate_limit_key(actor)
    now = time.monotonic()
    cutoff = now - _PIN_WINDOW_SECONDS
    with _pin_failures_lock:
        bucket = _pin_failures.get(key)
        if not bucket:
            return
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= _PIN_MAX_FAILURES:
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "ADMIN_PIN_RATE_LIMITED",
                    "message": "Demasiados intentos fallidos de contraseña de administrador. Intente nuevamente en unos minutos.",
                },
            )


def _record_pin_failure(actor: Actor, session: Session, report_type: str) -> None:
    key = _pin_rate_limit_key(actor)
    now = time.monotonic()
    cutoff = now - _PIN_WINDOW_SECONDS
    with _pin_failures_lock:
        bucket = _pin_failures.setdefault(key, deque())
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        bucket.append(now)
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_REPORT_PIN_FAILED",
        audit_detail(
            'Intento fallido de autorización para reporte {report_type} (terminal={v})',
            report_type=report_type,
            v=key[1] or 'default',
        ),
    )
    session.commit()


def _clear_pin_failures(actor: Actor) -> None:
    key = _pin_rate_limit_key(actor)
    with _pin_failures_lock:
        _pin_failures.pop(key, None)


def _admin_approver(session: Session, pin: Optional[str]) -> Optional[str]:
    """只认管理员密码；店长/收银员不能自己授权。"""
    if not pin or not pin.strip():
        return None
    for admin in session.exec(select(AdminUser)).all():
        if verify_password(pin.strip(), admin.password_hash):
            return admin.username
    return None


def _default_report_terminal(session: Session, terminal_id: Optional[int]) -> FiscalTerminal:
    if terminal_id:
        return get_terminal(session, terminal_id)
    # 工位绑了哪台就打哪台；绑定的那台被停用要报错，不能静默换机器（发票号会串）
    binding = get_binding(session, current_terminal_id())
    if binding is not None:
        bound = session.get(FiscalTerminal, binding.fiscal_terminal_id)
        if bound is None:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "TERMINAL_NOT_FOUND",
                    "message": "La caja está vinculada a un terminal fiscal que ya no existe.",
                },
            )
        if not bound.enabled:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "TERMINAL_DISABLED",
                    "message": f"El terminal '{bound.code}' de esta caja está deshabilitado.",
                },
            )
        return bound
    terminal = session.exec(
        select(FiscalTerminal).where(FiscalTerminal.enabled == True, FiscalTerminal.is_default == True)  # noqa: E712
    ).first()
    if not terminal:
        terminal = session.exec(
            select(FiscalTerminal).where(FiscalTerminal.enabled == True)  # noqa: E712
        ).first()
    if not terminal:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "TERMINAL_NOT_CONFIGURED",
                "message": "No hay terminal fiscal configurado.",
            },
        )
    return terminal

@router.post("/api/fiscal/reports/print")
def print_fiscal_report(
    payload: FiscalReportPrintPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """打 Reporte X / Z；两者都要管理员密码，Z 额外解开发驱动层开关。

    X 只读累计，可反复打；Z 关闭当日税控累计，打印前必须确认。
    """
    is_admin = actor.role in {"admin", "super_admin"} or "*" in (actor.permissions or [])
    # Z 不可逆（关当日累计），管理员本人也要再输一次密码。
    if payload.report_type == "Z":
        _check_pin_rate_limit(actor)
        approver = _admin_approver(session, payload.approval_pin)
        if not approver:
            _record_pin_failure(actor, session, "Z")
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "ADMIN_PIN_REQUIRED",
                    "message": "El reporte Z requiere contraseña de administrador.",
                },
            )
        _clear_pin_failures(actor)
    else:
        # X：管理员或有 fiscal:manage 的人直接打；其他角色要管理员密码。
        approver = None
        if is_admin or has_permission(actor, "fiscal:manage"):
            approver = actor.username
        else:
            _check_pin_rate_limit(actor)
            approver = _admin_approver(session, payload.approval_pin)
            if not approver:
                _record_pin_failure(actor, session, "X")
                raise HTTPException(
                    status_code=403,
                    detail={
                        "code": "ADMIN_PIN_REQUIRED",
                        "message": "El reporte X requiere contraseña de administrador.",
                    },
                )
            _clear_pin_failures(actor)

    terminal = _default_report_terminal(session, payload.terminal_id)
    if terminal.driver_key != "pp9":
        raise HTTPException(
            status_code=400,
            detail={
                "code": "REPORT_UNSUPPORTED",
                "message": "Este terminal no admite reportes X/Z desde el sistema.",
            },
        )

    try:
        driver = build_driver(terminal)
        try:
            if payload.report_type == "Z":
                if hasattr(driver, "allow_z"):
                    driver.allow_z = True
                result = driver.report_z()
            else:
                result = driver.report_x()
            wait = getattr(driver, "wait_until_ready", None)
            if callable(wait):
                wait(90 if payload.report_type == "Z" else 60)
        finally:
            driver.close()
    except FiscalDomainError:
        session.rollback()
        raise
    except FiscalDriverError as exc:
        session.rollback()
        raise HTTPException(
            status_code=502,
            detail={"code": exc.code, "message": exc.message},
        )

    # 打完回读一次机器审计内存：Z 之后这里就是新的 Z 号；读不到不影响报表已出。
    z_no = None
    last_invoice_no = None
    try:
        driver = build_driver(terminal)
        try:
            identity = driver.read_identity()
        finally:
            driver.close()
        if payload.report_type == "Z" and identity.z_count:
            z_no = f"{int(identity.z_count):07d}"
            terminal.last_z_no = z_no
            terminal.last_z_at = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
        last_invoice_no = identity.last_invoice_no or None
        if last_invoice_no:
            terminal.last_invoice_no = last_invoice_no
        session.add(terminal)
    except Exception:  # noqa: BLE001 - 回读失败不影响已出报表
        session.rollback()
        terminal = get_terminal(session, terminal.id)

    payload_json = json.dumps(
        {
            "report_type": payload.report_type,
            "terminal_code": terminal.code,
            "z_no": z_no,
            "last_invoice_no": last_invoice_no,
            "warnings": list(result.capability_warnings or ()),
        },
        ensure_ascii=False,
    )
    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            event_type=REPORT_EVENT_TYPES[payload.report_type],
            payload=payload_json,
            actor=actor.username,
        )
    )
    log_action(
        session,
        actor.username,
        actor.role,
        REPORT_EVENT_TYPES[payload.report_type],
        audit_detail(
            '{code} / {report_type} / aprobado por {approver}',
            code=terminal.code,
            report_type=payload.report_type,
            approver=approver,
        ),
    )
    session.commit()
    return {
        "status": "success",
        "terminal_id": terminal.id,
        "report_type": payload.report_type,
        "z_no": z_no,
        "last_invoice_no": last_invoice_no,
        "warnings": list(result.capability_warnings or ()),
        "approved_by": approver,
    }


@router.get("/api/fiscal/report-events")
def list_fiscal_report_events(
    terminal_id: Optional[int] = Query(default=None),
    report_type: Optional[Literal["X", "Z"]] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """X / Z 打印流水：谁、什么时候、在哪个终端打的。"""
    types = (
        [REPORT_EVENT_TYPES[report_type]]
        if report_type
        else list(REPORT_EVENT_TYPES.values())
    )
    stmt = select(FiscalEvent).where(FiscalEvent.event_type.in_(types))
    if terminal_id:
        stmt = stmt.where(FiscalEvent.terminal_id == terminal_id)
    events = session.exec(
        stmt.order_by(FiscalEvent.created_at.desc(), FiscalEvent.id.desc()).limit(limit)
    ).all()

    terminals = {
        terminal.id: terminal
        for terminal in session.exec(select(FiscalTerminal)).all()
    }
    rows = []
    for event in events:
        try:
            data = json.loads(event.payload or "{}")
        except (TypeError, ValueError):
            data = {}
        terminal = terminals.get(event.terminal_id)
        rows.append(
            {
                "id": event.id,
                "report_type": data.get("report_type")
                or ("Z" if event.event_type == REPORT_EVENT_TYPES["Z"] else "X"),
                "terminal_id": event.terminal_id,
                "terminal_code": data.get("terminal_code") or (terminal.code if terminal else None),
                "z_no": data.get("z_no"),
                "last_invoice_no": data.get("last_invoice_no"),
                "printed_at": event.created_at.isoformat() if event.created_at else None,
                "printed_by": event.actor,
            }
        )
    return {"status": "success", "events": rows}
