"""一键诊断包：把远程排查需要的日志与配置打成一个脱敏 zip。

用途：客户机出问题（装不上、打印没反应、后端报错）时，不需要远程连过去，
让客户在设置页点一下「导出诊断包」，把 zip 通过 WhatsApp 发回来即可。

安全：
- `.env` 里的密码 / 密钥 / 令牌全部打码，数据库连接串只保留主机与库名；
- 只收 `logs/`、`print-agent/` 下的日志和少量配置文件，不碰业务数据库与上传文件；
- 日志按「最近的优先」收录，单个文件只留尾部，总量封顶，避免把磁盘塞爆。
"""
from __future__ import annotations

import io
import json
import os
import platform
import re
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from app import __version__

MAX_LOG_FILE_BYTES = 2 * 1024 * 1024      # 单个日志最多留尾部 2 MB
MAX_LOG_FILES = 20                         # 最多收 20 个日志
MAX_TOTAL_LOG_BYTES = 15 * 1024 * 1024     # 所有日志总量上限 15 MB

_SENSITIVE_KEY_RE = re.compile(
    r"(SECRET|PASSWORD|PASSWD|TOKEN|PRIVATE|API_KEY|_KEY$|^KEY$|(?:^|_)PIN(?:_|$)|PIN$)",
    re.IGNORECASE,
)


def is_sensitive_key(key: str) -> bool:
    return bool(_SENSITIVE_KEY_RE.search(key.strip()))


def redact_url(value: str) -> str:
    """postgresql://user:pass@host:5432/db → postgresql://***@host:5432/db。"""
    raw = value.strip().strip('"').strip("'")
    try:
        parts = urlsplit(raw)
    except ValueError:
        return "***"
    if not parts.scheme:
        return raw if "@" not in raw and ":" not in raw else "***"
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    if parts.username or parts.password:
        host = f"***@{host}"
    path = parts.path or ""
    return f"{parts.scheme}://{host}{path}"


def redact_env(text: str) -> str:
    """打码 .env：敏感键整体替换，URL 里只去凭据。非 KEY=VALUE 行原样保留。"""
    out: list[str] = []
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            out.append(raw)
            continue
        key, _, value = raw.partition("=")
        name = key.strip()
        if is_sensitive_key(name):
            out.append(f"{name}=***")
        elif "://" in value and "@" in value:
            out.append(f"{name}={redact_url(value)}")
        else:
            out.append(raw)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def redact_json(text: str) -> str:
    """JSON 配置里的敏感键（如 pin/token/password）递归打码，解析失败则原样返回。"""
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return text

    def _walk(value):
        if isinstance(value, dict):
            return {
                key: "***" if is_sensitive_key(str(key)) else _walk(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [_walk(item) for item in value]
        return value

    return json.dumps(_walk(data), ensure_ascii=False, indent=2)


def _tail_bytes(path: Path, limit: int) -> tuple[bytes, bool]:
    size = path.stat().st_size
    with path.open("rb") as fh:
        if size > limit:
            fh.seek(size - limit)
            return fh.read(), True
        return fh.read(), False


def _iter_log_files(base_dir: Path) -> list[tuple[Path, str]]:
    """收集日志文件 → [(源文件, zip 内路径)]，按修改时间从新到旧。"""
    entries: list[tuple[float, Path, str]] = []
    logs_dir = base_dir / "logs"
    if logs_dir.is_dir():
        for p in logs_dir.rglob("*"):
            if p.is_file():
                entries.append((p.stat().st_mtime, p, f"logs/{p.relative_to(logs_dir).as_posix()}"))
    agent_dir = base_dir / "print-agent"
    if agent_dir.is_dir():
        for p in agent_dir.glob("*.log*"):
            if p.is_file():
                entries.append((p.stat().st_mtime, p, f"print-agent/{p.name}"))
    entries.sort(key=lambda item: item[0], reverse=True)
    return [(p, arc) for _mtime, p, arc in entries[:MAX_LOG_FILES]]


def _windows_printers() -> list[dict]:
    """Windows 下枚举打印机队列（名称/驱动/端口），失败或无权限时返回空。"""
    if sys.platform != "win32":
        return []
    cmd = [
        "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
        "Get-Printer | Select-Object Name,DriverName,PortName | ConvertTo-Json -Compress",
    ]
    try:
        kwargs: dict = {
            "capture_output": True, "text": True, "timeout": 6,
            "encoding": "utf-8", "errors": "replace",
        }
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        proc = subprocess.run(cmd, **kwargs)
        if proc.returncode != 0 or not proc.stdout.strip():
            return []
        data = json.loads(proc.stdout)
        if isinstance(data, dict):
            data = [data]
        return [
            {
                "name": str(item.get("Name") or ""),
                "driver": str(item.get("DriverName") or ""),
                "port": str(item.get("PortName") or ""),
            }
            for item in data
            if isinstance(item, dict)
        ]
    except Exception:
        return []


def build_diagnostics_zip(
    base_dir: Path,
    build_date: str = "",
    now: datetime | None = None,
    include_printers: bool = True,
) -> tuple[bytes, str]:
    """生成诊断包，返回 (zip 字节, 建议文件名)。"""
    base_dir = Path(base_dir)
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    filename = f"NOVA-diagnostics-{__version__}-{stamp}.zip"

    buf = io.BytesIO()
    included_logs: list[dict] = []
    total_log_bytes = 0
    env_path = base_dir / ".env"

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if env_path.is_file():
            try:
                env_text = env_path.read_text(encoding="utf-8", errors="replace")
                zf.writestr("env.redacted.txt", redact_env(env_text))
            except OSError:
                pass

        for rel, arc in (
            ("desktop_lock.json", "config/desktop_lock.json"),
            ("print-agent/agent.config.json", "config/print-agent.config.json"),
        ):
            src = base_dir / rel
            if src.is_file():
                try:
                    raw = src.read_text(encoding="utf-8")
                    zf.writestr(arc, redact_json(raw) if arc.endswith(".json") else raw)
                except OSError:
                    pass

        for src, arc in _iter_log_files(base_dir):
            if total_log_bytes >= MAX_TOTAL_LOG_BYTES:
                break
            try:
                budget = min(MAX_LOG_FILE_BYTES, MAX_TOTAL_LOG_BYTES - total_log_bytes)
                raw, truncated = _tail_bytes(src, budget)
            except OSError:
                continue
            header = b""
            if truncated:
                header = (
                    f"[diagnostics] 仅保留文件末尾 {len(raw)} 字节（原文件 {src.stat().st_size} 字节）\n"
                ).encode("utf-8")
            zf.writestr(arc, header + raw)
            total_log_bytes += len(raw)
            included_logs.append({
                "path": arc,
                "original_bytes": src.stat().st_size,
                "included_bytes": len(raw),
                "truncated": truncated,
            })

        manifest = {
            "generated_at": (now or datetime.now()).isoformat(timespec="seconds"),
            "app_version": __version__,
            "build_date": build_date,
            "frozen": bool(getattr(sys, "frozen", False)),
            "platform": {
                "system": platform.system(),
                "release": platform.release(),
                "version": platform.version(),
                "machine": platform.machine(),
                "python": platform.python_version(),
            },
            "base_dir": str(base_dir),
            "has_env": env_path.is_file(),
            "logs": included_logs,
            "printers": _windows_printers() if include_printers else [],
        }
        zf.writestr(
            "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2),
        )

    return buf.getvalue(), filename
