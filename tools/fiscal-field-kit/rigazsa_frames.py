"""RIGAZSA / NetSoft 串口帧工具（现场工具箱共享模块）。

只做三件事：组帧、拆帧、把状态字段翻译成人话。

固件事实来源（三处互相对上）：
1. NetSoft-App 1.2.x 的 `ConstructTramaLast` / `Calculate_BCC`
2. `rigazsaNetsoft.dll` 2022 版反汇编（加法 BCC、分隔符 0x1C）
3. DESARROLLOS PNP《Protocolo de Comunicación Fiscal PNP V5.4》

帧格式：
    STX(0x02) + seq(0x20..0x7E) + payload + ETX(0x03) + BCC
    BCC = STX..ETX（含）逐字节算术和，4 位大写十六进制 ASCII

本模块不依赖项目代码，可单独拷到任何一台装了 pyserial 的机器上运行。
"""

from __future__ import annotations

import time
from dataclasses import dataclass

STX = 0x02
ETX = 0x03
SEP = 0x1C

FIRST_SEQ = 0x20
LEGACY_FIRST_SEQ = 0x1F
LAST_SEQ = 0x7F

# 状态查询：命令 0x4D，参数 0x4E（普通）/ 0x53（含打印信息）
CMD_STATUS = 0x4D
STATUS_PARAM_NORMAL = 0x4E
STATUS_PARAM_PRINT = 0x53

# 打印机状态位（与 PNP 手册 §2 编号一致，位号从 0 起）
PRINTER_BITS = {
    0x0001: "bit0_reservado",
    0x0002: "tapa_abierta",
    0x0004: "falla_impresora",
    0x0008: "impresora_offline",
    0x0010: "bit4_reservado",
    0x0020: "bit5_reservado",
    0x0040: "bit6_reservado",
    0x0080: "bit7_reservado",
    0x0100: "bit8_reservado",
    0x0200: "bit9_reservado",
    0x0400: "bit10_reservado",
    0x0800: "bit11_reservado",
    0x1000: "bit12_reservado",
    0x2000: "error_impresora",
    0x4000: "sin_papel",
    0x8000: "or_logico",
}

# fiscal 状态位（PNP 手册 §2，与 App JS 中的命名一一对应）
FISCAL_BITS = {
    0x0001: "compro_mf",                 # 税控内存校验错
    0x0002: "compro_mt",                 # 工作内存校验错
    0x0004: "compro_ma",                 # 审计内存校验错
    0x0008: "comando_no_reconocido",
    0x0010: "datos_invalidos",
    0x0020: "comando_no_valido",         # 当前状态不接受该命令
    0x0040: "desborde_totales",
    0x0080: "mf_llena",                  # 税控内存满
    0x0100: "mf_casi_llena",
    0x0200: "compro_rtc",                # 时钟校验错
    0x0400: "ma_llena",
    0x0800: "necesario_z",               # 必须先做 Z
    0x1000: "factura_fiscal_abierta",    # 有发票未关
    0x2000: "dnf_abierto",               # 有非税控单未关
    0x4000: "modo_entrenamiento",
    0x8000: "or_logico",
}


def bcc_ascii(frame_without_bcc: bytes) -> bytes:
    """STX 到 ETX（含）算术求和，输出 4 位大写十六进制 ASCII。"""
    total = sum(frame_without_bcc)
    if total > 0xFFFF:
        raise ValueError(f"BCC 溢出：{total:04X}")
    return f"{total:04X}".encode("ascii")


def build_frame(payload: bytes, seq: int = 0x20) -> bytes:
    # 0x1F 只给 NetSoft App 遗留配置用；PNP 手册范围是 0x20..0x7F。
    if not LEGACY_FIRST_SEQ <= seq <= LAST_SEQ:
        raise ValueError(f"序号必须在 0x1F..0x7F：0x{seq:02X}")
    body = bytes([STX, seq]) + payload + bytes([ETX])
    return body + bcc_ascii(body)


def status_payload(*, print_info: bool = False) -> bytes:
    return bytes([CMD_STATUS, SEP, STATUS_PARAM_PRINT if print_info else STATUS_PARAM_NORMAL])


@dataclass(frozen=True)
class Frame:
    seq: int
    payload: bytes
    raw: bytes
    bcc: str


def parse_frame(raw: bytes) -> Frame:
    start = raw.find(bytes([STX]))
    if start < 0:
        raise ValueError("没有找到 STX")
    etx = raw.find(bytes([ETX]), start + 2)
    if etx < 0:
        raise ValueError("没有找到 ETX")
    bcc_bytes = raw[etx + 1 : etx + 5]
    if len(bcc_bytes) != 4:
        raise ValueError("BCC 不足 4 字节")
    body = raw[start : etx + 1]
    expected = bcc_ascii(body)
    if bcc_bytes != expected:
        raise ValueError(
            f"BCC 不匹配：收到 {bcc_bytes.decode('ascii', 'replace')}，应为 {expected.decode('ascii')}"
        )
    return Frame(
        seq=raw[start + 1],
        payload=raw[start + 2 : etx],
        raw=raw[start : etx + 5],
        bcc=bcc_bytes.decode("ascii"),
    )


