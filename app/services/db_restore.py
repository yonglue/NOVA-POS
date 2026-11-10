"""数据库恢复：前置快照 + 失败自动回滚。

历史问题（扫描报告 P0-5/P0-6）：
- 原先通过 Popen 调 scripts/db_restore_worker.py，冻结交付物无 Python 解释器、
  且相对路径依赖 CWD，恢复从不执行却返回 success。
- 原先 DROP SCHEMA 后再导入，无恢复前快照，导入失败即清库。

本模块提供：
- restore_database(sql_filepath): 同步恢复，返回 (ok, logs)
- start_restore_async(sql_filepath, source_label): 后台守护线程启动恢复
- get_restore_state(): 查询当前/最近一次恢复状态
"""

import os
import re
import shutil
import subprocess
import tempfile
import threading
from datetime import datetime

from app.config import DATABASE_URL
from app.services.backup import BACKUP_DIR

_LOG = []
_STATE_LOCK = threading.Lock()
_RESTORE_LOCK = threading.Lock()
_STATE = {
    "running": False,
    "started_at": None,
    "finished_at": None,
    "success": None,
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


def _cleanup_temp(*paths):
    for p in paths:
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass


def restore_database(sql_filepath):
    global _LOG
    _LOG = []

    parsed = _parse_db_url(DATABASE_URL)
    if not parsed:
        _log("DATABASE_URL 解析失败")
        return False, list(_LOG)
    db_name = parsed[4]

    if not os.path.exists(sql_filepath):
        _log(f"源文件不存在: {sql_filepath}")
        return False, list(_LOG)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot_path = os.path.join(BACKUP_DIR, f"pre_restore_{ts}_{db_name}.sql")
    _log(f"生成前置快照: {os.path.basename(snapshot_path)}")
    ok, msg = _dump_snapshot(snapshot_path, parsed)
    if not ok:
        _log(f"前置快照失败，取消恢复: {msg}")
        return False, list(_LOG)
    _log("前置快照完成")

    clean_file = os.path.join(
        tempfile.gettempdir(),
        f"restore_clean_{os.getpid()}_{int(datetime.now().timestamp())}.sql",
    )
    try:
        _log("清理 SQL 参数")
        _clean_sql(sql_filepath, clean_file)
    except Exception as e:
        _log(f"清理 SQL 失败: {e}")
        _cleanup_temp(clean_file)
        return False, list(_LOG)

    _log("执行恢复")
    ok, msg = _apply_sql(clean_file, parsed)
    if ok:
        _log("恢复成功")
        _cleanup_temp(sql_filepath, clean_file)
        return True, list(_LOG)

    _log(f"导入失败: {msg}")
    _log(f"尝试用前置快照回滚: {os.path.basename(snapshot_path)}")
    rb_ok, rb_msg = _apply_sql(snapshot_path, parsed)
    if rb_ok:
        _log("回滚成功，数据库已恢复到恢复前状态")
    else:
        _log(f"回滚失败: {rb_msg}")
        _log(f"请手动从 {snapshot_path} 恢复")

    _cleanup_temp(sql_filepath, clean_file)
    return False, list(_LOG)


def start_restore_async(sql_filepath, source_label=""):
    if not _RESTORE_LOCK.acquire(blocking=False):
        return False

    def runner():
        with _STATE_LOCK:
            _STATE.update({
                "running": True,
                "started_at": datetime.now().isoformat(timespec="seconds"),
                "finished_at": None,
                "success": None,
                "message": "running",
                "source": source_label or os.path.basename(sql_filepath),
            })
        try:
            ok, logs = restore_database(sql_filepath)
            with _STATE_LOCK:
                _STATE.update({
                    "running": False,
                    "finished_at": datetime.now().isoformat(timespec="seconds"),
                    "success": ok,
                    "message": "\n".join(logs[-30:]),
                })
        except Exception as e:
            with _STATE_LOCK:
                _STATE.update({
                    "running": False,
                    "finished_at": datetime.now().isoformat(timespec="seconds"),
                    "success": False,
                    "message": f"异常: {e}",
                })
        finally:
            _RESTORE_LOCK.release()

    try:
        threading.Thread(target=runner, daemon=True, name="db-restore").start()
    except Exception:
        _RESTORE_LOCK.release()
        raise
    return True
