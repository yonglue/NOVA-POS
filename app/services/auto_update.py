"""应用内自动更新：下载官方安装包 → 校验 SHA256 → 静默升级 → 自动重启服务。

仅支持 Windows 打包版（服务由 NSSM 以 LocalSystem 运行，可以创建 SYSTEM 计划任务来执行安装器，
从而避开服务停止时把 installer 子进程一起结束的问题）：

1. 复用 `update_check` 查最新 Release，取 `NovaPOS_Setup_<ver>.exe` 与 `SHA256SUMS.txt`；
2. 后台线程下载安装包到 `<BASE_DIR>/updates/`，流式写盘并校验 SHA256；
3. 读取本机安装器留下的 PostgreSQL 超级用户密码（`instance/pg_super.txt`，post_install.bat 写入，
   仅 Administrators + SYSTEM 可读）以及打印代理角色，拼出无人值守参数：
   `/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /PGPASSWORD=... /ROLE=host|client|none [/PRINTHOST=...]`；
4. 通过一次性计划任务 `NovaPOS-Update`（SYSTEM / 最高权限 / /Z 运行后自删）启动安装器；
   安装器停服务、自动备份、替换文件、跑 post_install.bat 并重新拉起服务；post_install.bat 末尾会
   删除该计划任务并写入新的 pg_super.txt（升级时保留）。

前端只通过 `GET /api/system/update-status` 读状态：phase 为
idle → downloading → verifying → ready → installing，或 error（error 存错误码）。
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UPDATES_DIRNAME = "updates"
SCHEDULED_TASK_NAME = "NovaPOS-Update"
CHECKSUMS_ASSET_NAME = "SHA256SUMS.txt"
PG_SUPER_FILENAME = "pg_super.txt"

_CHUNK_SIZE = 1024 * 1024
_HTTP_TIMEOUT = 60
_MAX_CHECKSUM_BYTES = 64 * 1024
# Windows 计划任务 /TR 命令行上限 261 字符，留 1 字符余量
_MAX_TASK_COMMAND = 260
# 计划任务启动后若 10 分钟内服务仍未重启（例如安装器一启动就失败），允许重新发起安装
STALE_INSTALL_SECONDS = 10 * 60

_INSTALLER_RE = re.compile(r"^NovaPOS_Setup_(\d+\.\d+\.\d+)\.exe$")
_IPV4_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")
_SHA256_LINE_RE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+)$")


class UpdateError(RuntimeError):
    """带错误码的自动更新异常；路由层把 code 原样返回给前端。"""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code
        self.message = str(message or code)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def updates_dir(base_dir) -> Path:
    return Path(base_dir) / UPDATES_DIRNAME


def is_supported(*, platform_name: str | None = None, frozen: bool | None = None) -> bool:
    """仅 Windows 打包版支持应用内静默升级（开发机源码运行不提供）。"""
    plat = sys.platform if platform_name is None else str(platform_name)
    is_frozen = bool(getattr(sys, "frozen", False)) if frozen is None else bool(frozen)
    return plat == "win32" and is_frozen


def is_valid_ipv4(value: str) -> bool:
    m = _IPV4_RE.match(str(value or "").strip())
    if not m:
        return False
    return all(0 <= int(part) <= 255 for part in m.groups())


def select_release_assets(assets, latest_version: str = "") -> dict | None:
    """从 Release assets 里挑出与最新版本匹配的安装包和 SHA256SUMS.txt。

    assets 元素兼容 update_check 归一化后的 {"name","url","size"} 与 GitHub 原始字段。
    两者缺一返回 None（前端只显示「前往下载」外链，不提供应用内安装）。
    """
    installer = None
    checksums_url = ""
    target = str(latest_version or "").strip()
    for item in assets if isinstance(assets, list) else []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        url = str(item.get("url") or item.get("browser_download_url") or "").strip()
        if not name or not url:
            continue
        if name == CHECKSUMS_ASSET_NAME:
            checksums_url = url
            continue
        m = _INSTALLER_RE.match(name)
        if not m:
            continue
        if target and m.group(1) != target:
            continue
        try:
            size = int(item.get("size") or 0)
        except (TypeError, ValueError):
            size = 0
        if installer is None or m.group(1) == target:
            installer = {
                "name": name,
                "url": url,
                "size": max(size, 0),
                "version": m.group(1),
            }
    if not installer or not checksums_url:
        return None
    return {"installer": installer, "checksums_url": checksums_url}


def parse_checksums(text: str) -> dict[str, str]:
    """解析 `sha256sum` 风格文本：`<64位hex>  <文件名>`（兼容 `*文件名`）。"""
    result: dict[str, str] = {}
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m = _SHA256_LINE_RE.match(line)
        if not m:
            continue
        name = m.group(2).strip().replace("\\", "/").rsplit("/", 1)[-1]
        if name:
            result[name] = m.group(1).lower()
    return result


def expected_sha256(checksums_text: str, filename: str) -> str:
    expected = parse_checksums(checksums_text).get(str(filename or "").strip(), "")
    if not expected:
        raise UpdateError("checksum_missing", f"{CHECKSUMS_ASSET_NAME} no contiene {filename}")
    return expected


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _open_url(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "NOVA-POS-AutoUpdate"})
    return urllib.request.urlopen(req, timeout=_HTTP_TIMEOUT)


def _close_quietly(resp) -> None:
    close = getattr(resp, "close", None)
    if callable(close):
        try:
            close()
        except Exception:
            pass


def fetch_checksums_text(url: str, *, opener=None) -> str:
    try:
        resp = (opener or _open_url)(str(url))
        try:
            data = resp.read(_MAX_CHECKSUM_BYTES)
        finally:
            _close_quietly(resp)
    except UpdateError:
        raise
    except Exception as exc:
        raise UpdateError("checksum_failed", str(exc)[:200]) from exc
    if isinstance(data, (bytes, bytearray)):
        return bytes(data).decode("utf-8", errors="replace")
    return str(data or "")


def download_file(
    url: str,
    dest,
    *,
    opener=None,
    progress=None,
    chunk_size: int = _CHUNK_SIZE,
) -> int:
    """下载到 `dest.part` 再原子改名；返回写入字节数。失败清理半截文件。"""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    done = 0
    try:
        resp = (opener or _open_url)(str(url))
        try:
            headers = getattr(resp, "headers", None)
            total = 0
            try:
                if headers is not None:
                    raw_len = headers.get("Content-Length") or headers.get("content-length") or 0
                    total = int(raw_len or 0)
            except (TypeError, ValueError):
                total = 0
            with open(part, "wb") as fh:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    if isinstance(chunk, str):
                        chunk = chunk.encode("utf-8")
                    fh.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
        finally:
            _close_quietly(resp)
        part.replace(dest)
    except Exception as exc:
        try:
            if part.exists():
                part.unlink()
        except OSError:
            pass
        if isinstance(exc, UpdateError):
            raise
        raise UpdateError("download_failed", str(exc)[:200]) from exc
    return done


def _read_json_file(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def detect_print_role(base_dir) -> dict:
    """识别本机打印代理角色，静默升级必须显式传 /ROLE=，否则 Inno 会跳过 printagent 任务把代理清掉。

    - 没有 print-agent 目录 → {"role": "none", "host": ""}
    - agent.config.json 里 relayEnabled=true → host
    - instance/print_diag.json 记录 client + hostAddress → client（带 host）
    - 有 print-agent 目录但两处配置都读不到/不合法 → 抛 print_role_unknown，宁可不升级也不破坏打印
    """
    base = Path(base_dir)
    agent_dir = base / "print-agent"
    if not agent_dir.is_dir():
        return {"role": "none", "host": ""}
    cfg = _read_json_file(agent_dir / "agent.config.json")
    if cfg.get("relayEnabled") is True:
        return {"role": "host", "host": ""}
    diag = _read_json_file(base / "instance" / "print_diag.json")
    role = str(diag.get("role") or "").strip().lower()
    host = str(diag.get("hostAddress") or "").strip()
    if role == "host":
        return {"role": "host", "host": ""}
    if role == "client" and is_valid_ipv4(host):
        return {"role": "client", "host": host}
    raise UpdateError("print_role_unknown")


def read_pg_super_password(base_dir) -> str:
    """读取 post_install.bat 保存的 PostgreSQL 超级用户密码；不存在返回空串。"""
    path = Path(base_dir) / "instance" / PG_SUPER_FILENAME
    try:
        return path.read_text(encoding="utf-8-sig").strip()
    except OSError:
        return ""


def build_install_args(pg_password: str, role: str, print_host: str = "") -> list[str]:
    """构造 Inno 安装器无人值守参数（与 deploy/NovaPOS.iss 的 /PGPASSWORD /ROLE /PRINTHOST 对应）。"""
    role = str(role or "").strip().lower()
    if role not in {"host", "client", "none"}:
        raise UpdateError("print_role_unknown")
    password = str(pg_password or "")
    if not password.strip():
        raise UpdateError("pg_password_missing")
    if '"' in password or "\r" in password or "\n" in password or "\x00" in password:
        raise UpdateError("pg_password_invalid")
    args = [
        "/VERYSILENT",
        "/SUPPRESSMSGBOXES",
        "/NORESTART",
        f"/PGPASSWORD={password}",
        f"/ROLE={role}",
    ]
    if role == "client":
        host = str(print_host or "").strip()
        if not is_valid_ipv4(host):
            raise UpdateError("print_host_invalid")
        args.append(f"/PRINTHOST={host}")
    return args


def build_task_command(installer_path: str, args: list[str]) -> str:
    parts = [f'"{installer_path}"']
    for arg in args:
        text = str(arg)
        parts.append(f'"{text}"' if any(ch.isspace() for ch in text) else text)
    return " ".join(parts)


def _proc_error(proc) -> str:
    text = getattr(proc, "stderr", "") or getattr(proc, "stdout", "") or ""
    return str(text).strip()[:200]


def launch_silent_installer(installer_path, args: list[str], *, runner=None) -> None:
    """创建一次性 SYSTEM 计划任务并立即运行，让安装器脱离当前服务进程树。"""
    runner = runner or subprocess.run
    command = build_task_command(str(installer_path), list(args))
    if len(command) > _MAX_TASK_COMMAND:
        raise UpdateError("command_too_long")

    def _run(*cmd: str):
        try:
            return runner(list(cmd), capture_output=True, text=True, timeout=30)
        except Exception as exc:
            raise UpdateError("schedule_failed", str(exc)[:200]) from exc

    # 清掉可能残留的旧任务（例如上次升级中途失败）
    _run("schtasks", "/Delete", "/TN", SCHEDULED_TASK_NAME, "/F")
    created = _run(
        "schtasks",
        "/Create",
        "/TN",
        SCHEDULED_TASK_NAME,
        "/TR",
        command,
        "/SC",
        "ONCE",
        "/ST",
        "00:00",
        "/RU",
        "SYSTEM",
        "/RL",
        "HIGHEST",
        "/Z",
        "/F",
    )
    if getattr(created, "returncode", 1) != 0:
        raise UpdateError("schedule_failed", _proc_error(created))
    started = _run("schtasks", "/Run", "/TN", SCHEDULED_TASK_NAME)
    if getattr(started, "returncode", 1) != 0:
        raise UpdateError("schedule_run_failed", _proc_error(started))


# ---------------------------------------------------------------------------
# 下载/安装任务状态机（单任务：同一时间只允许一个下载或安装）
# ---------------------------------------------------------------------------

_state_lock = threading.Lock()


def _idle_state() -> dict:
    return {
        "phase": "idle",
        "version": "",
        "filename": "",
        "total_bytes": 0,
        "downloaded_bytes": 0,
        "percent": 0,
        "sha256": "",
        "error": "",
        "message": "",
        "updated_at": _now_iso(),
        "_path": "",
        "_expected_sha": "",
        "_updated_ts": time.time(),
    }


_state: dict = _idle_state()


def _percent(done: int, total: int) -> int:
    if total <= 0:
        return 0
    return max(0, min(100, int(done * 100 / total)))


def _set_state(**values) -> None:
    with _state_lock:
        _state.update(values)
        _state["_updated_ts"] = time.time()
        _state["updated_at"] = _now_iso()


def _snapshot_locked() -> dict:
    return {k: v for k, v in _state.items() if not k.startswith("_")}


def _expire_stale_install_locked() -> None:
    """安装任务超时未重启服务（多半是安装器启动即失败）→ 回到 ready/error 允许重试。"""
    if _state.get("phase") != "installing":
        return
    if time.time() - float(_state.get("_updated_ts") or 0) <= STALE_INSTALL_SECONDS:
        return
    path = Path(_state.get("_path") or "")
    if path.is_file():
        _state.update(phase="ready", error="", message="", updated_at=_now_iso(), _updated_ts=time.time())
    else:
        _state.update(phase="error", error="installer_missing", message="", updated_at=_now_iso(), _updated_ts=time.time())


def reset_job() -> None:
    """测试/排障用：清空任务状态（不打断已在跑的下载线程，其后续写入会覆盖状态）。"""
    with _state_lock:
        _state.clear()
        _state.update(_idle_state())


def get_job_state() -> dict:
    with _state_lock:
        _expire_stale_install_locked()
        return _snapshot_locked()


def is_busy(phase: str) -> bool:
    return phase in {"downloading", "verifying", "installing"}


def _download_worker(
    base_dir: str,
    filename: str,
    url: str,
    checksums_url: str,
    opener,
    chunk_size: int,
) -> None:
    def _progress(done: int, total: int) -> None:
        with _state_lock:
            if total > 0:
                _state["total_bytes"] = total
            _state["downloaded_bytes"] = done
            _state["percent"] = _percent(done, _state.get("total_bytes") or total or 0)
            _state["_updated_ts"] = time.time()
            _state["updated_at"] = _now_iso()

    try:
        checksums = fetch_checksums_text(checksums_url, opener=opener)
        expected = expected_sha256(checksums, filename)
        dest = updates_dir(base_dir) / filename
        if dest.is_file():
            _set_state(phase="verifying", percent=100)
            if sha256_file(dest) == expected:
                # 上次已下载完成且校验通过：直接复用，不重复下载 400MB
                size = dest.stat().st_size
                _set_state(
                    phase="ready",
                    sha256=expected,
                    downloaded_bytes=size,
                    total_bytes=size,
                    percent=100,
                    _path=str(dest),
                    _expected_sha=expected,
                )
                return
            try:
                dest.unlink()
            except OSError:
                pass
        done = download_file(url, dest, opener=opener, progress=_progress, chunk_size=chunk_size)
        _set_state(phase="verifying", downloaded_bytes=done, percent=100)
        if sha256_file(dest) != expected:
            try:
                dest.unlink()
            except OSError:
                pass
            raise UpdateError("checksum_mismatch")
        size = dest.stat().st_size
        _set_state(
            phase="ready",
            sha256=expected,
            downloaded_bytes=size,
            total_bytes=size,
            percent=100,
            _path=str(dest),
            _expected_sha=expected,
        )
    except UpdateError as exc:
        _set_state(phase="error", error=exc.code, message=exc.message)
    except Exception as exc:  # noqa: BLE001 - 后台线程必须兜底，错误写进状态给前端
        _set_state(phase="error", error="download_failed", message=str(exc)[:200])


def start_download(
    base_dir,
    *,
    version: str,
    installer: dict,
    checksums_url: str,
    opener=None,
    chunk_size: int = _CHUNK_SIZE,
) -> dict:
    """启动后台下载。返回启动瞬间的状态快照；进度由 get_job_state 轮询。"""
    info = installer if isinstance(installer, dict) else {}
    filename = str(info.get("name") or "").strip()
    url = str(info.get("url") or "").strip()
    if not filename or not url or not _INSTALLER_RE.match(filename):
        raise UpdateError("installer_unavailable")
    if not str(checksums_url or "").strip():
        raise UpdateError("checksums_unavailable")
    try:
        total = max(int(info.get("size") or 0), 0)
    except (TypeError, ValueError):
        total = 0

    with _state_lock:
        if is_busy(str(_state.get("phase") or "")):
            raise UpdateError("busy")
        _state.clear()
        _state.update(_idle_state())
        _state.update(
            {
                "phase": "downloading",
                "version": str(version or info.get("version") or ""),
                "filename": filename,
                "total_bytes": total,
                "updated_at": _now_iso(),
                "_updated_ts": time.time(),
            }
        )
        snapshot = _snapshot_locked()
        thread = threading.Thread(
            target=_download_worker,
            args=(str(base_dir), filename, url, str(checksums_url), opener, chunk_size),
            name="nova-auto-update-download",
            daemon=True,
        )
        thread.start()
    return snapshot


def install_update(base_dir, *, postgres_password: str | None = None, launcher=None) -> dict:
    """校验已下载的安装包并以静默模式启动；成功后服务会很快被安装器停止。"""
    with _state_lock:
        _expire_stale_install_locked()
        phase = str(_state.get("phase") or "idle")
        if phase == "installing":
            raise UpdateError("busy")
        if phase != "ready":
            raise UpdateError("not_ready")
        path = Path(str(_state.get("_path") or ""))
        expected = str(_state.get("_expected_sha") or "")

    if not expected or not path.is_file() or sha256_file(path) != expected:
        _set_state(phase="error", error="installer_missing", message="")
        raise UpdateError("installer_missing")

    role_info = detect_print_role(base_dir)  # 可能抛 print_role_unknown
    password = str(postgres_password or "").strip() or read_pg_super_password(base_dir)
    if not password:
        raise UpdateError("pg_password_missing")
    args = build_install_args(password, role_info["role"], role_info.get("host", ""))

    # 启动失败时保持 ready 状态，允许用户修正后重试
    (launcher or launch_silent_installer)(path, args)
    with _state_lock:
        _state.update(phase="installing", error="", message="", updated_at=_now_iso(), _updated_ts=time.time())
        return _snapshot_locked()