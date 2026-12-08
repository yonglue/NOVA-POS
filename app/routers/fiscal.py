"""税控 API：终端配置、待开票队列、真实/Mock 补开正单、已开票列表。"""

import json
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission, has_permission
from app.fiscal.constants import DOCUMENT_KIND_FISCAL, FISCAL_DOC_CREDIT_NOTE
from app.fiscal.drivers.base import FiscalDriverError
from app.fiscal.drivers.factory import build_driver
from app.fiscal.models import (
    FiscalAgent,
    FiscalDocument,
    FiscalEvent,
    FiscalTerminal,
    FiscalTerminalBinding,
)
from app.fiscal.service import (
    FiscalDomainError,
    bind_workstation,
    get_binding,
    get_terminal,
    issue_credit_note as issue_credit_note_service,
    issue_order_invoice as issue_invoice_service,
    list_documents,
    list_pending_orders,
    request_invoice,
    resolve_manual_invoice,
    resolve_workstation_terminal,
    serialize_document,
    serialize_pending_order,
    set_default_terminal,
    terminal_config,
    unbind_workstation,
    upsert_terminal,
    _record_sequence_gap,
)
from app.models import AdminUser, Order
from app.security import verify_password
from app.terminal import current_terminal_id, current_terminal_label
from app.services.audit import log_action
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["税控"])


def _fiscal_scope_operator(actor: Actor):
    """None = 看全店；否则只看该操作员自己的待开票/税控文档。"""
    if has_permission(actor, "sales:history_all") or has_permission(actor, "fiscal:manage"):
        return None
    return actor.username


def _can_view_fiscal_pii(actor: Actor) -> bool:
    return has_permission(actor, "clients:pii")


def _assert_order_in_fiscal_scope(order: Order, actor: Actor) -> None:
    operator = _fiscal_scope_operator(actor)
    if operator is not None and order.operator != operator:
        raise HTTPException(status_code=403, detail="No autorizado para esta orden")
    if (
        (order.sales_channel or "") != "fiscal"
        or (order.document_kind or "") != DOCUMENT_KIND_FISCAL
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ORDER_NOT_IN_FISCAL_SCOPE",
                "message": (
                    "Los presupuestos no se convierten en facturas fiscales. "
                    "Emita una factura nueva desde Facturación."
                ),
            },
        )


GENERIC_CLIENT_NAMES = {"", "cliente general", "consumidor final"}


def _is_generic_client(name: Optional[str]) -> bool:
    return (name or "").strip().lower() in GENERIC_CLIENT_NAMES


class FiscalInvoicePayload(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)
    # 已废弃：税控正单必须选建档客户，散客确认不再生效；字段仅兼容旧客户端。
    consumidor_final: bool = False
    # 不传则用默认终端；指定真实终端后 outcome 只能是 success。
    terminal_id: Optional[int] = Field(default=None, ge=1)
    # 仅 Mock 驱动使用：success / failed / timeout，便于演练失败与 UNKNOWN。
    outcome: Literal["success", "failed", "timeout"] = "success"


class FiscalProbePayload(BaseModel):
    port: str = Field(min_length=1, max_length=200)
    driver_key: Literal["hka80", "pp9"] = "hka80"
    mode: Optional[Literal["training", "fiscal"]] = None
    cashier_secret: Optional[str] = Field(default=None, max_length=20)
    fiscal_serial: Optional[str] = Field(default=None, max_length=80)


