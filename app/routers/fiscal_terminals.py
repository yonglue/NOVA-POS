"""税控终端与代理：终端配置、绑定、串口探测与代理配对。"""

from __future__ import annotations

import hmac
import ipaddress
import os
from typing import Literal, Optional
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from datetime import datetime

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.fiscal.drivers.base import FiscalDriverError
from app.fiscal.drivers.factory import build_driver
from app.fiscal.models import FiscalAgent, FiscalTerminal
from app.fiscal.service import (
    FiscalDomainError,
    _record_sequence_gap,
    bind_workstation,
    get_binding,
    get_terminal,
    resolve_workstation_terminal,
    set_default_terminal,
    terminal_config,
    unbind_workstation,
    upsert_terminal,
)
from app.services.audit import audit_detail, log_action, request_client_ip
from app.services.ratelimit import SlidingWindowLimiter
from app.utils.timezone import VENEZUELA_TZ
import json
from app.terminal import current_terminal_id, current_terminal_label


router = APIRouter(tags=["税控"])


class FiscalProbePayload(BaseModel):
    port: str = Field(min_length=1, max_length=200)
    driver_key: Literal["hka80", "pp9"] = "hka80"
    mode: Optional[Literal["training", "fiscal"]] = None
    cashier_secret: Optional[str] = Field(default=None, max_length=20)
    fiscal_serial: Optional[str] = Field(default=None, max_length=80)


