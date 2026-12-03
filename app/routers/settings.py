"""系统设置：公司抬头配置 / 数据清理与一键归档 / 汇率配置。"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from app.i18n import t
from pydantic import BaseModel
from sqlmodel import Session, text, select

from app.database import get_session, engine
from app.deps import Actor, get_current_actor, RequirePermission, has_permission
from app.services.audit import log_action
from app.services.config_service import get_system_settings
from app.services.receivables import business_today
from app.services import fx
from app.config import IGTF_RATE
from app.models import SystemSettings, DailyExchangeRate

router = APIRouter(tags=["系统设置"])

class SystemSettingsPayload(BaseModel):
    company_name: str
    rif: str
    address: str
    phone: str
    issuer_phone: Optional[str] = ""
    email: Optional[str] = ""
    # 安全阈值允许前端按需保存；不传则保留数据库原值。
    refund_approval_amount_usd: Optional[float] = None
    refund_approval_ratio_pct: Optional[float] = None
    purchase_price_alert_pct: Optional[float] = None
    purchase_price_admin_pct: Optional[float] = None
    fiscal_mode_enabled: Optional[bool] = None

class BcvRatePayload(BaseModel):
    rate: float


class ParaleloRatePayload(BaseModel):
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
        "bcv_rate": settings.bcv_rate,
        "refund_approval_amount_usd": settings.refund_approval_amount_usd,
        "refund_approval_ratio_pct": settings.refund_approval_ratio_pct,
        "purchase_price_alert_pct": settings.purchase_price_alert_pct,
        "purchase_price_admin_pct": settings.purchase_price_admin_pct,
        "fiscal_mode_enabled": bool(settings.fiscal_mode_enabled),
        "igtf_rate": IGTF_RATE,
    }

@router.post("/api/settings")
def update_settings(
    payload: SystemSettingsPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage"))
):
    """更新系统抬头配置。"""
    settings = get_system_settings(session)
    settings.company_name = payload.company_name
    settings.rif = payload.rif
    settings.address = payload.address
    settings.phone = payload.phone
    settings.issuer_phone = payload.issuer_phone or ""
    settings.email = payload.email
    if payload.refund_approval_amount_usd is not None:
        settings.refund_approval_amount_usd = max(0.0, float(payload.refund_approval_amount_usd))
    if payload.refund_approval_ratio_pct is not None:
        settings.refund_approval_ratio_pct = max(0.0, min(100.0, float(payload.refund_approval_ratio_pct)))
    if payload.purchase_price_alert_pct is not None:
        settings.purchase_price_alert_pct = max(0.0, min(1000.0, float(payload.purchase_price_alert_pct)))
    if payload.purchase_price_admin_pct is not None:
        settings.purchase_price_admin_pct = max(0.0, min(1000.0, float(payload.purchase_price_admin_pct)))
    if payload.fiscal_mode_enabled is not None:
        # 税控模式属于独立的高危配置，不能只靠 settings:manage 顺带拿到。
        # 店长保留该能力，但必须显式拥有 fiscal:manage。
        if not has_permission(actor, "fiscal:manage"):
            raise HTTPException(
                status_code=403,
                detail="Se requiere permiso fiscal:manage para cambiar el modo fiscal.",
            )
        settings.fiscal_mode_enabled = bool(payload.fiscal_mode_enabled)
    session.add(settings)

    log_action(session=session, username=actor.username, role=actor.role, action="UPDATE_SETTINGS",
               details=f"Actualizar configuración de empresa: {settings.company_name}")
    session.commit()
    return {"status": "success", "message": "Configuración de la empresa guardada"}

@router.get("/api/settings/bcv-rate")
def get_bcv_rate(session: Session = Depends(get_session)):
    # 这里返回的是服务端实际用于计价的权威快照，而不是数据库裸值。
    snapshot = fx.get_effective_rate()
    return {
        "rate": float(snapshot.rate),
        "source": snapshot.source,
        "updated_at": snapshot.updated_at.isoformat() if snapshot.updated_at else None,
        "stale": bool(snapshot.stale),
    }

@router.post("/api/settings/bcv-rate")
def update_bcv_rate(
    payload: BcvRatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:rate_manage"))
):
    settings = get_system_settings(session)
    settings.bcv_rate = round(payload.rate, 4)
    settings.bcv_rate_mode = "manual"
    settings.bcv_rate_source = "manual_override"
    settings.bcv_rate_updated_at = fx.now_ve()
    session.add(settings)
    log_action(session=session, username=actor.username, role=actor.role, action="UPDATE_BCV",
               details=f"Actualización manual de tasa: {settings.bcv_rate}")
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
    """从应急手工汇率切回官方自动模式，并立即抓一次。"""
    settings = get_system_settings(session)
    settings.bcv_rate_mode = "auto"
    settings.bcv_rate_source = "auto"
    settings.bcv_rate_updated_at = None
    session.add(settings)
    log_action(session=session, username=actor.username, role=actor.role, action="UPDATE_BCV",
               details="Modo de tasa cambiado a automático (BCV oficial)")
    session.commit()
    fx.invalidate_rate_cache()

    snapshot = fx.get_effective_rate(force_refresh=True)
    return {
        "status": "success",
        "rate": float(snapshot.rate),
        "source": snapshot.source,
        "updated_at": snapshot.updated_at.isoformat() if snapshot.updated_at else None,
        "stale": bool(snapshot.stale),
    }

PARALELO_KIND = "paralelo"


def _paralelo_for_today(session: Session):
    return session.exec(
        select(DailyExchangeRate).where(
            DailyExchangeRate.kind == PARALELO_KIND,
            DailyExchangeRate.rate_date == business_today().strftime("%Y-%m-%d"),
        )
    ).first()


@router.get("/api/settings/paralelo-rate")
def get_paralelo_rate(
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """今日 paralelo（黑市）价，供收款面板做快捷值。

    今天没填就返回最近一条并标 is_today=False，前端据此置灰，避免拿旧价收今天的钱。
    """
    today = business_today().strftime("%Y-%m-%d")
    row = _paralelo_for_today(session)
    latest = row or session.exec(
        select(DailyExchangeRate)
        .where(DailyExchangeRate.kind == PARALELO_KIND)
        .order_by(DailyExchangeRate.rate_date.desc())
    ).first()
    return {
        "rate": float(latest.rate) if latest else 0.0,
        "date": latest.rate_date if latest else None,
        "operator": latest.operator if latest else "",
        "is_today": bool(row),
        "today": today,
    }


@router.post("/api/settings/paralelo-rate")
def update_paralelo_rate(
    payload: ParaleloRatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:rate_manage")),
):
    """录入今日 paralelo 价：一天一条，留下填写人。"""
    if not (0 < payload.rate <= 1_000_000_000):
        raise HTTPException(status_code=400, detail="La tasa indicada es inválida.")
    today = business_today().strftime("%Y-%m-%d")
    row = _paralelo_for_today(session)
    if row is None:
        row = DailyExchangeRate(
            rate_date=today,
            kind=PARALELO_KIND,
            rate=round(payload.rate, 4),
            operator=actor.username,
        )
    else:
        row.rate = round(payload.rate, 4)
        row.operator = actor.username
        row.updated_at = fx.now_ve()
    session.add(row)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_PARALELO",
        details=f"Tasa paralelo {today}: {row.rate}",
    )
    session.commit()
    return {
        "status": "success",
        "rate": row.rate,
        "date": today,
        "operator": row.operator,
        "is_today": True,
    }


@router.post("/api/settings/cleanup")
def cleanup_database(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("db:maintenance"))
):
    try:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.execute(text("VACUUM;"))
        log_action(session=session, username=actor.username, role=actor.role, action="DB_CLEANUP",
                   details="Ejecutando VACUUM y limpieza de fragmentación")
        session.commit()
        return {"status": "success", "message": "Limpieza de base de datos exitosa"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=t("SETTINGS_CLEANUP_FAILED", error=str(e)))
