"""The Factory HKA / FISCAT HKA80 协议适配骨架。

当前实现范围：
- STX/ETX/LRC 帧
- ENQ 状态探测
- ST1/ST2 原始位解析

未实现：
- 开票命令序列
- 贷项单、作废、X/Z

这些命令在 Rev 3.6 里有章节，但必须先拿真机确认 HKA80 固件是否完全一致，
不能凭文档直接在生产税控机上试错。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from app.fiscal.constants import DRIVER_HKA80
from app.fiscal.drivers.base import (
    DriverCapabilities,
    FiscalDriver,
    FiscalNotImplementedError,
    FiscalProtocolError,
    FiscalResult,
    TerminalStatus,
)
from app.fiscal.drivers.frame import ENQ, build_frame, parse_frame, read_frame
from app.fiscal.drivers.transport import Transport

# HKA80 协议手册 Rev 3.6 的默认串口参数。
HKA80_SERIAL_DEFAULTS = {
    "baudrate": 9600,
    "bytesize": 8,
    "parity": "E",
    "stopbits": 1,
}


def _bits(value: int) -> dict[str, bool]:
    return {f"b{bit}": bool(value & (1 << bit)) for bit in range(8)}


def decode_st1(st1: int) -> dict[str, bool]:
    """解析 ST1。

    位含义来自 Rev 3.6 的状态表；HKA80 固件是否完全一致仍需真机确认。
    """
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
    """解析 ST2 原始位。

    ST2 的语义位在 Rev 3.6 里存在互相覆盖的说明，先只暴露原始位，
    等真机状态样本齐了再做语义映射。
    """
    return {f"st2_{key}": value for key, value in _bits(st2).items()}


@dataclass(frozen=True)
class Hka80StatusFrame:
    st1: int
    st2: int
    payload: bytes
    raw_frame: bytes


class Hka80Codec:
    """HKA80 的帧与状态解析。"""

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
        ready = fiscal_mode and not flags.get("buffer_full", False) and not flags.get(
            "fiscal_memory_full", False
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


class Hka80Driver(FiscalDriver):
    """HKA80 驱动骨架。

    目前只做“连接 + 状态”，开票命令等真机确认后再补。
    """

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
        implemented_operations=("probe", "get_status"),
        notes=(
            "Rev 3.6 通用协议，HKA80 固件需真机确认。",
            "用户手册显示端口写无校验；协议手册写 even parity，优先用 8E1 实测。",
            "无网口，只有 USB-B + RJ11 RS232。",
        ),
    )

    def __init__(
        self,
        transport: Transport,
        *,
        codec: Hka80Codec | None = None,
        status_timeout: float = 1.0,
        fiscal_serial: str | None = None,
    ):
        self.transport = transport
        self.codec = codec or Hka80Codec()
        self.status_timeout = float(status_timeout)
        self.fiscal_serial = fiscal_serial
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

    def probe(self) -> TerminalStatus:
        return self._read_status()

    def get_status(self) -> TerminalStatus:
        return self._read_status()

    def issue_invoice(self, document: Mapping[str, Any]) -> FiscalResult:
        raise FiscalNotImplementedError(
            "HKA80: la secuencia de facturación aún no está verificada en máquina real. "
            "Primero validar ENQ/S1/S2 y una factura de prueba; luego implementar el adapter."
        )

    def close(self) -> None:
        self.transport.close()
        self._opened = False