class FiscalTerminalPayload(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    store_id: Optional[int] = Field(default=None, ge=1)
    driver_key: Literal["hka80", "pp9", "rigazsa_serial", "rigazsa_dll", "agent"]
    port: Optional[str] = Field(default=None, max_length=200)
    fiscal_serial: Optional[str] = Field(default=None, max_length=80)
    cashier_secret: Optional[str] = Field(default=None, max_length=20)
    payment_methods: Optional[dict[str, str]] = None
    allow_z: bool = False
    mode: Optional[Literal["training", "fiscal"]] = None
    is_default: bool = True
    enabled: bool = True
    # driver_key="agent" 用：收银机上代理的地址、配对密钥、被代理的机型。
    # agent_key 只写入、不回读；留空表示沿用已存的值。
    agent_url: Optional[str] = Field(default=None, max_length=200)
    agent_key: Optional[str] = Field(default=None, max_length=200)
    upstream_driver_key: Optional[Literal["hka80", "pp9", "rigazsa_serial", "rigazsa_dll"]] = None


class FiscalAgentTestPayload(BaseModel):
    """保存前试连一台还没落库的 Agent。"""

    base_url: str = Field(min_length=1, max_length=200)
    agent_key: Optional[str] = Field(default=None, max_length=200)
    # 编辑已有终端时前端拿不到明文 key：给 code，后端用已存的 key 去试。
    terminal_code: Optional[str] = Field(default=None, max_length=40)


class FiscalBindingPayload(BaseModel):
    """工位绑定：哪个机器码用哪台税控机。

    priority 1 = 主机、2 = 备机；同一格位重复提交就是换机器。
    """

    terminal_id: str = Field(min_length=1, max_length=64)
    fiscal_terminal_id: int = Field(ge=1)
    label: Optional[str] = Field(default=None, max_length=100)
    priority: int = Field(default=1, ge=1, le=2)


class FiscalAgentRegisterPayload(BaseModel):
    """Agent 心跳/注册：只带自己的身份，不做业务写入。"""

    terminal_id: str = Field(min_length=1, max_length=64)
    name: Optional[str] = Field(default=None, max_length=120)
    base_url: Optional[str] = Field(default=None, max_length=200)
    version: Optional[str] = Field(default=None, max_length=40)
    upstream_driver_key: Optional[str] = Field(default=None, max_length=40)
    printer_serial: Optional[str] = Field(default=None, max_length=80)
    serial_ports: Optional[list[str]] = None


class FiscalAgentKeyPayload(BaseModel):
    fiscal_terminal_id: int = Field(ge=1)


@router.get("/api/fiscal/terminals")
def get_fiscal_terminals(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    terminals = list(
        session.exec(select(FiscalTerminal).order_by(FiscalTerminal.id.asc())).all()
    )
    return {
        "items": [
            {
                "id": t.id,
                "code": t.code,
                "name": t.name,
                "store_id": t.store_id,
                "driver_key": t.driver_key,
                "brand": t.brand,
                "model": t.model,
                "fiscal_serial": t.fiscal_serial,
                "connection_type": t.connection_type,
                "status": t.status,
                "enabled": t.enabled,
                "is_default": t.is_default,
                "last_invoice_no": t.last_invoice_no,
                "last_status_at": t.last_status_at.strftime("%Y-%m-%d %H:%M:%S")
                if t.last_status_at
                else "",
                "port": terminal_config(t).get("port", ""),
                "agent_url": terminal_config(t).get("agent_url", ""),
                "upstream_driver_key": terminal_config(t).get("upstream_driver_key", ""),
                "payment_methods": terminal_config(t).get("payment_methods", {}),
                "payment_method_names": terminal_config(t).get("payment_method_names", {}),
                "allow_z": bool(terminal_config(t).get("allow_z", False)),
                "mode": terminal_config(t).get("mode", "training"),
                "capabilities": json.loads(t.capabilities or "{}"),
            }
            for t in terminals
        ],
        "total": len(terminals),
    }


@router.get("/api/fiscal/bindings")
def get_fiscal_bindings(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """工位绑定一览；顺带告诉前端"我这台现在绑的是谁"。"""
    from app.fiscal.service import list_bindings

    wifi = current_terminal_id()
    mine = None
    try:
        terminal = resolve_workstation_terminal(session)
        mine = {
            "terminal_id": wifi,
            "label": current_terminal_label(),
            "fiscal_terminal_id": terminal.id,
            "fiscal_terminal_code": terminal.code,
            "fiscal_terminal_name": terminal.name,
            "fiscal_terminal_status": terminal.status,
            "bound": get_binding(session, wifi) is not None,
        }
    except FiscalDomainError as exc:
        mine = {"terminal_id": wifi, "label": current_terminal_label(), "bound": True, "error": exc.code}

    items = list_bindings(session)
    return {"items": items, "total": len(items), "workstation": mine}


@router.post("/api/fiscal/bindings")
def save_fiscal_binding(
    payload: FiscalBindingPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """绑定或换绑；同一工位重复提交就是换机器，不会堆出第二行。"""
    try:
        row = bind_workstation(
            session,
            workstation_id=payload.terminal_id,
            fiscal_terminal_id=payload.fiscal_terminal_id,
            label=payload.label or "",
            actor=actor.username,
            priority=payload.priority,
        )
        terminal = get_terminal(session, row.fiscal_terminal_id)
        log_action(
            session,
            username=actor.username,
            role=actor.role,
            action="BIND_FISCAL_TERMINAL",
            details=audit_detail('Caja {terminal_id} → {code}', terminal_id=row.terminal_id, code=terminal.code),
        )
        session.commit()
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})

    return {
        "status": "ok",
        "binding": {
            "terminal_id": row.terminal_id,
            "priority": row.priority,
            "label": row.label,
            "fiscal_terminal_id": row.fiscal_terminal_id,
            "fiscal_terminal_code": terminal.code,
        },
    }


@router.delete("/api/fiscal/bindings/{terminal_id}")
def delete_fiscal_binding(
    terminal_id: str,
    priority: Optional[int] = Query(default=None, ge=1, le=2),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """解绑：带 priority 只解那一格，不带就解掉整个工位（主+备）。"""
    if not unbind_workstation(session, terminal_id, priority=priority):
        raise HTTPException(
            status_code=404,
            detail={"code": "BINDING_NOT_FOUND", "message": "Esa caja no tiene vínculo configurado."},
        )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="UNBIND_FISCAL_TERMINAL",
        details=audit_detail('Caja {terminal_id} desvinculada', terminal_id=terminal_id),
    )
    session.commit()
    return {"status": "ok"}


@router.get("/api/fiscal/my-terminal")
def get_my_fiscal_terminal(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """POS 顶部显示用：当前这台收银机到底在打哪台税控机。"""
    wifi = current_terminal_id()
    binding = get_binding(session, wifi)
    try:
        terminal = resolve_workstation_terminal(session)
    except FiscalDomainError as exc:
        return {
            "terminal_id": wifi,
            "label": current_terminal_label(),
            "bound": binding is not None,
            "error": exc.code,
            "message": exc.message,
        }
    return {
        "terminal_id": wifi,
        "label": current_terminal_label(),
        "bound": binding is not None,
        "fiscal_terminal_id": terminal.id,
        "code": terminal.code,
        "name": terminal.name,
        "driver_key": terminal.driver_key,
        "status": terminal.status,
        "mode": terminal_config(terminal).get("mode", "training"),
    }


AGENT_STALE_SECONDS = 45
AGENT_OFFLINE_SECONDS = 120

# 失败注册限流：按 (IP, terminal_id) 计数，避免无鉴权接口被爆破 agent_key。
fiscal_agent_register_limiter = SlidingWindowLimiter(
    max_attempts=5, window_seconds=60, lockout_seconds=300
)
# 可选的额外主机名白名单（逗号分隔）；默认只允许 localhost 和局域网 IP 字面量。
_AGENT_ALLOWED_HOSTS = {
    h.strip().lower()
    for h in os.getenv("TK_FISCAL_AGENT_ALLOWED_HOSTS", "").split(",")
    if h.strip()
}


def _is_lan_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return bool(
        (ip.is_loopback or ip.is_private)
        and not (ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved)
    )


def _normalize_agent_base_url(raw: str) -> str:
    """校验并规范化 Agent 地址：仅 http/https、仅本机/局域网/白名单主机。"""
    value = (raw or "").strip()
    if not value or any(ord(ch) < 0x20 for ch in value):
        raise ValueError("invalid agent url")
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise ValueError("invalid agent url") from exc
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ValueError("invalid agent url")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("credentials not allowed")
    if parsed.query or parsed.fragment:
        raise ValueError("query or fragment not allowed")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("missing host")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("invalid port") from exc
    if port is not None and not (1 <= port <= 65535):
        raise ValueError("invalid port")

    if host == "localhost":
        pass
    else:
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            if host not in _AGENT_ALLOWED_HOSTS:
                raise ValueError("host not allowed")
        else:
            if not _is_lan_ip(ip):
                raise ValueError("host not allowed")

    path = (parsed.path or "").rstrip("/")
    return f"{scheme}://{parsed.netloc}{path}"


def _agent_origin(url: str) -> Optional[tuple[str, str, int]]:
    try:
        parsed = urlsplit((url or "").strip())
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").strip().lower()
        port = parsed.port or (443 if scheme == "https" else 80)
        if scheme not in ("http", "https") or not host:
            return None
        return scheme, host, int(port)
    except ValueError:
        return None


def _same_agent_origin(left: str, right: str) -> bool:
    a, b = _agent_origin(left), _agent_origin(right)
    return bool(a and b and a == b)


def _agent_status(last_seen: Optional[datetime]) -> str:
    if last_seen is None:
        return "NEVER_SEEN"
    age = (datetime.now(VENEZUELA_TZ).replace(tzinfo=None) - last_seen).total_seconds()
    if age <= AGENT_STALE_SECONDS:
        return "ONLINE"
    if age <= AGENT_OFFLINE_SECONDS:
        return "STALE"
    return "OFFLINE"


def _serialize_agent(agent: FiscalAgent) -> dict:
    return {
        "terminal_id": agent.terminal_id,
        "name": agent.name,
        "base_url": agent.base_url,
        "version": agent.version,
        "upstream_driver_key": agent.upstream_driver_key,
        "printer_serial": agent.printer_serial,
        "serial_ports": json.loads(agent.serial_ports) if agent.serial_ports else [],
        "status": _agent_status(agent.last_seen),
        "last_seen": agent.last_seen.isoformat() if agent.last_seen else None,
        "last_error": agent.last_error,
    }


@router.post("/api/fiscal/agents/register")
def register_fiscal_agent(
    payload: FiscalAgentRegisterPayload,
    request: Request,
    session: Session = Depends(get_session),
):
    """Agent 启动/心跳上报。不走用户鉴权：Agent 没有登录态。

    认证靠 terminal.connection_config.agent_key 与请求头 Bearer 比对；
    对不上就 401，避免同网段任何人拿地址就能顶替一台 Agent。
    """
    wifi = (payload.terminal_id or "").strip()
    client_ip = request_client_ip(request) or "unknown"
    rate_key = f"{client_ip}|{wifi.lower()}"
    wait = fiscal_agent_register_limiter.retry_after(rate_key)
    if wait > 0:
        raise HTTPException(
            status_code=429,
            detail=f"Demasiados intentos fallidos de registro. Espere {wait}s.",
            headers={"Retry-After": str(wait)},
        )
    try:
        terminal = resolve_workstation_terminal(session, workstation_id=wifi)
    except FiscalDomainError as exc:
        fiscal_agent_register_limiter.record_failure(rate_key)
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    expected = str(terminal_config(terminal).get("agent_key") or "").strip()
    supplied = (request.headers.get("authorization") or "").removeprefix("Bearer ").strip()
    if not expected:
        fiscal_agent_register_limiter.record_failure(rate_key)
        raise HTTPException(
            status_code=401,
            detail={
                "code": "AGENT_KEY_NOT_CONFIGURED",
                "message": "El terminal no tiene agent_key configurada.",
            },
        )
    if not supplied or not hmac.compare_digest(supplied, expected):
        fiscal_agent_register_limiter.record_failure(rate_key)
        raise HTTPException(
            status_code=401,
            detail={"code": "AGENT_UNAUTHORIZED", "message": "Clave del agente inválida."},
        )
    fiscal_agent_register_limiter.reset(rate_key)

    reported_base_url = agent_base_url = None
    if payload.base_url:
        try:
            reported_base_url = _normalize_agent_base_url(payload.base_url)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "AGENT_URL_INVALID",
                    "message": "La dirección del agente no es una IP local válida (http/https).",
                },
            )

    agent = session.exec(select(FiscalAgent).where(FiscalAgent.terminal_id == wifi)).first()
    now = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
    if agent is None:
        agent = FiscalAgent(terminal_id=wifi, created_at=now, updated_at=now)
    agent.name = (payload.name or agent.name or "")[:120]
    if reported_base_url:
        agent_base_url = reported_base_url
    agent.base_url = (agent_base_url or agent.base_url or "")[:200]
    agent.version = (payload.version or "")[:40]
    agent.upstream_driver_key = (payload.upstream_driver_key or terminal.driver_key or "")[:40]
    if payload.printer_serial is not None:
        agent.printer_serial = payload.printer_serial[:80] if payload.printer_serial else None
    if payload.serial_ports is not None:
        agent.serial_ports = json.dumps(payload.serial_ports[:40], ensure_ascii=False)
    agent.status = "ONLINE"
    agent.last_seen = now
    agent.updated_at = now
    agent.last_error = None
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return {"status": "ok", "terminal_id": agent.terminal_id, "fiscal_terminal_code": terminal.code}


@router.get("/api/fiscal/agents")
def get_fiscal_agents(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """运维看板的原料：每台收银机上的 Agent 活着没、连的什么机器。"""
    agents = session.exec(select(FiscalAgent).order_by(FiscalAgent.terminal_id.asc())).all()
    items = []
    for agent in agents:
        row = _serialize_agent(agent)
        # 顺带把"这台工位绑的是哪台税控机、绑的机器现在什么状态"带出来，
        # 看板一屏就能判断是 Agent 掉了还是机器掉了
        try:
            terminal = resolve_workstation_terminal(session, workstation_id=agent.terminal_id)
            row["fiscal_terminal"] = {
                "id": terminal.id,
                "code": terminal.code,
                "name": terminal.name,
                "driver_key": terminal.driver_key,
                "status": terminal.status,
                "enabled": bool(terminal.enabled),
                "last_status_at": terminal.last_status_at.isoformat() if terminal.last_status_at else None,
                "last_error": None,
            }
        except FiscalDomainError as exc:
            row["fiscal_terminal"] = {"error": exc.code, "message": exc.message}
        items.append(row)
    return {"items": items, "total": len(items)}


@router.post("/api/fiscal/agents/pairing-key")
def issue_agent_key(
    payload: FiscalAgentKeyPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """给某台税控机生成/轮换 agent_key，明文只在这个响应里出现一次。"""
    import secrets

    terminal = get_terminal(session, payload.fiscal_terminal_id)
    config = terminal_config(terminal)
    key = "nva_" + secrets.token_urlsafe(24)
    config["agent_key"] = key
    config.setdefault("agent_url", "")
    terminal.connection_config = json.dumps(config, ensure_ascii=False)
    terminal.updated_at = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
    session.add(terminal)
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="ROTATE_AGENT_KEY",
        details=audit_detail('Terminal {code} agent_key rotada', code=terminal.code),
    )
    session.commit()
    return {"status": "ok", "fiscal_terminal_id": terminal.id, "agent_key": key}


@router.post("/api/fiscal/agents/test")
def test_fiscal_agent(
    payload: FiscalAgentTestPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """试连一个还没保存的 Agent：只打 /health，不碰串口、不写库。

    保存前必须能确认"这个地址上确实站着一台活着的 Agent、且它认我们给的 key"，
    否则终端落库后要等第一次开票才发现地址写错。
    """
    import httpx

    try:
        base_url = _normalize_agent_base_url(payload.base_url)
    except ValueError:
        return {
            "status": "error",
            "code": "AGENT_URL_INVALID",
            "message": "La dirección debe ser una IP local válida (http:// o https://).",
        }
    headers = {}
    key = (payload.agent_key or "").strip()
    if not key and (payload.terminal_code or "").strip():
        # 前端不回读明文 key，编辑已有终端且地址 origin 未变时沿用库里那份；
        # 换了主机/端口绝不把已存 key 发过去，防止试连接口被用来外泄密钥。
        stored = session.exec(
            select(FiscalTerminal).where(FiscalTerminal.code == payload.terminal_code.strip())
        ).first()
        if stored is not None:
            stored_cfg = terminal_config(stored)
            stored_key = str(stored_cfg.get("agent_key") or "").strip()
            stored_url = str(stored_cfg.get("agent_url") or "").strip()
            if stored_key:
                if not stored_url or not _same_agent_origin(base_url, stored_url):
                    return {
                        "status": "error",
                        "code": "AGENT_URL_MISMATCH",
                        "message": (
                            "La nueva dirección no coincide con la del agente registrado; "
                            "introduzca la clave o rote el agent_key."
                        ),
                    }
                key = stored_key
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        response = httpx.get(
            f"{base_url}/health",
            headers=headers,
            timeout=8.0,
            follow_redirects=False,
        )
    except httpx.TimeoutException:
        return {
            "status": "error",
            "code": "AGENT_TIMEOUT",
            "message": "El agente no respondió a tiempo.",
        }
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "code": "AGENT_UNREACHABLE",
            "message": f"No se pudo conectar: {exc.__class__.__name__}",
        }
    if response.status_code == 401:
        return {
            "status": "error",
            "code": "AGENT_UNAUTHORIZED",
            "message": "El agente rechazó la clave (401). Revise agent_key.",
        }
    if 300 <= response.status_code < 400:
        return {
            "status": "error",
            "code": "AGENT_REDIRECT_BLOCKED",
            "message": "El agente respondió con una redirección no permitida.",
        }
    if response.status_code >= 400:
        return {
            "status": "error",
            "code": "AGENT_BAD_RESPONSE",
            "message": f"El agente respondió HTTP {response.status_code}.",
        }
    try:
        data = response.json()
    except ValueError:
        return {
            "status": "error",
            "code": "AGENT_BAD_RESPONSE",
            "message": "La respuesta del agente no es JSON.",
        }
    return {
        "status": "ok",
        "version": data.get("version", ""),
        "agent_terminal_id": data.get("terminal_id", ""),
        "agent_driver_key": data.get("driver_key", ""),
        "serial_ports": data.get("serial_ports") or [],
    }


@router.post("/api/fiscal/agents/{terminal_id}/probe")
def probe_fiscal_agent(
    terminal_id: str,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """经 Agent 远程探一次机器状态。

    为什么不让服务器直接开串口：串口在收银机上。这里必须绕 Agent 走，
    探到的主机状态同时回写 terminal，看板与税控页读同一份数据。
    """
    from app.fiscal.drivers.agent import AgentFiscalDriver

    agent = session.exec(select(FiscalAgent).where(FiscalAgent.terminal_id == terminal_id)).first()
    if agent is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "AGENT_NOT_FOUND", "message": "Esa caja no tiene agente registrado."},
        )
    if not (agent.base_url or "").strip():
        raise HTTPException(
            status_code=409,
            detail={"code": "AGENT_URL_UNKNOWN", "message": "El agente no reportó su dirección."},
        )
    try:
        terminal = resolve_workstation_terminal(session, workstation_id=terminal_id)
    except FiscalDomainError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})

    config = terminal_config(terminal)
    driver = AgentFiscalDriver(
        agent.base_url,
        agent_key=str(config.get("agent_key") or ""),
        upstream_driver_key=str(config.get("upstream_driver_key") or terminal.driver_key or ""),
        upstream_config=config,
    )
    now = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
    try:
        status = driver.probe()
    except FiscalDriverError as exc:
        agent.last_error = f"{exc.code}: {exc.message}"[:300]
        agent.updated_at = now
        session.add(agent)
        session.commit()
        return {
            "status": "error",
            "code": exc.code,
            "message": exc.message,
            "terminal_id": terminal_id,
            "fiscal_terminal_code": terminal.code,
        }
    finally:
        driver.close()

    terminal.status = "READY" if status.ready else "OFFLINE"
    terminal.last_status_at = now
    if status.last_invoice_no:
        # 审计批次4.12 #8：同步基线前先记号段断层（T2 告警不被探测静默抹掉）。
        _record_sequence_gap(
            session, terminal, terminal.last_invoice_no,
            status.last_invoice_no, actor.username,
        )
        terminal.last_invoice_no = status.last_invoice_no
    session.add(terminal)
    agent.last_error = None
    agent.last_seen = now
    agent.updated_at = now
    session.add(agent)
    session.commit()

    return {
        "status": "ok",
        "terminal_id": terminal_id,
        "fiscal_terminal_code": terminal.code,
        "ready": status.ready,
        "mode": status.mode,
        "fiscal_mode": status.fiscal_mode,
        "flags": status.flags,
        "last_invoice_no": status.last_invoice_no,
        "invoice_count": status.invoice_count,
        "rif": status.rif,
        "machine_registration": status.machine_registration,
    }


