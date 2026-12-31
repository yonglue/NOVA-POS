"""税控服务层：Mock 与真实驱动共用同一套 FiscalDocument 状态机。"""

import json
import logging
import re
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Optional

from sqlmodel import Session, select

from app.fiscal.constants import (
    BILLING_INVOICED,
    BILLING_INVOICED_LATER,
    BILLING_NOT_REQUIRED,
    BILLING_PENDING,
    DOCUMENT_KIND_FISCAL,
    DOCUMENT_KIND_INTERNAL,
    DRIVER_AGENT,
    DRIVER_MOCK,
    FISCAL_DOC_CREDIT_NOTE,
    FISCAL_DOC_INVOICE,
    FISCAL_STATUS_DRAFT,
    FISCAL_STATUS_FAILED,
    FISCAL_STATUS_ISSUED,
    FISCAL_STATUS_MANUAL_ENTERED,
    FISCAL_STATUS_TEST_ISSUED,
    FISCAL_STATUS_SENDING,
    FISCAL_STATUS_UNKNOWN,
    TERMINAL_STATUS_OFFLINE,
    TERMINAL_STATUS_READY,
)
from app.fiscal.drivers.base import (
    FiscalConnectionError,
    FiscalDriverError,
    FiscalNotImplementedError,
    FiscalProtocolError,
    FiscalTimeoutError,
)
from app.fiscal.drivers.factory import build_driver
from app.fiscal.drivers.registry import get_driver_capabilities
from app.services.audit import audit_detail, log_action
from app.services.client_tax import (
    SPECIAL_TAX_AGENT_TYPES,
    effective_tax_agent_type as _client_tax_agent_type,
)

from app.fiscal.models import (
    FiscalDocument,
    FiscalDocumentLine,
    FiscalEvent,
    FiscalTerminal,
    FiscalTerminalBinding,
)
from app.services.quantity import format_qty
from app.models import Client, Order, OrderItem, OrderRefundRecord
from app.terminal import current_terminal_id as workstation_id_of_request
from app.utils.timezone import VENEZUELA_TZ

logger = logging.getLogger(__name__)


class FiscalDomainError(Exception):
    """可被路由层转成 HTTP 错误的税控业务异常。"""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _now_ve() -> datetime:
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _dec(value) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _dec4(value) -> Decimal:
    if value is None:
        return Decimal("0.0000")
    return Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _order_client_tax_agent_type(session: Session, order: Order) -> str:
    if not order.client_id:
        return "NONE"
    return _client_tax_agent_type(session.get(Client, order.client_id))


def _refund_totals(session: Session, order) -> tuple[Decimal, Decimal]:
    """该订单已发生的退款合计：(退款金额 USD, 已退回给客人的实收 USD)。

    部分退款不会改 order.total_usd / paid_amount_usd，所以开票门禁与发票金额
    都必须自己减掉这部分，否则挂账单退过货后永远算「没收齐」，或者多开发票。
    """
    rows = session.exec(
        select(OrderRefundRecord).where(OrderRefundRecord.order_id == order.id)
    ).all()
    refunded = sum((_dec(r.refund_amount_usd) for r in rows), Decimal("0.00"))
    returned = sum((_dec(r.returned_paid_usd) for r in rows), Decimal("0.00"))
    return _dec(refunded), _dec(returned)


def _assert_fully_paid(session: Session, order) -> None:
    """业务口径：赊销不允许开税控正单，必须收齐后再补开。

    委内瑞拉发票一开，IVA 的纳税义务就落在税控机累计里，钱没到账等于店里
    先垫税。所以只有实收覆盖总额才放行；挂账部分留在内部单/待开票队列，
    客户还清后 paid_amount_usd 会被核销更新，此时再补开即可。

    比较的是「扣除已退款后的净应收」与「扣除已退回实收后的净实收」：
    挂账单退过一件货、客户再还清余款，必须能开出票，否则这条路是死结。
    """
    refunded, returned = _refund_totals(session, order)
    total = _dec(_dec(order.total_usd) - refunded)
    paid = _dec(_dec(getattr(order, "paid_amount_usd", 0)) - returned)
    if paid + Decimal("0.01") < total:
        unpaid = _dec(total - paid)
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOT_ALLOWED",
            (
                "No se puede facturar una venta a crédito. "
                f"Saldo pendiente: ${unpaid}. Cobre el saldo y luego emita la factura."
            ),
            409,
        )


def _invoice_sequence(value: Optional[str]) -> Optional[int]:
    """提取发票号尾部数字段，用于号段连续性比对。"""
    if not value:
        return None
    digits = re.findall(r"\d+", str(value))
    return int(digits[-1]) if digits else None


def _record_sequence_gap(
    session: Session,
    terminal: FiscalTerminal,
    prev_no: Optional[str],
    new_no: Optional[str],
    actor: str,
    order_id: Optional[int] = None,
) -> None:
    """税控号段断层告警（审计批次4 T2）：机器回传号 != 上张+1 时留事件，
    不阻断开票——但 ERP 外的直接开票/漏票从此可被发现。"""
    prev_seq = _invoice_sequence(prev_no)
    new_seq = _invoice_sequence(new_no)
    if prev_seq is None or new_seq is None:
        return
    if new_seq == prev_seq + 1:
        return
    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            order_id=order_id,
            event_type="FISCAL_SEQUENCE_GAP",
            payload=json.dumps(
                {"previous": prev_no, "current": new_no, "expected": prev_seq + 1},
                ensure_ascii=False,
            ),
            actor=actor,
        )
    )


def _next_mock_sequence(session: Session, terminal: FiscalTerminal) -> int:
    last = (terminal.last_invoice_no or "").strip()
    if last.startswith("MOCK-"):
        tail = last.rsplit("-", 1)[-1]
        if tail.isdigit():
            return int(tail) + 1
    # 审计批次4 T3：推导失败时按已有 MOCK 票的最大序号 +1，杜绝跨单重号。
    highest = 0
    for row in session.exec(
        select(FiscalDocument.fiscal_invoice_no).where(
            FiscalDocument.fiscal_invoice_no.like("MOCK-%")
        )
    ).all():
        seq = _invoice_sequence(row)
        if seq is not None:
            highest = max(highest, seq)
    return highest + 1


def get_or_create_mock_terminal(session: Session) -> FiscalTerminal:
    terminal = session.exec(
        select(FiscalTerminal).where(FiscalTerminal.code == "MOCK-01")
    ).first()
    if terminal:
        return terminal
    terminal = FiscalTerminal(
        code="MOCK-01",
        name="Terminal fiscal Mock",
        driver_key=DRIVER_MOCK,
        brand="NOVA POS",
        model="MOCK",
        fiscal_serial="MOCK-SERIAL-0001",
        connection_type="mock",
        connection_config=json.dumps({"mode": "mock"}, ensure_ascii=False),
        capabilities=json.dumps(
            {"invoice": True, "credit_note": False, "x": False, "z": False},
            ensure_ascii=False,
        ),
        status=TERMINAL_STATUS_READY,
        last_status_at=_now_ve(),
        enabled=True,
        is_default=True,
    )
    session.add(terminal)
    session.flush()
    return terminal


