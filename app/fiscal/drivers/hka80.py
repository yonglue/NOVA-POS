"""The Factory HKA / FISCAT HKA80 协议适配。

已实现：
- STX/ETX/LRC 帧
- ENQ 状态探测（ST1/ST2）
- S1 扩展状态（最后发票、RIF、注册号、机器日期/时间）
- 正单开票命令序列（客户资料、商品行、小计、付款）
- X/Z 报告触发

真机边界：
- 当前退役 HKA80 的 X 报告显示 ``FUNCIONALIDAD LIMITADA``，开票/收银员/
  训练模式命令都被机器 NAK；驱动代码按 HKA Rev 1.1 原始协议实现，但开票
  仍需等机器解除限制后做一次真机验收。
- HKA 的 S1 不返回“Número de Control”；该字段只能从纸质发票读取，驱动
  不臆造控制号。
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping

from app.fiscal.constants import DRIVER_HKA80
from app.fiscal.drivers.base import (
    DriverCapabilities,
    FiscalDriver,
    FiscalNotImplementedError,
    FiscalProtocolError,
    FiscalResult,
    FiscalTimeoutError,
    TerminalStatus,
)
from app.fiscal.drivers.frame import (
    ACK,
    ENQ,
    NAK,
    build_frame,
    parse_frame,
    read_frame,
)
from app.fiscal.drivers.transport import Transport

# HKA80 协议手册 Rev 1.1 的默认串口参数。
HKA80_SERIAL_DEFAULTS = {
    "baudrate": 9600,
    "bytesize": 8,
    "parity": "E",
    "stopbits": 1,
}

HKA80_CUSTOMER_LINES = 13
HKA80_TEXT_WIDTH = 40
HKA80_MAX_ITEM_BS = Decimal("9999999.99")
HKA80_MAX_PAYMENT_BS = Decimal("9999999999.99")

# 税率字符：! = Tasa 1 (16%), " = Tasa 2 (8%), # = Tasa 3 (31%),
# 空格 = Exento. 机器 S3 实测税率是 16.00 / 8.00 / 31.00。
_TAX_MARKERS = {
    Decimal("16.00"): "!",
    Decimal("8.00"): '"',
    Decimal("31.00"): "#",
    Decimal("0.00"): " ",
}


def _bits(value: int) -> dict[str, bool]:
    return {f"b{bit}": bool(value & (1 << bit)) for bit in range(8)}


def decode_st1(st1: int) -> dict[str, bool]:
    """解析 ST1。位含义来自 HKA Rev 1.1/3.6 状态表。"""
    flags = {f"st1_{key}": value for key, value in _bits(st1).items()}
    flags.update(
        {
            "fiscal_transaction": bool(st1 & 0x01),
            "no_fiscal_transaction": bool(st1 & 0x02),
            "buffer_full": bool(st1 & 0x04),
            "fiscal_memory_full": bool(st1 & 0x08),
            "fiscal_memory_almost_full": bool(st1 & 0x10),
            "fiscal_mode": bool(st1 & 0x40),
        }
    )
    return flags


def decode_st2(st2: int) -> dict[str, bool]:
    """解析 ST2 原始位；语义位先不强行映射，避免误判。"""
    return {f"st2_{key}": value for key, value in _bits(st2).items()}


def _text(value: Any, *, width: int | None = None) -> str:
    """按 CP850 编码清洗文本；超长截断，必要时右侧补空格。"""
    text = str(value or "").strip()
    # HKA 只接受单字节字符；先按 CP850 可编码范围清洗。
    text = text.encode("cp850", errors="replace").decode("cp850")
    if width is not None:
        text = text[:width].ljust(width)
    return text


def _fixed_digits(
    value: Any,
    *,
    width: int,
    decimals: int,
    label: str,
    max_value: Decimal | None = None,
) -> str:
    try:
        amount = Decimal(str(value)).quantize(
            Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"HKA80: {label} inválido: {value!r}") from exc
    if amount < 0:
        raise ValueError(f"HKA80: {label} no puede ser negativo: {amount}")
    if max_value is not None and amount > max_value:
        raise ValueError(
            f"HKA80: {label} excede el máximo permitido ({max_value}): {amount}"
        )
    scale = 10**decimals
    scaled = int(amount * scale)
    if scaled >= 10**width:
        raise ValueError(f"HKA80: {label} no cabe en {width} dígitos: {amount}")
    return f"{scaled:0{width}d}"


def _money_10(value: Any, *, label: str = "precio") -> str:
    return _fixed_digits(
        value,
        width=10,
        decimals=2,
        label=label,
        max_value=HKA80_MAX_ITEM_BS,
    )


def _quantity_8(value: Any) -> str:
    # 8 位 = 5 位整数 + 3 位小数，例如 1.000 -> 00001000。
    return _fixed_digits(value, width=8, decimals=3, label="cantidad")


def _amount_12(value: Any) -> str:
    return _fixed_digits(
        value,
        width=12,
        decimals=2,
        label="monto de pago",
        max_value=HKA80_MAX_PAYMENT_BS,
    )


def _payment_code(value: Any) -> str:
    text = str(value or "01").strip()
    if not text.isdigit():
        raise ValueError(f"HKA80: código de medio de pago inválido: {value!r}")
    number = int(text)
    if not 0 <= number <= 99:
        raise ValueError(f"HKA80: código de medio de pago fuera de rango: {value!r}")
    return f"{number:02d}"


def _tax_marker(value: Any) -> str:
    try:
        rate = Decimal(str(value or 0)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"HKA80: tasa de IVA inválida: {value!r}") from exc
    marker = _TAX_MARKERS.get(rate)
    if marker is None:
        raise ValueError(
            "HKA80: tasa de IVA no registrada en la máquina: "
            f"{rate}. Use 16, 8, 31 o 0 (exento)."
        )
    return marker


def _decimal(value: Any, *, default: str = "0") -> Decimal:
    if value is None:
        return Decimal(default)
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"HKA80: monto inválido: {value!r}") from exc


@dataclass(frozen=True)
class Hka80StatusFrame:
    st1: int
    st2: int
    payload: bytes
    raw_frame: bytes


@dataclass(frozen=True)
class Hka80S1:
    """S1 扩展状态；字段顺序按真机 ``S104`` 响应确认。"""

    cashier: str
    total_sales_bs: Decimal
    last_invoice_no: str
    invoice_count: int
    last_debit_no: str
    last_credit_no: str
    last_nonfiscal_no: str
    last_z_no: str
    rif: str
    machine_registration: str
    printer_time: str
    printer_date: str
    issued_at: datetime | None
    raw_payload: bytes
    raw_frame: bytes = b""


class Hka80Codec:
    """HKA80 的帧、状态和命令编码。"""

    encoding = "cp850"

    def build_command(self, payload: bytes | str) -> bytes:
        return build_frame(payload, encoding=self.encoding)

    def build_status_request(self) -> bytes:
        # 协议手册 “Leer Estado”：PC 发 ENQ，打印机回 STX-STATUS-ETX-LRC。
        return bytes([ENQ])

    def parse_status(self, raw_frame: bytes) -> TerminalStatus:
        decoded = parse_frame(raw_frame)
        if len(decoded.payload) < 2:
            raise FiscalProtocolError("Status HKA80 requiere al menos ST1/ST2.")

        st1 = decoded.payload[0]
        st2 = decoded.payload[1]
        flags = decode_st1(st1)
        flags.update(decode_st2(st2))

        fiscal_mode = flags.get("fiscal_mode", False)
        ready = (
            fiscal_mode
            and not flags.get("buffer_full", False)
            and not flags.get("fiscal_memory_full", False)
        )
        return TerminalStatus(
            ready=ready,
            mode="FISCAL" if fiscal_mode else "UNKNOWN",
            fiscal_mode=fiscal_mode,
            flags=flags,
            raw_payload=decoded.payload,
            raw_frame=decoded.raw,
        )

    def parse_status_frame(self, raw_frame: bytes) -> Hka80StatusFrame:
        decoded = parse_frame(raw_frame)
        if len(decoded.payload) < 2:
            raise FiscalProtocolError("Status HKA80 requiere al menos ST1/ST2.")
        return Hka80StatusFrame(
            st1=decoded.payload[0],
            st2=decoded.payload[1],
            payload=decoded.payload,
            raw_frame=decoded.raw,
        )

    def parse_s1(self, payload: bytes, *, raw_frame: bytes = b"") -> Hka80S1:
        """解析 S1；真机 S1 是 ``S1`` + 收银员号 + 换行分隔字段。"""
        text = payload.decode(self.encoding, errors="replace").replace("\r", "")
        lines = text.split("\n")
        if not lines or not lines[0].startswith("S1"):
            raise FiscalProtocolError("Respuesta S1 inválida: falta cabecera S1.")

        fields = [line.strip() for line in lines[1:]]

        def at(index: int) -> str:
            return fields[index] if index < len(fields) else ""

        def integer(index: int, label: str) -> int:
            value = at(index)
            try:
                return int(value or 0)
            except ValueError as exc:
                raise FiscalProtocolError(
                    f"S1 campo {label} no es entero: {value!r}"
                ) from exc

        date_text = at(14)
        time_text = at(13)
        issued_at = None
        if len(date_text) == 6 and len(time_text) == 6:
            try:
                issued_at = datetime.strptime(
                    f"{date_text}{time_text}", "%d%m%y%H%M%S"
                )
            except ValueError:
                issued_at = None

        return Hka80S1(
            cashier=lines[0][2:].strip(),
            total_sales_bs=_decimal(at(0)),
            last_invoice_no=at(1),
            invoice_count=integer(2, "invoice_count"),
            last_debit_no=at(3),
            last_credit_no=at(5),
            last_nonfiscal_no=at(7),
            last_z_no=at(10),
            rif=at(11),
            machine_registration=at(12),
            printer_time=time_text,
            printer_date=date_text,
            issued_at=issued_at,
            raw_payload=payload,
            raw_frame=raw_frame,
        )

    def customer_line(self, line_no: int, value: Any) -> str:
        if not 0 <= int(line_no) < HKA80_CUSTOMER_LINES:
            raise ValueError(f"HKA80: línea de cliente fuera de rango: {line_no}")
        return f"i{int(line_no):02d}" + _text(value, width=HKA80_TEXT_WIDTH)

    def item_line(
        self,
        *,
        description: Any,
        unit_price_bs: Any,
        quantity: Any,
        tax_rate: Any,
    ) -> str:
        return (
            _tax_marker(tax_rate)
            + _money_10(unit_price_bs)
            + _quantity_8(quantity)
            + _text(description, width=HKA80_TEXT_WIDTH)
        )

    def subtotal_line(self) -> str:
        return "3"

    def direct_payment_line(self, method_code: Any = "01") -> str:
        # 1 + 两位支付方式；101 = efectivo。
        return "1" + _payment_code(method_code)

    def partial_payment_line(self, method_code: Any, amount_bs: Any) -> str:
        # 2 + 两位支付方式 + 12 位金额（10 位整数 + 2 位小数）。
        return "2" + _payment_code(method_code) + _amount_12(amount_bs)

    def cashier_login_line(self, secret: Any) -> str:
        try:
            value = int(str(secret).strip())
        except (TypeError, ValueError) as exc:
            raise ValueError(f"HKA80: clave de cajero inválida: {secret!r}") from exc
        if not 0 <= value <= 99999:
            raise ValueError(f"HKA80: clave de cajero fuera de rango: {secret!r}")
        return "5" + f"{value:05d}"

    def report_x_line(self) -> str:
        return "I0X"

    def report_z_line(self) -> str:
        return "I0Z"


class Hka80Driver(FiscalDriver):
    """HKA80 串口驱动。"""

    driver_key = DRIVER_HKA80
    capabilities = DriverCapabilities(
        fiscal_capable=True,
        supports_invoice=True,
        supports_credit_note=True,
        supports_debit_note=True,
        supports_void=True,
        supports_reprint=True,
        supports_x_report=True,
        supports_z_report=True,
        supports_partial_payment=True,
        supports_igtf=True,
        max_tax_rates=3,
        max_payment_methods=24,
        max_line_length=48,
        encoding="cp850",
        connection_type="serial",
        implemented_operations=("probe", "get_status", "issue_invoice", "report_x"),
        notes=(
            "Rev 1.1 原始协议；HKA80 固件真机已确认 S1/X 可用，开票被机器 "
            "FUNCIONALIDAD LIMITADA 拦截。",
            "开票价格字段按不含 IVA 的单价解释；税额由机器按税率计算。",
            "S1 不返回 Número de Control；控制号必须从纸质发票读取。",
            "无网口，只有 USB-B + RJ11 RS232。",
        ),
    )

    def __init__(
        self,
        transport: Transport,
        *,
        codec: Hka80Codec | None = None,
        status_timeout: float = 1.0,
        command_timeout: float = 2.0,
        fiscal_serial: str | None = None,
        cashier_secret: str | int | None = None,
        allow_z: bool = False,
    ):
        self.transport = transport
        self.codec = codec or Hka80Codec()
        self.status_timeout = float(status_timeout)
        self.command_timeout = float(command_timeout)
        self.fiscal_serial = fiscal_serial
        self.cashier_secret = cashier_secret
        self.allow_z = bool(allow_z)
        self._opened = False

    def _ensure_open(self) -> None:
        if not self._opened:
            self.transport.open()
            self._opened = True

    def _read_status(self) -> TerminalStatus:
        self._ensure_open()
        self.transport.write(self.codec.build_status_request())
        raw_frame = read_frame(self.transport, timeout=self.status_timeout)
        status = self.codec.parse_status(raw_frame.raw)
        if self.fiscal_serial:
            status.machine_registration = self.fiscal_serial
        return status

    def _read_s1(self) -> Hka80S1:
        self._ensure_open()
        self.transport.write(self.codec.build_command("S1"))
        raw_frame = read_frame(self.transport, timeout=self.status_timeout)
        return self.codec.parse_s1(raw_frame.payload, raw_frame=raw_frame.raw)

    def _send_command(self, payload: str, *, label: str) -> None:
        """发送简单命令并等待 ACK；NAK 立即抛错，不自动重试。"""
        self._ensure_open()
        self.transport.write(self.codec.build_command(payload))
        deadline = time.monotonic() + self.command_timeout
        response = b""
        while time.monotonic() < deadline:
            response = self.transport.read(1)
            if response:
                break
            time.sleep(0.01)

        if not response:
            raise FiscalTimeoutError(
                f"HKA80: timeout esperando ACK de {label}.",
                code="TIMEOUT_COMMAND",
            )
        if response[0] == ACK:
            return
        if response[0] == NAK:
            raise FiscalProtocolError(
                f"HKA80: la máquina rechazó {label} con NAK. "
                "Verifique FUNCIONALIDAD LIMITADA, cajero y estado de la máquina.",
                code="MACHINE_NAK",
            )
        raise FiscalProtocolError(
            f"HKA80: respuesta inesperada a {label}: {response.hex()}",
            code="UNEXPECTED_RESPONSE",
        )

    def probe(self) -> TerminalStatus:
        return self._read_status()

    def get_status(self) -> TerminalStatus:
        return self._read_status()

    def read_identity(self) -> Hka80S1:
        """只读 S1 身份/计数；不打印、不改税控状态。"""
        return self._read_s1()

    def _invoice_lines(
        self, document: Mapping[str, Any]
    ) -> tuple[list[tuple[str, str]], Decimal, Decimal]:
        """把标准单据翻译成 HKA 命令；返回 commands, base_total, tax_total。"""
        raw_lines = document.get("lines") or []
        if not isinstance(raw_lines, list) or not raw_lines:
            raise ValueError("HKA80: la factura no tiene líneas.")

        commands: list[tuple[str, str]] = []
        total_base = Decimal("0.00")
        total_tax = Decimal("0.00")

        for index, line in enumerate(raw_lines, start=1):
            if not isinstance(line, Mapping):
                raise ValueError(f"HKA80: línea {index} no es un objeto.")
            quantity = _decimal(line.get("quantity"))
            if quantity <= 0:
                raise ValueError(f"HKA80: cantidad inválida en línea {index}.")
            unit_price = line.get("unit_price_bs")
            if unit_price is None:
                base = _decimal(line.get("base_bs"))
                unit_price = base / quantity
            unit_price = _decimal(unit_price)
            tax_rate = _decimal(line.get("tax_rate"))
            description = line.get("description") or line.get("name") or f"ITEM {index}"

            commands.append(
                (
                    f"item_{index}",
                    self.codec.item_line(
                        description=description,
                        unit_price_bs=unit_price,
                        quantity=quantity,
                        tax_rate=tax_rate,
                    ),
                )
            )
            base = _decimal(line.get("base_bs"), default=str(unit_price * quantity))
            tax = _decimal(
                line.get("tax_bs"),
                default=str(base * tax_rate / Decimal("100")),
            )
            total_base += base
            total_tax += tax

        return commands, total_base, total_tax

    def _payment_commands(
        self,
        document: Mapping[str, Any],
        *,
        total_bs: Decimal,
    ) -> list[tuple[str, str]]:
        raw_payments = document.get("payments")
        if raw_payments is None:
            raw_payments = [
                {
                    "method_code": document.get("payment_method_code", "01"),
                    "amount_bs": total_bs,
                }
            ]
        if not isinstance(raw_payments, list) or not raw_payments:
            raise ValueError("HKA80: la factura no tiene pagos.")

        payments: list[tuple[str, Decimal]] = []
        paid = Decimal("0.00")
        for index, payment in enumerate(raw_payments, start=1):
            if not isinstance(payment, Mapping):
                raise ValueError(f"HKA80: pago {index} no es un objeto.")
            code = _payment_code(
                payment.get("method_code")
                or payment.get("method")
                or payment.get("code")
            )
            amount = _decimal(payment.get("amount_bs") or payment.get("amount"))
            if amount <= 0:
                raise ValueError(f"HKA80: monto de pago inválido en pago {index}.")
            paid += amount
            payments.append((code, amount))

        if paid.quantize(Decimal("0.01")) != total_bs.quantize(Decimal("0.01")):
            raise ValueError(
                "HKA80: la suma de pagos no coincide con el total de la factura: "
                f"pagos={paid} total={total_bs}"
            )

        # 最后一笔用 "1XX" 关闭发票并支付剩余余额；前面的用 "2XX" 部分付款。
        # C# 参考实现也是这个顺序，不能把最后一笔也发成部分付款，否则单据不关。
        if len(payments) == 1:
            return [("payment", self.codec.direct_payment_line(payments[0][0]))]

        commands = [
            (f"payment_{index}", self.codec.partial_payment_line(code, amount))
            for index, (code, amount) in enumerate(payments[:-1], start=1)
        ]
        last_code = payments[-1][0]
        commands.append(("payment_final", self.codec.direct_payment_line(last_code)))
        return commands

    def _build_invoice_commands(
        self, document: Mapping[str, Any]
    ) -> tuple[list[tuple[str, str]], Decimal, Decimal]:
        commands: list[tuple[str, str]] = []

        if self.cashier_secret is not None:
            commands.append(
                ("cashier_login", self.codec.cashier_login_line(self.cashier_secret))
            )

        customer_fields = (
            (0, document.get("client_rif")),
            (1, document.get("client_name")),
            (2, document.get("client_address")),
        )
        for line_no, value in customer_fields:
            if value not in (None, ""):
                commands.append(
                    (f"customer_{line_no}", self.codec.customer_line(line_no, value))
                )

        item_commands, base_total, tax_total = self._invoice_lines(document)
        commands.extend(item_commands)
        commands.append(("subtotal", self.codec.subtotal_line()))

        total_bs = _decimal(document.get("total_bs"), default=str(base_total + tax_total))
        if _decimal(document.get("discount_total_bs")) != 0:
            raise ValueError("HKA80: descuentos aún no implementados en la secuencia de factura.")

        commands.extend(self._payment_commands(document, total_bs=total_bs))
        return commands, total_bs, tax_total

    def issue_invoice(self, document: Mapping[str, Any]) -> FiscalResult:
        """开一张 HKA80 正单。

        ``document`` 约定：
        - client_rif / client_name / client_address
        - lines: [{description, quantity, unit_price_bs, tax_rate, base_bs, tax_bs}]
          其中 unit_price_bs 是“不含 IVA 的单价”，税额由机器按 tax_rate 计算。
        - payments: [{method_code, amount_bs}]；单笔 01 现金走 ``101``。
        - total_bs: 可选，不传则由行金额汇总。
        """
        status = self._read_status()
        if not status.ready:
            raise FiscalProtocolError(
                "HKA80: la máquina no está lista para facturar.",
                code="NOT_READY",
            )
        if status.flags.get("fiscal_transaction"):
            raise FiscalProtocolError(
                "HKA80: hay una transacción fiscal abierta; no se envía otra factura.",
                code="FISCAL_TRANSACTION_OPEN",
            )

        before = self._read_s1()
        commands, total_bs, tax_total = self._build_invoice_commands(document)

        for label, payload in commands:
            self._send_command(payload, label=label)

        # 最后一条付款命令会关单并打印；给打印机留一点收尾时间再读 S1。
        time.sleep(0.5)
        after = self._read_s1()

        try:
            before_no = int(before.last_invoice_no or 0)
            after_no = int(after.last_invoice_no or 0)
        except ValueError as exc:
            raise FiscalProtocolError(
                f"HKA80: número de factura S1 no es entero: {before.last_invoice_no!r} -> "
                f"{after.last_invoice_no!r}"
            ) from exc

        if after_no == before_no:
            raise FiscalProtocolError(
                "HKA80: la máquina aceptó los comandos pero S1 no muestra una factura "
                "nueva; revise el ticket antes de reintentar.",
                code="INVOICE_NOT_CONFIRMED",
            )

        return FiscalResult(
            success=True,
            invoice_no=after.last_invoice_no or None,
            control_no=None,
            fiscal_serial=after.machine_registration or self.fiscal_serial,
            issued_at=after.issued_at,
            total_bs=total_bs,
            tax_bs=tax_total,
            igtf_bs=Decimal("0.00"),
            raw_payload=after.raw_payload,
            raw_frame=after.raw_frame,
            capability_warnings=(
                "HKA80 no devuelve Número de Control por S1; léalo del ticket fiscal.",
            ),
        )

    def report_x(self) -> FiscalResult:
        self._send_command(self.codec.report_x_line(), label="reporte X")
        return FiscalResult(
            success=True,
            raw_payload=b"I0X",
            capability_warnings=("Reporte X enviado; la impresión puede tardar varios segundos.",),
        )

    def report_z(self) -> FiscalResult:
        # Z cierra el día fiscal y no debe ejecutarse en pruebas.
        if not self.allow_z:
            raise FiscalNotImplementedError(
                "HKA80: reporte Z deshabilitado; construya el driver con allow_z=True "
                "solo después de autorización operativa."
            )
        self._send_command(self.codec.report_z_line(), label="reporte Z")
        return FiscalResult(
            success=True,
            raw_payload=b"I0Z",
            capability_warnings=("Reporte Z cierra el día fiscal; no repetir sin autorización.",),
        )

    def issue_credit_note(self, document: Mapping[str, Any]) -> FiscalResult:
        raise FiscalNotImplementedError(
            "HKA80: la nota de crédito (d/f) aún no está verificada en máquina real "
            "por FUNCIONALIDAD LIMITADA. No se envía hasta validar la secuencia."
        )

    def void_document(self, document_ref: Mapping[str, Any], reason: str) -> FiscalResult:
        raise FiscalNotImplementedError(
            "HKA80: la anulación ('7') aún no está verificada en máquina real. "
            "No se envía hasta confirmar el formato exacto."
        )

    def close(self) -> None:
        self.transport.close()
        self._opened = False
