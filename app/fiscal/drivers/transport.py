"""税控机本地连接层。

当前只实现串口；USB 虚拟串口在操作系统里通常也表现为串口。
网口/厂商 DLL/HTTP 桥以后单独加 Transport，不影响 driver。
"""

from __future__ import annotations

import time
from typing import Protocol


class Transport(Protocol):
    """driver 需要的最小传输接口。"""

    def open(self) -> None: ...

    def close(self) -> None: ...

    def write(self, data: bytes) -> None: ...

    def read(self, size: int = 1) -> bytes: ...


class SerialTransport:
    """pyserial 串口连接。

    HKA80 协议手册默认 `9600, 8, E, 1`；用户手册的显示端口写的是无校验。
    因此这里把 parity 作为显式配置，第一次接真机时优先用 `E`，读不到再用 `N`。
    """

    def __init__(
        self,
        port: str,
        *,
        baudrate: int = 9600,
        bytesize: int = 8,
        parity: str = "E",
        stopbits: float = 1,
        timeout: float = 0.25,
        write_timeout: float = 0.5,
        rtscts: bool = False,
        dsrdtr: bool = False,
    ):
        self.port = port
        self.baudrate = int(baudrate)
        self.bytesize = int(bytesize)
        self.parity = parity.upper()
        self.stopbits = float(stopbits)
        self.timeout = float(timeout)
        self.write_timeout = float(write_timeout)
        self.rtscts = bool(rtscts)
        self.dsrdtr = bool(dsrdtr)
        self._serial = None

    @property
    def is_open(self) -> bool:
        return bool(self._serial and self._serial.is_open)

    def open(self) -> None:
        if self.is_open:
            return
        try:
            import serial  # 延迟导入，测试环境不需要 pyserial
        except ImportError as exc:
            raise RuntimeError(
                "pyserial 未安装；请先执行 `pip install pyserial` 再连接真机。"
            ) from exc

        try:
            self._serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=self.bytesize,
                parity=self.parity,
                stopbits=self.stopbits,
                timeout=self.timeout,
                write_timeout=self.write_timeout,
                rtscts=self.rtscts,
                dsrdtr=self.dsrdtr,
            )
        except (serial.SerialException, OSError, ValueError) as exc:
            # 端口不存在/被占用/权限不足都算"连不上"，不能让它冒成 500：
            # 上层要的是可判定的 CONNECTION，UI 才能提示"检查打印机电源和线"。
            from app.fiscal.drivers.base import FiscalConnectionError

            raise FiscalConnectionError(
                f"No se pudo abrir el puerto {self.port}: {exc}"
            ) from exc
        # 清掉上次异常退出留下的半帧，避免第一次探测读到旧数据。
        try:
            self._serial.reset_input_buffer()
            self._serial.reset_output_buffer()
        except Exception:
            pass

    def close(self) -> None:
        if self._serial:
            try:
                self._serial.close()
            finally:
                self._serial = None

    def write(self, data: bytes) -> None:
        if not self.is_open:
            self.open()
        self._serial.write(data)

    def read(self, size: int = 1) -> bytes:
        if not self.is_open:
            return b""
        return self._serial.read(size)

    def drain(self, timeout: float = 0.5) -> bytes:
        """读取缓冲区里剩余字节，主要用于诊断。"""
        if not self.is_open:
            return b""
        deadline = time.monotonic() + timeout
        chunks = bytearray()
        while time.monotonic() < deadline:
            chunk = self._serial.read(1)
            if not chunk:
                break
            chunks.extend(chunk)
        return bytes(chunks)