def terminal_config(terminal: FiscalTerminal) -> dict[str, Any]:
    try:
        loaded = json.loads(terminal.connection_config or "{}")
    except (TypeError, ValueError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def set_default_terminal(session: Session, terminal: FiscalTerminal) -> FiscalTerminal:
    """把某个终端设为唯一默认；Mock 也可以被恢复为默认。"""
    if not terminal.enabled:
        raise FiscalDomainError(
            "FISCAL_TERMINAL_DISABLED",
            f"Terminal fiscal '{terminal.code}' está deshabilitado.",
            409,
        )
    for other in session.exec(select(FiscalTerminal)).all():
        if other.id != terminal.id and other.is_default:
            other.is_default = False
            session.add(other)
    terminal.is_default = True
    terminal.updated_at = _now_ve()
    session.add(terminal)
    session.flush()
    return terminal


def get_terminal(session: Session, terminal_id: Optional[int] = None) -> FiscalTerminal:
    if terminal_id is not None:
        terminal = session.get(FiscalTerminal, terminal_id)
        if not terminal:
            raise FiscalDomainError(
                "FISCAL_TERMINAL_NOT_FOUND",
                f"Terminal fiscal {terminal_id} no encontrado.",
                404,
            )
        if not terminal.enabled:
            raise FiscalDomainError(
                "FISCAL_TERMINAL_DISABLED",
                f"Terminal fiscal '{terminal.code}' está deshabilitado.",
                409,
            )
        return terminal

    terminal = session.exec(
        select(FiscalTerminal)
        .where(FiscalTerminal.enabled == True)  # noqa: E712
        .where(FiscalTerminal.is_default == True)  # noqa: E712
        .order_by(FiscalTerminal.id.asc())
    ).first()
    if terminal:
        return terminal
    return get_or_create_mock_terminal(session)


def get_binding(
    session: Session, workstation_id: str, priority: Optional[int] = None
) -> Optional[FiscalTerminalBinding]:
    """取某工位的绑定；工位号空则视为"没有绑定"，回落默认终端。

    priority 为空时按主→备返回第一条，调用方通常只关心"有没有绑"。
    """
    wifi = (workstation_id or "").strip()
    if not wifi:
        return None
    statement = select(FiscalTerminalBinding).where(FiscalTerminalBinding.terminal_id == wifi)
    if priority is not None:
        statement = statement.where(FiscalTerminalBinding.priority == priority)
    return session.exec(statement.order_by(FiscalTerminalBinding.priority.asc())).first()


def list_workstation_bindings(session: Session, workstation_id: str) -> list[FiscalTerminalBinding]:
    """某工位的全部绑定，主机在前。"""
    wifi = (workstation_id or "").strip()
    if not wifi:
        return []
    return list(
        session.exec(
            select(FiscalTerminalBinding)
            .where(FiscalTerminalBinding.terminal_id == wifi)
            .order_by(FiscalTerminalBinding.priority.asc())
        ).all()
    )


def list_bindings(session: Session) -> list[dict[str, Any]]:
    """绑定列表，顺带把税控机当前状态带出来，前端一屏就能判断死活。"""
    rows = session.exec(
        select(FiscalTerminalBinding).order_by(FiscalTerminalBinding.terminal_id.asc())
    ).all()
    terminals = {t.id: t for t in session.exec(select(FiscalTerminal)).all()}
    out: list[dict[str, Any]] = []
    for row in rows:
        terminal = terminals.get(row.fiscal_terminal_id)
        out.append(
            {
                "terminal_id": row.terminal_id,
                "priority": row.priority,
                "label": row.label,
                "fiscal_terminal_id": row.fiscal_terminal_id,
                "fiscal_terminal_code": terminal.code if terminal else "",
                "fiscal_terminal_name": terminal.name if terminal else "",
                "fiscal_terminal_status": terminal.status if terminal else "MISSING",
                "fiscal_terminal_enabled": bool(terminal.enabled) if terminal else False,
                "bound_by": row.bound_by,
                "bound_at": row.bound_at.isoformat() if row.bound_at else None,
            }
        )
    return out


def bind_workstation(
    session: Session,
    *,
    workstation_id: str,
    fiscal_terminal_id: int,
    label: str = "",
    actor: str = "",
    priority: int = 1,
) -> FiscalTerminalBinding:
    """把工位绑到税控机；已绑过就是换绑，不新增第二行。

    解绑不删行、绑新机才换 fiscal_terminal_id —— 保留 bound_at 方便追"什么时候换的"。
    """
    wifi = (workstation_id or "").strip()
    if not wifi:
        raise FiscalDomainError(
            "FISCAL_WORKSTATION_REQUIRED",
            "Falta el identificador de la caja (terminal_id).",
            400,
        )
    terminal = get_terminal(session, fiscal_terminal_id)
    if not terminal.enabled:
        raise FiscalDomainError(
            "FISCAL_TERMINAL_DISABLED",
            f"Terminal fiscal '{terminal.code}' está deshabilitado.",
            409,
        )
    slot = 1 if int(priority) <= 1 else 2
    row = get_binding(session, wifi, priority=slot)
    if row is None:
        row = FiscalTerminalBinding(
            terminal_id=wifi,
            priority=slot,
            label=(label or "").strip()[:100],
            fiscal_terminal_id=terminal.id,
            bound_by=actor or None,
            bound_at=_now_ve(),
            updated_at=_now_ve(),
        )
    else:
        row.fiscal_terminal_id = terminal.id
        if label:
            row.label = label.strip()[:100]
        row.bound_by = actor or row.bound_by
        row.updated_at = _now_ve()
    session.add(row)
    session.flush()
    return row


def unbind_workstation(
    session: Session, workstation_id: str, priority: Optional[int] = None
) -> bool:
    """解绑；带 priority 只解那一格，不带就解掉整个工位。

    解完没有绑定就回落默认终端，不会把收银台卡死。
    """
    wifi = (workstation_id or "").strip()
    if not wifi:
        return False
    statement = select(FiscalTerminalBinding).where(FiscalTerminalBinding.terminal_id == wifi)
    if priority is not None:
        statement = statement.where(FiscalTerminalBinding.priority == int(priority))
    rows = list(session.exec(statement).all())
    if not rows:
        return False
    for row in rows:
        session.delete(row)
    session.flush()
    return True


def resolve_workstation_terminal(
    session: Session,
    *,
    fiscal_terminal_id: Optional[int] = None,
    workstation_id: Optional[str] = None,
) -> FiscalTerminal:
    """开票/打报表时"这次用哪台税控机"的唯一裁决点。

    顺序：
      1. 调用方显式指定了终端 → 用它（后台补开、指定终端重打）
      2. 当前工位有绑定 → 用绑定的那台；那台被停用就报错，绝不偷偷换机器
         （换了机器发票号会串，宁可不打）
      3. 没绑定 → 回落全店默认终端；没有默认就用 Mock
    """
    if fiscal_terminal_id is not None:
        return get_terminal(session, fiscal_terminal_id)

    wifi = workstation_id if workstation_id is not None else workstation_id_of_request()
    bindings = list_workstation_bindings(session, wifi or "")
    if bindings:
        missing: list[str] = []
        disabled: list[str] = []
        # 主机优先；主机停用/被删就顺位到备机，而不是整台收银机瘫掉
        for binding in bindings:
            terminal = session.get(FiscalTerminal, binding.fiscal_terminal_id)
            if terminal is None:
                missing.append(str(binding.fiscal_terminal_id))
                continue
            if not terminal.enabled:
                disabled.append(terminal.code)
                continue
            return terminal
        if disabled:
            raise FiscalDomainError(
                "FISCAL_TERMINAL_DISABLED",
                f"La caja '{wifi}' no tiene ningún terminal habilitado ({', '.join(disabled)}).",
                409,
            )
        raise FiscalDomainError(
            "FISCAL_TERMINAL_NOT_FOUND",
            f"La caja '{wifi}' apunta a terminales que ya no existen ({', '.join(missing)}).",
            409,
        )

    return get_terminal(session, None)


def standby_terminal_for(
    session: Session, workstation_id: str, *, exclude_id: Optional[int] = None
) -> Optional[FiscalTerminal]:
    """开票连线失败时的备机：同工位里下一台启用的、不是刚失败的那台。"""
    for binding in list_workstation_bindings(session, workstation_id):
        if exclude_id is not None and binding.fiscal_terminal_id == exclude_id:
            continue
        terminal = session.get(FiscalTerminal, binding.fiscal_terminal_id)
        if terminal is not None and terminal.enabled:
            return terminal
    return None


def upsert_terminal(
    session: Session,
    *,
    code: str,
    name: str,
    driver_key: str,
    store_id: Optional[int] = None,
    port: Optional[str] = None,
    fiscal_serial: Optional[str] = None,
    cashier_secret: Optional[str] = None,
    payment_methods: Optional[dict[str, str]] = None,
    allow_z: bool = False,
    mode: Optional[str] = None,
    is_default: bool = True,
    enabled: bool = True,
    agent_url: Optional[str] = None,
    agent_key: Optional[str] = None,
    upstream_driver_key: Optional[str] = None,
) -> FiscalTerminal:
    """创建/更新终端配置；真实驱动只从 connection_config 取连接参数。"""
    code = (code or "").strip()
    if not code:
        raise FiscalDomainError("FISCAL_TERMINAL_CODE_REQUIRED", "El código del terminal es obligatorio.")
    if driver_key == DRIVER_MOCK:
        raise FiscalDomainError(
            "FISCAL_MOCK_TERMINAL_RESERVED",
            "El terminal Mock se crea automáticamente; registre un driver real.",
        )

    existing = session.exec(
        select(FiscalTerminal).where(FiscalTerminal.code == code)
    ).first()
    existing_config = terminal_config(existing) if existing is not None else {}
    is_agent = driver_key == DRIVER_AGENT
    resolved_agent_url = (agent_url if agent_url is not None else existing_config.get("agent_url") or "")
    if is_agent:
        # Agent 型终端没有本地串口：要求的是收银机上那个代理的地址。
        if not str(resolved_agent_url or "").strip():
            raise FiscalDomainError(
                "FISCAL_AGENT_URL_NOT_CONFIGURED",
                "El terminal por agente requiere connection_config.agent_url.",
                400,
            )
    elif not (port or "").strip():
        raise FiscalDomainError(
            "FISCAL_PORT_NOT_CONFIGURED",
            "El terminal real requiere connection_config.port.",
            400,
        )
    try:
        capabilities = asdict(get_driver_capabilities(driver_key))
    except Exception as exc:
        raise FiscalDomainError("UNSUPPORTED_FISCAL_DRIVER", str(exc), 400) from exc

    terminal = existing
    if terminal and terminal.driver_key == DRIVER_MOCK:
        raise FiscalDomainError(
            "FISCAL_TERMINAL_CODE_RESERVED",
            "MOCK-01 está reservado para el terminal simulado.",
            409,
        )
    if terminal is None:
        terminal = FiscalTerminal(code=code, name=name, driver_key=driver_key)
        session.add(terminal)

    resolved_mode = (mode or str(existing_config.get("mode") or "")).strip().lower()
    if not resolved_mode:
        # 只有 PP9 这类分训练/正式模式的机型需要显式声明；默认训练，宁可多问一次，
        # 也不要在没确认注册状态的情况下把票当正式票打出去。
        resolved_mode = "training"
    config: dict[str, Any] = {
        "port": (port or "").strip(),
        "cashier_secret": (
            cashier_secret
            if cashier_secret is not None
            else str(existing_config.get("cashier_secret") or "")
        ),
        "allow_z": bool(allow_z),
        "mode": resolved_mode,
        "payment_methods": (
            payment_methods
            if payment_methods is not None
            else existing_config.get("payment_methods") or {}
        ),
        # 写进机器的名称快照，保存终端时不能被抹掉。
        "payment_method_names": existing_config.get("payment_method_names") or {},
    }
    if is_agent:
        # 代理连接的三件套必须显式落进 config，否则下次保存会把 agent_key 抹掉，
        # 收银机上的 Agent 下个心跳就被 401 打回。
        config["agent_url"] = str(resolved_agent_url or "").strip()
        config["agent_key"] = (
            agent_key
            if agent_key is not None
            else str(existing_config.get("agent_key") or "")
        )
        config["upstream_driver_key"] = (
            str(upstream_driver_key or "").strip()
            or str(existing_config.get("upstream_driver_key") or "").strip()
        )
    terminal.name = name.strip() or code
    terminal.driver_key = driver_key
    terminal.fiscal_serial = (fiscal_serial or "").strip() or None
    terminal.connection_type = str(capabilities.get("connection_type") or "serial")
    terminal.connection_config = json.dumps(config, ensure_ascii=False)
    terminal.capabilities = json.dumps(capabilities, ensure_ascii=False, default=str)
    terminal.enabled = bool(enabled)
    terminal.is_default = bool(is_default)
    if store_id is not None:
        terminal.store_id = int(store_id)
    elif terminal.store_id is None:
        try:
            from app.services.tax_store_scope import get_default_store_id

            terminal.store_id = get_default_store_id(session)
        except Exception:
            terminal.store_id = None
    terminal.updated_at = _now_ve()
    if terminal.status == "DISABLED":
        terminal.status = TERMINAL_STATUS_READY
    session.add(terminal)

    session.flush()
    if terminal.id is None:
        raise FiscalDomainError("FISCAL_TERMINAL_ID_MISSING", "No se pudo crear el terminal.", 500)
    if is_default:
        # 同一门店内只保留一台默认终端；不同门店各有一台默认主机。
        for other in session.exec(
            select(FiscalTerminal).where(FiscalTerminal.id != terminal.id)
        ).all():
            same_store = (other.store_id or None) == (terminal.store_id or None)
            if other.is_default and same_store:
                other.is_default = False
                session.add(other)
    session.flush()
    return terminal


def _order_invoice_lines(order: Order, session: Session) -> tuple[list[FiscalDocumentLine], dict[str, Decimal]]:
    """把订单明细换算成税控行；unit_price_bs 为不含 IVA 的单价。

    部分退款后开票只能开剩下的货：按行剩余数量比例折 base/tax，
    整行退完的直接不出发票行，避免多开金额与多计 IVA。
    """
    rate = Decimal(str(order.bcv_rate or 0))
    items = list(
        session.exec(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    )
    base_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    exempt_total = Decimal("0.00")
    lines: list[FiscalDocumentLine] = []
    for item in items:
        ordered_qty = Decimal(str(item.quantity or 0))
        refunded_qty = Decimal(str(getattr(item, "refunded_quantity", 0) or 0))
        quantity = ordered_qty - refunded_qty
        if quantity <= 0 or ordered_qty <= 0:
            continue
        ratio = quantity / ordered_qty
        base_bs = _dec(Decimal(str(item.base_subtotal_usd or 0)) * ratio * rate)
        tax_bs = _dec(Decimal(str(item.tax_subtotal_usd or 0)) * ratio * rate)
        unit_price_bs = _dec(base_bs / quantity) if quantity > 0 else _dec(item.price_usd or 0)
        tax_rate = _dec4(item.tax_rate or 0)
        is_exempt = tax_rate <= 0
        lines.append(
            FiscalDocumentLine(
                document_id=0,
                line_no=len(lines) + 1,
                order_item_id=item.id,
                part_id=item.part_id,
                description=item.name,
                quantity=quantity,
                unit_price_bs=unit_price_bs,
                discount_bs=_dec(0),
                tax_code="EXEMPT" if is_exempt else "IVA",
                tax_rate=tax_rate,
                base_bs=base_bs,
                tax_bs=tax_bs,
                igtf_bs=_dec(0),
                total_bs=base_bs + tax_bs,
                is_exempt=is_exempt,
                source_line_id=item.id,
            )
        )
        # La base imponible y las ventas exentas son columnas excluyentes del
        # Libro de Ventas: no se puede sumar dos veces la misma línea exenta.
        if is_exempt:
            exempt_total += base_bs
        else:
            base_total += base_bs
        tax_total += tax_bs
    return lines, {
        "base_total": base_total,
        "tax_total": tax_total,
        "exempt_total": exempt_total,
    }


def _allocate_line_rounding(
    lines: list[FiscalDocumentLine],
    totals: dict[str, Decimal],
    *,
    total_bs: Decimal,
    igtf_total_bs: Decimal,
) -> Decimal:
    """Absorbe el redondeo del documento en una línea (normalmente ±0.01).

    Cada línea se cuantifica a Bs antes de sumar; el total del documento se
    cuantifica aparte desde el total USD. Sin esta asignación, el Libro de
    Ventas rechaza la línea con TOTAL_MISMATCH y no deja bloquear el período.
    El residuo se absorbe en el IVA de las líneas gravadas (de mayor base
    primero) y, si no alcanza, en la base; en un documento totalmente exento
    va a la base exenta.
    """
    diff = (
        total_bs
        - (
            totals["base_total"]
            + totals["tax_total"]
            + totals["exempt_total"]
            + igtf_total_bs
        )
    ).quantize(Decimal("0.01"))
    if diff == 0 or not lines:
        return diff
    taxable = sorted(
        (
            line
            for line in lines
            if not line.is_exempt and (line.base_bs or 0) > 0
        ),
        key=lambda item: item.base_bs or Decimal("0"),
        reverse=True,
    )
    remaining = diff
    for line in taxable:
        if remaining == 0:
            break
        current = line.tax_bs or Decimal("0")
        take = remaining if remaining > 0 else max(remaining, -current)
        if take == 0:
            continue
        line.tax_bs = (current + take).quantize(Decimal("0.01"))
        line.total_bs = ((line.total_bs or 0) + take).quantize(Decimal("0.01"))
        totals["tax_total"] = (totals["tax_total"] + take).quantize(Decimal("0.01"))
        remaining = (remaining - take).quantize(Decimal("0.01"))
    if remaining != 0:
        # Residuo extremo (muchas líneas diminutas): se absorbe en la base.
        for line in sorted(
            lines,
            key=lambda item: item.base_bs or Decimal("0"),
            reverse=True,
        ):
            if remaining == 0:
                break
            current = line.base_bs or Decimal("0")
            if current <= 0:
                continue
            take = remaining if remaining > 0 else max(remaining, -current)
            line.base_bs = (current + take).quantize(Decimal("0.01"))
            line.total_bs = ((line.total_bs or 0) + take).quantize(Decimal("0.01"))
            key = "exempt_total" if line.is_exempt else "base_total"
            totals[key] = (totals[key] + take).quantize(Decimal("0.01"))
            remaining = (remaining - take).quantize(Decimal("0.01"))
    return diff


# 美元收款必须落在 20–24：只有这些槽位机器才会算 IGTF（3%）。
# 参见 The Factory HKA 技术支持确认 + 同型号票面样张。
_DEFAULT_PAYMENT_CODES = {
    "cash": "01",
    "cash_usd": "20",
    "cash_bs": "01",
    "card": "02",
    "card_pos": "02",
    "pago_movil": "03",
    "transfer": "04",
    "transfer_usd": "21",
}


def _payment_bucket(value: str | None) -> str:
    text = (value or "").strip().lower()
    if "biopago" in text or "bio_pago" in text or "bio pago" in text:
        return "card"
    if "pago" in text or "movil" in text or "móvil" in text:
        return "pago_movil"
    if "card" in text or "tarjeta" in text or "punto" in text or "pos" in text:
        return "card"
    if "transfer" in text:
        if "usd" in text or "dolar" in text or "dólar" in text or "divisa" in text:
            return "transfer_usd"
        return "transfer"
    if "usd" in text or "dolar" in text or "dólar" in text:
        return "cash_usd"
    if "bs" in text:
        return "cash_bs"
    return "cash"


def _payment_code(terminal: FiscalTerminal, bucket: str) -> str:
    try:
        config = json.loads(terminal.connection_config or "{}")
    except (TypeError, ValueError):
        config = {}
    methods = config.get("payment_methods") if isinstance(config, dict) else None
    if isinstance(methods, dict):
        if bucket in methods and str(methods[bucket]).strip():
            return str(methods[bucket]).strip()
        if bucket == "cash_bs" and str(methods.get("cash", "")).strip():
            return str(methods["cash"]).strip()
        if bucket == "card_pos" and str(methods.get("card", "")).strip():
            return str(methods["card"]).strip()
    return _DEFAULT_PAYMENT_CODES.get(bucket, "01")


def _payment_entries(order: Order, terminal: FiscalTerminal, total_bs: Decimal) -> list[dict[str, Any]]:
    """把 POS 的混合支付快照换算成 HKA 的 [method_code, amount_bs]。"""
    rate = Decimal(str(order.bcv_rate or 0))
    splits: dict[str, Any] = {}
    if order.payment_splits:
        try:
            loaded = json.loads(order.payment_splits)
            if isinstance(loaded, dict):
                splits = loaded
        except (TypeError, ValueError):
            splits = {}

    entries: list[dict[str, Any]] = []
    if splits:
        buckets: list[tuple[str, Decimal]] = []
        try:
            cash_usd = Decimal(str(splits.get("cashUsd", 0) or 0))
            cash_bs = Decimal(str(splits.get("cashBs", 0) or 0))
            card_bs = Decimal(str(splits.get("cardPos", 0) or 0))
            bio_bs = Decimal(str(splits.get("biopago", 0) or 0))
            pago_bs = Decimal(str(splits.get("pagoMovil", 0) or 0))
        except (InvalidOperation, TypeError, ValueError):
            cash_usd = cash_bs = card_bs = bio_bs = pago_bs = Decimal("0.00")
        if cash_usd > 0:
            buckets.append(("cash_usd", _dec(cash_usd * rate)))
        if cash_bs > 0:
            buckets.append(("cash_bs", _dec(cash_bs)))
        if card_bs > 0:
            buckets.append(("card", _dec(card_bs)))
        if bio_bs > 0:
            # Biopago 是生物识别卡支付，税控机按 tarjeta 渠道入账。
            buckets.append(("card", _dec(bio_bs)))
        if pago_bs > 0:
            buckets.append(("pago_movil", _dec(pago_bs)))
        for bucket, amount in buckets:
            if amount > 0:
                entries.append(
                    {
                        "method_code": _payment_code(terminal, bucket),
                        "amount_bs": str(amount),
                    }
                )

    if not entries:
        bucket = _payment_bucket(order.payment_method)
        entries = [
            {
                "method_code": _payment_code(terminal, bucket),
                "amount_bs": str(_dec(total_bs)),
            }
        ]

    # 混合支付的四舍五入差额放到最后一笔，避免 HKA 校验 payments 合计失败。
    paid = sum((Decimal(entry["amount_bs"]) for entry in entries), Decimal("0.00"))
    # 审计批次4（T1 测试暴露）：部分退款后开票，支付快照是退前毛值、
    # 发票总额是退后净额——必须把支付明细按净额比例缩下来，否则机器拒收。
    if paid > 0 and total_bs > 0 and paid > total_bs:
        ratio = total_bs / paid
        for entry in entries:
            entry["amount_bs"] = str(_dec(Decimal(entry["amount_bs"]) * ratio))
        paid = sum((Decimal(entry["amount_bs"]) for entry in entries), Decimal("0.00"))
    difference = _dec(total_bs) - _dec(paid)
    if abs(difference) > Decimal("0.05"):
        # 只吸收分位四舍五入；差得多说明 POS 拆分和订单总额不同源，不能静默放过。
        raise FiscalDomainError(
            "FISCAL_PAYMENT_MISMATCH",
            f"La suma de pagos ({paid}) no coincide con el total ({total_bs}).",
            409,
        )
    if difference != 0:
        entries[-1]["amount_bs"] = str(_dec(Decimal(entries[-1]["amount_bs"]) + difference))
    if Decimal(entries[-1]["amount_bs"]) <= 0:
        raise FiscalDomainError(
            "FISCAL_PAYMENT_INVALID",
            "La suma de pagos no cubre el total de la factura.",
            409,
        )
    return entries


def build_hka_invoice_payload(
    session: Session,
    order: Order,
    lines: list[FiscalDocumentLine],
    terminal: FiscalTerminal,
) -> dict[str, Any]:
    """构造 HKA80 标准单据，不触碰串口，便于单测。"""
    if not (order.client_rif or "").strip():
        raise FiscalDomainError(
            "FISCAL_CLIENT_RIF_REQUIRED",
            "La factura fiscal requiere RIF del cliente.",
            400,
        )
    refunded_usd, _returned_usd = _refund_totals(session, order)
    gross_total_usd = _dec(order.total_usd)
    net_total_usd = _dec(gross_total_usd - refunded_usd)
    rate = Decimal(str(order.bcv_rate or 0))
    total_bs = _dec(net_total_usd * rate)
    # IGTF 由机器按外币收款（20–24）自算 3%；服务层只校验客户身份与 Flag。
    # 部分退款要按剩余占比同步缩，否则发票 IGTF 会按已退部分多收。
    igtf_usd = Decimal(str(order.igtf_amount_usd or 0))
    if gross_total_usd > 0 and refunded_usd > 0:
        igtf_usd = igtf_usd * net_total_usd / gross_total_usd
    igtf_bs = _dec(igtf_usd * rate)

    client = session.get(Client, order.client_id) if order.client_id else None
    client_address = (order.delivery_address or (client.address if client else "") or "").strip()
    tax_lines = []
    for line in lines:
        raw_rate = Decimal(str(line.tax_rate or 0))
        tax_percent = raw_rate * 100 if raw_rate <= 1 else raw_rate
        tax_lines.append(
            {
                "description": line.description,
                "quantity": format_qty(line.quantity),
                "unit_price_bs": str(_dec(line.unit_price_bs)),
                "tax_rate": str(tax_percent.quantize(Decimal("0.01"))),
                "base_bs": str(_dec(line.base_bs)),
                "tax_bs": str(_dec(line.tax_bs)),
            }
        )
    return {
        "order_id": order.id,
        "order_no": order.order_no,
        "client_rif": order.client_rif.strip(),
        "client_name": order.client_name,
        "client_address": client_address,
        "currency": "VES",
        "bcv_rate": str(Decimal(str(order.bcv_rate or 0))),
        "lines": tax_lines,
        "payments": _payment_entries(order, terminal, total_bs),
        "total_bs": str(total_bs),
        "discount_total_bs": "0.00",
    }


def _classify_driver_error(
    exc: FiscalDriverError, terminal: Optional[FiscalTerminal] = None
) -> tuple[str, str, bool]:
    """把驱动异常映射为 FiscalDocument 状态。

    只有“确定没有发出去”的失败才允许重试；NAK、超时、S1 未确认都可能
    已经产生纸质单据，因此一律进入 UNKNOWN，等待人工核对。
    """
    if isinstance(exc, FiscalTimeoutError):
        return FISCAL_STATUS_UNKNOWN, "TIMEOUT_UNKNOWN", False
    if isinstance(exc, FiscalProtocolError):
        return FISCAL_STATUS_UNKNOWN, exc.code or "MACHINE_REJECTED", False
    if isinstance(exc, FiscalConnectionError):
        # 审计批次4.12 #1/#2：HTTP Agent 链路「连接失败」无法证明没出票——
        # Agent 先出票后应答，应答丢失即表现为连接错误。此时必须按 UNKNOWN
        # 处理并禁止重试/自动切机，否则同一订单会在两台机器各出一张票。
        if terminal is not None and terminal.driver_key == "agent":
            return FISCAL_STATUS_UNKNOWN, "CONNECTION_UNKNOWN", False
        return FISCAL_STATUS_FAILED, exc.code or "CONNECTION", True
    if isinstance(exc, FiscalNotImplementedError):
        return FISCAL_STATUS_FAILED, exc.code or "NOT_IMPLEMENTED", False
    if exc.code in {
        "NOT_READY",
        "FISCAL_TRANSACTION_OPEN",
        "FISCAL_PORT_NOT_CONFIGURED",
        "INVALID_TERMINAL_CONFIG",
        # 模式不符时一条命令都没发出去，重试是安全的。
        "MODE_MISMATCH_TRAINING",
        "MODE_MISMATCH_FISCAL",
    }:
        return FISCAL_STATUS_FAILED, exc.code, True
    return FISCAL_STATUS_UNKNOWN, exc.code or "DRIVER_ERROR", False


def issue_order_invoice(
    session: Session,
    order: Order,
    *,
    actor: str,
    actor_role: str = "system",
    terminal_id: Optional[int] = None,
    reason: Optional[str] = None,
    outcome: str = "success",
    audit_action: Optional[str] = None,
) -> FiscalDocument:
    """统一入口：Mock 走旧实现；真实终端走 driver + 同一 FiscalDocument 状态机。

    terminal_id 为空时按工位绑定解析，不再一律落到默认终端：一台收银机
    绑了哪台税控机就打哪台，没绑才回落默认（单终端门店行为不变）。
    """
    terminal = resolve_workstation_terminal(session, fiscal_terminal_id=terminal_id)
    if terminal.driver_key == DRIVER_MOCK:
        return issue_mock_invoice(
            session,
            order,
            actor=actor,
            reason=reason,
            outcome=outcome,
        )
    if outcome != "success":
        raise FiscalDomainError(
            "REAL_DRIVER_OUTCOME_FORBIDDEN",
            "El resultado simulado solo aplica al terminal Mock.",
            400,
        )
    doc = issue_real_invoice(
        session,
        order,
        terminal=terminal,
        actor=actor,
        actor_role=actor_role,
        reason=reason,
        audit_action=audit_action,
    )

    # 主备切换：只有"确定没打出去"的连线失败才切备机。
    # 超时/协议错误一律进 UNKNOWN 等人工核对——那台机器可能已经出票了，
    # 这时换一台再打就是两张发票，比停机更糟。
    if doc.status == FISCAL_STATUS_FAILED and (doc.error_code or "") == "CONNECTION":
        standby = standby_terminal_for(
            session,
            workstation_id_of_request(),
            exclude_id=terminal.id,
        )
        if standby is not None and standby.driver_key != DRIVER_MOCK:
            log_action(
                session,
                actor,
                actor_role,
                "FISCAL_FAILOVER",
                audit_detail(
                    '{code} sin conexión; se reintenta en {code2}',
                    code=terminal.code,
                    code2=standby.code,
                ),
            )
            session.add(
                FiscalEvent(
                    terminal_id=standby.id,
                    document_id=doc.id,
                    order_id=order.id,
                    event_type="FISCAL_FAILOVER",
                    payload=json.dumps(
                        {"primary": terminal.code, "standby": standby.code},
                        ensure_ascii=False,
                    ),
                    actor=actor,
                )
            )
            session.commit()
            # 主机失败记录保留 FAILED/CONNECTION；备机另起一张单据（审计 #3）。
            doc = issue_real_invoice(
                session,
                order,
                terminal=standby,
                actor=actor,
                actor_role=actor_role,
                reason=reason,
                audit_action=audit_action,
                new_document=True,
            )

    return doc


def issue_real_invoice(
    session: Session,
    order: Order,
    *,
    terminal: FiscalTerminal,
    actor: str,
    actor_role: str = "system",
    reason: Optional[str] = None,
    audit_action: Optional[str] = None,
    new_document: bool = False,
) -> FiscalDocument:
    """真实驱动开票：先落 SENDING 审计，再发命令，结果按契约落库。"""
    if order.status in {"CANCELLED", "REFUNDED"}:
        raise FiscalDomainError("ORDER_NOT_INVOICEABLE", "La orden no permite facturación.", 409)
    if order.billing_status in {BILLING_INVOICED, BILLING_INVOICED_LATER}:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)
    _assert_fully_paid(session, order)

    existing = session.exec(
        select(FiscalDocument).where(
            FiscalDocument.order_id == order.id,
            FiscalDocument.document_type == FISCAL_DOC_INVOICE,
            FiscalDocument.status != "VOIDED",
        )
    ).first()
    if existing and existing.status == FISCAL_STATUS_ISSUED:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)
    if existing and existing.status == FISCAL_STATUS_UNKNOWN:
        raise FiscalDomainError(
            "FISCAL_UNKNOWN_RECONCILIATION",
            "La factura quedó en UNKNOWN; confirme en la máquina o registre el número real antes de continuar.",
            409,
        )
    if existing and existing.status == FISCAL_STATUS_TEST_ISSUED:
        # 训练票留在历史里；正式票另起一张单据，不能覆盖测试票的号码与时间。
        existing = None
    if existing and existing.status not in {FISCAL_STATUS_FAILED, FISCAL_STATUS_DRAFT}:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)

    if new_document:
        # 审计批次4.12 #3：failover 时主机失败记录保留原状，另起一张单据，
        # 不再覆盖 terminal_id 抹掉主机痕迹。
        existing = None

    lines, totals = _order_invoice_lines(order, session)
    if not lines:
        raise FiscalDomainError("FISCAL_ORDER_EMPTY", "La orden no tiene líneas para facturar.", 409)
    rate = Decimal(str(order.bcv_rate or 0))
    # 审计批次4 T1：部分退款后补开正单，单据头必须与发给机器的 payload 同口径
    #（退后净额），否则 doc.base+tax+igtf ≠ doc.total_bs，税务台账自相矛盾。
    refunded_usd, _returned_usd = _refund_totals(session, order)
    gross_usd = _dec(order.total_usd)
    net_usd = _dec(gross_usd - refunded_usd)
    total_bs = _dec(net_usd * rate)
    igtf_usd = Decimal(str(order.igtf_amount_usd or 0))
    if gross_usd > 0 and refunded_usd > 0:
        igtf_usd = igtf_usd * net_usd / gross_usd
    igtf_total_bs = _dec(igtf_usd * rate)
    discount_total_bs = _dec((order.discount_amount_usd or 0) * float(rate))
    _allocate_line_rounding(
        lines, totals, total_bs=total_bs, igtf_total_bs=igtf_total_bs
    )
    payload = build_hka_invoice_payload(session, order, lines, terminal)

    if existing:
        doc = existing
        doc.attempt_count = int(doc.attempt_count or 0) + 1
    else:
        # 同一订单可能先有一张训练票再开正式票；幂等键必须唯一，所以带上已有张数。
        prior_docs = session.exec(
            select(FiscalDocument).where(
                FiscalDocument.order_id == order.id,
                FiscalDocument.document_type == FISCAL_DOC_INVOICE,
            )
        ).all()
        key_suffix = "" if not prior_docs else f":{len(prior_docs) + 1}"
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=order.id,
            document_type=FISCAL_DOC_INVOICE,
            status=FISCAL_STATUS_SENDING,
            idempotency_key=(
                f"{terminal.driver_key}:{terminal.code}:{order.id}:invoice{key_suffix}"
            ),
            currency="VES",
            bcv_rate=rate,
            attempt_count=1,
        )
        session.add(doc)

    doc.terminal_id = terminal.id
    doc.status = FISCAL_STATUS_SENDING
    doc.error_code = None
    doc.error_message = None
    doc.retryable = False
    doc.fiscal_invoice_no = None
    doc.fiscal_control_no = None
    doc.fiscal_issued_at = None
    doc.manual_entered_by = None
    doc.manual_reason = None
    doc.client_name = order.client_name
    doc.client_rif = order.client_rif
    doc.client_tax_agent_type = _order_client_tax_agent_type(session, order)
    doc.base_total_bs = totals["base_total"]
    doc.tax_total_bs = totals["tax_total"]
    doc.igtf_total_bs = igtf_total_bs
    doc.exempt_total_bs = totals["exempt_total"]
    doc.discount_total_bs = discount_total_bs
    doc.total_bs = total_bs
    doc.total_usd_reference = net_usd
    doc.request_payload = json.dumps(payload, ensure_ascii=False, default=str)
    session.add(doc)
    session.flush()

    for old_line in session.exec(
        select(FiscalDocumentLine).where(FiscalDocumentLine.document_id == doc.id)
    ).all():
        session.delete(old_line)
    session.flush()
    for line in lines:
        line.document_id = doc.id
        session.add(line)
    session.flush()

    # 必须在发命令前提交 SENDING，否则进程崩溃会丢掉“可能已出票”的审计。
    session.commit()
    session.refresh(doc)

    def _audit_invoice() -> None:
        action = audit_action or {
            FISCAL_STATUS_ISSUED: "FISCAL_INVOICE_ISSUED",
            FISCAL_STATUS_TEST_ISSUED: "FISCAL_INVOICE_TEST",
            FISCAL_STATUS_FAILED: "FISCAL_INVOICE_FAILED",
            FISCAL_STATUS_UNKNOWN: "FISCAL_INVOICE_UNKNOWN",
        }.get(doc.status, "FISCAL_INVOICE_ATTEMPTED")
        suffix = f" · {doc.fiscal_invoice_no}" if doc.fiscal_invoice_no else ""
        log_action(
            session,
            actor,
            actor_role,
            action,
            audit_detail(
                '{status} para {order_no}{suffix}',
                status=doc.status,
                order_no=order.order_no,
                suffix=suffix,
            ),
        )

    driver = None
    restore_flag: Optional[str] = None
    try:
        driver = build_driver(terminal)
        if igtf_total_bs != 0:
            # IGTF 只对 SENIAT 特殊/代扣身份开征；不能只看旧布尔，
            # 否则 STATE / PRECIOUS_METALS 客户会被误拦。
            client = session.get(Client, order.client_id) if order.client_id else None
            if _client_tax_agent_type(client) not in SPECIAL_TAX_AGENT_TYPES:
                raise FiscalDomainError(
                    "FISCAL_IGTF_REQUIRES_SPECIAL_TAXPAYER",
                    "La factura lleva IGTF pero el cliente no está marcado como "
                    "contribuyente especial.",
                    409,
                )
            if hasattr(driver, "program_flag"):
                current = driver.read_flags().get("50")
                if current != "01":
                    driver.program_flag(50, "01")
                    restore_flag = current or "00"
        result = driver.issue_invoice(payload)
    except FiscalDriverError as exc:
        status, error_code, retryable = _classify_driver_error(exc, terminal)
        doc.status = status
        doc.error_code = error_code
        doc.error_message = reason or exc.message
        doc.retryable = retryable
        doc.response_payload = json.dumps(
            {"driver": terminal.driver_key, "error_code": error_code, "error": exc.message},
            ensure_ascii=False,
        )
        terminal.status = TERMINAL_STATUS_OFFLINE if status == FISCAL_STATUS_FAILED else terminal.status
        terminal.last_status_at = _now_ve()
        session.add(doc)
        session.add(terminal)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=order.id,
                event_type=f"{terminal.driver_key.upper()}_INVOICE_{status}",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _audit_invoice()
        session.commit()
        return doc
    except ValueError as exc:
        doc.status = FISCAL_STATUS_FAILED
        doc.error_code = "INVALID_INVOICE_PAYLOAD"
        doc.error_message = reason or str(exc)
        doc.retryable = True
        doc.response_payload = json.dumps(
            {"driver": terminal.driver_key, "error_code": doc.error_code, "error": str(exc)},
            ensure_ascii=False,
        )
        session.add(doc)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=order.id,
                event_type=f"{terminal.driver_key.upper()}_INVOICE_FAILED",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _audit_invoice()
        session.commit()
        return doc
    except Exception as exc:
        # 未预期异常发生在串口写入之后，不能假设没有出票。
        doc.status = FISCAL_STATUS_UNKNOWN
        doc.error_code = "UNEXPECTED_DRIVER_ERROR"
        doc.error_message = reason or f"{type(exc).__name__}: {exc}"
        doc.retryable = False
        doc.response_payload = json.dumps(
            {"driver": terminal.driver_key, "error_code": doc.error_code, "error": doc.error_message},
            ensure_ascii=False,
        )
        session.add(doc)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=order.id,
                event_type=f"{terminal.driver_key.upper()}_INVOICE_UNKNOWN",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _audit_invoice()
        session.commit()
        return doc
    finally:
        if driver is not None and restore_flag is not None:
            # 单据刚关单时机器仍在出纸，直接写 flag 会被拒（机器报告"有单据打开"），
            # 那样 Flag 50 就永久停在 01。先等回待机，写完回读确认。
            try:
                if hasattr(driver, "wait_until_ready"):
                    driver.wait_until_ready(30.0)
                driver.program_flag(50, restore_flag)
                if hasattr(driver, "read_flags"):
                    current = driver.read_flags().get("50")
                    if current != restore_flag:
                        log_action(
                            session,
                            username="sistema",
                            role="system",
                            action="fiscal.igtf.flag_restore_failed",
                            details=audit_detail(
                                "Restauración del flag 50 fallida: terminal {terminal_id}, "
                                "pedido {order_id}, esperado {expected}, actual {actual}",
                                terminal_id=terminal.id,
                                order_id=order.id,
                                expected=restore_flag,
                                actual=current,
                            ),
                        )
                        session.commit()
            except Exception as exc:
                logger.warning(
                    "Failed to restore fiscal flag 50 after invoice "
                    "(terminal_id=%s, order_id=%s, expected=%s): %s",
                    terminal.id,
                    order.id,
                    restore_flag,
                    exc,
                )
        if driver is not None:
            try:
                driver.close()
            except Exception as exc:
                logger.debug(
                    "Failed to close fiscal driver after invoice (terminal_id=%s, order_id=%s): %s",
                    terminal.id,
                    order.id,
                    exc,
                )

    if not result.success or not result.invoice_no:
        doc.status = FISCAL_STATUS_UNKNOWN
        doc.error_code = result.error_code or "INVOICE_NOT_CONFIRMED"
        doc.error_message = reason or result.error_message or "El driver no devolvió número de factura."
        doc.retryable = False
        doc.response_payload = json.dumps(
            {
                "driver": terminal.driver_key,
                "error_code": doc.error_code,
                "error": doc.error_message,
            },
            ensure_ascii=False,
        )
        session.add(doc)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=order.id,
                event_type=f"{terminal.driver_key.upper()}_INVOICE_UNKNOWN",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _audit_invoice()
        session.commit()
        return doc

    issued_at = result.issued_at or _now_ve()
    is_training = bool(getattr(result, "is_training", False))
    doc.status = FISCAL_STATUS_TEST_ISSUED if is_training else FISCAL_STATUS_ISSUED
    doc.fiscal_invoice_no = result.invoice_no
    doc.fiscal_control_no = result.control_no
    doc.fiscal_serial = result.fiscal_serial or terminal.fiscal_serial
    doc.fiscal_issued_at = issued_at
    doc.error_code = None
    doc.error_message = None
    doc.retryable = False
    doc.response_payload = json.dumps(
        {
            "driver": terminal.driver_key,
            "invoice_no": result.invoice_no,
            "control_no": result.control_no,
            "issued_at": issued_at.isoformat(),
            "total_bs": str(result.total_bs) if result.total_bs is not None else None,
            "training": is_training,
            "warnings": list(result.capability_warnings),
            "mock": False,
        },
        ensure_ascii=False,
    )
    if result.invoice_no and result.invoice_no != terminal.last_invoice_no:
        _record_sequence_gap(
            session, terminal, terminal.last_invoice_no, result.invoice_no,
            actor, order_id=order.id,
        )
    terminal.last_invoice_no = result.invoice_no or terminal.last_invoice_no
    terminal.status = TERMINAL_STATUS_READY
    terminal.last_status_at = _now_ve()
    if not is_training:
        # 训练票不是税务凭证：订单的 billing_status 必须留在 PENDING，
        # 否则这张订单再也不会出现在待开票队列里。
        order.billing_status = (
            BILLING_INVOICED_LATER
            if order.document_kind == DOCUMENT_KIND_INTERNAL
            else BILLING_INVOICED
        )
    session.add(doc)
    session.add(terminal)
    session.add(order)
    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            document_id=doc.id,
            order_id=order.id,
            event_type=f"{terminal.driver_key.upper()}_INVOICE_{doc.status}",
            payload=doc.response_payload,
            actor=actor,
        )
    )
    _audit_invoice()
    session.commit()
    return doc


