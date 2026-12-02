"""RIGAZSA / NetSoft 串口协议（从 NetSoft-App 1.2.x 源码还原）。

NetSoft 的 Electron 程序并没有调用 ``rigazsaNetsoft.dll``，而是直接用
Node ``serialport`` 以 **9600 8N1** 打开 ``\\\\.\\COMx``，发送自定义帧。

帧格式（来自 ``ConstructTramaLast`` / ``Calculate_BCC``）：

- ``STX`` 0x02
- 序号 0x20..0x7E（从 0x1F 自增，到 0x7F 回绕）
- 业务 payload，字段以 ``SEP`` 0x1C 分隔
- ``ETX`` 0x03
- BCC：STX 到 ETX 所有字节之和，转 4 位大写十六进制 ASCII

例：状态查询 payload ``4D 1C 4E``，序号 0x20：
``02 20 4D 1C 4E 03 30 30 44 43``。

当前只实现只读状态，不开票、不打印、不打 Z。
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Mapping

from app.fiscal.constants import DRIVER_RIGAZSA_SERIAL
from app.fiscal.drivers.base import (
    DriverCapabilities,
    FiscalDriver,
    FiscalNotImplementedError,
    FiscalResult,
    FiscalTimeoutError,
    TerminalStatus,
)
from app.fiscal.drivers.transport import SerialTransport, Transport

STX = 0x02
ETX = 0x03
SEP = 0x1C
FIRST_SEQ = 0x1F
LAST_SEQ = 0x7F

CMD_STATUS = 0x4D
STATUS_PARAM_NORMAL = 0x4E
STATUS_PARAM_PRINT = 0x53

# 状态位表，来自 NetSoft-App contents/js/declare_var_printerfis.js。
PRINTER_STATUS_BITS = {
    0x0001: "uiBit1",
    0x0002: "uiTapaAbierta",
    0x0004: "uiFallaImpresora",
    0x0008: "uiImpresoraOffLine",
    0x0010: "uiBit5",
    0x0020: "uiBit6",
    0x0040: "uiBit7",
    0x0080: "uiBit8",
    0x0100: "uiBit9",
    0x0200: "uiBit10",
    0x0400: "uiBit11",
    0x0800: "uiBit12",
    0x1000: "uiBit13",
    0x2000: "uiBit14",
    0x4000: "uiImprSinPapel",
    0x8000: "or_logico",
}

FISCAL_STATUS_BITS = {
    0x0001: "compro_mf",
    0x0002: "compro_mt",
    0x0004: "compro_ma",
    0x0008: "comando_no_reconocido",
    0x0010: "datos_invalidos",
    0x0020: "comando_no_valido",
    0x0040: "desborde_totales",
    0x0080: "mf_llena",
    0x0100: "mf_casi_llena",
    0x0200: "compro_rtc",
    0x0400: "ma_llena",
    0x0800: "necesario_z",
    0x1000: "factura_fiscal_abierta",
    0x2000: "dnf_abierto",
    0x4000: "modo_entrenamiento",
    0x8000: "or_logico",
}


def bcc_ascii(frame_without_bcc: bytes) -> bytes:
    """STX 到 ETX（含）求和，输出 4 位大写十六进制 ASCII。"""
    total = sum(frame_without_bcc)
    text = f"{total:04X}"
    if len(text) != 4:
        raise ValueError(f"BCC fuera de rango: {text}")
    return text.encode("ascii")


def build_frame(payload: bytes, seq: int = 0x20) -> bytes:
    """构造完整帧，payload 内的字段用 SEP 分隔。"""
    if not FIRST_SEQ < seq < LAST_SEQ:
        raise ValueError(f"序号必须在 0x20..0x7E：{seq}")
    body = bytes([STX, seq]) + payload + bytes([ETX])
    return body + bcc_ascii(body)


def status_payload(*, print_info: bool = False) -> bytes:
    return bytes([CMD_STATUS, SEP, STATUS_PARAM_PRINT if print_info else STATUS_PARAM_NORMAL])


@dataclass(frozen=True)
class RigazsaFrame:
    seq: int
    payload: bytes
    raw: bytes
    bcc: str


def parse_frame(raw: bytes) -> RigazsaFrame:
    start = raw.find(bytes([STX]))
    if start < 0:
        raise ValueError("没有 STX")
    etx = raw.find(bytes([ETX]), start + 2)
    if etx < 0:
        raise ValueError("没有 ETX")
    bcc_bytes = raw[etx + 1 : etx + 5]
    if len(bcc_bytes) != 4:
        raise ValueError("BCC 不足 4 字节")
    body = raw[start : etx + 1]
    expected = bcc_ascii(body)
    if bcc_bytes != expected:
        raise ValueError(f"BCC 不匹配：收到 {bcc_bytes!r}，期望 {expected!r}")
    return RigazsaFrame(
        seq=raw[start + 1],
        payload=raw[start + 2 : etx],
        raw=raw[start : etx + 5],
        bcc=bcc_bytes.decode("ascii"),
    )


def read_frame(transport: Transport, *, timeout: float = 3.0) -> RigazsaFrame:
    """逐字节读到 ETX + 4 位 BCC；允许前面有噪声。"""
    deadline = time.monotonic() + timeout
    buffer = bytearray()
    while time.monotonic() < deadline:
        chunk = transport.read(1)
        if not chunk:
            continue
        buffer.extend(chunk)
        start = buffer.find(bytes([STX]))
        if start < 0:
            buffer.clear()
            continue
        etx = buffer.find(bytes([ETX]), start + 2)
        if etx >= 0 and len(buffer) >= etx + 5:
            return parse_frame(bytes(buffer[start : etx + 5]))
    raise FiscalTimeoutError(
        f"RIGAZSA 在 {timeout:.1f}s 内没有返回完整帧。",
        code="TIMEOUT_STATUS",
    )


def _decode_status_field(field: bytes, label: str) -> int:
    try:
        return int(field.decode("ascii"), 16)
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"{label} 不是十六进制状态字段：{field!r}") from exc


def parse_status_payload(payload: bytes, *, raw_frame: bytes = b"") -> TerminalStatus:
    fields = payload.split(bytes([SEP]))
    if len(fields) < 2:
        raise ValueError("状态 payload 至少需要打印机状态和 fiscal 状态两个字段")
    printer = _decode_status_field(fields[0], "打印机状态")
    fiscal = _decode_status_field(fields[1], "fiscal 状态")
    flags = {
        f"printer_{name}": bool(printer & bit)
        for bit, name in PRINTER_STATUS_BITS.items()
    }
    flags.update(
        {
            f"fiscal_{name}": bool(fiscal & bit)
            for bit, name in FISCAL_STATUS_BITS.items()
        }
    )
    ready = (
        not flags["printer_or_logico"]
        and not flags["fiscal_or_logico"]
        and not flags["fiscal_factura_fiscal_abierta"]
    )
    return TerminalStatus(
        ready=ready,
        mode="FISCAL" if ready else "UNKNOWN",
        fiscal_mode=True,
        flags=flags,
        raw_payload=payload,
        raw_frame=raw_frame,
        error_code=None if ready else "STATUS_BLOCKED",
        error_message=None if ready else "RIGAZSA 状态位阻止开票",
    )


class RigazsaSerialDriver(FiscalDriver):
    """RIGAZSA FD-TA55A 串口只读 adapter。"""

    driver_key = DRIVER_RIGAZSA_SERIAL
    capabilities = DriverCapabilities(
        fiscal_capable=True,
        supports_invoice=True,
        supports_credit_note=True,
        supports_debit_note=False,
        supports_void=True,
        supports_reprint=False,
        supports_x_report=True,
        supports_z_report=True,
        supports_partial_payment=True,
        supports_igtf=True,
        max_tax_rates=4,
        max_payment_methods=24,
        max_line_length=39,
        encoding="cp1252",
        connection_type="serial",
        implemented_operations=("probe", "get_status"),
        notes=(
            "NetSoft-App 1.2.x 实际使用 serialport 9600 8N1，不依赖 DLL。",
            "帧：STX + seq + payload + ETX + 4 位 ASCII BCC；字段 SEP=0x1C。",
            "当前只实现状态查询；开票/作废/X/Z 未启用。",
        ),
    )

    def __init__(
        self,
        port: str = "COM4",
        *,
        transport: Transport | None = None,
        timeout: float = 3.0,
        sequence_start: int = 0x1F,
    ):
        self.port = port
        self.transport = transport or SerialTransport(
            port,
            baudrate=9600,
            bytesize=8,
            parity="N",
            stopbits=1,
            timeout=0.25,
            write_timeout=0.5,
        )
        self.timeout = float(timeout)
        self._seq = int(sequence_start)
        self._opened = False

    def _next_seq(self) -> int:
        self._seq += 1
        if self._seq >= LAST_SEQ:
            self._seq = FIRST_SEQ + 1
        return self._seq

    def _ensure_open(self) -> None:
        if not self._opened:
            self.transport.open()
            self._opened = True

    def _read_status(self, *, print_info: bool = False) -> TerminalStatus:
        self._ensure_open()
        frame = build_frame(status_payload(print_info=print_info), self._next_seq())
        self.transport.write(frame)
        response = read_frame(self.transport, timeout=self.timeout)
        return parse_status_payload(response.payload, raw_frame=response.raw)

    def probe(self) -> TerminalStatus:
        return self._read_status()

    def get_status(self) -> TerminalStatus:
        return self._read_status()

    def issue_invoice(self, document: Mapping[str, Any]) -> FiscalResult:
        raise FiscalNotImplementedError(
            "RIGAZSA serial: secuencia de facturación aún no habilitada. "
            "Primero validar CONSULTA_ESTADO en máquina real y comparar "
            "ABRIR_FF/PFrenglon/PFtotal/PFCierraNF con NetSoft-App."
        )

    def close(self) -> None:
        if self._opened:
            self.transport.close()
        self._opened = False
