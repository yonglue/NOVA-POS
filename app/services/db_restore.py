"""数据库恢复：前置快照 + 失败自动回滚 + 支持 zip（SQL + uploads）。

- .sql：仅恢复数据库
- .zip：database.sql + uploads/，数据库恢复成功后替换 uploads
恢复期间由 main.py 的维护中间件阻断业务请求；结束后释放连接池。
"""

import os
import re
import shutil
import subprocess
import tempfile
import threading
import zipfile
from datetime import datetime
from pathlib import Path

from app.config import DATABASE_URL, UPLOAD_DIR
from app.services.backup import BACKUP_DIR
from app.services.backup_crypto import decrypt_file

_LOG = []
_STATE_LOCK = threading.Lock()
_RESTORE_LOCK = threading.Lock()
_STATE = {
    "running": False,
    "started_at": None,
    "finished_at": None,
    "success": None,
    "partial": False,
    "uploads_ok": True,
    "message": "",
    "source": "",
}


def _log(msg):
    line = f"{datetime.now().isoformat(timespec='seconds')} {msg}"
    print(f"[DB_RESTORE] {msg}", flush=True)
    _LOG.append(line)


def get_restore_state():
    with _STATE_LOCK:
        return dict(_STATE)


def is_restore_running():
    with _STATE_LOCK:
        return bool(_STATE["running"])


def _find_pg_bin(name):
    candidates = [
        name,
        f"C:\\Program Files\\PostgreSQL\\16\\bin\\{name}.exe",
        f"C:\\Program Files\\PostgreSQL\\15\\bin\\{name}.exe",
        f"C:\\Program Files\\PostgreSQL\\14\\bin\\{name}.exe",
        f"/opt/homebrew/opt/postgresql@18/bin/{name}",
        f"/opt/homebrew/opt/postgresql@16/bin/{name}",
        f"/usr/local/bin/{name}",
        f"/usr/bin/{name}",
    ]
    for c in candidates:
        if os.path.isabs(c) and os.path.exists(c):
            return c
        found = shutil.which(c)
        if found:
            return found
    return name


def _parse_db_url(url):
    m = re.search(r"://([^:]+):([^@]+)@([^:]+):(\d+)/([^?]+)", url)
    return m.groups() if m else None


def _pg_env(password):
    env = os.environ.copy()
    env["PGPASSWORD"] = password
    return env


def _run_psql(args, password):
    psql = _find_pg_bin("psql")
    return subprocess.run(
        [psql, *args], env=_pg_env(password), capture_output=True, text=True,
    )


def _dump_snapshot(snapshot_path, parsed):
    db_user, password, db_host, db_port, db_name = parsed
    pg_dump = _find_pg_bin("pg_dump")
    cmd = [
        pg_dump, "-h", db_host, "-p", db_port, "-U", db_user,
        "-d", db_name, "-f", snapshot_path,
    ]
    try:
        subprocess.run(cmd, env=_pg_env(password), check=True, capture_output=True, text=True)
        return True, "snapshot_ok"
    except FileNotFoundError:
        return False, "pg_dump 未找到（请检查 PostgreSQL 安装路径或 PATH）"
    except subprocess.CalledProcessError as e:
        return False, f"pg_dump 失败: {(e.stderr or '')[:300]}"