def _abs_dec(value) -> Decimal:
    """金额绝对值，统一两位小数；贷项单在库里存负数，发给机器时全用正数。"""
    return _dec(abs(_dec(value)))


def _existing_credit_note(
    session: Session, parent_document_id: int
) -> Optional[FiscalDocument]:
    return session.exec(
        select(FiscalDocument)
        .where(
            FiscalDocument.parent_document_id == parent_document_id,
            FiscalDocument.document_type == FISCAL_DOC_CREDIT_NOTE,
            FiscalDocument.status != "VOIDED",
        )
        .order_by(FiscalDocument.id.asc())
    ).first()


def _credit_note_line_rows(
    session: Session, parent: FiscalDocument
) -> list[FiscalDocumentLine]:
    """把原发票行复制成红字行；数量保持正数，金额全部取负。"""
    parent_lines = list(
        session.exec(
            select(FiscalDocumentLine)
            .where(FiscalDocumentLine.document_id == parent.id)
            .order_by(FiscalDocumentLine.line_no.asc())
        ).all()
    )
    if not parent_lines:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_NO_LINES",
            "La factura afectada no tiene líneas para revertir.",
            409,
        )
    rows: list[FiscalDocumentLine] = []
    for index, line in enumerate(parent_lines, start=1):
        rows.append(
            FiscalDocumentLine(
                document_id=0,
                line_no=index,
                order_item_id=line.order_item_id,
                part_id=line.part_id,
                description=line.description,
                quantity=line.quantity,
                unit_price_bs=_abs_dec(line.unit_price_bs),
                discount_bs=-_abs_dec(line.discount_bs),
                tax_code=line.tax_code,
                tax_rate=line.tax_rate,
                base_bs=-_abs_dec(line.base_bs),
                tax_bs=-_abs_dec(line.tax_bs),
                igtf_bs=-_abs_dec(line.igtf_bs),
                total_bs=-_abs_dec(line.total_bs),
                is_exempt=line.is_exempt,
                source_line_id=line.id,
            )
        )
    return rows


