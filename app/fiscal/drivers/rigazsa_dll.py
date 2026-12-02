"""RIGAZSA / NetSoft DLL 适配骨架。

厂商 DLL 导出 44 个 ``PF*`` 函数，覆盖打开端口、开正单、商品行、合计、
付款、关单、作废、X/Z 报表。当前只实现 **只读探测**：

- ``PFabrepuerto``
- ``PFestatus``
- ``PFcierrapuerto``

开票/作废/报表在拿到真机并确认参数顺序前一律抛
``FiscalNotImplementedError``，绝不在生产税控机上试错。

DLL 约定（从字符串和反汇编推断，待真机确认）：

- ``PFabrepuerto`` 接收 COM 端口号，例如 ``"3"``；DLL 内部拼成 ``\\\\.\\COM%s``。
- 返回值是 ANSI 字符串，通常 ``OK`` 或 ``ER,...``。
- x64 后端使用 ``rigazsaNetsoft-x64.dll``。
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
from typing import Any, Mapping

from app.fiscal.constants import DRIVER_RIGAZSA_DLL
from app.fiscal.drivers.base import (
    DriverCapabilities,
    FiscalConnectionError,
    FiscalDriver,
    FiscalNotImplementedError,
    FiscalResult,
    TerminalStatus,
)

DEFAULT_DLL_NAME = "rigazsaNetsoft-x64.dll"


def normalize_port(port: str) -> str:
    """把 ``COM3`` / ``\\\\.\\COM3`` / ``3`` 统一成 DLL 需要的端口号。"""
    text = str(port).strip()
    upper = text.upper()
    if upper.startswith("\\\\.\\COM"):
        return text[7:]
    if upper.startswith("COM"):
        return text[3:]
    return text


class RigazsaDllDriver(FiscalDriver):
    """RIGAZSA x64 DLL 的只读探测 adapter。"""

    driver_key = DRIVER_RIGAZSA_DLL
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
        max_line_length=48,
        encoding="cp1252",
        connection_type="serial",
        implemented_operations=("probe", "get_status"),
        notes=(
            "RIGAZSA FD-TA55A / NetSoft DLL，x64 版可直接被 64 位后端加载。",
            "当前只实现打开端口与状态；开票命令必须真机确认后启用。",
            "DLL 为厂商私有文件，不提交仓库。",
        ),
    )

    def __init__(
        self,
        port: str,
        *,
        dll_path: str | Path | None = None,
        lib: Any | None = None,
        encoding: str = "cp1252",
    ):
        self.port = normalize_port(port)
        self.dll_path = Path(dll_path) if dll_path else None
        self.encoding = encoding
        self._lib = lib
        self._opened = False

    def _resolve_dll_path(self) -> Path:
        if self.dll_path:
            return self.dll_path
        env_path = os.getenv("RIGAZSA_DLL")
        if env_path:
            return Path(env_path)
        return Path(__file__).resolve().parents[3] / "vendor" / "rigazsa" / DEFAULT_DLL_NAME

    def _load_library(self) -> Any:
        if self._lib is not None:
            return self._lib
        if os.name != "nt":
            raise FiscalConnectionError(
                "RIGAZSA DLL 只能在 Windows 上加载；当前环境不是 Windows。",
                code="WRONG_PLATFORM",
            )
        win_dll = getattr(ctypes, "WinDLL", None)
        if win_dll is None:
            raise FiscalConnectionError(
                "当前 Python 没有 ctypes.WinDLL，无法加载 RIGAZSA DLL。",
                code="NO_WIN_DLL",
            )
        path = self._resolve_dll_path()
        if not path.exists():
            raise FiscalConnectionError(
                f"RIGAZSA DLL 不存在：{path}",
                code="DLL_NOT_FOUND",
            )
        lib = win_dll(str(path))
        lib.PFabrepuerto.argtypes = [ctypes.c_char_p]
        lib.PFabrepuerto.restype = ctypes.c_char_p
        lib.PFestatus.argtypes = []
        lib.PFestatus.restype = ctypes.c_char_p
        lib.PFcierrapuerto.argtypes = []
        lib.PFcierrapuerto.restype = ctypes.c_char_p
        self._lib = lib
        return lib

    def _call(self, name: str, *args: str) -> str:
        lib = self._load_library()
        fn = getattr(lib, name)
        encoded = [arg.encode(self.encoding, errors="strict") for arg in args]
        result = fn(*encoded)
        if isinstance(result, bytes):
            return result.decode(self.encoding, errors="replace").strip()
        return str(result).strip()

    def _open(self) -> None:
        if self._opened:
            return
        result = self._call("PFabrepuerto", self.port)
        if not result.upper().startswith("OK"):
            raise FiscalConnectionError(
                f"RIGAZSA 打开 COM{self.port} 失败：{result or '空返回'}",
                code="PORT_OPEN_FAILED",
            )
        self._opened = True

    def _read_status(self) -> TerminalStatus:
        self._open()
        raw = self._call("PFestatus")
        ready = raw.upper().startswith("OK")
        return TerminalStatus(
            ready=ready,
            mode="FISCAL" if ready else "UNKNOWN",
            raw_payload=raw.encode(self.encoding, errors="replace"),
            error_code=None if ready else raw or "STATUS_ERROR",
            error_message=None if ready else raw or "RIGAZSA 状态读取失败",
        )

    def probe(self) -> TerminalStatus:
        return self._read_status()

    def get_status(self) -> TerminalStatus:
        return self._read_status()

    def issue_invoice(self, document: Mapping[str, Any]) -> FiscalResult:
        raise FiscalNotImplementedError(
            "RIGAZSA: la secuencia de facturación aún no está verificada en máquina real. "
            "Primero ejecutar rigazsa_probe.py y validar PFestatus; luego implementar "
            "PFabrefiscal/PFrenglon/PFtotal/PFpagoMonto/PFCierraNF."
        )

    def report_x(self) -> FiscalResult:
        raise FiscalNotImplementedError(
            "RIGAZSA: reporte X aún no implementado; requiere confirmar PFrepx en máquina real."
        )

    def report_z(self) -> FiscalResult:
        raise FiscalNotImplementedError(
            "RIGAZSA: reporte Z aún no implementado; nunca probar Z en producción."
        )

    def close(self) -> None:
        if self._opened:
            self._call("PFcierrapuerto")
        self._opened = False
