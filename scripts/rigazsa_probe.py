#!/usr/bin/env python3
"""RIGAZSA 税控机只读探测脚本（Windows）。

只调用 PFabrepuerto / PFestatus / PFcierrapuerto，不打印、不开票、不碰报表。
用途：拿到机器后先确认 COM 口和 DLL 能否通信，再谈业务接入。

示例（Windows，在仓库根目录）：

    .venv\\Scripts\\python.exe scripts\\rigazsa_probe.py --port COM3

也可指定 DLL：

    .venv\\Scripts\\python.exe scripts\\rigazsa_probe.py --port COM3 ^
        --dll vendor\\rigazsa\\rigazsaNetsoft-x64.dll
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.fiscal.drivers.base import FiscalDriverError  # noqa: E402
from app.fiscal.drivers.rigazsa_dll import DEFAULT_DLL_NAME, RigazsaDllDriver  # noqa: E402
from app.fiscal.drivers.rigazsa_serial import RigazsaSerialDriver  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="RIGAZSA FD-TA55A 只读探测")
    parser.add_argument("--port", required=True, help="COM 端口，例如 COM3")
    parser.add_argument(
        "--mode",
        choices=("serial", "dll"),
        default="serial",
        help="serial=NetSoft 原生串口协议（推荐）；dll=厂商 DLL 只读探测",
    )
    parser.add_argument(
        "--dll",
        default=os.getenv("RIGAZSA_DLL", str(ROOT / "vendor" / "rigazsa" / DEFAULT_DLL_NAME)),
        help="rigazsaNetsoft-x64.dll 路径",
    )
    args = parser.parse_args()

    if os.name != "nt":
        print("Este script solo corre en Windows; no hay COM/DLL en este sistema.", file=sys.stderr)
        return 2

    if args.mode == "serial":
        driver = RigazsaSerialDriver(args.port)
    else:
        driver = RigazsaDllDriver(args.port, dll_path=args.dll)
    try:
        status = driver.probe()
        payload = {
            "mode": args.mode,
            "port": args.port,
            "ready": status.ready,
            "terminal_mode": status.mode,
            "raw": status.raw_payload.decode("cp1252", errors="replace"),
            "error_code": status.error_code,
            "error_message": status.error_message,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if status.ready else 1
    except FiscalDriverError as exc:
        print(
            json.dumps(
                {
                    "mode": args.mode,
                    "port": args.port,
                    "ready": False,
                    "error_code": getattr(exc, "code", "ERROR"),
                    "error_message": str(exc),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2
    finally:
        driver.close()


if __name__ == "__main__":
    raise SystemExit(main())