def build_credit_note_payload(
    session: Session,
    parent: FiscalDocument,
    terminal: FiscalTerminal,
) -> dict[str, Any]:
    """构造 PP9 贷项单：必须带原发票号、日期和开票机注册号。"""
    if parent.document_type != FISCAL_DOC_INVOICE:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_PARENT_INVALID",
            "Solo una factura puede tener una nota de crédito.",
            409,
        )
    if parent.status not in {FISCAL_STATUS_ISSUED, FISCAL_STATUS_MANUAL_ENTERED}:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_PARENT_NOT_ISSUED",
            "La factura debe estar emitida para poder acreditarla.",
            409,
        )
    invoice_no = (parent.fiscal_invoice_no or "").strip()
    if not invoice_no:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_INVOICE_REQUIRED",
            "La factura afectada no tiene número fiscal.",
            409,
        )
    issued_at = parent.fiscal_issued_at
    if issued_at is None:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_DATE_REQUIRED",
            "La factura afectada no tiene fecha de emisión.",
            409,
        )
    affected_serial = (parent.fiscal_serial or terminal.fiscal_serial or "").strip()
    if not affected_serial or "?" in affected_serial:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_SERIAL_REQUIRED",
            "La factura afectada no tiene serial de registro válido.",
            409,
        )
    client_rif = (parent.client_rif or "").strip()
    client_name = (parent.client_name or "").strip()
    if not client_rif or not client_name:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_CLIENT_REQUIRED",
            "La factura afectada no tiene RIF o razón social del cliente.",
            409,
        )

    try:
        original_payload = json.loads(parent.request_payload or "{}")
    except (TypeError, ValueError):
        original_payload = {}
    raw_payments = (
        original_payload.get("payments") if isinstance(original_payload, dict) else None
    )
    if not isinstance(raw_payments, list) or not raw_payments:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_PAYMENTS_MISSING",
            "La factura original no tiene detalle de pagos; no se puede revertir en la máquina.",
            409,
        )
    payments: list[dict[str, str]] = []
    for index, item in enumerate(raw_payments, start=1):
        if not isinstance(item, dict):
            raise FiscalDomainError(
                "FISCAL_CREDIT_NOTE_PAYMENTS_INVALID",
                f"Pago {index} de la factura original inválido.",
                409,
            )
        method_code = str(
            item.get("method_code") or item.get("method") or ""
        ).strip()
        amount = _dec(item.get("amount_bs") or item.get("amount"))
        if not method_code or amount <= 0:
            raise FiscalDomainError(
                "FISCAL_CREDIT_NOTE_PAYMENTS_INVALID",
                f"Pago {index} de la factura original inválido.",
                409,
            )
        payments.append({"method_code": method_code, "amount_bs": str(amount)})

    total_bs = _abs_dec(parent.total_bs)
    if total_bs <= 0:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_TOTAL_INVALID",
            "La factura afectada no tiene total para revertir.",
            409,
        )
    paid = sum((Decimal(item["amount_bs"]) for item in payments), Decimal("0.00"))
    difference = total_bs - _dec(paid)
    if abs(difference) > Decimal("0.05"):
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_PAYMENT_MISMATCH",
            f"Los pagos de la factura ({paid}) no coinciden con su total ({total_bs}).",
            409,
        )
    if difference != 0:
        payments[-1]["amount_bs"] = str(
            _dec(Decimal(payments[-1]["amount_bs"]) + difference)
        )

    lines: list[dict[str, str]] = []
    for line in _credit_note_line_rows(session, parent):
        raw_rate = Decimal(str(line.tax_rate or 0))
        tax_percent = raw_rate * 100 if raw_rate <= 1 else raw_rate
        lines.append(
            {
                "description": line.description,
                "quantity": format_qty(abs(line.quantity)),
                "unit_price_bs": str(_abs_dec(line.unit_price_bs)),
                "tax_rate": str(tax_percent.quantize(Decimal("0.01"))),
                "base_bs": str(_abs_dec(line.base_bs)),
                "tax_bs": str(_abs_dec(line.tax_bs)),
            }
        )
    if not lines:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_NO_LINES",
            "La factura afectada no tiene líneas para revertir.",
            409,
        )

    return {
        "document_type": FISCAL_DOC_CREDIT_NOTE,
        "parent_document_id": parent.id,
        "client_rif": client_rif,
        "client_name": client_name,
        "client_address": str(original_payload.get("client_address") or ""),
        "affected_invoice_no": invoice_no,
        "affected_invoice_date": issued_at.strftime("%d/%m/%Y"),
        "affected_serial": affected_serial,
        "bcv_rate": str(parent.bcv_rate or 0),
        "lines": lines,
        "payments": payments,
        "total_bs": str(total_bs),
        "igtf_bs": str(_abs_dec(parent.igtf_total_bs)),
        "reason": None,
    }


