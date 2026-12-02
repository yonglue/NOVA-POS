"""品牌无关的税控驱动契约。

业务层只依赖这里的数据结构和接口；厂商协议、串口参数、命令字、错误码
全部留在具体 driver 内，不能泄漏到 FiscalService 或订单业务。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, ClassVar, Mapping


class FiscalDriverError(Exception):
    """税控驱动异常基类。"""

    code = "INTERNAL"

    def __init__(self, message: str, *, code: str | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code


class FiscalConnectionError(FiscalDriverError):
    code = "CONNECTION"


class FiscalTimeoutError(FiscalDriverError):
    code = "TIMEOUT_UNKNOWN"


class FiscalProtocolError(FiscalDriverError):
    code = "MACHINE_REJECTED"


class FiscalNotImplementedError(FiscalDriverError):
    code = "NOT_IMPLEMENTED"


@dataclass(frozen=True)
class DriverCapabilities:
    """机器能力 + 当前 driver 已实现的操作。

    `supports_*` 描述机器本身能做什么；`implemented_operations` 描述当前
    代码已经敢调用哪些方法。UI 不能用前者直接点亮按钮，应该看后者。
    """

    fiscal_capable: bool = True
    supports_invoice: bool = True
    supports_credit_note: bool = False
    supports_debit_note: bool = False
    supports_void: bool = False
    supports_reprint: bool = False
    supports_x_report: bool = False
    supports_z_report: bool = False
    supports_partial_payment: bool = False
    supports_igtf: bool = False
    max_tax_rates: int = 3
    max_payment_methods: int = 24
    max_line_length: int = 48
    encoding: str = "cp850"
    connection_type: str = "serial"
    implemented_operations: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass
class TerminalStatus:
    """一次状态探测的标准化结果。"""

    ready: bool
    mode: str = "UNKNOWN"
    fiscal_mode: bool = False
    flags: dict[str, bool] = field(default_factory=dict)
    last_invoice_no: str | None = None
    invoice_count: int | None = None
    rif: str | None = None
    machine_registration: str | None = None
    raw_payload: bytes = b""
    raw_frame: bytes = b""
    error_code: str | None = None
    error_message: str | None = None


@dataclass
class FiscalResult:
    """一次开票/贷项/作废/报表的标准化结果。"""

    success: bool
    invoice_no: str | None = None
    control_no: str | None = None
    fiscal_serial: str | None = None
    issued_at: datetime | None = None
    total_bs: Decimal | None = None
    tax_bs: Decimal | None = None
    igtf_bs: Decimal | None = None
    raw_payload: bytes = b""
    raw_frame: bytes = b""
    error_code: str | None = None
    error_message: str | None = None
    retryable: bool = False
    # True 表示这张单据出自机器的 Entrenamiento（训练）模式：号码和纸面都是真的，
    # 但不构成税务凭证，业务层必须记 TEST 而不能记 ISSUED。
    is_training: bool = False
    capability_warnings: tuple[str, ...] = ()


class FiscalDriver(ABC):
    """所有税控驱动的统一入口。

    具体 driver 的 `issue_invoice(document)` 接收标准税控单据 dict，
    内部负责翻译成厂商命令并解析机器应答。业务层不碰帧、命令字和串口。
    """

    driver_key: ClassVar[str]
    capabilities: ClassVar[DriverCapabilities]

    @abstractmethod
    def probe(self) -> TerminalStatus:
        """连接并读取一次机器状态；可重复调用。"""

    @abstractmethod
    def get_status(self) -> TerminalStatus:
        """读取当前状态，不改变税控单据。"""

    @abstractmethod
    def issue_invoice(self, document: Mapping[str, Any]) -> FiscalResult:
        """开一张正单；document 是标准税控单据快照。"""

    def issue_credit_note(self, document: Mapping[str, Any]) -> FiscalResult:
        raise FiscalNotImplementedError(
            f"{self.driver_key}: credit note no implementado en este driver."
        )

    def void_document(self, document_ref: Mapping[str, Any], reason: str) -> FiscalResult:
        raise FiscalNotImplementedError(
            f"{self.driver_key}: anulación no implementada en este driver."
        )

    def reprint(self, document_ref: Mapping[str, Any], copy_label: str) -> FiscalResult:
        raise FiscalNotImplementedError(
            f"{self.driver_key}: reimpresión no implementada en este driver."
        )

    def report_x(self) -> FiscalResult:
        raise FiscalNotImplementedError(
            f"{self.driver_key}: reporte X no implementado en este driver."
        )

    def report_z(self) -> FiscalResult:
        raise FiscalNotImplementedError(
            f"{self.driver_key}: reporte Z no implementado en este driver."
        )

    def close(self) -> None:
        """释放连接；默认无操作。"""
