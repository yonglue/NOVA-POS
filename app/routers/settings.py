"""系统设置：公司抬头配置 / 数据库压缩 / 汇率配置。"""
import math
import os
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Request, UploadFile
from app.i18n import t
from pydantic import BaseModel
from sqlmodel import Session, text, select

from app.database import get_session, engine
from app.auth_database import get_auth_session
from app.deps import Actor, get_current_actor, RequirePermission, has_permission
from app.services.audit import audit_detail, diff_fields, log_action, request_client_ip
from app.services.config_service import (
    get_system_settings,
    normalize_cash_control_mode,
)
from app.services.bcv import fetch_official_rate
from app.services import fx
from app.config import IGTF_RATE, UPLOAD_DIR
from app.models import SystemSettings, DailyExchangeRate

router = APIRouter(tags=["系统设置"])

class SystemSettingsPayload(BaseModel):
    company_name: str
    rif: str
    address: str
    phone: str
    issuer_phone: Optional[str] = ""
    email: Optional[str] = ""
    logo_url: Optional[str] = None
    # 安全阈值允许前端按需保存；不传则保留数据库原值。
    # 退款不再按金额/比例配置，统一走管理员密码红线。
    purchase_price_alert_pct: Optional[float] = None
    purchase_price_admin_pct: Optional[float] = None
    fiscal_mode_enabled: Optional[bool] = None
    cash_control_mode: Optional[str] = None
    client_credit_control_enabled: Optional[bool] = None

class BcvRatePayload(BaseModel):
    rate: float


@router.get("/api/settings")
def get_settings(
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor)
):
    """获取当前系统抬头配置。"""
    settings = get_system_settings(session)
    # 返回字典格式兼容前端
    return {
        "company_name": settings.company_name,
        "rif": settings.rif,
        "address": settings.address,
        "phone": settings.phone,
        "issuer_phone": settings.issuer_phone,
        "email": settings.email,
        "logo_url": settings.logo_url or "",
        "bcv_rate": settings.bcv_rate,
        "purchase_price_alert_pct": settings.purchase_price_alert_pct,
        "purchase_price_admin_pct": settings.purchase_price_admin_pct,
        "fiscal_mode_enabled": bool(settings.fiscal_mode_enabled),
        "cash_control_mode": getattr(settings, "cash_control_mode", None) or "strict",
        "client_credit_control_enabled": (
            True
            if getattr(settings, "client_credit_control_enabled", True) is None
            else bool(getattr(settings, "client_credit_control_enabled", True))
        ),
        "igtf_rate": IGTF_RATE,
    }