def _credit_note_audit(
    session: Session,
    doc: FiscalDocument,
    parent: FiscalDocument,
    *,
    actor: str,
    actor_role: str,
) -> None:
    action = {
        FISCAL_STATUS_ISSUED: "FISCAL_CREDIT_NOTE_ISSUED",
        FISCAL_STATUS_TEST_ISSUED: "FISCAL_CREDIT_NOTE_TEST",
        FISCAL_STATUS_FAILED: "FISCAL_CREDIT_NOTE_FAILED",
        FISCAL_STATUS_UNKNOWN: "FISCAL_CREDIT_NOTE_UNKNOWN",
    }.get(doc.status, "FISCAL_CREDIT_NOTE_ATTEMPTED")
    suffix = f" · {doc.fiscal_invoice_no}" if doc.fiscal_invoice_no else ""
    log_action(
        session,
        actor,
        actor_role,
        action,
        audit_detail(
            '{status} NC de {v}{suffix}',
            status=doc.status,
            v=parent.fiscal_invoice_no or parent.id,
            suffix=suffix,
        ),
    )


def issue_credit_note(
    session: Session,
    parent: FiscalDocument,
    *,
    actor: str,
    actor_role: str = "system",
    reason: Optional[str] = None,
) -> FiscalDocument:
    """对一张已开出的真实发票开全额红字票（Nota de crédito）。

    只做税控凭证，不动库存、不退钱：需要退货时另走 POS 的 ``Devolver``。
    PP9 不允许作废原发票，只能引用原票号/日期/注册号开贷项单。
    """
    if parent.document_type != FISCAL_DOC_INVOICE:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_PARENT_INVALID",
            "Solo una factura puede tener una nota de crédito.",
            409,
        )
    if parent.status not in {FISCAL_STATUS_ISSUED, FISCAL_STATUS_MANUAL_ENTERED}:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_PARENT_NOT_ISSUED",
            "La factura debe estar emitida para poder acreditarla.",
            409,
        )
    terminal = session.get(FiscalTerminal, parent.terminal_id)
    if terminal is None:
        raise FiscalDomainError(
            "FISCAL_TERMINAL_NOT_FOUND",
            "El terminal que emitió la factura ya no existe.",
            409,
        )
    if not terminal.enabled:
        raise FiscalDomainError(
            "FISCAL_TERMINAL_DISABLED",
            f"Terminal fiscal '{terminal.code}' está deshabilitado.",
            409,
        )

    existing = _existing_credit_note(session, parent.id)
    if existing and existing.status in {
        FISCAL_STATUS_ISSUED,
        FISCAL_STATUS_TEST_ISSUED,
        FISCAL_STATUS_MANUAL_ENTERED,
    }:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_ALREADY_ISSUED",
            "Esta factura ya tiene una nota de crédito emitida.",
            409,
        )
    if existing and existing.status == FISCAL_STATUS_UNKNOWN:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_UNKNOWN_RECONCILIATION",
            "La nota de crédito quedó en UNKNOWN; confirme en la máquina antes de continuar.",
            409,
        )
    if existing and existing.status == FISCAL_STATUS_SENDING:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_SENDING",
            "La nota de crédito se está emitiendo; espere el resultado.",
            409,
        )

    if terminal.driver_key == DRIVER_MOCK:
        return issue_mock_credit_note(
            session, parent, actor=actor, reason=reason
        )

    payload = build_credit_note_payload(session, parent, terminal)
    payload["reason"] = reason
    line_rows = _credit_note_line_rows(session, parent)
    total_bs = _abs_dec(parent.total_bs)

    if existing is not None:
        doc = existing
        doc.attempt_count = int(doc.attempt_count or 0) + 1
    else:
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=parent.order_id,
            parent_document_id=parent.id,
            document_type=FISCAL_DOC_CREDIT_NOTE,
            status=FISCAL_STATUS_SENDING,
            idempotency_key=(
                f"credit-note:{terminal.driver_key}:{terminal.code}:{parent.id}"
            ),
            currency="VES",
            bcv_rate=parent.bcv_rate,
            attempt_count=1,
        )
        session.add(doc)
        session.flush()

    doc.terminal_id = terminal.id
    doc.order_id = parent.order_id
    doc.parent_document_id = parent.id
    doc.document_type = FISCAL_DOC_CREDIT_NOTE
    doc.status = FISCAL_STATUS_SENDING
    doc.error_code = None
    doc.error_message = None
    doc.retryable = False
    doc.fiscal_invoice_no = None
    doc.fiscal_control_no = None
    doc.fiscal_issued_at = None
    doc.fiscal_serial = parent.fiscal_serial or terminal.fiscal_serial
    doc.client_name = parent.client_name
    doc.client_rif = parent.client_rif
    doc.client_tax_agent_type = parent.client_tax_agent_type
    doc.base_total_bs = -_abs_dec(parent.base_total_bs)
    doc.tax_total_bs = -_abs_dec(parent.tax_total_bs)
    doc.igtf_total_bs = -_abs_dec(parent.igtf_total_bs)
    doc.exempt_total_bs = -_abs_dec(parent.exempt_total_bs)
    doc.discount_total_bs = -_abs_dec(parent.discount_total_bs)
    doc.total_bs = -total_bs
    doc.total_usd_reference = -_abs_dec(parent.total_usd_reference)
    doc.request_payload = json.dumps(payload, ensure_ascii=False, default=str)
    doc.response_payload = None
    doc.manual_entered_by = None
    doc.manual_reason = None
    session.add(doc)
    session.flush()

    for old_line in session.exec(
        select(FiscalDocumentLine).where(FiscalDocumentLine.document_id == doc.id)
    ).all():
        session.delete(old_line)
    session.flush()
    for row in line_rows:
        row.document_id = doc.id
        session.add(row)
    session.flush()

    # 先提交 SENDING：进程崩溃/断线时能证明“可能已经出票”。
    session.commit()
    session.refresh(doc)

    driver = None
    restore_flag: Optional[str] = None
    try:
        driver = build_driver(terminal)
        if _abs_dec(parent.igtf_total_bs) != 0:
            if hasattr(driver, "read_flags") and hasattr(driver, "program_flag"):
                current = driver.read_flags().get("50")
                if current != "01":
                    driver.program_flag(50, "01")
                    restore_flag = current or "00"
        result = driver.issue_credit_note(payload)
    except FiscalDriverError as exc:
        status, error_code, retryable = _classify_driver_error(exc, terminal)
        doc.status = status
        doc.error_code = error_code
        doc.error_message = exc.message
        doc.retryable = retryable
        doc.response_payload = json.dumps(
            {
                "driver": terminal.driver_key,
                "error_code": error_code,
                "error": exc.message,
            },
            ensure_ascii=False,
        )
        terminal.status = (
            TERMINAL_STATUS_OFFLINE
            if status == FISCAL_STATUS_FAILED
            else terminal.status
        )
        terminal.last_status_at = _now_ve()
        session.add(doc)
        session.add(terminal)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=parent.order_id,
                event_type=f"{terminal.driver_key.upper()}_CREDIT_NOTE_{status}",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _credit_note_audit(session, doc, parent, actor=actor, actor_role=actor_role)
        session.commit()
        return doc
    except ValueError as exc:
        doc.status = FISCAL_STATUS_FAILED
        doc.error_code = "INVALID_CREDIT_NOTE_PAYLOAD"
        doc.error_message = str(exc)
        doc.retryable = True
        doc.response_payload = json.dumps(
            {
                "driver": terminal.driver_key,
                "error_code": doc.error_code,
                "error": str(exc),
            },
            ensure_ascii=False,
        )
        session.add(doc)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=parent.order_id,
                event_type=f"{terminal.driver_key.upper()}_CREDIT_NOTE_FAILED",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _credit_note_audit(session, doc, parent, actor=actor, actor_role=actor_role)
        session.commit()
        return doc
    except Exception as exc:
        doc.status = FISCAL_STATUS_UNKNOWN
        doc.error_code = "UNEXPECTED_DRIVER_ERROR"
        doc.error_message = f"{type(exc).__name__}: {exc}"
        doc.retryable = False
        doc.response_payload = json.dumps(
            {
                "driver": terminal.driver_key,
                "error_code": doc.error_code,
                "error": doc.error_message,
            },
            ensure_ascii=False,
        )
        session.add(doc)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=parent.order_id,
                event_type=f"{terminal.driver_key.upper()}_CREDIT_NOTE_UNKNOWN",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _credit_note_audit(session, doc, parent, actor=actor, actor_role=actor_role)
        session.commit()
        return doc
    finally:
        if driver is not None and restore_flag is not None:
            try:
                if hasattr(driver, "wait_until_ready"):
                    driver.wait_until_ready(30.0)
                driver.program_flag(50, restore_flag)
            except Exception as exc:
                logger.warning(
                    "Failed to restore fiscal flag 50 after credit note "
                    "(terminal_id=%s, document_id=%s, expected=%s): %s",
                    terminal.id,
                    doc.id,
                    restore_flag,
                    exc,
                )
        if driver is not None:
            try:
                driver.close()
            except Exception as exc:
                logger.debug(
                    "Failed to close fiscal driver after credit note (terminal_id=%s, document_id=%s): %s",
                    terminal.id,
                    doc.id,
                    exc,
                )

    if not result.success or not result.invoice_no:
        doc.status = FISCAL_STATUS_UNKNOWN
        doc.error_code = result.error_code or "CREDIT_NOTE_NOT_CONFIRMED"
        doc.error_message = (
            result.error_message
            or "El driver no devolvió número de nota de crédito."
        )
        doc.retryable = False
        doc.response_payload = json.dumps(
            {
                "driver": terminal.driver_key,
                "error_code": doc.error_code,
                "error": doc.error_message,
            },
            ensure_ascii=False,
        )
        session.add(doc)
        session.add(
            FiscalEvent(
                terminal_id=terminal.id,
                document_id=doc.id,
                order_id=parent.order_id,
                event_type=f"{terminal.driver_key.upper()}_CREDIT_NOTE_UNKNOWN",
                payload=doc.response_payload,
                actor=actor,
            )
        )
        _credit_note_audit(session, doc, parent, actor=actor, actor_role=actor_role)
        session.commit()
        return doc

    is_training = bool(getattr(result, "is_training", False))
    doc.status = FISCAL_STATUS_TEST_ISSUED if is_training else FISCAL_STATUS_ISSUED
    doc.fiscal_invoice_no = result.invoice_no
    doc.fiscal_control_no = result.control_no
    doc.fiscal_serial = result.fiscal_serial or doc.fiscal_serial
    doc.fiscal_issued_at = result.issued_at or _now_ve()
    doc.error_code = None
    doc.error_message = None
    doc.retryable = False
    doc.response_payload = json.dumps(
        {
            "driver": terminal.driver_key,
            "credit_note_no": result.invoice_no,
            "control_no": result.control_no,
            "issued_at": doc.fiscal_issued_at.isoformat(),
            "total_bs": str(result.total_bs) if result.total_bs is not None else None,
            "training": is_training,
            "warnings": list(result.capability_warnings),
            "mock": False,
        },
        ensure_ascii=False,
    )
    terminal.status = TERMINAL_STATUS_READY
    terminal.last_status_at = _now_ve()
    session.add(doc)
    session.add(terminal)
    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            document_id=doc.id,
            order_id=parent.order_id,
            event_type=f"{terminal.driver_key.upper()}_CREDIT_NOTE_{doc.status}",
            payload=doc.response_payload,
            actor=actor,
        )
    )
    _credit_note_audit(session, doc, parent, actor=actor, actor_role=actor_role)
    session.commit()
    return doc


