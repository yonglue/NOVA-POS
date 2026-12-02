"""税控机只读诊断探针（阶段 1 现场用）。

只发一件事：状态查询。不打印、不开单、不做 Z、不写任何税控内存。

用法（在装了 pyserial 的机器上）：

    python fiscal_probe.py ports
    python fiscal_probe.py status --port COM4
    python fiscal_probe.py status --port COM4 --repeat 3
    python fiscal_probe.py raw --port COM4 --hex 4D1C4E
    python fiscal_probe.py status --port COM4 --no-send       # 只看要发什么

退出码：
    0  成功收到并解析了响应
    2  串口打不开
    3  超时没收到帧
    4  收到字节但帧不完整 / BCC 不对（说明参数或协议不对，不是没接上）
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    print("缺少 pyserial。请在项目 venv 里运行：../../.venv/bin/python fiscal_probe.py ...")
    print("或先安装：pip install pyserial==3.5")
    raise SystemExit(2)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigazsa_frames as rf  # noqa: E402

CHIP_HINTS = {
    "1A86:7523": "CH340（需要 CH34x 驱动）",
    "1A86:7524": "CH341（需要 CH34x 驱动）",
    "10C4:EA60": "CP210x（需要 Silicon Labs CP210x 驱动）",
    "0403:6001": "FTDI FT232（需要 FTDI VCP 驱动）",
    "0483:5740": "STM32 虚拟串口（CDC，通常免驱）",
    "2341:0043": "Arduino/CDC 类（免驱）",
}


def _port(path: str) -> str:
    if os.name == "nt" and path.upper().startswith("COM") and path[3:].isdigit():
        if int(path[3:]) >= 10:
            return f"\\\\.\\{path}"
    return path


def cmd_ports(_args: argparse.Namespace) -> int:
    ports = list(list_ports.comports())
    if not ports:
        print("没有发现任何串口。")
        print("检查：线是否插好、驱动是否装好（CH34x / CP210x / FTDI）。")
        print("若设备管理器里出现在“打印机和扫描仪”而不是“端口”，说明装错了驱动。")
        return 1
    for p in ports:
        hwid = (p.hwid or "").upper()
        chip = next((v for k, v in CHIP_HINTS.items() if k in hwid), "未识别")
        print(f"{p.device:<10} {p.description}")
        print(f"            hwid={p.hwid}  芯片推断：{chip}")
    return 0


def _open(args: argparse.Namespace) -> serial.Serial:
    return serial.Serial(
        port=_port(args.port),
        baudrate=args.baud,
        bytesize=args.bytesize,
        parity=args.parity,
        stopbits=args.stopbits,
        timeout=0.25,
        write_timeout=0.5,
    )


def _log(args, entry: dict) -> None:
    path = Path(args.log_dir) / f"probe-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    if args.verbose and path.exists():
        print(f"[log] {path}")


def _run_once(ser: serial.Serial, args, payload: bytes, seq: int) -> int:
    frame = rf.build_frame(payload, seq)
    print(f"\n→ TX seq=0x{seq:02X} payload={payload.hex(' ').upper()}")
    print(rf.hexdump(frame, prefix="    TX "))
    if args.no_send:
        print("(--no-send：未发送)")
        return 0

    ser.reset_input_buffer()
    ser.write(frame)
    ser.flush()

    try:
        resp = rf.read_frame(ser, timeout=args.timeout)
    except TimeoutError as exc:
        print(f"✗ {exc}")
        _log(args, {"event": "timeout", "tx": frame.hex(), "payload": payload.hex()})
        return 3
    except ValueError as exc:
        # 收到字节但帧不合法：把缓冲区剩余内容打出来，现场判断是哪一层错
        print(f"✗ 收到数据但不构成合法帧：{exc}")
        _log(args, {"event": "bad_frame", "tx": frame.hex(), "error": str(exc)})
        return 4

    print(f"← RX seq=0x{resp.seq:02X} BCC={resp.bcc}")
    print(rf.hexdump(resp.raw, prefix="    RX "))
    _log(args, {"event": "frame", "tx": frame.hex(), "rx": resp.raw.hex(), "seq_rx": resp.seq})

    try:
        status = rf.decode_status(resp.payload, raw_frame=resp.raw)
    except ValueError as exc:
        print(f"! 帧合法但不是状态响应（字段数不对）：{exc}")
        print("  原始字段：", [f.hex(' ').upper() for f in resp.payload.split(bytes([rf.SEP]))])
        return 4

    print("\n状态解析：")
    print(f"    打印机状态 {status.printer_hex}   fiscal 状态 {status.fiscal_hex}")
    print(f"    置位标志   {status.describe()}")
    print(f"    可否开单   {'是' if status.ready else '否'}")
    if not status.ready:
        if status.fiscal_bits.get("factura_fiscal_abierta"):
            print("    → 有发票未关。先确认机器上那张单，不要开新单。")
        if status.fiscal_bits.get("necesario_z"):
            print("    → 需要做 Z。开新单前必须先完成 Z。")
        if status.printer_bits.get("sin_papel"):
            print("    → 缺纸。")
        if status.printer_bits.get("impresora_offline"):
            print("    → 打印机离线。")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    return _with_port(args, rf.status_payload(print_info=args.print_info))


def cmd_raw(args: argparse.Namespace) -> int:
    try:
        payload = bytes.fromhex(args.hex.replace(" ", ""))
    except ValueError:
        print(f"--hex 不是合法十六进制：{args.hex}")
        return 5
    if not payload:
        print("--hex 为空")
        return 5
    return _with_port(args, payload)


def _with_port(args, payload: bytes) -> int:
    try:
        ser = _open(args)
    except serial.SerialException as exc:
        print(f"✗ 打不开 {args.port}：{exc}")
        print("  常见原因：端口号不对 / 被别的程序占用 / 驱动没装好。")
        print("  先用 `python fiscal_probe.py ports` 确认端口。")
        return 2

    code = 0
    with ser:
        for i in range(args.repeat):
            seq = args.seq_start + i
            if seq > 0x7F:
                seq = 0x20
            code = _run_once(ser, args, payload, seq)
            if code != 0:
                break
            if i + 1 < args.repeat:
                time.sleep(args.interval)
    return code


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--port", required=True, help="串口号，如 COM4 或 /dev/ttyUSB0")
    common.add_argument("--baud", type=int, default=9600)
    common.add_argument("--bytesize", type=int, default=8)
    common.add_argument("--parity", default="N", choices=["N", "E", "O", "S"])
    common.add_argument("--stopbits", type=float, default=1)
    common.add_argument("--seq-start", type=int, default=0x20,
                        help="首帧序号；PNP 范围 0x20..0x7F。0x1F 仅为 NetSoft 遗留值")
    common.add_argument("--timeout", type=float, default=3.0)
    common.add_argument("--repeat", type=int, default=1)
    common.add_argument("--interval", type=float, default=1.0)
    common.add_argument("--no-send", action="store_true", help="只打印要发的帧，不实际发送")
    common.add_argument("--log-dir", default="logs")
    common.add_argument("--verbose", action="store_true")

    parser = argparse.ArgumentParser(description="RIGAZSA / PNP 税控机只读诊断探针")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ports", help="列出本机串口并推断芯片型号")

    p_status = sub.add_parser("status", parents=[common], help="状态查询（4D 1C 4E）")
    p_status.add_argument("--print-info", action="store_true",
                          help="用 0x53 参数，返回含打印信息的更完整状态")

    p_raw = sub.add_parser("raw", parents=[common], help="发送自定义 payload（只读用途）")
    p_raw.add_argument("--hex", required=True, help="payload 十六进制，如 4D1C4E")

    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "ports":
        return cmd_ports(args)
    if args.cmd == "status":
        return cmd_status(args)
    if args.cmd == "raw":
        return cmd_raw(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