@router.delete("/api/fiscal/agents/{terminal_id}")
def delete_fiscal_agent(
    terminal_id: str,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    agent = session.exec(select(FiscalAgent).where(FiscalAgent.terminal_id == terminal_id)).first()
    if agent is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "AGENT_NOT_FOUND", "message": "Esa caja no tiene agente registrado."},
        )
    session.delete(agent)
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="DELETE_FISCAL_AGENT",
        details=audit_detail('Agente de {terminal_id} eliminado', terminal_id=terminal_id),
    )
    session.commit()
    return {"status": "ok"}


@router.post("/api/fiscal/terminals/probe")
def probe_fiscal_port(
    payload: FiscalProbePayload,
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """保存前试探测；不写数据库，不开票，不打 X/Z。"""
    terminal = FiscalTerminal(
        code="PROBE-TEMP",
        name="Probe temporal",
        driver_key=payload.driver_key,
        connection_type="serial",
        fiscal_serial=payload.fiscal_serial,
        connection_config=json.dumps(
            {
                "port": payload.port.strip(),
                "cashier_secret": payload.cashier_secret or "",
                "allow_z": False,
                "mode": payload.mode or "training",
            },
            ensure_ascii=False,
        ),
    )
    try:
        driver = build_driver(terminal)
        try:
            status = driver.probe()
            identity = None
            identity_error = ""
            try:
                identity = driver.read_identity()
            except FiscalDriverError as exc:
                identity_error = exc.message
        finally:
            driver.close()
    except FiscalDriverError as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": exc.code, "message": exc.message},
        )
    return {
        "status": "success",
        "ready": status.ready,
        "mode": status.mode,
        "fiscal_mode": status.fiscal_mode,
        "flags": status.flags,
        "last_invoice_no": status.last_invoice_no,
        "rif": status.rif,
        "machine_registration": status.machine_registration,
        "error_code": status.error_code,
        "error_message": status.error_message,
        "identity": {
            "last_invoice_no": identity.last_invoice_no,
            "last_nonfiscal_no": identity.last_nonfiscal_no,
            "z_count": identity.z_count,
            "rif": identity.rif,
            "machine_registration": identity.machine_registration,
            "printer_date": identity.printer_date,
            "printer_time": identity.printer_time,
        }
        if identity
        else None,
        "identity_error": identity_error,
    }