def issue_mock_credit_note(
    session: Session,
    parent: FiscalDocument,
    *,
    actor: str,
    reason: Optional[str] = None,
) -> FiscalDocument:
    """Mock 红字票：只走数据状态机，便于演示和回归。"""
    existing = _existing_credit_note(session, parent.id)
    if existing and existing.status in {
        FISCAL_STATUS_ISSUED,
        FISCAL_STATUS_TEST_ISSUED,
        FISCAL_STATUS_MANUAL_ENTERED,
    }:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_ALREADY_ISSUED",
            "Esta factura ya tiene una nota de crédito emitida.",
            409,
        )
    if existing and existing.status == FISCAL_STATUS_UNKNOWN:
        raise FiscalDomainError(
            "FISCAL_CREDIT_NOTE_UNKNOWN_RECONCILIATION",
            "La nota de crédito quedó en UNKNOWN; confirme en la máquina antes de continuar.",
            409,
        )

    terminal = get_or_create_mock_terminal(session)
    highest = 0
    for row in session.exec(
        select(FiscalDocument.fiscal_invoice_no).where(
            FiscalDocument.fiscal_invoice_no.like("MOCK-NC-%")
        )
    ).all():
        seq = _invoice_sequence(row)
        if seq is not None:
            highest = max(highest, seq)
    credit_no = f"MOCK-NC-{highest + 1:08d}"
    line_rows = _credit_note_line_rows(session, parent)

    if existing is not None:
        doc = existing
        doc.attempt_count = int(doc.attempt_count or 0) + 1
    else:
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=parent.order_id,
            parent_document_id=parent.id,
            document_type=FISCAL_DOC_CREDIT_NOTE,
            status=FISCAL_STATUS_DRAFT,
            idempotency_key=f"mock:{terminal.code}:{parent.id}:credit-note",
            currency="VES",
            bcv_rate=parent.bcv_rate,
            attempt_count=1,
        )
        session.add(doc)
        session.flush()

    doc.terminal_id = terminal.id
    doc.order_id = parent.order_id
    doc.parent_document_id = parent.id
    doc.document_type = FISCAL_DOC_CREDIT_NOTE
    doc.status = FISCAL_STATUS_ISSUED
    doc.error_code = None
    doc.error_message = None
    doc.retryable = False
    doc.fiscal_invoice_no = credit_no
    doc.fiscal_control_no = f"MOCK-CTRL-{credit_no.rsplit('-', 1)[-1]}"
    doc.fiscal_serial = terminal.fiscal_serial
    doc.fiscal_issued_at = _now_ve()
    doc.client_name = parent.client_name
    doc.client_rif = parent.client_rif
    doc.client_tax_agent_type = parent.client_tax_agent_type
    doc.base_total_bs = -_abs_dec(parent.base_total_bs)
    doc.tax_total_bs = -_abs_dec(parent.tax_total_bs)
    doc.igtf_total_bs = -_abs_dec(parent.igtf_total_bs)
    doc.exempt_total_bs = -_abs_dec(parent.exempt_total_bs)
    doc.discount_total_bs = -_abs_dec(parent.discount_total_bs)
    doc.total_bs = -_abs_dec(parent.total_bs)
    doc.total_usd_reference = -_abs_dec(parent.total_usd_reference)
    doc.request_payload = json.dumps(
        {
            "document_type": FISCAL_DOC_CREDIT_NOTE,
            "parent_document_id": parent.id,
            "affected_invoice_no": parent.fiscal_invoice_no,
            "affected_invoice_date": (
                parent.fiscal_issued_at.strftime("%d/%m/%Y")
                if parent.fiscal_issued_at
                else None
            ),
            "reason": reason,
        },
        ensure_ascii=False,
    )
    doc.response_payload = json.dumps(
        {
            "driver": DRIVER_MOCK,
            "credit_note_no": credit_no,
            "mock": True,
            "reason": reason,
        },
        ensure_ascii=False,
    )
    doc.manual_entered_by = None
    doc.manual_reason = None
    session.add(doc)
    session.flush()

    for old_line in session.exec(
        select(FiscalDocumentLine).where(FiscalDocumentLine.document_id == doc.id)
    ).all():
        session.delete(old_line)
    session.flush()
    for row in line_rows:
        row.document_id = doc.id
        session.add(row)
    session.flush()

    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            document_id=doc.id,
            order_id=parent.order_id,
            event_type="MOCK_CREDIT_NOTE_ISSUED",
            payload=doc.response_payload,
            actor=actor,
        )
    )
    session.flush()
    return doc