@router.post("/api/settings")
def update_settings(
    payload: SystemSettingsPayload,
    request: Request,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage"))
):
    """更新系统抬头配置。"""
    settings = get_system_settings(session)

    # 在改动前抓取所有可编辑字段，提交时与改动后逐项 diff；这样 RIF、税控开关、
    # 采购价预警阈值等任何一项发生变化都能在审计里看到 before/after。
    def _settings_snapshot() -> dict:
        return {
            "company_name": settings.company_name or "",
            "rif": settings.rif or "",
            "address": settings.address or "",
            "phone": settings.phone or "",
            "issuer_phone": settings.issuer_phone or "",
            "email": settings.email or "",
            "logo_url": settings.logo_url or "",
            "purchase_price_alert_pct": settings.purchase_price_alert_pct,
            "purchase_price_admin_pct": settings.purchase_price_admin_pct,
            "fiscal_mode_enabled": bool(settings.fiscal_mode_enabled),
            "cash_control_mode": normalize_cash_control_mode(
                getattr(settings, "cash_control_mode", "strict")
            ),
            "client_credit_control_enabled": (
                True
                if getattr(settings, "client_credit_control_enabled", True) is None
                else bool(getattr(settings, "client_credit_control_enabled", True))
            ),
        }

    before_settings = _settings_snapshot()

    settings.company_name = payload.company_name
    settings.rif = payload.rif
    settings.address = payload.address
    settings.phone = payload.phone
    settings.issuer_phone = payload.issuer_phone or ""
    settings.email = payload.email
    if payload.logo_url is not None:
        logo_url = payload.logo_url.strip()
        if logo_url and not _is_safe_upload_path(logo_url):
            raise HTTPException(status_code=400, detail="Ruta de logo inválida")
        settings.logo_url = logo_url
    if payload.purchase_price_alert_pct is not None:
        alert_pct = float(payload.purchase_price_alert_pct)
        if not math.isfinite(alert_pct) or not (0.0 <= alert_pct <= 1000.0):
            raise HTTPException(status_code=400, detail="Porcentaje de alerta de precio inválido (0-1000).")
        settings.purchase_price_alert_pct = alert_pct
    if payload.purchase_price_admin_pct is not None:
        admin_pct = float(payload.purchase_price_admin_pct)
        if not math.isfinite(admin_pct) or not (0.0 <= admin_pct <= 1000.0):
            raise HTTPException(status_code=400, detail="Porcentaje de autorización de precio inválido (0-1000).")
        settings.purchase_price_admin_pct = admin_pct
    if payload.fiscal_mode_enabled is not None:
        # 税控模式属于独立的高危配置，不能只靠 settings:manage 顺带拿到。
        # 店长保留该能力，但必须显式拥有 fiscal:manage。
        if not has_permission(actor, "fiscal:manage"):
            raise HTTPException(
                status_code=403,
                detail="Se requiere permiso fiscal:manage para cambiar el modo fiscal.",
            )
        settings.fiscal_mode_enabled = bool(payload.fiscal_mode_enabled)
    cash_mode_change = None
    if payload.cash_control_mode is not None:
        mode = (payload.cash_control_mode or "").strip().lower()
        if mode not in ("simple", "strict"):
            raise HTTPException(
                status_code=400,
                detail="Modo de control de caja inválido: use simple o strict.",
            )
        previous_mode = normalize_cash_control_mode(
            getattr(settings, "cash_control_mode", "strict")
        )
        if mode != previous_mode:
            cash_mode_change = (previous_mode, mode)
        settings.cash_control_mode = mode
    credit_control_change = None
    if payload.client_credit_control_enabled is not None:
        new_enabled = bool(payload.client_credit_control_enabled)
        prev_val = getattr(settings, "client_credit_control_enabled", True)
        previous_enabled = True if prev_val is None else bool(prev_val)
        if new_enabled != previous_enabled:
            credit_control_change = (previous_enabled, new_enabled)
        settings.client_credit_control_enabled = new_enabled
    session.add(settings)

    after_settings = _settings_snapshot()
    changed_before, changed_after = diff_fields(before_settings, after_settings)
    detail_template = "Actualizar configuración de empresa: {company_name}"
    detail_params = {"company_name": settings.company_name}
    if cash_mode_change:
        detail_template += "; modo de control de caja: {previous_mode} -> {mode}"
        detail_params.update(previous_mode=cash_mode_change[0], mode=cash_mode_change[1])
    if credit_control_change:
        detail_template += "; control de crédito de clientes: {previous_enabled} -> {new_enabled}"
        detail_params.update(
            previous_enabled=credit_control_change[0],
            new_enabled=credit_control_change[1],
        )
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_SETTINGS",
        details=audit_detail(detail_template, **detail_params),
        before=changed_before,
        after=changed_after,
        ip_address=request_client_ip(request),
    )
    session.commit()
    return {"status": "success", "message": "Configuración de la empresa guardada"}

LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
LOGO_MAX_BYTES = 2 * 1024 * 1024


def _is_safe_upload_path(raw: str) -> bool:
    """仅允许 /uploads/<单层文件名>，拒绝路径穿越与控制字符。"""
    if not raw.startswith("/uploads/"):
        return False
    name = raw[len("/uploads/"):]
    if not name or "/" in name or "\\" in name or ".." in name:
        return False
    return all(ch.isprintable() for ch in name)


def _remove_logo_file(path: str) -> None:
    if not path or not path.startswith("/uploads/"):
        return
    file_path = os.path.join(UPLOAD_DIR, os.path.basename(path))
    try:
        if os.path.isfile(file_path):
            os.remove(file_path)
    except OSError:
        pass