@router.get("/api/fiscal/serial-ports")
def get_fiscal_serial_ports(
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """列出本机串口；只读，不打开端口，不发任何税控命令。"""
    try:
        from serial.tools import list_ports
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "PYSERIAL_NOT_INSTALLED", "message": "pyserial no está instalado."},
        ) from exc
    items = []
    for port in list_ports.comports():
        items.append(
            {
                "device": port.device,
                "description": port.description or "",
                "hwid": port.hwid or "",
                "manufacturer": port.manufacturer or "",
                "vid": port.vid,
                "pid": port.pid,
            }
        )
    items.sort(key=lambda item: (0 if "/cu." in item["device"] else 1, item["device"]))
    return {"items": items, "total": len(items)}


@router.post("/api/fiscal/terminals/{terminal_id}/default")
def make_fiscal_terminal_default(
    terminal_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """把指定终端设为唯一默认；Mock 也可以恢复为默认。"""
    try:
        terminal = get_terminal(session, terminal_id)
        set_default_terminal(session, terminal)
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_TERMINAL_DEFAULT_SET",
            audit_detail('{code} / {driver_key}', code=terminal.code, driver_key=terminal.driver_key),
        )
        session.commit()
        session.refresh(terminal)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    return {
        "status": "success",
        "terminal": {
            "id": terminal.id,
            "code": terminal.code,
            "driver_key": terminal.driver_key,
            "is_default": terminal.is_default,
        },
    }