class FiscalTerminalPayload(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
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


class FiscalPaymentMethodItem(BaseModel):
    code: str = Field(min_length=1, max_length=2)
    name: str = Field(min_length=1, max_length=14)


class FiscalPaymentMethodsPayload(BaseModel):
    methods: list[FiscalPaymentMethodItem] = Field(default_factory=list, max_length=19)
    print_report: bool = True


class FiscalReprintPayload(BaseModel):
    """重打：给编号就打那一份，不给就打审计内存里最后一份。"""

    doc_type: Literal["F", "Z", "C", "D", "X", "T", "N"] = "F"
    number: Optional[str] = Field(default=None, max_length=20)
    end_number: Optional[str] = Field(default=None, max_length=20)


class FiscalManualResolvePayload(BaseModel):
    invoice_no: str = Field(min_length=1, max_length=40)
    control_no: str = Field(min_length=1, max_length=60)
    issued_at: Optional[str] = Field(default=None, max_length=30)
    reason: Optional[str] = Field(default=None, max_length=300)


class FiscalCreditNotePayload(BaseModel):
    """全额红字票：引用原发票号、日期和税控机注册号。"""

    reason: str = Field(min_length=3, max_length=300)


@router.get("/api/fiscal/pending-invoices")
def get_pending_invoices(
    q: Optional[str] = Query(None, description="搜索单号或客户名"),
    limit: int = Query(200, ge=1, le=500),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    operator = _fiscal_scope_operator(actor)
    include_pii = _can_view_fiscal_pii(actor)
    orders = list_pending_orders(session, q=q, limit=limit, operator=operator)
    # 每张待开票单带上最近一次失败：页面一个列表就能区分「还没打」和「打失败」。
    problems: dict[int, FiscalDocument] = {}
    order_ids = [order.id for order in orders if order.id]
    if order_ids:
        docs = session.exec(
            select(FiscalDocument)
            .where(FiscalDocument.order_id.in_(order_ids))
            .where(FiscalDocument.status.in_(["FAILED", "UNKNOWN"]))
            .order_by(FiscalDocument.id.desc())
        ).all()
        for doc in docs:
            if doc.order_id and doc.order_id not in problems:
                problems[doc.order_id] = doc
    items = []
    for order in orders:
        item = serialize_pending_order(order, include_pii=include_pii)
        doc = problems.get(order.id)
        if doc:
            item["fiscal_status"] = doc.status
            item["fiscal_document_id"] = doc.id
            item["fiscal_error_code"] = doc.error_code
            item["fiscal_error_message"] = doc.error_message
            item["fiscal_attempts"] = doc.attempt_count
            item["fiscal_last_attempt_at"] = (
                doc.updated_at.strftime("%Y-%m-%d %H:%M:%S") if doc.updated_at else None
            )
        else:
            item["fiscal_status"] = "READY"
        items.append(item)
    return {"items": items, "total": len(items)}


@router.get("/api/fiscal/documents")
def get_fiscal_documents(
    limit: int = Query(200, ge=1, le=500),
    status: Optional[str] = Query(None, max_length=30),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    docs = list_documents(
        session,
        limit=limit,
        status=status,
        operator=_fiscal_scope_operator(actor),
    )
    order_ids = {doc.order_id for doc in docs if doc.order_id}
    orders = {}
    if order_ids:
        orders = {
            order.id: order
            for order in session.exec(
                select(Order).where(Order.id.in_(order_ids))
            ).all()
        }

    parent_ids = {
        doc.parent_document_id
        for doc in docs
        if doc.document_type == FISCAL_DOC_CREDIT_NOTE and doc.parent_document_id
    }
    parents = {}
    if parent_ids:
        parents = {
            parent.id: parent
            for parent in session.exec(
                select(FiscalDocument).where(FiscalDocument.id.in_(parent_ids))
            ).all()
        }
    credit_notes_by_parent: dict[int, FiscalDocument] = {}
    for doc in docs:
        if (
            doc.document_type == FISCAL_DOC_CREDIT_NOTE
            and doc.parent_document_id
            and doc.parent_document_id not in credit_notes_by_parent
        ):
            credit_notes_by_parent[doc.parent_document_id] = doc

    items = []
    for doc in docs:
        item = serialize_document(
            doc,
            orders.get(doc.order_id),
            include_pii=_can_view_fiscal_pii(actor),
        )
        parent = parents.get(doc.parent_document_id) if doc.parent_document_id else None
        if parent is not None:
            item["parent_invoice_no"] = parent.fiscal_invoice_no
            item["parent_document_type"] = parent.document_type
        credit_note = (
            credit_notes_by_parent.get(doc.id)
            if doc.document_type != FISCAL_DOC_CREDIT_NOTE
            else None
        )
        if credit_note is not None:
            item["credit_note_status"] = credit_note.status
            item["credit_note_document_id"] = credit_note.id
            item["credit_note_no"] = credit_note.fiscal_invoice_no
        items.append(item)
    return {
        "items": items,
        "total": len(docs),
    }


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
            details=f"Caja {row.terminal_id} → {terminal.code}",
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
        details=f"Caja {terminal_id} desvinculada",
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
    terminal = resolve_workstation_terminal(session, workstation_id=wifi)
    expected = str(terminal_config(terminal).get("agent_key") or "").strip()
    supplied = (request.headers.get("authorization") or "").removeprefix("Bearer ").strip()
    if not expected:
        raise HTTPException(
            status_code=401,
            detail={
                "code": "AGENT_KEY_NOT_CONFIGURED",
                "message": "El terminal no tiene agent_key configurada.",
            },
        )
    if supplied != expected:
        raise HTTPException(
            status_code=401,
            detail={"code": "AGENT_UNAUTHORIZED", "message": "Clave del agente inválida."},
        )

    agent = session.exec(select(FiscalAgent).where(FiscalAgent.terminal_id == wifi)).first()
    now = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
    if agent is None:
        agent = FiscalAgent(terminal_id=wifi, created_at=now, updated_at=now)
    agent.name = (payload.name or agent.name or "")[:120]
    agent.base_url = (payload.base_url or agent.base_url or "")[:200]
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
        details=f"Terminal {terminal.code} agent_key rotada",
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

    base_url = (payload.base_url or "").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        return {
            "status": "error",
            "code": "AGENT_URL_INVALID",
            "message": "La dirección debe empezar por http:// o https://.",
        }
    headers = {}
    key = (payload.agent_key or "").strip()
    if not key and (payload.terminal_code or "").strip():
        # 前端不回读明文 key，编辑已有终端时沿用库里那份，否则每次试连都 401。
        stored = session.exec(
            select(FiscalTerminal).where(FiscalTerminal.code == payload.terminal_code.strip())
        ).first()
        if stored is not None:
            key = str(terminal_config(stored).get("agent_key") or "").strip()
    if key:
        headers["Authorization"] = f"Bearer {key}"
    try:
        response = httpx.get(f"{base_url}/health", headers=headers, timeout=8.0)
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
        details=f"Agente de {terminal_id} eliminado",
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
            f"{terminal.code} / {terminal.driver_key}",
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
            f"{terminal.code} / {terminal.driver_key} / default={terminal.is_default}",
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
        f"{terminal.code} / ready={status.ready} / mode={status.mode}",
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
        f"{terminal.code} / " + ", ".join(f"{code}={name}" for code, name in methods.items()),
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
        f"{terminal.code}",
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
        approver = _admin_approver(session, payload.approval_pin)
        if not approver:
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "ADMIN_PIN_REQUIRED",
                    "message": "El reporte Z requiere contraseña de administrador.",
                },
            )
    else:
        # X：管理员或有 fiscal:manage 的人直接打；其他角色要管理员密码。
        approver = None
        if is_admin or has_permission(actor, "fiscal:manage"):
            approver = actor.username
        else:
            approver = _admin_approver(session, payload.approval_pin)
            if not approver:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "code": "ADMIN_PIN_REQUIRED",
                        "message": "El reporte X requiere contraseña de administrador.",
                    },
                )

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
        f"{terminal.code} / {payload.report_type} / aprobado por {approver}",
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