def _clean_sql(src, dst):
    with open(src, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    content = re.sub(r"SET transaction_timeout = 0;\n?", "", content)
    content = re.sub(r"SET idle_in_transaction_session_timeout = 0;\n?", "", content)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(content)


def _apply_sql(sql_file, parsed):
    db_user, password, db_host, db_port, db_name = parsed
    base = ["-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name]

    _run_psql(base + [
        "-c",
        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        f"WHERE datname = '{db_name}' AND pid <> pg_backend_pid();",
    ], password)

    r = _run_psql(base + ["-c", "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"], password)
    if r.returncode != 0:
        return False, f"DROP SCHEMA 失败: {(r.stderr or '')[:300]}"

    r = _run_psql(base + ["-v", "ON_ERROR_STOP=1", "-f", sql_file], password)
    if r.returncode != 0:
        return False, f"psql 导入失败: {(r.stderr or '')[:500]}"
    return True, "import_ok"


def _dispose_engine():
    try:
        from app.database import engine
        engine.dispose()
        _log("连接池已释放")
    except Exception as e:
        _log(f"连接池释放失败: {e}")


def _replace_uploads(src_dir):
    """用备份里的 uploads 替换当前目录；失败时回滚目录，不影响数据库。"""
    src = Path(src_dir)
    if not src.is_dir():
        return True, "uploads 未包含在备份中，保持原样"

    target = Path(UPLOAD_DIR)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    staging = target.parent / f".uploads_new_{ts}"
    old = target.parent / f".uploads_old_{ts}"

    try:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        shutil.copytree(src, staging)
        if target.exists():
            target.rename(old)
        staging.rename(target)
        _log("uploads 已替换")
    except Exception as e:
        if not target.exists() and old.exists():
            try:
                old.rename(target)
            except Exception:
                pass
        shutil.rmtree(staging, ignore_errors=True)
        return False, f"uploads 替换失败: {e}"

    # 只保留最近 3 份旧图片目录
    olds = sorted(target.parent.glob(".uploads_old_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in olds[3:]:
        shutil.rmtree(p, ignore_errors=True)
    return True, "uploads_ok"


def _extract_archive(path):
    """从 zip 中安全解出 database.sql 与 uploads/，返回 (sql_path, uploads_dir, temp_dir)。"""
    tmp_dir = tempfile.mkdtemp(prefix="restore_zip_")
    with zipfile.ZipFile(path) as zf:
        for member in zf.namelist():
            member_path = os.path.realpath(os.path.join(tmp_dir, member))
            if not member_path.startswith(os.path.realpath(tmp_dir) + os.sep):
                raise ValueError(f"压缩包包含非法路径: {member}")
        zf.extractall(tmp_dir)

    sql_candidates = [
        os.path.join(tmp_dir, "database.sql"),
        *[os.path.join(tmp_dir, f) for f in os.listdir(tmp_dir) if f.lower().endswith(".sql")],
    ]
    sql_path = next((p for p in sql_candidates if os.path.isfile(p)), None)
    if not sql_path:
        raise ValueError("压缩包内未找到 database.sql")
    uploads_dir = os.path.join(tmp_dir, "uploads")
    return sql_path, (uploads_dir if os.path.isdir(uploads_dir) else None), tmp_dir


def _cleanup_temp(*paths):
    for p in paths:
        if not p or not os.path.exists(p):
            continue
        try:
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                os.remove(p)
        except OSError:
            pass


def restore_database(sql_filepath):
    global _LOG
    _LOG = []

    parsed = _parse_db_url(DATABASE_URL)
    if not parsed:
        _log("DATABASE_URL 解析失败")
        return False, list(_LOG), {"partial": False, "uploads_ok": True}
    db_name = parsed[4]

    if not os.path.exists(sql_filepath):
        _log(f"源文件不存在: {sql_filepath}")
        return False, list(_LOG), {"partial": False, "uploads_ok": True}

    original_path = sql_filepath
    temp_dir = None
    dec_path = None
    uploads_src = None

    def cleanup(clean_file=None):
        _cleanup_temp(clean_file, temp_dir, dec_path, original_path)

    try:
        if original_path.lower().endswith(".enc"):
            _log("解密备份包")
            dec_path = os.path.join(
                tempfile.gettempdir(),
                f"restore_dec_{os.getpid()}_{int(datetime.now().timestamp())}.zip",
            )
            decrypt_file(original_path, dec_path)
            sql_filepath = dec_path

        if sql_filepath.lower().endswith(".zip"):
            _log("解压备份包")
            sql_to_apply, uploads_src, temp_dir = _extract_archive(sql_filepath)
            _log(f"备份包内容: SQL={os.path.basename(sql_to_apply)}, uploads={'sí' if uploads_src else 'no'}")
        else:
            sql_to_apply = sql_filepath
    except Exception as e:
        _log(f"读取备份失败: {e}")
        cleanup()
        return False, list(_LOG), {"partial": False, "uploads_ok": True}

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot_path = os.path.join(BACKUP_DIR, f"pre_restore_{ts}_{db_name}.sql")
    _log(f"生成前置快照: {os.path.basename(snapshot_path)}")
    ok, msg = _dump_snapshot(snapshot_path, parsed)
    if not ok:
        _log(f"前置快照失败，取消恢复: {msg}")
        cleanup()
        return False, list(_LOG), {"partial": False, "uploads_ok": True}
    try:
        os.chmod(snapshot_path, 0o600)
        _log("前置快照权限已收紧为 0600")
    except OSError as exc:
        _log(f"警告：无法收紧前置快照权限（Windows 或无 POSIX 权限）: {exc}")
    _log("前置快照完成")

    clean_file = os.path.join(
        tempfile.gettempdir(),
        f"restore_clean_{os.getpid()}_{int(datetime.now().timestamp())}.sql",
    )
    try:
        _log("清理 SQL 参数")
        _clean_sql(sql_to_apply, clean_file)
    except Exception as e:
        _log(f"清理 SQL 失败: {e}")
        cleanup(clean_file)
        return False, list(_LOG), {"partial": False, "uploads_ok": True}

    _log("执行恢复")
    ok, msg = _apply_sql(clean_file, parsed)
    if ok:
        _log("数据库恢复成功")
        uploads_ok = True
        if uploads_src:
            up_ok, up_msg = _replace_uploads(uploads_src)
            _log(up_msg)
            if not up_ok:
                uploads_ok = False
                _log("警告：数据库已恢复，但 uploads 替换失败——恢复结果为部分成功")
        _dispose_engine()
        cleanup(clean_file)
        return True, list(_LOG), {"partial": not uploads_ok, "uploads_ok": uploads_ok}

    _log(f"导入失败: {msg}")
    _log(f"尝试用前置快照回滚: {os.path.basename(snapshot_path)}")
    rb_ok, rb_msg = _apply_sql(snapshot_path, parsed)
    if rb_ok:
        _log("回滚成功，数据库已恢复到恢复前状态")
    else:
        _log(f"回滚失败: {rb_msg}")
        _log(f"请手动从 {snapshot_path} 恢复")

    _dispose_engine()
    cleanup(clean_file)
    return False, list(_LOG), {"partial": False, "uploads_ok": True}


def start_restore_async(sql_filepath, source_label=""):
    if not _RESTORE_LOCK.acquire(blocking=False):
        return False

    with _STATE_LOCK:
        _STATE.update({
            "running": True,
            "started_at": datetime.now().isoformat(timespec="seconds"),
            "finished_at": None,
            "success": None,
            "message": "running",
            "source": source_label or os.path.basename(sql_filepath),
        })

    def runner():
        try:
            ok, logs, meta = restore_database(sql_filepath)
            _STATE.update({
                "running": False,
                "finished_at": datetime.now().isoformat(timespec="seconds"),
                "success": ok,
                "partial": bool(meta.get("partial")) if ok else False,
                "uploads_ok": bool(meta.get("uploads_ok", True)),
                "message": "\n".join(logs[-30:]),
            })
        except Exception as e:
            _STATE.update({
                "running": False,
                "finished_at": datetime.now().isoformat(timespec="seconds"),
                "success": False,
                "partial": False,
                "uploads_ok": False,
                "message": f"异常: {e}",
            })
        finally:
            _RESTORE_LOCK.release()

    try:
        threading.Thread(target=runner, daemon=True, name="db-restore").start()
    except Exception:
        with _STATE_LOCK:
            _STATE.update({"running": False, "success": False, "partial": False, "uploads_ok": False, "message": "恢复线程启动失败"})
        _RESTORE_LOCK.release()
        raise
    return True