@router.post("/api/fiscal/terminals")
def configure_fiscal_terminal(
    payload: FiscalTerminalPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """注册/更新真实终端；默认把新终端设为默认，Mock 自动退居备用。"""
    try:
        terminal = upsert_terminal(
            session,
            code=payload.code,
            name=payload.name,
            store_id=payload.store_id,
            driver_key=payload.driver_key,
            port=payload.port,
            fiscal_serial=payload.fiscal_serial,
            cashier_secret=payload.cashier_secret,
            payment_methods=payload.payment_methods,
            allow_z=payload.allow_z,
            mode=payload.mode,
            is_default=payload.is_default,
            enabled=payload.enabled,
            agent_url=payload.agent_url,
            agent_key=payload.agent_key,
            upstream_driver_key=payload.upstream_driver_key,
        )
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_TERMINAL_CONFIGURED",
            audit_detail(
                '{code} / {driver_key} / default={is_default}',
                code=terminal.code,
                driver_key=terminal.driver_key,
                is_default=terminal.is_default,
            ),
        )
        session.commit()
        session.refresh(terminal)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    return {
        "status": "success",
        "terminal": {
            "id": terminal.id,
            "code": terminal.code,
            "name": terminal.name,
            "store_id": terminal.store_id,
            "driver_key": terminal.driver_key,
            "fiscal_serial": terminal.fiscal_serial,
            "enabled": terminal.enabled,
            "is_default": terminal.is_default,
        },
    }