@router.post("/api/fiscal/terminals/{terminal_id}/reprint")
def reprint_fiscal_document(
    terminal_id: int,
    payload: FiscalReprintPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """重打审计内存里的单据（缺纸、卡纸、打印错位时用）。

    不传编号 = 重打最后一份（``RU`` + 14 个 0）；传编号 = ``R`` + 类型 + 起止各 7 位。
    重打只出纸，不动任何计数器，所以不会产生新的票号。
    """
    try:
        terminal = get_terminal(session, terminal_id)
        if terminal.driver_key != "pp9":
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "REPRINT_UNSUPPORTED",
                    "message": "La reimpresión solo está implementada para PP9.",
                },
            )
        driver = build_driver(terminal)
        try:
            if payload.number:
                result = driver.reprint_document(
                    payload.doc_type, payload.number, payload.end_number
                )
            elif payload.doc_type == "F":
                # 不给编号就是"重打最后一份发票"；用 S1 的票号，别用 RU 打错单据。
                number = driver.last_number_of("F")
                result = driver.reprint_document("F", number, None)
            else:
                number = driver.last_number_of(payload.doc_type)
                result = driver.reprint_document(payload.doc_type, number, None)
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
    except ValueError as exc:
        session.rollback()
        raise HTTPException(
            status_code=400,
            detail={"code": "REPRINT_INVALID", "message": str(exc)},
        )

    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_DOCUMENT_REPRINTED",
        f"{terminal.code} / {payload.doc_type} / {payload.number or 'último'}",
    )
    session.commit()
    return {
        "status": "success",
        "terminal_id": terminal.id,
        "doc_type": payload.doc_type,
        "number": payload.number,
        "warnings": list(result.capability_warnings),
    }


