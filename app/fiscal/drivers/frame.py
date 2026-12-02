"""通用税控帧：STX + DATA + ETX + LRC。

这是 HKA 协议手册 Rev 3.6 的帧结构；其他品牌如果也用同一种
ASCII 帧，可以直接复用。LRC 覆盖 DATA 到 ETX（含 ETX）。
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from app.fiscal.drivers.base import FiscalProtocolError, FiscalTimeoutError
from app.fiscal.drivers.transport import Transport

STX = 0x02
ETX = 0x03
EOT = 0x04
ENQ = 0x05
ACK = 0x06
NAK = 0x15
ETB = 0x17


def lrc(data: bytes) -> int:
    """按字节 XOR 计算 LRC。"""
    value = 0
    for byte in data:
        value ^= byte
    return value


@dataclass(frozen=True)
class DecodedFrame:
    payload: bytes
    raw: bytes
    lrc: int


def build_frame(payload: bytes | str, *, encoding: str = "cp850") -> bytes:
    """构造完整帧；payload 不能包含 STX/ETX。"""
    if isinstance(payload, str):
        payload = payload.encode(encoding)
    if not payload:
        raise ValueError("payload vacío")
    if STX in payload or ETX in payload:
        raise ValueError("payload no puede contener STX/ETX")

    body = payload + bytes([ETX])
    checksum = lrc(body)
    return bytes([STX]) + body + bytes([checksum])


def parse_frame(raw: bytes) -> DecodedFrame:
    """解析一帧；允许帧前有噪声，帧后多余字节忽略。"""
    start = raw.find(bytes([STX]))
    if start < 0:
        raise FiscalProtocolError("Frame sin STX.")
    end = raw.find(bytes([ETX]), start + 1)
    if end < 0:
        raise FiscalProtocolError("Frame sin ETX.")
    if end + 1 >= len(raw):
        raise FiscalProtocolError("Frame sin LRC.")

    body = raw[start + 1 : end + 1]
    expected = lrc(body)
    actual = raw[end + 1]
    if actual != expected:
        raise FiscalProtocolError(
            f"LRC inválido: recibido 0x{actual:02X}, esperado 0x{expected:02X}."
        )
    return DecodedFrame(
        payload=raw[start + 1 : end],
        raw=raw[start : end + 2],
        lrc=actual,
    )


def read_frame(
    transport: Transport,
    *,
    timeout: float = 1.0,
    max_bytes: int = 4096,
) -> DecodedFrame:
    """从 transport 读取一帧，超时抛 FiscalTimeoutError。"""
    deadline = time.monotonic() + max(0.05, timeout)
    buffer = bytearray()
    started = False

    while time.monotonic() < deadline:
        chunk = transport.read(1)
        if not chunk:
            time.sleep(0.002)
            continue

        for byte in chunk:
            if not started:
                if byte == STX:
                    started = True
                    buffer.clear()
                    buffer.append(byte)
                continue

            buffer.append(byte)
            if len(buffer) > max_bytes:
                raise FiscalProtocolError("Frame excede max_bytes.")
            if byte == ETX:
                # 再读一个字节作为 LRC；下一轮循环会进入这里吗？不会，
                # 因为下面直接读并返回。
                while time.monotonic() < deadline:
                    tail = transport.read(1)
                    if tail:
                        buffer.extend(tail)
                        break
                    time.sleep(0.002)
                if len(buffer) < 4:
                    raise FiscalProtocolError("Frame incompleto.")
                return parse_frame(bytes(buffer))

    if started:
        raise FiscalTimeoutError("Timeout esperando ETX/LRC.")
    raise FiscalTimeoutError("Timeout esperando STX.")
