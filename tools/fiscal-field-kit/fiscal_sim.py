"""离线假串口模拟器（只用于验证工具箱，不接真机）。

它模拟 pyserial 的最小接口，让 `fiscal_try.Link` 走完整的
TX → RX → hexdump → JSONL → 解析流程，但一个字节都不会到物理串口。

明确边界：
- 这不是税控机，不能证明协议兼容。
- 模拟“成功”只代表工具箱的代码路径能跑通。
- 超时/坏 BCC/ERROR 场景只用来验证“停止、不重试、保留原始字节”。

可直接跑一个场景：

    python3 fiscal_sim.py --scenario ok
    python3 fiscal_sim.py --scenario invoice_open
    python3 fiscal_sim.py --scenario timeout
"""

from __future__ import annotations

import argparse
import builtins
import json
import sys
import tempfile
import types
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rigazsa_frames as rf  # noqa: E402

SCENARIOS = (
    "ok",
    "invoice_open",
    "z_needed",
    "printer_fault",
    "timeout",
    "partial",
    "bad_bcc",
    "error",
    "noise",
)


class FakeSerial:
    """pyserial Serial 的最小替身。"""

    def __init__(self, scenario: str, *, timeout: float = 0.05):
        if scenario not in SCENARIOS:
            raise ValueError(f"未知场景：{scenario}")
        self.scenario = scenario
        self.timeout = timeout
        self.rx = bytearray()
        self.writes: list[bytes] = []
        self.closed = False
        self.machine = FakeMachine(scenario)

    def reset_input_buffer(self) -> None:
        self.rx.clear()

    def write(self, data: bytes) -> int:
        self.writes.append(bytes(data))
        self.machine.on_frame(bytes(data), self)
        return len(data)

    def flush(self) -> None:
        pass

    def read(self, size: int = 1) -> bytes:
        if not self.rx:
            return b""
        out = bytes(self.rx[:size])
        del self.rx[:size]
        return out

    def push(self, data: bytes) -> None:
        self.rx.extend(data)

    def close(self) -> None:
        self.closed = True


class FakeMachine:
    """按请求命令生成响应；故意提供几个异常场景。"""

    def __init__(self, scenario: str):
        self.scenario = scenario

    def _payload(self, cmd: int) -> bytes:
        if self.scenario == "invoice_open":
            return b"0000\x1c1000" if cmd == 0x4D else b"0000\x1c0000"
        if self.scenario == "z_needed":
            return b"0000\x1c0800" if cmd == 0x4D else b"0000\x1c0000"
        if self.scenario == "printer_fault":
            return b"0004\x1c0000" if cmd == 0x4D else b"0000\x1c0000"
        if self.scenario == "error":
            return b"ERROR\x1c00"
        if cmd == 0x4D:
            return b"0000\x1c0000"
        if cmd == 0x45:
            # 故意带命令字节，用来验证 parse_close_response 会剥掉它。
            return bytes([0x45]) + b"\x1c0000\x1c0001\x1c000123\x1c0001\x1c0000"
        return b"0000\x1c0000"

    def on_frame(self, frame: bytes, serial: FakeSerial) -> None:
        if self.scenario == "timeout":
            return
        try:
            request = rf.parse_frame(frame)
        except ValueError:
            return

        cmd = request.payload[0] if request.payload else 0
        response = rf.build_frame(self._payload(cmd), seq=request.seq)

        if self.scenario == "partial":
            serial.push(response[:3])
            return
        if self.scenario == "bad_bcc":
            serial.push(response[:-4] + b"0000")
            return
        if self.scenario == "noise":
            serial.push(b"\x00\xff" + response)
            return
        serial.push(response)


@contextmanager
def fake_serial(scenario: str, *, timeout: float = 0.05):
    """临时把 `serial` 模块替换为假模块，退出时恢复。"""
    if scenario not in SCENARIOS:
        raise ValueError(f"未知场景：{scenario}")

    module = types.ModuleType("serial")
    module.last_serial = None

    def factory(*args, **kwargs):
        inst = FakeSerial(scenario, timeout=timeout)
        module.last_serial = inst
        return inst

    module.Serial = factory
    old = sys.modules.get("serial")
    sys.modules["serial"] = module
    try:
        yield module
    finally:
        if old is None:
            sys.modules.pop("serial", None)
        else:
            sys.modules["serial"] = old


def run_scenario(scenario: str, config: str, document: str, log_dir: str | None) -> int:
    """用假串口跑一次 fiscal_try.run；仍然要求手输确认词。"""
    import fiscal_try as ft

    cfg = ft.load_config(Path(config))
    cfg.setdefault("serial", {})["timeout"] = 0.2
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False)
        cfg_path = fh.name
    out_dir = Path(log_dir) if log_dir else Path(tempfile.mkdtemp(prefix="fiscal-sim-"))

    args = SimpleNamespace(
        config=cfg_path,
        document=document,
        port=None,
        send=True,
        frame=None,
        explain=False,
        log_dir=str(out_dir),
    )
    old_input = builtins.input
    builtins.input = lambda prompt="": "FISCAL"
    try:
        with fake_serial(scenario):
            return ft.run(args)
    finally:
        builtins.input = old_input
        Path(cfg_path).unlink(missing_ok=True)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="假串口跑 fiscal_try 的完整发送流程（不接真机）")
    p.add_argument("--scenario", choices=SCENARIOS, default="ok")
    p.add_argument("--config", default="fiscal_try_config.json")
    p.add_argument("--document", default="sample_document.json")
    p.add_argument("--log-dir", default=None, help="默认放临时目录，不写仓库 logs")
    args = p.parse_args(argv)

    print("=" * 72)
    print(f"假串口模拟：{args.scenario}。没有物理串口，不会有税控记录。")
    print("=" * 72)
    code = run_scenario(args.scenario, args.config, args.document, args.log_dir)
    print(f"\n模拟退出码：{code}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