@router.post("/api/fiscal/documents/{document_id}/reprint")
def reprint_fiscal_document_by_id(
    document_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """按已开票文档重打：只允许重打真实税控发票，不能改票号/计数器。

    收银员在 Facturación 的“Facturas emitidas”里点 Reimprimir 就走这里；
    终端和票号由文档自身决定，前端不需要知道税控机 ID。
    """
    doc = session.get(FiscalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    if doc.document_type != "INVOICE" or doc.status not in (
        "ISSUED",
        "MANUAL_ENTERED",
        "TEST_ISSUED",
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "REPRINT_NOT_ALLOWED",
                "message": "Solo se pueden reimprimir facturas emitidas.",
            },
        )
    if not doc.fiscal_invoice_no:
        raise HTTPException(
            status_code=400,
            detail={"code": "REPRINT_NO_NUMBER", "message": "La factura no tiene número."},
        )
    if not doc.terminal_id:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "REPRINT_NO_TERMINAL",
                "message": "La factura no tiene terminal fiscal asociado.",
            },
        )

    # 非管理员只能重打自己开的票；管理员/全店历史权限可补打任意票。
    order = session.get(Order, doc.order_id) if doc.order_id else None
    if (
        order is not None
        and _fiscal_scope_operator(actor) is not None
        and order.operator != actor.username
    ):
        raise HTTPException(status_code=403, detail="No autorizado para esta factura")

    driver = None
    try:
        terminal = get_terminal(session, doc.terminal_id)
        if terminal.driver_key != "pp9":
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "REPRINT_UNSUPPORTED",
                    "message": "La reimpresión solo está implementada para PP9.",
                },
            )
        driver = build_driver(terminal)
        result = driver.reprint_document("F", doc.fiscal_invoice_no, None)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})
    except FiscalDriverError as exc:
        session.rollback()
        raise HTTPException(status_code=502, detail={"code": exc.code, "message": exc.message})
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail={"code": "REPRINT_INVALID", "message": str(exc)})
    finally:
        if driver is not None:
            driver.close()

    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_DOCUMENT_REPRINTED",
        f"{terminal.code} / F / {doc.fiscal_invoice_no} / doc:{doc.id}",
    )
    session.commit()
    return {
        "status": "success",
        "document_id": doc.id,
        "terminal_id": terminal.id,
        "invoice_no": doc.fiscal_invoice_no,
        "warnings": list(result.capability_warnings),
    }


