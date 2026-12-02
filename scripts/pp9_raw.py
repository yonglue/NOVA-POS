#!/usr/bin/env python3
"""PP9 原始帧收发：看真实回帧结构，不解析。

用法: .venv/bin/python scripts/pp9_raw.py <端口> <命令...> [--parity N|E]
"""
from __future__ import annotations

import sys
import time

import serial

STX, ETX, ENQ = 0x02, 0x03, 0x05


def lrc(data: bytes) -> int:
    v = 0
    for b in data:
        v ^= b
    return v


def frame(payload: bytes) -> bytes:
    body = payload + bytes([ETX])
    return bytes([STX]) + body + bytes([lrc(body)])


def drain(ser: serial.Serial, wait: float = 1.5) -> bytes:
    deadline = time.time() + wait
    buf = bytearray()
    while time.time() < deadline:
        n = ser.in_waiting
        if n:
            buf += ser.read(n)
            deadline = time.time() + 0.25
        else:
            time.sleep(0.02)
    return bytes(buf)


def show(label: str, data: bytes) -> None:
    if not data:
        print(f"{label}: <空>")
        return
    print(f"{label}: {data.hex(' ').upper()}")
    print(f"{label} ASCII: {data.decode('latin-1', 'replace')!r}")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    parity = "N"
    if "--parity" in sys.argv:
        parity = sys.argv[sys.argv.index("--parity") + 1]
    port, cmds = args[0], args[1:]

    p = serial.PARITY_EVEN if parity.upper() == "E" else serial.PARITY_NONE
    with serial.Serial(port, 9600, bytesize=8, parity=p, stopbits=1, timeout=0.5) as ser:
        ser.reset_input_buffer()
        ser.write(bytes([ENQ]))
        ser.flush()
        show("ENQ", drain(ser, 0.8))

        for cmd in cmds:
            print(f"\n--- {cmd} ---")
            ser.reset_input_buffer()
            if cmd.upper() == "ENQ":
                ser.write(bytes([ENQ]))
            else:
                ser.write(frame(cmd.encode("ascii")))
            ser.flush()
            show(f"{cmd} 回帧", drain(ser, 2.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