def _matches_logo_magic(ext: str, header: bytes) -> bool:
    if ext == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return header.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    return False


@router.post("/api/settings/logo")
def upload_logo(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """上传店铺 logo。只接受 2MB 内的 PNG/JPG/WebP，文件名由服务端生成。"""
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in LOGO_EXTENSIONS:
        raise HTTPException(status_code=400, detail="El logo debe ser PNG, JPG o WebP")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    stored_name = f"logo_{uuid4().hex}{ext}"
    file_path = os.path.join(UPLOAD_DIR, stored_name)
    size = 0
    header = b""
    try:
        with open(file_path, "wb") as buffer:
            while chunk := file.file.read(512 * 1024):
                if len(header) < 16:
                    header += chunk[: 16 - len(header)]
                size += len(chunk)
                if size > LOGO_MAX_BYTES:
                    raise HTTPException(status_code=400, detail="El logo supera 2MB")
                buffer.write(chunk)
        if not _matches_logo_magic(ext, header):
            raise HTTPException(status_code=400, detail="El logo debe ser una imagen PNG, JPG o WebP válida")
    except Exception:
        if os.path.isfile(file_path):
            os.remove(file_path)
        raise

    settings = get_system_settings(session)
    previous = settings.logo_url or ""
    settings.logo_url = f"/uploads/{stored_name}"
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_SETTINGS",
        details=audit_detail('Actualizar logo de la tienda'),
    )
    session.add(settings)
    session.commit()
    _remove_logo_file(previous)
    return {"status": "success", "logo_url": settings.logo_url}


@router.delete("/api/settings/logo")
def delete_logo(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    settings = get_system_settings(session)
    previous = settings.logo_url or ""
    settings.logo_url = ""
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_SETTINGS",
        details=audit_detail('Eliminar logo de la tienda'),
    )
    session.add(settings)
    session.commit()
    _remove_logo_file(previous)
    return {"status": "success", "logo_url": ""}


BCV_KIND = "bcv"


def _upsert_daily_bcv(
    session: Session,
    rate: float,
    source: str,
    operator: str,
    overwrite: bool = True,
    day: str | None = None,
) -> None:
    """在设置请求的同一事务里写当日锁定行；设置与汇率同生共死。

    overwrite=False 时只在当天还没有值的时候落库（切回自动不覆盖已锁定值）。
    """
    day = day or fx.now_ve().strftime("%Y-%m-%d")
    row = session.exec(
        select(DailyExchangeRate).where(
            DailyExchangeRate.kind == BCV_KIND,
            DailyExchangeRate.rate_date == day,
        )
    ).first()
    if row is None:
        row = DailyExchangeRate(
            rate_date=day,
            kind=BCV_KIND,
            rate=round(float(rate), 4),
            source=source,
            operator=operator,
        )
    elif not overwrite:
        return
    else:
        row.rate = round(float(rate), 4)
        row.source = source
        row.operator = operator
        row.updated_at = fx.now_ve()
    session.add(row)


def _rate_payload(snapshot: fx.RateSnapshot) -> dict:
    return {
        "rate": float(snapshot.rate),
        "source": snapshot.source,
        "updated_at": snapshot.updated_at.isoformat() if snapshot.updated_at else None,
        "stale": bool(snapshot.stale),
        "locked": bool(snapshot.locked),
        "lock_date": snapshot.lock_date,
        "reference_rate": float(snapshot.reference_rate) if snapshot.reference_rate else None,
        "reference_at": snapshot.reference_at.isoformat() if snapshot.reference_at else None,
        "reference_effective_date": snapshot.reference_effective_date,
    }


@router.get("/api/settings/bcv-rate")
def get_bcv_rate(
    force_refresh: bool = Query(False),
    authorization: str = Header(default=""),
    session: Session = Depends(get_session),
    auth_session: Session = Depends(get_auth_session),
):
    # 未登录仅允许读取当前锁定汇率/缓存；force_refresh 会触发上游抓取，须校验登录态。
    if force_refresh:
        get_current_actor(
            authorization=authorization,
            session=session,
            auth_session=auth_session,
        )
    # 这里返回的是服务端实际用于计价的权威快照，而不是数据库裸值。
    # 传入 session 才能读取/建立当日的锁定行。
    # force_refresh 只刷新参考值，不覆盖当日锁定汇率。
    snapshot = fx.get_effective_rate(force_refresh=force_refresh, session=session)
    return _rate_payload(snapshot)