@router.post("/api/fiscal/orders/{order_id}/request")
def request_order_invoice(
    order_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """把税控正单标记为待开票；内部单不能再转 Facturación。"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    _assert_order_in_fiscal_scope(order, actor)
    try:
        request_invoice(session, order)
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_INVOICE_REQUESTED",
            f"Solicitud de factura fiscal para {order.order_no}",
        )
        session.commit()
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    return {"status": "success", "order_no": order.order_no, "billing_status": order.billing_status}


@router.post("/api/fiscal/orders/{order_id}/invoice")
def issue_order_invoice(
    order_id: int,
    payload: Optional[FiscalInvoicePayload] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """真实/Mock 补开正单：只生成 FiscalDocument，不改单据性质、不重复扣库存。"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    _assert_order_in_fiscal_scope(order, actor)
    # 税控正单必须落到建档客户档案：不接受 Consumidor final 散客。
    if order.client_id is None or _is_generic_client(order.client_name):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "CLIENT_REQUIRED_FOR_FISCAL",
                "message": (
                    "El pedido no tiene un cliente registrado. Asocie un cliente "
                    "antes de facturar."
                ),
            },
        )
    try:
        doc = issue_invoice_service(
            session,
            order,
            actor=actor.username,
            actor_role=actor.role,
            terminal_id=(payload.terminal_id if payload else None),
            reason=(payload.reason if payload else None),
            outcome=(payload.outcome if payload else "success"),
        )
        terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
        # 真实驱动在 service 内部连税控事件一起提交；Mock 在这里随业务同事务提交。
        if terminal and terminal.driver_key == "mock":
            action = {
                "ISSUED": "FISCAL_INVOICE_ISSUED",
                "FAILED": "FISCAL_INVOICE_FAILED",
                "UNKNOWN": "FISCAL_INVOICE_UNKNOWN",
            }.get(doc.status, "FISCAL_INVOICE_ATTEMPTED")
            log_action(
                session,
                actor.username,
                actor.role,
                action,
                f"{doc.status} para {order.order_no}"
                + (f" · {doc.fiscal_invoice_no}" if doc.fiscal_invoice_no else ""),
            )
        session.commit()
        session.refresh(doc)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )

    order = session.get(Order, order_id)
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    body = {
        "status": "success" if doc.status == "ISSUED" else doc.status.lower(),
        "document": serialize_document(
            doc, order, include_pii=_can_view_fiscal_pii(actor)
        ),
        "billing_status": order.billing_status if order else None,
        "mock": bool(terminal and terminal.driver_key == "mock"),
    }
    if doc.status == "FAILED":
        raise HTTPException(
            status_code=502,
            detail={
                "code": "FISCAL_DRIVER_FAILED",
                "message": doc.error_message or "Fallo del driver fiscal.",
                "document": body["document"],
            },
        )
    if doc.status == "UNKNOWN":
        raise HTTPException(
            status_code=504,
            detail={
                "code": "FISCAL_DRIVER_TIMEOUT",
                "message": doc.error_message or "Timeout del driver fiscal.",
                "document": body["document"],
            },
        )
    return body


@router.post("/api/fiscal/documents/{document_id}/credit-note")
def issue_fiscal_credit_note(
    document_id: int,
    payload: FiscalCreditNotePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """给已开出的发票开全额 Nota de crédito；不动物流库存、不退钱。"""
    parent = session.get(FiscalDocument, document_id)
    if not parent:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    try:
        doc = issue_credit_note_service(
            session,
            parent,
            actor=actor.username,
            actor_role=actor.role,
            reason=payload.reason.strip(),
        )
        terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
        if terminal and terminal.driver_key == "mock":
            action = {
                "ISSUED": "FISCAL_CREDIT_NOTE_ISSUED",
                "FAILED": "FISCAL_CREDIT_NOTE_FAILED",
                "UNKNOWN": "FISCAL_CREDIT_NOTE_UNKNOWN",
            }.get(doc.status, "FISCAL_CREDIT_NOTE_ATTEMPTED")
            log_action(
                session,
                actor.username,
                actor.role,
                action,
                f"{doc.status} NC de {parent.fiscal_invoice_no or parent.id}"
                + (f" · {doc.fiscal_invoice_no}" if doc.fiscal_invoice_no else ""),
            )
        session.commit()
        session.refresh(doc)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )

    order = session.get(Order, doc.order_id) if doc.order_id else None
    document = serialize_document(
        doc, order, include_pii=_can_view_fiscal_pii(actor)
    )
    document["parent_invoice_no"] = parent.fiscal_invoice_no
    document["parent_document_id"] = parent.id
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    body = {
        "status": "success" if doc.status in {"ISSUED", "TEST_ISSUED"} else doc.status.lower(),
        "document": document,
        "credit_note_no": doc.fiscal_invoice_no,
        "mock": bool(terminal and terminal.driver_key == "mock"),
    }
    if doc.status == "FAILED":
        raise HTTPException(
            status_code=502,
            detail={
                "code": "FISCAL_CREDIT_NOTE_FAILED",
                "message": doc.error_message or "Fallo del driver fiscal.",
                "document": document,
            },
        )
    if doc.status == "UNKNOWN":
        raise HTTPException(
            status_code=504,
            detail={
                "code": "FISCAL_CREDIT_NOTE_UNKNOWN",
                "message": doc.error_message or "Timeout del driver fiscal.",
                "document": document,
            },
        )
    return body