def _assert_order_is_fiscal_document(order: Order) -> None:
    """Presupuestos（内部单）不得转成 Facturación。

    两套单号/两套 cierre 独立：只有一开始就在税控渠道、且单据性质为
    FISCAL_INVOICE 的正单，才允许进入待开票队列或补开发票。
    """
    if (
        (order.sales_channel or "") != "fiscal"
        or (order.document_kind or "") != DOCUMENT_KIND_FISCAL
    ):
        raise FiscalDomainError(
            "ORDER_NOT_IN_FISCAL_SCOPE",
            "Los presupuestos no se convierten en facturas fiscales. "
            "Emita una factura nueva desde Facturación.",
            409,
        )


def list_pending_orders(
    session: Session,
    *,
    q: Optional[str] = None,
    limit: int = 200,
    operator: Optional[str] = None,
) -> list[Order]:
    stmt = (
        select(Order)
        .where(Order.billing_status == BILLING_PENDING)
        .where(Order.sales_channel == "fiscal")
        .where(Order.document_kind == DOCUMENT_KIND_FISCAL)
        .where(Order.status != "OPENING")
    )
    if operator:
        stmt = stmt.where(Order.operator == operator)
    stmt = (
        stmt.order_by(Order.created_at.desc(), Order.id.desc())
        .limit(max(1, min(int(limit or 200), 500)))
    )
    if q and q.strip():
        needle = f"%{q.strip()}%"
        stmt = stmt.where(
            (Order.order_no.ilike(needle)) | (Order.client_name.ilike(needle))
        )
    # 不强制 selectinload：调用方按需自己加载明细，避免服务层耦合查询策略
    return list(session.exec(stmt).all())


def list_documents(
    session: Session,
    *,
    limit: int = 200,
    status: Optional[str] = None,
    operator: Optional[str] = None,
) -> list[FiscalDocument]:
    stmt = select(FiscalDocument)
    if operator:
        stmt = stmt.where(
            FiscalDocument.order_id.in_(
                select(Order.id).where(Order.operator == operator)
            )
        )
    if status:
        stmt = stmt.where(FiscalDocument.status == status)
    stmt = (
        stmt.order_by(FiscalDocument.id.desc())
        .limit(max(1, min(int(limit or 200), 500)))
    )
    return list(session.exec(stmt).all())


def request_invoice(session: Session, order: Order) -> Order:
    """把税控正单标记为“待开票”，不改单据性质、不重复扣库存。"""
    _assert_order_is_fiscal_document(order)
    if order.status in {"CANCELLED", "REFUNDED"}:
        raise FiscalDomainError("ORDER_NOT_INVOICEABLE", "La orden no permite facturación.", 409)
    if order.billing_status == BILLING_INVOICED:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)
    if order.billing_status == BILLING_INVOICED_LATER:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya fue facturada después.", 409)
    order.billing_status = BILLING_PENDING
    session.add(order)
    session.flush()
    return order