@router.get("/api/settings/bcv-rate/history")
def get_bcv_rate_history(
    days: int = Query(30, ge=1, le=365),
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """按日汇率历史：业务日、锁定值、来源（official/manual）、填写人、时间。"""
    rows = session.exec(
        select(DailyExchangeRate)
        .where(DailyExchangeRate.kind == BCV_KIND)
        .order_by(DailyExchangeRate.rate_date.desc())
        .limit(days)
    ).all()
    return {
        "items": [
            {
                "date": row.rate_date,
                "rate": float(row.rate),
                "source": row.source or "official",
                "operator": row.operator or "",
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            }
            for row in rows
        ]
    }


@router.post("/api/settings/bcv-rate")
def update_bcv_rate(
    payload: BcvRatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:rate_manage"))
):
    if not (0 < payload.rate <= 1_000_000_000):
        raise HTTPException(status_code=400, detail="La tasa indicada es inválida.")
    settings = get_system_settings(session)
    settings.bcv_rate = round(payload.rate, 4)
    settings.bcv_rate_mode = "manual"
    settings.bcv_rate_source = "manual_override"
    settings.bcv_rate_updated_at = fx.now_ve()
    session.add(settings)
    # 手工改价是显式管理员动作：覆盖今天的锁定值，并留下是谁填的。
    _upsert_daily_bcv(session, settings.bcv_rate, "manual", actor.username)
    log_action(session=session, username=actor.username, role=actor.role, action="UPDATE_BCV",
               details=audit_detail('Actualización manual de tasa: {bcv_rate}', bcv_rate=settings.bcv_rate))
    session.commit()
    # 汇率立即生效，不能等 fx 的 5 分钟 TTL
    fx.invalidate_rate_cache()

    return {
        "status": "success",
        "rate": settings.bcv_rate,
        "source": "manual_override",
        "updated_at": settings.bcv_rate_updated_at.isoformat() if settings.bcv_rate_updated_at else None,
        "stale": False,
    }


@router.post("/api/settings/bcv-rate/auto")
def use_auto_bcv_rate(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:rate_manage"))
):
    """从应急手工汇率切回官方自动模式，并立即抓一次写为今日锁定值。"""
    settings = get_system_settings(session)
    settings.bcv_rate_mode = "auto"
    settings.bcv_rate_source = "auto"
    settings.bcv_rate_updated_at = None
    session.add(settings)

    # 切回自动是显式动作：用最新官方值覆盖今天的锁定行；抓不到就保留原行。
    official = fetch_official_rate()
    if official is not None and float(official) > 0:
        # 按 BCV 生效日落库：工作日 16:00 后 / 周末属于下一工作日，不能写进今天。
        _upsert_daily_bcv(
            session,
            official,
            "official",
            actor.username,
            overwrite=False,
            day=fx.official_effective_day(),
        )
    log_action(session=session, username=actor.username, role=actor.role, action="UPDATE_BCV",
               details=audit_detail('Modo de tasa cambiado a automático (BCV oficial)'))
    session.commit()
    fx.invalidate_rate_cache()

    snapshot = fx.get_effective_rate(force_refresh=True, session=session)
    return _rate_payload(snapshot)


@router.post("/api/settings/cleanup")
def cleanup_database(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("db:maintenance"))
):
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(text("VACUUM;"))
        log_action(session=session, username=actor.username, role=actor.role, action="DB_CLEANUP",
                   details=audit_detail('Ejecutando VACUUM (compactación, sin borrar datos de negocio)'))
        session.commit()
        return {
            "status": "success",
            "message": "Compactación completada. No se eliminaron ventas, clientes ni inventario.",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=t("SETTINGS_CLEANUP_FAILED", error=str(e)))