@router.post("/api/fiscal/terminals/{terminal_id}/probe")
def probe_fiscal_terminal(
    terminal_id: int,
    session: Session = Depends(get_session),
    # 审计批次4 T4：向税控机发命令的接口不能只挂查看权限。
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """只读探测；不会开票，也不会打 X/Z。"""
    try:
        terminal = get_terminal(session, terminal_id)
        driver = build_driver(terminal)
        try:
            status = driver.probe()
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
    terminal.status = "READY" if status.ready else "OFFLINE"
    terminal.last_status_at = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
    if status.last_invoice_no:
        # 审计批次4.12 #8：同步基线前先记号段断层（T2 告警不被探测静默抹掉）。
        _record_sequence_gap(
            session, terminal, terminal.last_invoice_no,
            status.last_invoice_no, actor.username,
        )
        terminal.last_invoice_no = status.last_invoice_no
    session.add(terminal)
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_TERMINAL_PROBED",
        audit_detail(
            '{code} / ready={ready} / mode={mode}',
            code=terminal.code,
            ready=status.ready,
            mode=status.mode,
        ),
    )
    session.commit()
    return {
        "status": "success",
        "terminal_id": terminal.id,
        "ready": status.ready,
        "mode": status.mode,
        "fiscal_mode": status.fiscal_mode,
        "flags": status.flags,
        "last_invoice_no": status.last_invoice_no,
        "rif": status.rif,
        "machine_registration": status.machine_registration,
        "error_code": status.error_code,
        "error_message": status.error_message,
    }