def issue_mock_invoice(
    session: Session,
    order: Order,
    *,
    actor: str,
    reason: Optional[str] = None,
    outcome: str = "success",
) -> FiscalDocument:
    """用 Mock 驱动给一张销售单开正单或补开正单。

    约束：同一个 order 只允许一张有效 INVOICE；不生成第二张订单、不再扣库存、
    不再计收入，只在 fiscal_document 上新增/更新税控凭证。

    outcome:
    - success: 正常出票，回传 Mock 发票号/控制号
    - failed: 模拟驱动失败，订单保持 PENDING，可重试
    - timeout: 模拟超时，进入 UNKNOWN，禁止自动重发，必须人工核对/回填
    """
    if outcome not in {"success", "failed", "timeout"}:
        raise FiscalDomainError("INVALID_MOCK_OUTCOME", "Resultado Mock inválido.", 400)
    if order.status in {"CANCELLED", "REFUNDED"}:
        raise FiscalDomainError("ORDER_NOT_INVOICEABLE", "La orden no permite facturación.", 409)
    if order.billing_status in {BILLING_INVOICED, BILLING_INVOICED_LATER}:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)
    _assert_fully_paid(session, order)

    existing = session.exec(
        select(FiscalDocument).where(
            FiscalDocument.order_id == order.id,
            FiscalDocument.document_type == FISCAL_DOC_INVOICE,
            FiscalDocument.status != "VOIDED",
        )
    ).first()
    if existing and existing.status == FISCAL_STATUS_ISSUED:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)
    if existing and existing.status == FISCAL_STATUS_UNKNOWN:
        raise FiscalDomainError(
            "FISCAL_UNKNOWN_RECONCILIATION",
            "La factura quedó en UNKNOWN; confirme en la máquina o registre el número real antes de continuar.",
            409,
        )
    if existing and existing.status not in {FISCAL_STATUS_FAILED, FISCAL_STATUS_DRAFT}:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)

    terminal = get_or_create_mock_terminal(session)
    rate = Decimal(str(order.bcv_rate or 0))
    lines, totals = _order_invoice_lines(order, session)
    base_total = totals["base_total"]
    tax_total = totals["tax_total"]
    exempt_total = totals["exempt_total"]

    # 与真实驱动同口径：部分退款只开剩下的货，总额与 IGTF 按净额缩。
    refunded_usd, _returned_usd = _refund_totals(session, order)
    gross_total_usd = _dec(order.total_usd)
    net_total_usd = _dec(gross_total_usd - refunded_usd)
    total_bs = _dec(net_total_usd * rate)
    igtf_usd = Decimal(str(order.igtf_amount_usd or 0))
    if gross_total_usd > 0 and refunded_usd > 0:
        igtf_usd = igtf_usd * net_total_usd / gross_total_usd
    igtf_total_bs = _dec(igtf_usd * rate)
    _allocate_line_rounding(
        lines, totals, total_bs=total_bs, igtf_total_bs=igtf_total_bs
    )
    base_total = totals["base_total"]
    tax_total = totals["tax_total"]
    exempt_total = totals["exempt_total"]
    discount_total_bs = _dec((order.discount_amount_usd or 0) * float(rate))
    issued_at = _now_ve() if outcome == "success" else None
    invoice_no = control_no = None
    if outcome == "success":
        seq = _next_mock_sequence(session, terminal)
        invoice_no = f"MOCK-{seq:08d}"
        control_no = f"MOCK-CTRL-{seq:08d}"

    if existing:
        doc = existing
        doc.attempt_count = int(doc.attempt_count or 0) + 1
        doc.status = FISCAL_STATUS_DRAFT
        doc.error_code = None
        doc.error_message = None
        doc.retryable = False
        doc.fiscal_issued_at = None
        doc.fiscal_invoice_no = None
        doc.fiscal_control_no = None
        doc.manual_entered_by = None
        doc.manual_reason = None
        session.add(doc)
    else:
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=order.id,
            document_type=FISCAL_DOC_INVOICE,
            status=FISCAL_STATUS_DRAFT,
            idempotency_key=f"mock:{terminal.code}:{order.id}:invoice",
            currency="VES",
            bcv_rate=rate,
            attempt_count=1,
        )
        session.add(doc)
        session.flush()

    # 重试时先清掉上一轮行，保持一行一税控行。
    if existing:
        for old_line in session.exec(
            select(FiscalDocumentLine).where(FiscalDocumentLine.document_id == doc.id)
        ).all():
            session.delete(old_line)
        session.flush()

    doc.terminal_id = terminal.id
    doc.status = (
        FISCAL_STATUS_ISSUED
        if outcome == "success"
        else FISCAL_STATUS_FAILED
        if outcome == "failed"
        else FISCAL_STATUS_UNKNOWN
    )
    doc.fiscal_invoice_no = invoice_no
    doc.fiscal_control_no = control_no
    doc.fiscal_serial = terminal.fiscal_serial
    doc.fiscal_issued_at = issued_at
    doc.client_name = order.client_name
    doc.client_rif = order.client_rif
    doc.client_tax_agent_type = _order_client_tax_agent_type(session, order)
    doc.base_total_bs = base_total
    doc.tax_total_bs = tax_total
    doc.igtf_total_bs = igtf_total_bs
    doc.exempt_total_bs = exempt_total
    doc.discount_total_bs = discount_total_bs
    doc.total_bs = total_bs
    doc.total_usd_reference = _dec(order.total_usd)
    doc.request_payload = json.dumps(
        {
            "order_id": order.id,
            "order_no": order.order_no,
            "document_kind": order.document_kind,
            "billing_status": order.billing_status,
            "bcv_rate": str(rate),
            "total_bs": str(total_bs),
            "client_name": order.client_name,
            "client_rif": order.client_rif,
            "outcome": outcome,
            "lines": [
                {
                    "line_no": line.line_no,
                    "description": line.description,
                    "quantity": format_qty(line.quantity),
                    "base_bs": str(line.base_bs),
                    "tax_bs": str(line.tax_bs),
                }
                for line in lines
            ],
        },
        ensure_ascii=False,
    )
    if outcome == "failed":
        doc.error_code = "MOCK_DRIVER_FAILED"
        doc.error_message = reason or "Fallo simulado del driver Mock."
        doc.retryable = True
    elif outcome == "timeout":
        doc.error_code = "MOCK_DRIVER_TIMEOUT"
        doc.error_message = reason or "Timeout simulado: verifique la máquina antes de continuar."
        doc.retryable = False
    else:
        doc.error_code = None
        doc.error_message = None
        doc.retryable = False
    doc.response_payload = json.dumps(
        {
            "driver": DRIVER_MOCK,
            "invoice_no": invoice_no,
            "control_no": control_no,
            "issued_at": issued_at.isoformat() if issued_at else None,
            "outcome": outcome,
            "mock": True,
            "client_name": doc.client_name,
            "client_rif": doc.client_rif,
        },
        ensure_ascii=False,
    )
    session.add(doc)
    session.flush()

    for line in lines:
        line.document_id = doc.id
        session.add(line)
    session.flush()

    if outcome == "success":
        _record_sequence_gap(
            session, terminal, terminal.last_invoice_no, invoice_no,
            actor, order_id=order.id,
        )
        terminal.last_invoice_no = invoice_no
        terminal.status = TERMINAL_STATUS_READY
        order.billing_status = (
            BILLING_INVOICED_LATER
            if order.document_kind == DOCUMENT_KIND_INTERNAL
            else BILLING_INVOICED
        )
        session.add(order)
        event_type = "MOCK_INVOICE_ISSUED"
    elif outcome == "failed":
        terminal.last_status_at = _now_ve()
        session.add(terminal)
        event_type = "MOCK_INVOICE_FAILED"
    else:
        terminal.last_status_at = _now_ve()
        session.add(terminal)
        event_type = "MOCK_INVOICE_UNKNOWN"
    terminal.last_status_at = _now_ve()
    session.add(terminal)

    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            document_id=doc.id,
            order_id=order.id,
            event_type=event_type,
            payload=doc.response_payload,
            actor=actor,
        )
    )
    session.flush()
    return doc


def resolve_manual_invoice(
    session: Session,
    doc: FiscalDocument,
    *,
    invoice_no: str,
    control_no: str,
    issued_at: datetime | None,
    actor: str,
    reason: Optional[str] = None,
) -> FiscalDocument:
    """把 FAILED/UNKNOWN 的税控单据人工回填为真实外部号码。"""
    if doc.status not in {FISCAL_STATUS_FAILED, FISCAL_STATUS_UNKNOWN}:
        raise FiscalDomainError("FISCAL_DOC_NOT_RESOLVABLE", "Solo se pueden resolver facturas FAILED o UNKNOWN.", 409)
    invoice_no = (invoice_no or "").strip()
    control_no = (control_no or "").strip()
    if not invoice_no or not control_no:
        raise FiscalDomainError("FISCAL_MANUAL_NUMBERS_REQUIRED", "Número de factura y control son obligatorios.", 400)
    duplicate = session.exec(
        select(FiscalDocument).where(
            FiscalDocument.fiscal_invoice_no == invoice_no,
            FiscalDocument.id != doc.id,
            FiscalDocument.status != "VOIDED",
        )
    ).first()
    if duplicate:
        raise FiscalDomainError("FISCAL_DUPLICATE_INVOICE_NO", "Ese número de factura ya está registrado.", 409)

    doc.status = FISCAL_STATUS_MANUAL_ENTERED
    doc.fiscal_invoice_no = invoice_no
    doc.fiscal_control_no = control_no
    doc.fiscal_issued_at = issued_at or _now_ve()
    doc.error_code = None
    doc.error_message = None
    doc.retryable = False
    doc.manual_entered_by = actor
    doc.manual_reason = reason
    session.add(doc)

    order = session.get(Order, doc.order_id) if doc.order_id else None
    if order:
        if (doc.client_tax_agent_type or "NONE").strip().upper() == "NONE":
            doc.client_tax_agent_type = _order_client_tax_agent_type(session, order)
        order.billing_status = (
            BILLING_INVOICED_LATER
            if order.document_kind == DOCUMENT_KIND_INTERNAL
            else BILLING_INVOICED
        )
        session.add(order)
    session.add(
        FiscalEvent(
            terminal_id=doc.terminal_id,
            document_id=doc.id,
            order_id=doc.order_id,
            event_type="FISCAL_MANUAL_ENTERED",
            payload=json.dumps(
                {
                    "invoice_no": invoice_no,
                    "control_no": control_no,
                    "issued_at": doc.fiscal_issued_at.isoformat(),
                    "reason": reason,
                },
                ensure_ascii=False,
            ),
            actor=actor,
        )
    )
    session.flush()
    return doc


def serialize_pending_order(order: Order, *, include_pii: bool = True) -> dict:
    return {
        "order_id": order.id,
        "order_no": order.order_no,
        "client_id": order.client_id,
        "client_name": order.client_name,
        "client_rif": order.client_rif if include_pii else None,
        "created_at": order.created_at.strftime("%Y-%m-%d %H:%M:%S")
        if order.created_at
        else "",
        "sale_mode": order.sale_mode,
        "document_kind": order.document_kind,
        "billing_status": order.billing_status,
        "total_usd": float(order.total_usd or 0),
        "total_bs": float(order.total_bs or 0),
        "bcv_rate": float(order.bcv_rate or 0),
        "payment_status": order.payment_status,
        # 赊销不许开税控正单：页面据此标出「saldo pendiente」并拦在点按钮之前。
        "paid_amount_usd": float(order.paid_amount_usd or 0),
        "balance_usd": float(
            max(0.0, round(float(order.total_usd or 0) - float(order.paid_amount_usd or 0), 2))
        ),
        "operator": order.operator,
    }


def _response_is_mock(payload: Optional[str]) -> bool:
    if not payload:
        return False
    try:
        loaded = json.loads(payload)
    except (TypeError, ValueError):
        return False
    return bool(isinstance(loaded, dict) and loaded.get("mock") is True)


def serialize_document(
    doc: FiscalDocument,
    order: Optional[Order] = None,
    *,
    include_pii: bool = True,
) -> dict:
    return {
        "id": doc.id,
        "terminal_id": doc.terminal_id,
        "order_id": doc.order_id,
        "order_no": order.order_no if order else None,
        "client_name": order.client_name if order else None,
        "document_type": doc.document_type,
        "parent_document_id": doc.parent_document_id,
        "status": doc.status,
        "client_name": doc.client_name or (order.client_name if order else None),
        "client_rif": (
            doc.client_rif or (order.client_rif if order else None)
            if include_pii
            else None
        ),
        "error_code": doc.error_code,
        "error_message": doc.error_message,
        "retryable": doc.retryable,
        "attempt_count": doc.attempt_count,
        "fiscal_invoice_no": doc.fiscal_invoice_no,
        "fiscal_control_no": doc.fiscal_control_no,
        "fiscal_issued_at": doc.fiscal_issued_at.strftime("%Y-%m-%d %H:%M:%S")
        if doc.fiscal_issued_at
        else "",
        "base_total_bs": float(doc.base_total_bs or 0),
        "tax_total_bs": float(doc.tax_total_bs or 0),
        "igtf_total_bs": float(doc.igtf_total_bs or 0),
        "total_bs": float(doc.total_bs or 0),
        "total_usd_reference": float(doc.total_usd_reference or 0),
        "bcv_rate": float(doc.bcv_rate or 0),
        "print_count": doc.print_count,
        "mock": _response_is_mock(doc.response_payload),
    }
