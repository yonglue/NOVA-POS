#!/usr/bin/env python3
"""ACLAS PP9 Plus 只读探测：ENQ -> S1 -> S3。

只读，不写 flags、不打 Z、不开票。
用法:
    .venv/bin/python scripts/pp9_probe.py [端口]
端口省略时自动找 /dev/cu.usbmodem* 或 /dev/cu.usbserial*。
"""
from __future__ import annotations

import glob
import sys
import time

import serial

STX, ETX, ENQ, ACK, NAK = 0x02, 0x03, 0x05, 0x06, 0x15


def lrc(data: bytes) -> int:
    v = 0
    for b in data:
        v ^= b
    return v


def frame(payload: bytes) -> bytes:
    body = payload + bytes([ETX])
    return bytes([STX]) + body + bytes([lrc(body)])


def candidates() -> list[str]:
    ports = sorted(glob.glob("/dev/cu.usbmodem*")) + sorted(glob.glob("/dev/cu.usbserial*"))
    return ports


MODE_MAP = {
    0x40: "Entrenamiento 待机",
    0x41: "Entrenamiento 中（税控交易）",
    0x42: "Entrenamiento 中（非税控交易）",
    0x60: "Fiscal 待机",
    0x68: "Fiscal 待机（MF 将满）",
    0x61: "Fiscal 中（税控交易）",
    0x69: "Fiscal 中（MF 将满）",
    0x62: "Fiscal 中（非税控交易）",
    0x6A: "Fiscal 中（MF 将满，非税控）",
}

ERROR_MAP = {
    0x40: "无错误",
    0x48: "钱箱错误",
    0x41: "缺纸",
    0x42: "打印机构/纸路机械错误",
    0x43: "机械错误且纸尽",
    0x60: "税务错误",
    0x64: "税控内存错误",
    0x6C: "税控内存已满",
}


def describe_mode(v: int) -> str:
    return MODE_MAP.get(v, f"未知模式 0x{v:02X}")


def describe_error(v: int) -> str:
    return ERROR_MAP.get(v, f"未知错误 0x{v:02X}")


def read_bytes(ser: serial.Serial, timeout: float = 1.0) -> bytes:
    deadline = time.time() + timeout
    buf = bytearray()
    while time.time() < deadline:
        n = ser.in_waiting
        if n:
            buf += ser.read(n)
            deadline = time.time() + 0.12
        else:
            time.sleep(0.02)
    return bytes(buf)


def try_parity(port: str, parity: str) -> dict | None:
    p = serial.PARITY_EVEN if parity == "E" else serial.PARITY_NONE
    try:
        ser = serial.Serial(
            port=port,
            baudrate=9600,
            bytesize=8,
            parity=p,
            stopbits=1,
            timeout=0.5,
            rtscts=False,
            dsrdtr=False,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"  [{parity}] 打不开端口: {exc}")
        return None

    with ser:
        ser.reset_input_buffer()
        ser.write(bytes([ENQ]))
        ser.flush()
        resp = read_bytes(ser, 1.0)
        if not resp:
            print(f"  [{parity}] ENQ 无回应")
            return None

        print(f"  [{parity}] ENQ 回应: {resp.hex(' ').upper()}")

        if len(resp) != 5 or resp[0] != STX or resp[3] != ETX:
            print(f"  [{parity}] 结构不合法，跳过")
            return None
        if lrc(resp[1:4]) != resp[4]:
            print(f"  [{parity}] LRC 校验失败，跳过")
            return None

        sts1, sts2 = resp[1], resp[2]
        print(f"  [{parity}] 合法状态帧 STS1=0x{sts1:02X} STS2=0x{sts2:02X}")
        print(f"  [{parity}] 模式: {describe_mode(sts1)}  错误: {describe_error(sts2)}")
        return {"port": port, "parity": parity, "sts1": sts1, "sts2": sts2, "ser": ser}


def send_cmd(ser: serial.Serial, cmd: str, wait: float = 1.5) -> str:
    ser.reset_input_buffer()
    ser.write(frame(cmd.encode("ascii")))
    ser.flush()

    ack = ser.read(1)
    if ack != bytes([ACK]):
        return f"<无 ACK，收到 {ack.hex().upper() or '空'}>"

    ser.write(bytes([ENQ]))
    ser.flush()
    resp = read_bytes(ser, wait)
    if not resp:
        return "<无数据>"
    if resp[:1] == bytes([STX]):
        body = resp[1:]
        if body.endswith(bytes([ETX])) or len(body) > 1:
            text = body[:-2] if len(body) >= 2 else body
            return text.decode("latin-1", "replace")
    return resp.decode("latin-1", "replace")


def main() -> int:
    ports = [sys.argv[1]] if len(sys.argv) > 1 else candidates()
    if not ports:
        print("没有找到 usbmodem / usbserial 端口。确认 USB-B 线已接到 Mac。")
        return 2

    print(f"候选端口: {ports}")
    ok = None
    for port in ports:
        print(f"\n== 尝试 {port} ==")
        for parity in ("N", "E"):
            res = try_parity(port, parity)
            if res:
                ok = res
                break
        if ok:
            break

    if not ok:
        print("\n两种 parity 都没有合法回帧。检查：数据线是否支持传输、USB 口、机器是否开机装纸。")
        return 3

    print(f"\n通信已建立: {ok['port']} 8{ok['parity']}1 9600")

    port, parity = ok["port"], ok["parity"]
    p = serial.PARITY_EVEN if parity == "E" else serial.PARITY_NONE
    with serial.Serial(port, 9600, bytesize=8, parity=p, stopbits=1, timeout=0.5) as ser:
        print("\n== S1（身份）==")
        print(send_cmd(ser, "S1", 2.0))
        print("\n== S3（税率与 Flags）==")
        print(send_cmd(ser, "S3", 3.0))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
