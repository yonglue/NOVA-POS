"""机器指纹采集。

三源（MachineGuid / 主板序列号 / CPU ID）任一可用即参与，
有效源 >= 2 才允许生成 machine_id；不足则抛 FingerprintError。

设计原则：**绝不允许返回兜底值**。采集失败 = 服务拒绝启动，
而不是降级到 TK-UNKNOWN 式的一码通吃（历史硬伤）。
"""
from __future__ import annotations
import hashlib
import subprocess
import sys
from typing import Iterable

SEP = "\x1f"
VALID_SOURCES = ("machine_guid", "baseboard", "cpu")
INVALID_VALUES = {
    "", "0", "none", "to be filled by o.e.m.", "default string",
    "not specified", "unknown", "system serial number",
}

class FingerprintError(RuntimeError):
    """指纹采集失败。"""

def _run_ps(script: str, timeout: int = 10) -> str:
    """执行 PowerShell 脚本，返回 stdout（已 strip）。失败抛 FingerprintError。"""
    if sys.platform != "win32":
        raise FingerprintError(f"fingerprint 采集仅支持 Windows，当前平台 {sys.platform}")
    full = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", full],
            stderr=subprocess.STDOUT, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        raise FingerprintError(f"PowerShell 采集失败：{e}") from e
    return out.decode("utf-8", errors="replace").strip()

def _collect_machine_guid() -> str | None:
    try:
        v = _run_ps("(Get-ItemProperty -Path 'HKLM:\\SOFTWARE\\Microsoft\\Cryptography' -Name MachineGuid).MachineGuid")
        return v or None
    except FingerprintError:
        return None

def _collect_baseboard() -> str | None:
    try:
        v = _run_ps("(Get-CimInstance Win32_BaseBoard).SerialNumber")
        return v or None
    except FingerprintError:
        return None

def _collect_cpu() -> str | None:
    try:
        v = _run_ps("(Get-CimInstance Win32_Processor | Select-Object -First 1).ProcessorId")
        return v or None
    except FingerprintError:
        return None

_DEFAULT_COLLECTORS = {
    "machine_guid": _collect_machine_guid,
    "baseboard": _collect_baseboard,
    "cpu": _collect_cpu,
}

def _clean(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    if v.lower() in INVALID_VALUES:
        return None
    return v

def compute_machine_id(
    collectors: dict | None = None,
) -> tuple[str, list[str]]:
    """返回 (machine_id, 有效源名列表)。失败抛 FingerprintError。"""
    cs = collectors or _DEFAULT_COLLECTORS
    valid: list[tuple[str, str]] = []
    for name in VALID_SOURCES:
        fn = cs.get(name)
        if fn is None:
            continue
        raw = _clean(fn())
        if raw:
            valid.append((name, raw))
    if len(valid) < 2:
        raise FingerprintError(
            f"指纹有效源不足 2 个（采集到：{[n for n,_ in valid]}），"
            f"请联系供应商提供机器信息"
        )
    joined = SEP.join(f"{n}={v}" for n, v in valid)
    mid = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16].upper()
    return mid, [n for n, _ in valid]

def verify_against(payload: dict, collectors: dict | None = None) -> None:
    """用 payload 里记录的 fingerprint_sources 重算，比对 machine_id。"""
    sources = payload.get("fingerprint_sources") or []
    cs = collectors or _DEFAULT_COLLECTORS
    valid: list[tuple[str, str]] = []
    for name in sources:
        fn = cs.get(name)
        if fn is None:
            raise FingerprintError(f"未知采集源：{name}")
        raw = _clean(fn())
        if raw:
            valid.append((name, raw))
    if len(valid) < 2:
        raise FingerprintError(f"重算指纹失败：有效源不足 2 个（{sources}）")
    joined = SEP.join(f"{n}={v}" for n, v in valid)
    recomputed = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16].upper()
    expected = (payload.get("machine_id") or "").upper()
    if recomputed != expected:
        raise FingerprintError(
            f"机器指纹不匹配：License 绑定 {expected}，本机为 {recomputed}"
        )