@router.post("/api/fiscal/documents/{document_id}/retry")
def retry_fiscal_document(
    document_id: int,
    payload: Optional[FiscalInvoicePayload] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """仅允许重试 FAILED；UNKNOWN 必须先核对/人工回填。"""
    doc = session.get(FiscalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    if doc.status == "UNKNOWN":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "FISCAL_UNKNOWN_RECONCILIATION",
                "message": "Documento en UNKNOWN: confirme la máquina o registre el número real.",
            },
        )
    if doc.status != "FAILED":
        raise HTTPException(
            status_code=409,
            detail={"code": "FISCAL_DOC_NOT_RETRYABLE", "message": "Solo se reintentan documentos FAILED."},
        )
    order = session.get(Order, doc.order_id) if doc.order_id else None
    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    _assert_order_in_fiscal_scope(order, actor)
    try:
        doc = issue_invoice_service(
            session,
            order,
            actor=actor.username,
            actor_role=actor.role,
            terminal_id=doc.terminal_id,
            reason=(payload.reason if payload else None),
            outcome="success",
            audit_action="FISCAL_INVOICE_RETRIED",
        )
        terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
        if terminal and terminal.driver_key == "mock":
            log_action(
                session,
                actor.username,
                actor.role,
                "FISCAL_INVOICE_RETRIED",
                f"Reintento {doc.fiscal_invoice_no} para {order.order_no}",
            )
        session.commit()
        session.refresh(doc)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    order = session.get(Order, order.id)
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    return {
        "status": "success",
        "document": serialize_document(
            doc, order, include_pii=_can_view_fiscal_pii(actor)
        ),
        "billing_status": order.billing_status if order else None,
        "mock": bool(terminal and terminal.driver_key == "mock"),
    }


@router.post("/api/fiscal/documents/{document_id}/manual")
def manually_resolve_fiscal_document(
    document_id: int,
    payload: FiscalManualResolvePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manual")),
):
    """有 fiscal:manual 权限的人可人工回填真实外部发票号/控制号；只允许 FAILED/UNKNOWN。"""
    doc = session.get(FiscalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    issued_at = None
    if payload.issued_at:
        try:
            parsed = datetime.fromisoformat(payload.issued_at.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(VENEZUELA_TZ).replace(tzinfo=None)
            issued_at = parsed
        except ValueError:
            raise HTTPException(status_code=400, detail="issued_at inválido")
    try:
        resolve_manual_invoice(
            session,
            doc,
            invoice_no=payload.invoice_no,
            control_no=payload.control_no,
            issued_at=issued_at,
            actor=actor.username,
            reason=payload.reason,
        )
        order = session.get(Order, doc.order_id) if doc.order_id else None
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_MANUAL_ENTERED",
            f"Factura manual {doc.fiscal_invoice_no} para {order.order_no if order else doc.order_id}",
        )
        session.commit()
        session.refresh(doc)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    order = session.get(Order, doc.order_id) if doc.order_id else None
    return {
        "status": "success",
        "document": serialize_document(
            doc, order, include_pii=_can_view_fiscal_pii(actor)
        ),
        "billing_status": order.billing_status if order else None,
    }
