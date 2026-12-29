"""机器指纹采集。

三源（MachineGuid / 主板序列号 / CPU ID）任一可用即参与，
正常情况下有效源 >= 2 才允许生成 machine_id；若不足，则降级为单源（MachineGuid）生成。
"""
from __future__ import annotations
import hashlib
import logging
import os
import shutil
import subprocess
import sys
import platform
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)

SEP = "\x1f"
FALLBACK_SALT = "TOS-ERP-FALLBACK-2026"
VALID_SOURCES = ("machine_guid", "baseboard", "cpu")
INVALID_VALUES = {
    "", "0", "none", "to be filled by o.e.m.", "default string",
    "not specified", "unknown", "system serial number",
}

class FingerprintError(RuntimeError):
    """指纹采集失败。"""

def _powershell_exe() -> str:
    """固定用 System32 下的 powershell.exe。

    直接用 "powershell" 会走 PATH：GUI（用户登录）和服务（LocalSystem）
    的 PATH 不同，采不到的源就不同，machine_id 跟着变，同一台机器会被
    判成换了机器。所以这里必须写死绝对路径，拿不到才退回 PATH 查找。
    """
    if sys.platform == "win32":
        system_root = os.environ.get("SystemRoot") or r"C:\Windows"
        candidate = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if candidate.is_file():
            return str(candidate)
        found = shutil.which("powershell")
        if found:
            return found
    return "powershell"


def _run_ps(script: str, timeout: int = 10) -> str:
    if sys.platform != "win32":
        raise FingerprintError(f"当前平台不支持：{sys.platform}")
    full = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script
    try:
        out = subprocess.check_output(
            [_powershell_exe(), "-NoProfile", "-NonInteractive", "-Command", full],
            stderr=subprocess.STDOUT, timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        raise FingerprintError(f"PowerShell 采集失败：{e}") from e
    return out.decode("utf-8", errors="replace").strip()

def _collect_machine_guid() -> str | None:
    """跨平台采集稳定机器标识。

    Windows 读注册表 MachineGuid；macOS 读 IOPlatformUUID；
    Linux 读 systemd machine-id。最后才回退到 MAC + hostname，
    保证开发环境（macOS）也能生成 machine_id。
    """
    if sys.platform == "win32":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
            )
            v, _ = winreg.QueryValueEx(key, "MachineGuid")
            if v:
                return str(v)
        except Exception as exc:
            logger.debug("读取 Windows MachineGuid 失败: %s", exc)
    elif sys.platform == "darwin":
        try:
            out = subprocess.check_output(
                ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                stderr=subprocess.DEVNULL, timeout=10,
            ).decode("utf-8", errors="replace")
            marker = '"IOPlatformUUID" = "'
            for line in out.splitlines():
                if marker in line:
                    return line.split(marker, 1)[1].split('"', 1)[0]
        except Exception as exc:
            logger.debug("读取 macOS IOPlatformUUID 失败: %s", exc)
    else:
        for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            try:
                raw = Path(path).read_text(encoding="utf-8").strip()
                if raw:
                    return raw
            except Exception as exc:
                logger.debug("读取 %s 失败: %s", path, exc)
    try:
        mac = uuid.getnode()
        node = platform.node()
        return f"MAC-{mac}-NODE-{node}"
    except Exception as e:
        return f"FALLBACK-{e}"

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

def _calculate_mid(valid: list[tuple[str, str]]) -> str:
    # 降级逻辑：只拿到 machine_guid 时，加盐计算
    if len(valid) == 1 and valid[0][0] == "machine_guid":
        raw_val = valid[0][1]
        joined = f"machine_guid={raw_val}{SEP}{FALLBACK_SALT}"
        return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16].upper()
    
    # 正常逻辑
    joined = SEP.join(f"{n}={v}" for n, v in valid)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16].upper()

def compute_machine_id(collectors: dict | None = None) -> tuple[str, list[str]]:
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
        if len(valid) == 1 and valid[0][0] == "machine_guid":
            pass  # 触发降级
        else:
            raise FingerprintError(f"指纹有效源不足 2 个（采集到：{[n for n,_ in valid]}）")
            
    mid = _calculate_mid(valid)
    return mid, [n for n, _ in valid]

def verify_against(payload: dict, collectors: dict | None = None) -> None:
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
        if len(valid) == 1 and valid[0][0] == "machine_guid":
            pass  # 允许降级重算
        else:
            raise FingerprintError(f"重算指纹失败：有效源不足 2 个（{sources}）")
            
    recomputed = _calculate_mid(valid)
    expected = (payload.get("machine_id") or "").upper()
    
    if recomputed != expected:
        raise FingerprintError(f"机器指纹不匹配：License 绑定 {expected}，本机为 {recomputed}")