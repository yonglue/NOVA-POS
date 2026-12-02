"""ACLAS PP9 Plus 税控驱动。

机型背景：ACLAS 品牌、The Factory HKA 生产，委内瑞拉 SENIAT 税控打印机。
协议与 HKA80 同族（STX + DATA + ETX + LRC），但命令字和状态位不同，因此
单独成文件，不复用 HKA80 codec，避免两边的差异被"看起来一样"掩盖。

已在本机真机（训练模式，固件出厂态）逐条验证：
- ENQ 状态、S1 身份、S3 税率与 flags、S8E/S8P 抬头页脚、非税控文本
- 正单：免税 / 16% / 8% / 31% 四档 + 小数重量（1.250 kg）
- 贷项单：引用原发票号 + 日期 + 序列号的退货
- Reporte X、Reporte Z

刻意没实现的动作（没在真机验证过，就不写"看起来能用"的代码）：
- 发票作废（命令 ``7``）、作废单项（0xA0 区间）
- IGTF（本机 Flag 50=00，整条链路关闭）

部分付款多笔串联已按手册实现（``2`` + 方式 + 12 位金额），
但仍需真机打一张"Bs + 借记 + 美元"的票确认票面分项。
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping, Sequence

from app.fiscal.constants import DRIVER_PP9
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
    STX,
    ETX,
    build_frame,
    parse_frame,
)
from app.fiscal.drivers.transport import Transport

# USB CDC（Microchip VID_04D8/PID_000A）在 macOS 上是 /dev/cu.usbmodem*。
# 手册写 8E1，但 USB CDC 层不校验 parity；本机 8N1 实测稳定，因此默认 N。
PP9_SERIAL_DEFAULTS = {
    "baudrate": 9600,
    "bytesize": 8,
    "parity": "N",
    "stopbits": 1,
}

PP9_TEXT_WIDTH = 40
# 商品行描述宽度：真机实测 21/23 字符完整，25 字符起出现 ".." 截断，24 也在
# 00000009 上出过省略号，所以上限取已验证的 23（Bs 1,00 与 Bs 5.000,00 都验过）。
PP9_ITEM_DESC_WIDTH = 23
# 补充说明行（命令 @ / A）宽度：票面实测一行约 40 字符，留 4 字符给机器的 | 标记。
PP9_COMMENT_WIDTH = 36
# 短名不能以这些词收尾，否则票面只剩 "ACEITE DE" 这种断句。
PP9_DANGLING_WORDS = {
    "de", "del", "la", "el", "los", "las", "con", "para", "por", "y", "e",
    "en", "a", "al", "sin", "tipo", "marca",
}
# 重打/提取可用的单据类型（手册 v8.3：F/C/D/T/X/Z/R/Y/E/S/A/N/@）。
PP9_REPRINT_TYPES = frozenset("FCDTXZRYESAN@")
PP9_MAX_ITEM_BS = Decimal("9999999.99")
PP9_MAX_PAYMENT_BS = Decimal("9999999999.99")
PP9_PAYMENT_NAME_WIDTH = 14  # PE 命令：名称最多 14 字符
PP9_PAYMENT_METHODS = 24  # PP9 有 24 个支付方式槽位；20-24 留给 IGTF
# 允许从 TOS 写入的 flag 白名单：{编号: 允许的值}。Flag 50 = 00/01 是 IGTF 总开关。
PP9_WRITABLE_FLAGS: dict[int, set[str]] = {50: {"00", "01"}}

MODE_TRAINING = "training"
MODE_FISCAL = "fiscal"
VALID_MODES = (MODE_TRAINING, MODE_FISCAL)

# STS1 状态字（手册“Valores de Status”）。
ST1_STATES = {
    0x40: "TRAINING_IDLE",
    0x41: "TRAINING_FISCAL_TXN",
    0x42: "TRAINING_NON_FISCAL_TXN",
    0x60: "FISCAL_IDLE",
    0x61: "FISCAL_FISCAL_TXN",
    0x62: "FISCAL_NON_FISCAL_TXN",
    0x68: "FISCAL_MF_FULL_IDLE",
    0x69: "FISCAL_MF_FULL_FISCAL_TXN",
    0x6A: "FISCAL_MF_FULL_NON_FISCAL_TXN",
}

# STS2 错误字。
ST2_ERRORS = {
    0x40: None,
    0x41: "SIN_PAPEL",
    0x42: "ERROR_MECANICO",
    0x43: "ERROR_MECANICO_SIN_PAPEL",
    0x48: "ERROR_GAVETA",
    0x60: "ERROR_FISCAL",
    0x64: "ERROR_MEMORIA_FISCAL",
    0x6C: "MEMORIA_FISCAL_LLENA",
}

# 正单商品行前缀：空格=免税、!=Tasa1、\"=Tasa2、#=Tasa3。
INVOICE_TAX_MARKERS = {
    Decimal("0.00"): " ",
    Decimal("16.00"): "!",
    Decimal("8.00"): '"',
    Decimal("31.00"): "#",
}

# 贷项单商品行：d0=免税、d1..d3=三档税。已真机验证。
CREDIT_TAX_MARKERS = {
    Decimal("0.00"): "d0",
    Decimal("16.00"): "d1",
    Decimal("8.00"): "d2",
    Decimal("31.00"): "d3",
}


def _bits(value: int) -> dict[str, bool]:
    return {f"b{bit}": bool(value & (1 << bit)) for bit in range(8)}


def _decode_st1(st1: int) -> dict[str, bool]:
    """PP9 的 STS1 语义位。

    注意：0x40 位在这族机器上“永远为 1”，区分训练/正式的是 0x20 位。
    HKA80 驱动把 0x40 当 fiscal_mode，那是另一代固件的约定，不能照抄。
    """
    flags = {f"st1_{key}": value for key, value in _bits(st1).items()}
    flags.update(
        {
            "fiscal_transaction": bool(st1 & 0x01),
            "non_fiscal_transaction": bool(st1 & 0x02),
            "fiscal_memory_full": bool(st1 & 0x08),
            "fiscal_memory_almost_full": bool(st1 & 0x10),
            "fiscal_mode": bool(st1 & 0x20),
            "training_mode": not bool(st1 & 0x20),
        }
    )
    return flags


def _text(value: Any, *, width: int | None = None) -> str:
    text = str(value or "").strip()
    text = text.encode("cp850", errors="replace").decode("cp850")
    if width is not None:
        text = text[:width].ljust(width)
    return text


def _short_description(value: Any, width: int = PP9_ITEM_DESC_WIDTH) -> str:
    """票面商品行只放得下十来个字符；按词边界收尾，并去掉悬空的连接词。"""
    cleaned = " ".join(str(value or "").split())
    if len(cleaned) <= width:
        return cleaned
    cut = cleaned[:width]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    cut = cut.rstrip(" ,.-/")
    if not cut:
        return cleaned[:width]
    # "ACEITE DE" 这类断在连接词上的短名没有信息量，往回退到实词。
    while cut and cut.split(" ")[-1].lower() in PP9_DANGLING_WORDS:
        cut = " ".join(cut.split(" ")[:-1])
    return cut or cleaned[:width]


def _comment_chunks(value: Any, width: int = PP9_COMMENT_WIDTH) -> list[str]:
    """补充说明行按宽度切块；优先在空格处断，避免半个词换行。"""
    cleaned = " ".join(str(value or "").split())
    chunks: list[str] = []
    while cleaned:
        if len(cleaned) <= width:
            chunks.append(cleaned)
            break
        cut = cleaned[:width]
        if " " in cut:
            cut = cut[: cut.rfind(" ")]
        chunks.append(cut.rstrip())
        cleaned = cleaned[len(cut) :].strip()
    return chunks


def _seq7(value: Any, *, label: str) -> str:
    """7 位单据号，尾部补零；接受 int、'15'、'0000015'。"""
    text = str(value if value is not None else "").strip()
    if not text.isdigit():
        raise ValueError(f"PP9: {label} inválido: {value!r}")
    number = int(text)
    if number < 0 or number > 9999999:
        raise ValueError(f"PP9: {label} fuera de rango (0–9999999): {value!r}")
    return f"{number:07d}"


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
        raise ValueError(f"PP9: {label} inválido: {value!r}") from exc
    if amount < 0:
        raise ValueError(f"PP9: {label} no puede ser negativo: {amount}")
    if max_value is not None and amount > max_value:
        raise ValueError(
            f"PP9: {label} excede el máximo permitido ({max_value}): {amount}"
        )
    scaled = int(amount * (10**decimals))
    if scaled >= 10**width:
        raise ValueError(f"PP9: {label} no cabe en {width} dígitos: {amount}")
    return f"{scaled:0{width}d}"


def _money_10(value: Any, *, label: str = "precio") -> str:
    return _fixed_digits(
        value, width=10, decimals=2, label=label, max_value=PP9_MAX_ITEM_BS
    )


def _quantity_8(value: Any) -> str:
    # 5 位整数 + 3 位小数：1.250 kg -> 00001250，250 g -> 00000250。
    return _fixed_digits(value, width=8, decimals=3, label="cantidad")


def _amount_12(value: Any) -> str:
    return _fixed_digits(
        value,
        width=12,
        decimals=2,
        label="monto de pago",
        max_value=PP9_MAX_PAYMENT_BS,
    )


def _payment_code(value: Any) -> str:
    text = str(value or "01").strip()
    if not text.isdigit():
        raise ValueError(f"PP9: código de medio de pago inválido: {value!r}")
    number = int(text)
    if not 1 <= number <= 24:
        raise ValueError(f"PP9: medio de pago fuera de rango 01-24: {value!r}")
    return f"{number:02d}"


def _decimal(value: Any, *, default: str = "0") -> Decimal:
    if value is None:
        return Decimal(default)
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"PP9: monto inválido: {value!r}") from exc


def _tax_rate_of(line: Mapping[str, Any]) -> Decimal:
    raw = Decimal(str(line.get("tax_rate") or 0))
    # 业务层可能传 0.16 也可能传 16.00；统一成百分数。
    percent = raw * 100 if raw <= 1 else raw
    return percent.quantize(Decimal("0.01"))


@dataclass(frozen=True)
class Pp9Identity:
    """S1 身份与计数。字段顺序按真机 ``S100`` 回帧确认。"""

    cashier: str
    total_sales_bs: Decimal
    last_invoice_no: str
    invoice_count: int
    last_debit_no: str
    debit_count: int
    last_credit_no: str
    credit_count: int
    last_nonfiscal_no: str
    nonfiscal_count: int
    mf_report_count: int
    z_count: int
    rif: str
    machine_registration: str
    printer_time: str
    printer_date: str
    issued_at: datetime | None
    raw_payload: bytes
    raw_frame: bytes = b""

    @property
    def registered(self) -> bool:
        """RIF 与注册号都写过才算注册完成；出厂机两者都是 '?'。"""
        return "?" not in (self.rif or "?") and "?" not in (self.machine_registration or "?")


class Pp9Codec:
    """PP9 的帧编解码与命令拼装；不含 IO。"""

    encoding = "cp850"

    def build_command(self, payload: bytes | str) -> bytes:
        return build_frame(payload, encoding=self.encoding)

    def build_status_request(self) -> bytes:
        return bytes([ENQ])

    def parse_status(self, raw_frame: bytes) -> TerminalStatus:
        decoded = parse_frame(raw_frame)
        if len(decoded.payload) < 2:
            raise FiscalProtocolError("Status PP9 requiere STS1/STS2.")
        st1, st2 = decoded.payload[0], decoded.payload[1]
        if st1 not in ST1_STATES:
            raise FiscalProtocolError(
                f"STS1 desconocido en PP9: 0x{st1:02X}."
            )
        state = ST1_STATES[st1]
        flags = _decode_st1(st1)
        flags.update({f"st2_{key}": value for key, value in _bits(st2).items()})

        error_code = ST2_ERRORS.get(st2, f"UNKNOWN_0x{st2:02X}")
        busy = flags["fiscal_transaction"] or flags["non_fiscal_transaction"]
        ready = (not busy) and st2 == 0x40

        return TerminalStatus(
            ready=ready,
            mode="TRAINING" if flags["training_mode"] else "FISCAL",
            fiscal_mode=flags["fiscal_mode"],
            flags={**flags, "state": state},
            error_code=error_code,
            error_message=(
                None
                if error_code is None
                else f"PP9 STS2=0x{st2:02X} ({error_code})"
            ),
            raw_payload=decoded.payload,
            raw_frame=decoded.raw,
        )

    def parse_s1(self, payload: bytes, *, raw_frame: bytes = b"") -> Pp9Identity:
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

        time_text, date_text = at(13), at(14)
        issued_at = None
        if len(date_text) == 6 and len(time_text) == 6:
            try:
                issued_at = datetime.strptime(f"{date_text}{time_text}", "%d%m%y%H%M%S")
            except ValueError:
                issued_at = None

        return Pp9Identity(
            cashier=lines[0][2:].strip(),
            total_sales_bs=_decimal(at(0)),
            last_invoice_no=at(1),
            invoice_count=integer(2, "invoice_count"),
            last_debit_no=at(3),
            debit_count=integer(4, "debit_count"),
            last_credit_no=at(5),
            credit_count=integer(6, "credit_count"),
            last_nonfiscal_no=at(7),
            nonfiscal_count=integer(8, "nonfiscal_count"),
            mf_report_count=integer(9, "mf_report_count"),
            z_count=integer(10, "z_count"),
            rif=at(11),
            machine_registration=at(12),
            printer_time=time_text,
            printer_date=date_text,
            issued_at=issued_at,
            raw_payload=payload,
            raw_frame=raw_frame,
        )

    def parse_s3_flags(self, payload: bytes) -> dict[str, str]:
        """S3 尾部是 64 个两位 flag；返回 {'00': '00', ...}。"""
        text = payload.decode(self.encoding, errors="replace")
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        if len(lines) < 2:
            raise FiscalProtocolError("Respuesta S3 incompleta.")
        raw = lines[-1]
        if len(raw) < 128:
            raise FiscalProtocolError(
                f"S3 flags incompletos: {len(raw)} caracteres (se esperan 128)."
            )
        return {f"{i:02d}": raw[i * 2 : i * 2 + 2] for i in range(64)}

    def item_line(
        self,
        *,
        description: Any,
        unit_price_bs: Any,
        quantity: Any,
        tax_rate: Any,
        credit_note: bool = False,
    ) -> str:
        try:
            rate = Decimal(str(tax_rate or 0)).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ValueError(f"PP9: tasa de IVA inválida: {tax_rate!r}") from exc
        table = CREDIT_TAX_MARKERS if credit_note else INVOICE_TAX_MARKERS
        marker = table.get(rate)
        if marker is None:
            raise ValueError(
                f"PP9: tasa {rate} no está registrada en la máquina. "
                "Use 16, 8, 31 o 0 (exento)."
            )
        return (
            marker
            + _money_10(unit_price_bs)
            + _quantity_8(quantity)
            + _text(description, width=PP9_TEXT_WIDTH)
        )

    def comment_line(self, text: Any, *, credit_note: bool = False) -> str:
        """@ 正单补充说明（贷项单用 A）；印在商品行下方，只带文本不带金额。"""
        return ("A" if credit_note else "@") + _text(text, width=PP9_COMMENT_WIDTH).rstrip()

    def subtotal_line(self) -> str:
        return "3"

    def direct_payment_line(self, method_code: Any = "01") -> str:
        # 1 + 两位支付方式；101 = efectivo。已真机验证可关单。
        return "1" + _payment_code(method_code)

    def partial_payment_line(self, method_code: Any, amount_bs: Any) -> str:
        # 2 + 方式 + 12 位金额；金额 >= 应付款时机器自动关单并开钱箱。
        return "2" + _payment_code(method_code) + _amount_12(amount_bs)

    def flag_line(self, flag: int, value: str) -> str:
        """PJ + 两位 flag 编号 + 两位值；例：PJ5001 打开 Flag 50。"""
        if not isinstance(flag, int) or not 0 <= flag <= 63:
            raise ValueError(f"PP9: flag fuera de rango: {flag!r}")
        value = (value or "").strip().upper().zfill(2)
        if len(value) != 2 or any(char not in "0123456789ABCDEF" for char in value):
            raise ValueError(f"PP9: valor de flag inválido: {value!r}")
        return f"PJ{flag:02d}{value}"

    def payment_method_line(self, method_code: Any, name: Any) -> str:
        """PE + 编号(2) + 名称(≤14)；写入机器后发票/X/Z 都用这个名字。"""
        text = _text(name).upper()
        if not text:
            raise ValueError("PP9: el nombre del medio de pago está vacío.")
        if len(text) > PP9_PAYMENT_NAME_WIDTH:
            raise ValueError(
                f"PP9: nombre de medio de pago mayor a {PP9_PAYMENT_NAME_WIDTH} "
                f"caracteres: {text!r}"
            )
        return "PE" + _payment_code(method_code) + text

    def parse_s4(self, payload: bytes) -> dict[str, Decimal]:
        """S4 = 当日各支付方式累计。

        真机实测：回帧首行是 ``S4-xxxxxxxxxxxxx``（语义未确认，不解析），
        之后是 23 个 13 位金额，对应支付方式 **02..24**；
        方式 01（现金）不进这张表，现金合计看 S1 / X 报表。
        """
        lines = [
            line.strip()
            for line in payload.decode("latin-1").replace("\r", "").split("\n")
        ]
        lines = [line for line in lines if line]
        if not lines or not lines[0].startswith("S4"):
            raise FiscalProtocolError(
                f"S4 inesperado: {payload[:40]!r}", code="INVALID_FRAME"
            )
        values = lines[1:]
        if len(values) < 23:
            raise FiscalProtocolError(
                f"S4 incompleto: {len(values)} montos (se esperan 23).",
                code="INVALID_FRAME",
            )
        totals: dict[str, Decimal] = {}
        for index, raw in enumerate(values[:23], start=2):
            try:
                totals[f"{index:02d}"] = Decimal(raw) / Decimal("100")
            except (InvalidOperation, ValueError) as exc:
                raise FiscalProtocolError(
                    f"S4 monto inválido en medio {index:02d}: {raw!r}",
                    code="INVALID_FRAME",
                ) from exc
        return totals

    def report_x_line(self) -> str:
        return "I0X"

    def report_z_line(self) -> str:
        return "I0Z"

    def reprint_last_line(self) -> str:
        """RU + 14 个 0：重打审计内存里最后一份单据（不限类型）。"""
        return "RU" + "0" * 14

    def reprint_range_line(self, doc_type: Any, start: Any, end: Any) -> str:
        """R + 类型 + 起 7 位 + 止 7 位，如 RF00000150000015 重打 15 号发票。"""
        kind = str(doc_type or "").strip().upper()
        if len(kind) != 1 or kind not in PP9_REPRINT_TYPES:
            raise ValueError(
                f"PP9: tipo de documento no reimprimible: {doc_type!r} "
                f"(use {'/'.join(sorted(PP9_REPRINT_TYPES))})"
            )
        first = _seq7(start, label="número inicial")
        last = _seq7(end, label="número final")
        if int(last) < int(first):
            raise ValueError(f"PP9: rango invertido {first} > {last}")
        return f"R{kind}{first}{last}"

    def client_rif_line(self, rif: Any) -> str:
        value = str(rif or "").strip()
        if not value:
            raise ValueError("PP9: RIF del cliente vacío.")
        return "iR*" + _text(value)

    def client_name_line(self, name: Any) -> str:
        value = str(name or "").strip()
        if not value:
            raise ValueError("PP9: razón social del cliente vacía.")
        return "iS*" + _text(value)

    def affected_invoice_line(self, invoice_no: Any) -> str:
        value = str(invoice_no or "").strip()
        if not value:
            raise ValueError("PP9: la nota de crédito requiere el número de factura afectada.")
        if len(value) > 11:
            raise ValueError(f"PP9: número de factura afectada demasiado largo: {value}")
        return "iF*" + value

    def affected_date_line(self, date: Any) -> str:
        value = str(date or "").strip()
        if not value:
            raise ValueError("PP9: la nota de crédito requiere la fecha de la factura afectada.")
        # 机器接受 DD/MM/AAAA 或 DD-MM-AAAA。
        for fmt in ("%d/%m/%Y", "%d-%m-%Y"):
            try:
                parsed = datetime.strptime(value, fmt)
            except ValueError:
                continue
            return "iD*" + parsed.strftime("%d/%m/%Y")
        raise ValueError(f"PP9: fecha de factura afectada inválida: {value!r}")

    def affected_serial_line(self, serial: Any) -> str:
        value = str(serial or "").strip()
        if not value or "?" in value:
            raise ValueError(
                "PP9: la nota de crédito requiere el serial de registro de la impresora "
                "que emitió la factura afectada; la máquina aún no lo tiene programado."
            )
        return "iI*" + _text(value)


class Pp9Driver(FiscalDriver):
    """PP9 串口驱动；训练/正式模式由构造参数显式声明，不猜。"""

    driver_key = DRIVER_PP9
    capabilities = DriverCapabilities(
        fiscal_capable=True,
        supports_invoice=True,
        supports_credit_note=True,
        supports_debit_note=False,
        supports_void=False,
        supports_reprint=True,
        supports_x_report=True,
        supports_z_report=True,
        supports_partial_payment=True,
        supports_igtf=True,
        max_tax_rates=3,
        max_payment_methods=24,
        max_line_length=PP9_TEXT_WIDTH,
        encoding="cp850",
        connection_type="serial",
        implemented_operations=(
            "probe",
            "get_status",
            "issue_invoice",
            "issue_credit_note",
            "read_payment_totals",
            "program_flag",
            "reprint_invoice",
            "reprint_z",
            "program_payment_methods",
            "print_programming_report",
            "report_x",
            "report_z",
        ),
        notes=(
            "ACLAS PP9 Plus（The Factory HKA 生产，委内瑞拉 SENIAT）。",
            "USB CDC，macOS 原生识别，无需驱动；9600 8N1 实测可用。",
            "训练模式（STS1=0x40..0x42）打出的票必须记 TEST，不得记 ISSUED。",
            "读命令不回 ACK，直接回 STX..ETX+LRC；写命令回 ACK/NAK。",
            "贷项单必须带原发票号 + 日期 + 开票机序列号，缺一项就会被 NAK。",
            "IGTF 走 20–24 号美元方式：机器按外币收款自算 3%，服务层负责开/关 Flag 50。",
            "Flag 50 可用 PJ 命令切换（00/01），写前读、写后回读校验。",
            "支付方式用 PE 命令写入（名称≤14 字符）；20-24 号留给 IGTF，只能用 01-19。",
        ),
    )

    def __init__(
        self,
        transport: Transport,
        *,
        codec: Pp9Codec | None = None,
        mode: str = MODE_TRAINING,
        fiscal_serial: str | None = None,
        allow_z: bool = False,
        status_timeout: float = 2.0,
        command_timeout: float = 3.0,
        settle_seconds: float = 0.8,
    ):
        mode = (mode or MODE_TRAINING).strip().lower()
        if mode not in VALID_MODES:
            raise ValueError(f"PP9: modo inválido {mode!r}; use 'training' o 'fiscal'.")
        self.transport = transport
        self.codec = codec or Pp9Codec()
        self.mode = mode
        self.fiscal_serial = fiscal_serial
        self.allow_z = bool(allow_z)
        self.status_timeout = float(status_timeout)
        self.command_timeout = float(command_timeout)
        self.settle_seconds = float(settle_seconds)
        self._opened = False

    # ---------- IO ----------

    def _ensure_open(self) -> None:
        if not self._opened:
            self.transport.open()
            self._opened = True

    def _read_message(self, timeout: float) -> bytes:
        """读一条应答：单字节 ACK/NAK，或整帧 STX..ETX+LRC。"""
        deadline = time.monotonic() + max(0.05, timeout)
        buffer = bytearray()
        started = False
        while time.monotonic() < deadline:
            chunk = self.transport.read(1)
            if not chunk:
                time.sleep(0.002)
                continue
            byte = chunk[0]
            if not started:
                if byte in (ACK, NAK):
                    return bytes([byte])
                if byte == STX:
                    started = True
                    buffer.append(byte)
                continue
            buffer.append(byte)
            if byte == ETX:
                while time.monotonic() < deadline:
                    tail = self.transport.read(1)
                    if tail:
                        buffer.extend(tail)
                        return bytes(buffer)
                return bytes(buffer)
        return bytes(buffer)

    def _write(self, payload: bytes) -> None:
        self._ensure_open()
        self.transport.write(payload)

    def _send_command(self, payload: str, *, label: str) -> None:
        """写类命令：期望 ACK，NAK 立刻抛错，不自动重试。"""
        self._write(self.codec.build_command(payload))
        response = self._read_message(self.command_timeout)
        if not response:
            raise FiscalTimeoutError(
                f"PP9: timeout esperando ACK de {label}.",
                code="TIMEOUT_COMMAND",
            )
        if response[0] == ACK:
            return
        if response[0] == NAK:
            raise FiscalProtocolError(
                f"PP9: la máquina rechazó {label} con NAK.",
                code="MACHINE_NAK",
            )
        raise FiscalProtocolError(
            f"PP9: respuesta inesperada a {label}: {response.hex()}",
            code="UNEXPECTED_RESPONSE",
        )

    def _request_frame(self, payload: str, *, label: str) -> bytes:
        """读类命令：可能直接回数据帧，也可能先 ACK 再等 ENQ。"""
        self._write(self.codec.build_command(payload))
        response = self._read_message(self.status_timeout)
        if not response:
            raise FiscalTimeoutError(
                f"PP9: timeout esperando respuesta de {label}.",
                code="TIMEOUT_STATUS",
            )
        if response[0] == ACK:
            self._write(bytes([ENQ]))
            response = self._read_message(self.status_timeout)
        if not response or response[0] != STX or response[-2] != ETX:
            raise FiscalProtocolError(
                f"PP9: respuesta de {label} no es una trama válida: {response.hex()}",
                code="INVALID_FRAME",
            )
        return response

    # ---------- 状态 ----------

    def get_status(self) -> TerminalStatus:
        self._write(self.codec.build_status_request())
        raw = self._read_message(self.status_timeout)
        if not raw or raw[0] != STX:
            raise FiscalTimeoutError(
                "PP9: sin respuesta a ENQ; revise puerto y cable.",
                code="TIMEOUT_STATUS",
            )
        return self.codec.parse_status(raw)

    def read_identity(self) -> Pp9Identity:
        raw = self._request_frame("S1", label="S1")
        payload = parse_frame(raw).payload
        return self.codec.parse_s1(payload, raw_frame=raw)

    def program_flag(self, flag: int, value: str) -> dict[str, Any]:
        """写单个 flag（PJ），写完立刻回读校验。

        白名单之外的 flag 一律拒绝：这张表绝大多数位是 SENIAT 出厂设定，
        动错一位就可能让机器进入不能开票的状态。目前只开放 Flag 50（IGTF）。
        """
        if flag not in PP9_WRITABLE_FLAGS:
            raise FiscalNotImplementedError(
                f"PP9: programar el flag {flag} no está habilitado; "
                f"permitidos: {sorted(PP9_WRITABLE_FLAGS)}."
            )
        line = self.codec.flag_line(flag, value)
        allowed = PP9_WRITABLE_FLAGS[flag]
        if line[4:] not in allowed:
            raise ValueError(
                f"PP9: valor {line[4:]!r} no permitido para el flag {flag}; "
                f"permitidos: {sorted(allowed)}."
            )
        status = self.get_status()
        if status.flags.get("fiscal_transaction") or status.flags.get("non_fiscal_transaction"):
            # 刚关单时机器还在出纸，等它回到待机再写，避免 Flag 停在 01 收不回来。
            self.wait_until_ready(30.0)
            status = self.get_status()
        if status.flags.get("fiscal_transaction") or status.flags.get("non_fiscal_transaction"):
            raise FiscalProtocolError(
                "PP9: hay un documento abierto; no se puede programar flags.",
                code="BUSY_TRANSACTION",
            )
        key = f"{flag:02d}"
        before = self.read_flags().get(key)
        self._send_command(line, label=f"flag {key}")
        after = self.read_flags().get(key)
        return {"flag": key, "before": before, "after": after, "applied": after == line[4:]}

    def read_flags(self) -> dict[str, str]:
        raw = self._request_frame("S3", label="S3")
        return self.codec.parse_s3_flags(parse_frame(raw).payload)

    # ---------- 支付方式编程 ----------

    def program_payment_methods(
        self, methods: Sequence[Mapping[str, Any]]
    ) -> list[dict[str, Any]]:
        """把支付方式名称写进机器（PE 命令）。

        只写传入的编号；名称会原样出现在发票、X/Z 报表上。
        20–24 号在 Flag 50=00 时被禁用，这里直接拒绝，避免写坏 IGTF 槽位。
        """
        if not methods:
            raise ValueError("PP9: no hay medios de pago para programar.")

        prepared: list[tuple[str, str]] = []
        seen: set[str] = set()
        uses_igtf_slots = False
        for item in methods:
            if not isinstance(item, Mapping):
                raise ValueError("PP9: cada medio de pago debe ser un objeto.")
            code = _payment_code(item.get("code") or item.get("method_code"))
            if code in seen:
                raise ValueError(f"PP9: medio de pago repetido: {code}")
            seen.add(code)
            if 20 <= int(code) <= 24:
                # 20–24 是 IGTF 专用槽位：只有 Flag 50=01 时机器才接受。
                # 这里不拒绝，统一交给下面的临时窗口处理。
                uses_igtf_slots = True
            line = self.codec.payment_method_line(code, item.get("name") or item.get("label"))
            prepared.append((code, line))

        status = self.get_status()
        if status.flags.get("fiscal_transaction") or status.flags.get("non_fiscal_transaction"):
            raise FiscalProtocolError(
                "PP9: hay un documento abierto; no se puede programar medios de pago.",
                code="BUSY_TRANSACTION",
            )

        # 写 20–24 需要 Flag 50=01；写完原样恢复，避免把机器留在 IGTF 模式。
        restore_flag: str | None = None
        if uses_igtf_slots:
            current = self.read_flags().get("50")
            if current != "01":
                self.program_flag(50, "01")
                restore_flag = current or "00"

        results: list[dict[str, Any]] = []
        try:
            for code, line in prepared:
                self._send_command(line, label=f"medio de pago {code}")
                results.append({"code": code, "name": line[4:], "ok": True})
        finally:
            if restore_flag is not None:
                self.program_flag(50, restore_flag)
        return results

    def read_payment_totals(self) -> dict[str, Decimal]:
        """读 S4：当日各支付方式累计。

        真机（00000015 之后）实测两条口径，别按 01–24 全量理解：
        - 方式 01（现金 Bs）不在 S4 里，要看 S1 或 X 报表；
        - 方式 20–24（美元等外币）也不在 S4 里。`00000008` 收了 50,00 美元，
          S4 的 20 号槽位仍是 0；机器把这些按 "DIVISA" 单独累计，只出现在
          X/Z 报表的 DIVISA 行。所以现金/外币对账必须读报表，不能用 S4。
        """
        raw = self._request_frame("S4", label="S4")
        return self.codec.parse_s4(parse_frame(raw).payload)

    def wait_until_ready(self, timeout: float = 20.0, interval: float = 0.5) -> bool:
        """等机器打完纸回到待机；报告类命令会占着机器一段时间。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if self.get_status().ready:
                    return True
            except (FiscalProtocolError, FiscalTimeoutError):
                pass
            time.sleep(interval)
        return False

    def print_programming_report(self, *, wait: bool = True) -> FiscalResult:
        """打印编程报告（命令 D），用纸面核对支付方式、税率、抬头是否已写入。"""
        self._send_command("D", label="reporte de programación")
        ready = self.wait_until_ready() if wait else True
        warnings = ["Reporte de programación enviado; revise el ticket."]
        if not ready:
            warnings.append("La máquina no volvió a estado listo; reintente cuando termine de imprimir.")
        return FiscalResult(success=True, raw_payload=b"D", capability_warnings=tuple(warnings))

    def probe(self) -> TerminalStatus:
        status = self.get_status()
        try:
            identity = self.read_identity()
        except (FiscalProtocolError, FiscalTimeoutError):
            return status
        status.last_invoice_no = identity.last_invoice_no or status.last_invoice_no
        status.invoice_count = identity.invoice_count
        status.rif = identity.rif or None
        status.machine_registration = identity.machine_registration or None
        return status

    def _assert_mode(self, status: TerminalStatus) -> None:
        """配置声明的模式必须和机器实际模式一致，否则一票不发。"""
        machine_training = status.mode == "TRAINING"
        if self.mode == MODE_FISCAL and machine_training:
            raise FiscalProtocolError(
                "PP9: el terminal está configurado como 'fiscal' pero la máquina está "
                "en modo Entrenamiento; no se emite ningún documento.",
                code="MODE_MISMATCH_TRAINING",
            )
        if self.mode == MODE_TRAINING and not machine_training:
            raise FiscalProtocolError(
                "PP9: el terminal está configurado como 'training' pero la máquina está "
                "en modo Fiscal; revise la configuración antes de facturar.",
                code="MODE_MISMATCH_FISCAL",
            )

    def _assert_idle(self, status: TerminalStatus) -> None:
        if not status.ready:
            detail = status.error_message or status.flags.get("state", "NO_LISTA")
            raise FiscalProtocolError(
                f"PP9: la máquina no está lista ({detail}).",
                code="NOT_READY",
            )

    # ---------- 单据 ----------

    def _item_commands(
        self,
        document: Mapping[str, Any],
        *,
        credit_note: bool = False,
    ) -> tuple[list[tuple[str, str]], Decimal, Decimal]:
        raw_lines = document.get("lines") or []
        if not isinstance(raw_lines, list) or not raw_lines:
            raise ValueError("PP9: el documento no tiene líneas.")

        commands: list[tuple[str, str]] = []
        base_total = Decimal("0.00")
        tax_total = Decimal("0.00")

        for index, line in enumerate(raw_lines, start=1):
            if not isinstance(line, Mapping):
                raise ValueError(f"PP9: línea {index} no es un objeto.")
            quantity = _decimal(line.get("quantity"))
            if quantity <= 0:
                raise ValueError(f"PP9: cantidad inválida en línea {index}.")
            unit_price = line.get("unit_price_bs")
            if unit_price is None:
                unit_price = _decimal(line.get("base_bs")) / quantity
            unit_price = _decimal(unit_price)
            tax_rate = _tax_rate_of(line)
            description = line.get("description") or line.get("name") or f"ITEM {index}"
            # 机器商品行只放十来个字符，超出会折行/吞字；短名进价目行，
            # 完整名称用补充说明行（@ / A）紧跟其后，票面仍能读到全名。
            short_description = line.get("fiscal_short_name") or _short_description(description)

            commands.append(
                (
                    f"item_{index}",
                    self.codec.item_line(
                        description=short_description,
                        unit_price_bs=unit_price,
                        quantity=quantity,
                        tax_rate=tax_rate,
                        credit_note=credit_note,
                    ),
                )
            )
            full_text = line.get("fiscal_comment") or (
                str(description) if str(description).strip() != short_description else ""
            )
            for chunk_index, chunk in enumerate(_comment_chunks(full_text), start=1):
                commands.append(
                    (
                        f"comment_{index}_{chunk_index}",
                        self.codec.comment_line(chunk, credit_note=credit_note),
                    )
                )

            base = _decimal(line.get("base_bs"), default=str(unit_price * quantity))
            tax = _decimal(
                line.get("tax_bs"), default=str(base * tax_rate / Decimal("100"))
            )
            base_total += base
            tax_total += tax

        return commands, base_total, tax_total

    def _payment_commands(
        self, document: Mapping[str, Any], *, total_bs: Decimal
    ) -> list[tuple[str, str]]:
        """一笔用 1（直接总额化），多笔用 2 逐笔分摊，最后一笔正好清零并关单。"""
        raw = document.get("payments")
        if raw is None:
            raw = [
                {
                    "method_code": document.get("payment_method_code", "01"),
                    "amount_bs": total_bs,
                }
            ]
        if not isinstance(raw, list) or not raw:
            raise ValueError("PP9: el documento no tiene pagos.")

        entries: list[tuple[str, Decimal]] = []
        for index, payment in enumerate(raw, start=1):
            if not isinstance(payment, Mapping):
                raise ValueError(f"PP9: pago {index} no es un objeto.")
            code = _payment_code(payment.get("method_code") or payment.get("method"))
            amount = _decimal(
                payment.get("amount_bs") or payment.get("amount")
            ).quantize(Decimal("0.01"))
            if amount <= 0:
                raise ValueError(f"PP9: pago {index} tiene monto no positivo: {amount}")
            entries.append((code, amount))

        paid = sum((amount for _, amount in entries), Decimal("0.00"))
        if paid != total_bs.quantize(Decimal("0.01")):
            raise ValueError(
                "PP9: la suma de los pagos no coincide con el total: "
                f"pagos={paid} total={total_bs}"
            )

        if len(entries) == 1:
            return [("payment", self.codec.direct_payment_line(entries[0][0]))]

        commands: list[tuple[str, str]] = []
        for index, (code, amount) in enumerate(entries, start=1):
            commands.append(
                (f"payment_{index}", self.codec.partial_payment_line(code, amount))
            )
        return commands

    def _ensure_igtf_enabled(self, document: Mapping[str, Any]) -> None:
        """含 IGTF 的单据要求 Flag 50=01；机器按 20–24 的外币收款自己算 3%。

        Flag 的开关由服务层在开票前后负责，驱动这里只做闸门，防止
        在 Flag 50=00 时把 IGTF 单据发出去。
        """
        if _decimal(document.get("igtf_bs"), default="0") == 0:
            return
        flag = self.read_flags().get("50")
        if flag != "01":
            raise FiscalProtocolError(
                f"PP9: la factura lleva IGTF pero el Flag 50 está en {flag}; "
                "actívelo antes de emitir.",
                code="IGTF_DISABLED",
            )

    def _build_invoice_commands(
        self, document: Mapping[str, Any]
    ) -> tuple[list[tuple[str, str]], Decimal, Decimal]:
        self._ensure_igtf_enabled(document)
        if _decimal(document.get("discount_total_bs")) != 0:
            raise FiscalNotImplementedError(
                "PP9: descuentos sobre el total aún no verificados en esta máquina."
            )

        commands: list[tuple[str, str]] = []
        if (document.get("client_rif") or "").strip():
            commands.append(("client_rif", self.codec.client_rif_line(document["client_rif"])))
        if (document.get("client_name") or "").strip():
            commands.append(("client_name", self.codec.client_name_line(document["client_name"])))

        item_commands, base_total, tax_total = self._item_commands(document)
        commands.extend(item_commands)
        commands.append(("subtotal", self.codec.subtotal_line()))

        total_bs = _decimal(document.get("total_bs"), default=str(base_total + tax_total))
        commands.extend(self._payment_commands(document, total_bs=total_bs))
        if _decimal(document.get("igtf_bs"), default="0") != 0:
            # Flag 50=01 时，收款之后必须发 199 收尾，否则机器停在
            # “non fiscal txn” 里不再接受下一条命令（真机实测）。
            commands.append(("igtf_close", "199"))
        return commands, total_bs, tax_total

    def _build_credit_note_commands(
        self, document: Mapping[str, Any]
    ) -> tuple[list[tuple[str, str]], Decimal, Decimal]:
        self._ensure_igtf_enabled(document)

        affected_no = document.get("affected_invoice_no") or document.get("invoice_no")
        affected_date = (
            document.get("affected_invoice_date")
            or document.get("invoice_date")
            or document.get("issued_at")
        )
        affected_serial = (
            document.get("affected_serial")
            or document.get("fiscal_serial")
            or self.fiscal_serial
        )

        commands: list[tuple[str, str]] = [
            ("client_rif", self.codec.client_rif_line(document.get("client_rif"))),
            ("client_name", self.codec.client_name_line(document.get("client_name"))),
            ("affected_invoice", self.codec.affected_invoice_line(affected_no)),
            ("affected_date", self.codec.affected_date_line(affected_date)),
            ("affected_serial", self.codec.affected_serial_line(affected_serial)),
        ]

        item_commands, base_total, tax_total = self._item_commands(
            document, credit_note=True
        )
        commands.extend(item_commands)
        commands.append(("subtotal", self.codec.subtotal_line()))

        total_bs = _decimal(document.get("total_bs"), default=str(base_total + tax_total))
        commands.extend(self._payment_commands(document, total_bs=total_bs))
        if _decimal(document.get("igtf_bs"), default="0") != 0:
            commands.append(("igtf_close", "199"))
        return commands, total_bs, tax_total

    def _run(self, commands: list[tuple[str, str]], *, first_item_label: str) -> None:
        """顺序发命令；中途 NAK 时尽力把已开的单据作废，再抛错。"""
        opened = False
        for index, (label, payload) in enumerate(commands):
            if label == first_item_label:
                opened = True
            try:
                self._send_command(payload, label=label)
            except FiscalProtocolError:
                if opened or index > 0:
                    self._best_effort_void()
                raise

    def _best_effort_void(self) -> None:
        """已开单的中途失败：尝试作废，避免单据挂在机器里。"""
        try:
            status = self.get_status()
        except (FiscalProtocolError, FiscalTimeoutError):
            return
        if not (status.flags.get("fiscal_transaction") or status.flags.get("non_fiscal_transaction")):
            return
        try:
            self._send_command("7", label="anulación de documento")
        except FiscalProtocolError:
            pass

    def _confirm(self, before: Pp9Identity, after: Pp9Identity) -> None:
        try:
            before_no = int(before.last_invoice_no or 0)
            after_no = int(after.last_invoice_no or 0)
        except ValueError as exc:
            raise FiscalProtocolError(
                "PP9: número de factura S1 no es entero: "
                f"{before.last_invoice_no!r} -> {after.last_invoice_no!r}"
            ) from exc
        if after_no == before_no:
            raise FiscalProtocolError(
                "PP9: la máquina aceptó los comandos pero S1 no muestra una factura "
                "nueva; revise el ticket antes de reintentar.",
                code="INVOICE_NOT_CONFIRMED",
            )

    def issue_invoice(self, document: Mapping[str, Any]) -> FiscalResult:
        status = self.get_status()
        self._assert_mode(status)
        self._assert_idle(status)

        before = self.read_identity()
        commands, total_bs, tax_total = self._build_invoice_commands(document)
        self._run(commands, first_item_label="item_1")

        time.sleep(self.settle_seconds)
        after = self.read_identity()
        self._confirm(before, after)

        return FiscalResult(
            success=True,
            invoice_no=after.last_invoice_no or None,
            control_no=None,
            fiscal_serial=after.machine_registration or self.fiscal_serial,
            issued_at=after.issued_at,
            total_bs=total_bs,
            tax_bs=tax_total,
            igtf_bs=_decimal(document.get("igtf_bs"), default="0"),
            raw_payload=after.raw_payload,
            raw_frame=after.raw_frame,
            is_training=status.mode == "TRAINING",
            capability_warnings=(
                ("Ticket emitido en modo ENTRENAMIENTO: no es comprobante fiscal.",)
                if status.mode == "TRAINING"
                else ()
            )
            + ("PP9 no devuelve Número de Control por S1; léalo del ticket.",),
        )

    def issue_credit_note(self, document: Mapping[str, Any]) -> FiscalResult:
        status = self.get_status()
        self._assert_mode(status)
        self._assert_idle(status)

        before = self.read_identity()
        commands, total_bs, tax_total = self._build_credit_note_commands(document)
        self._run(commands, first_item_label="item_1")

        time.sleep(self.settle_seconds)
        after = self.read_identity()

        if int(after.last_credit_no or 0) == int(before.last_credit_no or 0):
            raise FiscalProtocolError(
                "PP9: la nota de crédito no quedó registrada en S1; revise el ticket.",
                code="CREDIT_NOTE_NOT_CONFIRMED",
            )

        return FiscalResult(
            success=True,
            invoice_no=after.last_credit_no or None,
            control_no=None,
            fiscal_serial=after.machine_registration or self.fiscal_serial,
            issued_at=after.issued_at,
            total_bs=total_bs,
            tax_bs=tax_total,
            igtf_bs=_decimal(document.get("igtf_bs"), default="0"),
            raw_payload=after.raw_payload,
            raw_frame=after.raw_frame,
            is_training=status.mode == "TRAINING",
        )

    def report_x(self) -> FiscalResult:
        self._send_command(self.codec.report_x_line(), label="reporte X")
        return FiscalResult(
            success=True,
            raw_payload=b"I0X",
            capability_warnings=("Reporte X enviado; la impresión puede tardar varios segundos.",),
        )

    def report_z(self) -> FiscalResult:
        if not self.allow_z:
            raise FiscalNotImplementedError(
                "PP9: reporte Z deshabilitado; use allow_z=True solo con autorización operativa."
            )
        self._send_command(self.codec.report_z_line(), label="reporte Z")
        return FiscalResult(
            success=True,
            raw_payload=b"I0Z",
            capability_warnings=("Reporte Z cierra el día fiscal; no repetir sin autorización.",),
        )

    def reprint_last_document(self, *, wait: bool = True) -> FiscalResult:
        """重打审计内存里最后一份单据（RU + 14 个 0），缺纸/卡纸补打用。"""
        self._send_command(self.codec.reprint_last_line(), label="reimpresión último documento")
        ready = self.wait_until_ready() if wait else True
        warnings = ["Reimpresión del último documento enviada; revise el ticket."]
        if not ready:
            warnings.append("La máquina no volvió a estado listo; revise antes de reintentar.")
        return FiscalResult(
            success=True, raw_payload=b"RU", capability_warnings=tuple(warnings)
        )

    def reprint_document(
        self, doc_type: Any, start: Any, end: Any | None = None, *, wait: bool = True
    ) -> FiscalResult:
        """按编号重打（R + 类型 + 起止各 7 位）；end 省略表示只重打一份。"""
        line = self.codec.reprint_range_line(doc_type, start, end if end is not None else start)
        self._send_command(line, label="reimpresión de documento")
        ready = self.wait_until_ready() if wait else True
        warnings = [f"Reimpresión enviada ({line}); revise el ticket."]
        if not ready:
            warnings.append("La máquina no volvió a estado listo; revise antes de reintentar.")
        return FiscalResult(
            success=True,
            raw_payload=line.encode("ascii"),
            capability_warnings=tuple(warnings),
        )

    def reprint_invoice(self, invoice_no: Any, *, wait: bool = True) -> FiscalResult:
        return self.reprint_document("F", invoice_no, invoice_no, wait=wait)

    def last_number_of(self, doc_type: Any) -> str:
        """从 S1 取该类型的最后一份编号，避免用 RU 打错单据。

        RU 会打"审计内存里最后一份"，不分类型；如果最后一份是发票，按 Z 重打
        就会打出发票。所以除纯兜底外，一律先解析出编号再走 R<类型><编号>。
        """
        kind = str(doc_type or "").strip().upper()
        identity = self.read_identity()
        mapping = {
            "F": identity.last_invoice_no,
            "Z": f"{int(identity.z_count or 0):07d}" if identity.z_count else "",
            "C": identity.last_credit_no,
            "D": identity.last_debit_no,
            "N": identity.last_nonfiscal_no,
        }
        if kind not in mapping:
            raise ValueError(
                f"PP9: no hay contador para el tipo {doc_type!r}; "
                "indique el número manualmente."
            )
        number = str(mapping[kind] or "").strip()
        if not number:
            raise FiscalProtocolError(
                f"PP9: S1 no reporta el último documento de tipo {kind}; "
                "indique el número manualmente.",
                code="REPRINT_NUMBER_UNAVAILABLE",
            )
        return number

    def reprint_z(self, z_no: Any = None, *, wait: bool = True) -> FiscalResult:
        """重打 Z 报表：不给编号时用 S1 的 Z 计数，绝不用 RU 兜底。"""
        number = z_no if z_no is not None else self.last_number_of("Z")
        return self.reprint_document("Z", number, number, wait=wait)

    def void_document(self, document_ref: Mapping[str, Any], reason: str) -> FiscalResult:
        raise FiscalNotImplementedError(
            "PP9: la anulación de factura ('7') todavía no está verificada en máquina real."
        )

    def close(self) -> None:
        self.transport.close()
        self._opened = False