def read_frame(ser, *, timeout: float = 3.0) -> Frame:
    """逐字节读到 ETX + 4 位 BCC；允许前面有噪声字节。"""
    deadline = time.monotonic() + timeout
    buf = bytearray()
    while time.monotonic() < deadline:
        chunk = ser.read(1)
        if not chunk:
            continue
        buf.extend(chunk)
        start = buf.find(bytes([STX]))
        if start < 0:
            buf.clear()
            continue
        etx = buf.find(bytes([ETX]), start + 2)
        if etx >= 0 and len(buf) >= etx + 5:
            return parse_frame(bytes(buf[start : etx + 5]))
    if buf:
        raise TimeoutError(
            f"{timeout:.1f}s 内没有收到完整帧；但收到 {len(buf)} 字节：{bytes(buf).hex(' ').upper()}"
        )
    raise TimeoutError(f"{timeout:.1f}s 内一个字节都没收到")


@dataclass
class RawResponse:
    raw: bytes
    frame: Frame | None
    error: str | None


def read_raw_frame(ser, *, timeout: float = 3.0) -> RawResponse:
    """先收完整原始字节，再尝试解析；BCC 错也不丢 payload。

    PNP 的 0x12 继续码会把等待上限延长 800ms，不当作帧内容。
    超时返回已经收到的部分字节，由调用方落日志后再决定是否中止。
    """
    deadline = time.monotonic() + timeout
    buf = bytearray()
    while time.monotonic() < deadline:
        chunk = ser.read(1)
        if not chunk:
            continue
        if chunk == b"\x12":
            deadline += 0.8
            continue
        buf.extend(chunk)
        start = buf.find(bytes([STX]))
        if start < 0:
            if len(buf) > 256:
                del buf[:-64]
            continue
        etx = buf.find(bytes([ETX]), start + 2)
        if etx >= 0 and len(buf) >= etx + 5:
            raw = bytes(buf[start : etx + 5])
            return RawResponse(raw=raw, frame=None, error=None)
    partial = bytes(buf)
    if partial:
        return RawResponse(
            raw=partial,
            frame=None,
            error=f"{timeout:.1f}s 内没有收到完整帧；已收到 {len(partial)} 字节",
        )
    return RawResponse(raw=b"", frame=None, error=f"{timeout:.1f}s 内一个字节都没收到")


def _hex_field(field: bytes, label: str) -> int:
    try:
        return int(field.decode("ascii"), 16)
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"{label} 不是 4 位十六进制：{field!r}") from exc


@dataclass
class Status:
    printer_hex: str
    fiscal_hex: str
    printer_bits: dict
    fiscal_bits: dict
    payload: bytes
    raw_frame: bytes
    printer_value: int = 0
    fiscal_value: int = 0

    @property
    def ready(self) -> bool:
        """只有 fiscal 全零、打印机无故障/离线/缺纸/开盖才算 ready。

        不能只看 five bits：bit12 未关发票、bit11 需要 Z、bit13 非税控单未关、
        bit0/1/2/7/8/9/10/14 任何一位都意味着现场状态不干净。
        这里采用保守策略：fiscal 有任何置位就拒绝开新单。
        """
        fiscal_block = any(self.fiscal_bits.values())
        printer_block = any(
            self.printer_bits.get(name)
            for name in (
                "tapa_abierta",
                "falla_impresora",
                "impresora_offline",
                "sin_papel",
                "or_logico",
            )
        )
        return not fiscal_block and not printer_block

    def describe(self) -> str:
        active = [k for k, v in {**self.printer_bits, **self.fiscal_bits}.items() if v]
        if not active:
            return "无置位标志"
        return "、".join(active)


def decode_status(payload: bytes, *, raw_frame: bytes = b"") -> Status:
    fields = payload.split(bytes([SEP]))
    if len(fields) < 2:
        raise ValueError(f"状态 payload 至少两个字段，实际 {len(fields)} 个：{fields!r}")
    printer = _hex_field(fields[0], "打印机状态")
    fiscal = _hex_field(fields[1], "fiscal 状态")
    return Status(
        printer_hex=f"0x{printer:04X}",
        fiscal_hex=f"0x{fiscal:04X}",
        printer_bits={n: bool(printer & b) for b, n in PRINTER_BITS.items()},
        fiscal_bits={n: bool(fiscal & b) for b, n in FISCAL_BITS.items()},
        payload=payload,
        raw_frame=raw_frame,
        printer_value=printer,
        fiscal_value=fiscal,
    )


def hexdump(data: bytes, *, prefix: str = "") -> str:
    """按 16 字节分组输出，便于对照手册逐字节核对。"""
    if not data:
        return f"{prefix}(空)"
    lines = []
    for i in range(0, len(data), 16):
        chunk = data[i : i + 16]
        hexpart = " ".join(f"{b:02X}" for b in chunk)
        asciipart = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{prefix}{i:04X}  {hexpart:<47}  |{asciipart}|")
    return "\n".join(lines)
