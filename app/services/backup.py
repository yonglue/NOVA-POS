import os
import asyncio
import subprocess
import shutil
import threading
import zipfile
from datetime import datetime, timedelta

from app.database import engine
from app.services.backup_crypto import encrypt_file

# 备份目录统一走 config.BACKUP_DIR（冻结后是 exe 同级）。
from app.config import BACKUP_DIR as _CFG_BACKUP_DIR, UPLOAD_DIR
BASE_DIR = str(_CFG_BACKUP_DIR.parent)
BACKUP_DIR = str(_CFG_BACKUP_DIR)
os.makedirs(BACKUP_DIR, exist_ok=True)

_STATE_LOCK = threading.Lock()
_BACKUP_LOCK = threading.Lock()
_STATE = {
    "last_run": None,
    "last_success": None,
    "last_file": None,
    "last_error": None,
    "next_run": None,
    "running": False,
}


def get_backup_state():
    with _STATE_LOCK:
        return dict(_STATE)


def _set_state(**kwargs):
    with _STATE_LOCK:
        _STATE.update(kwargs)


def _cleanup_old_backups(keep: int = 30):
    """只清理 backup_*，保留最近 N 个；pre_restore 快照单独保留最近 10 个。"""
    backups = [
        os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR)
        if f.startswith("backup_") and f.lower().endswith((".sql", ".zip", ".zip.enc"))
    ]
    backups.sort(key=os.path.getmtime, reverse=True)
    for old_file in backups[keep:]:
        try:
            os.remove(old_file)
        except OSError:
            pass

    snapshots = [
        os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR)
        if f.startswith("pre_restore_") and f.lower().endswith(".sql")
    ]
    snapshots.sort(key=os.path.getmtime, reverse=True)
    for old_file in snapshots[10:]:
        try:
            os.remove(old_file)
        except OSError:
            pass


def cleanup_legacy_backup_files():
    """把旧版 .dump / .db 备份移到 backups/_legacy，不直接删除用户文件。"""
    legacy_dir = os.path.join(BACKUP_DIR, "_legacy")
    moved = 0
    for name in os.listdir(BACKUP_DIR):
        if not name.lower().endswith((".dump", ".db")):
            continue
        src = os.path.join(BACKUP_DIR, name)
        if not os.path.isfile(src):
            continue
        os.makedirs(legacy_dir, exist_ok=True)
        dst = os.path.join(legacy_dir, name)
        if os.path.exists(dst):
            dst = os.path.join(legacy_dir, f"{name}.{int(datetime.now().timestamp())}")
        try:
            shutil.move(src, dst)
            moved += 1
        except Exception as e:
            print(f"[BACKUP] 旧备份移动失败 {name}: {e}")
    if moved:
        print(f"[BACKUP] 已将 {moved} 个旧格式备份移入 backups/_legacy")
    return moved


def _pg_dump_bin():
    """和恢复流程共用同一套探测：Windows 装在 Program Files 时 PATH 里没有
    PostgreSQL\\bin，只靠 shutil.which 会直接 FileNotFoundError。"""
    try:
        from app.services.db_restore import _find_pg_bin

        return _find_pg_bin("pg_dump")
    except Exception:
        import shutil

        pg18_path = "/opt/homebrew/opt/postgresql@18/bin/pg_dump"
        if os.path.exists(pg18_path):
            return pg18_path
        return shutil.which("pg_dump") or "pg_dump"


def _zip_backup(sql_path, zip_path):
    """把 SQL 与 uploads/ 打进一个 zip；SQL 在压缩包内命名为 database.sql。"""
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.write(sql_path, arcname="database.sql")
        if os.path.isdir(UPLOAD_DIR):
            for root, _dirs, files in os.walk(UPLOAD_DIR):
                for name in files:
                    full = os.path.join(root, name)
                    rel = os.path.relpath(full, UPLOAD_DIR)
                    zf.write(full, arcname=os.path.join("uploads", rel))


def perform_backup():
    """执行备份：PostgreSQL 导出 SQL，再与 uploads/ 一起打包为 zip。"""
    if not _BACKUP_LOCK.acquire(timeout=60):
        _set_state(last_success=False, last_error="已有备份任务在执行")
        print("❌ 已有备份任务在执行，跳过")
        return False
    try:
        return _perform_backup_locked()
    finally:
        _BACKUP_LOCK.release()


def _perform_backup_locked():
    db_url = str(engine.url)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if not db_url.startswith("postgresql"):
        _set_state(last_run=datetime.now().isoformat(timespec="seconds"),
                   last_success=False, last_error=f"不支持的数据库类型: {db_url}")
        print(f"❌ 不支持的数据库类型: {db_url}")
        return False

    sql_name = f"backup_{timestamp}.sql"
    sql_path = os.path.join(BACKUP_DIR, sql_name)
    zip_name = f"backup_{timestamp}.zip"
    zip_path = os.path.join(BACKUP_DIR, zip_name)

    env = os.environ.copy()
    if engine.url.password:
        env["PGPASSWORD"] = engine.url.password

    cmd = [
        _pg_dump_bin(),
        "-h", engine.url.host or "localhost",
        "-p", str(engine.url.port or 5432),
        "-U", engine.url.username,
        "-d", engine.url.database,
        "-f", sql_path,
    ]

    _set_state(running=True, last_error=None)
    try:
        subprocess.run(cmd, env=env, check=True, capture_output=True)
        if not os.path.exists(sql_path) or os.path.getsize(sql_path) == 0:
            raise RuntimeError("pg_dump 生成了空文件")

        _zip_backup(sql_path, zip_path)
        if not zipfile.is_zipfile(zip_path):
            raise RuntimeError("备份压缩包校验失败")

        encrypted = False
        enc_path = f"{zip_path}.enc"
        try:
            encrypt_file(zip_path, enc_path)
            os.remove(zip_path)
            zip_name = f"{zip_name}.enc"
            local_file = enc_path
            encrypted = True
        except Exception as crypto_err:
            # 加密失败时绝不能把含 database.sql + uploads 的明文 zip 留在磁盘。
            # 删除所有中间产物，并把本次备份明确标为失败；不提供“静默降级明文”开关。
            for leftover in (zip_path, enc_path, sql_path):
                try:
                    if os.path.exists(leftover):
                        os.remove(leftover)
                except OSError:
                    pass
            msg = f"备份加密失败，已删除明文备份: {crypto_err}"
            _set_state(
                running=False,
                last_run=datetime.now().isoformat(timespec="seconds"),
                last_success=False,
                last_file=None,
                last_error=msg[:400],
            )
            print(f"❌ {msg}")
            return False
        try:
            os.chmod(local_file, 0o600)
        except OSError:
            pass
        os.remove(sql_path)  # SQL 已进入 zip，不再单独保留
        _cleanup_old_backups()
        _set_state(
            running=False, last_run=datetime.now().isoformat(timespec="seconds"),
            last_success=True, last_file=zip_name,
            last_error=None,
        )
        print(f"✅ PostgreSQL 备份成功: {zip_name} (encrypted={encrypted})")
        return True
    except FileNotFoundError:
        try:
            if os.path.exists(zip_path):
                os.remove(zip_path)
        except OSError:
            pass
        msg = "pg_dump no encontrado. Verifique PostgreSQL y PATH."
        _set_state(running=False, last_run=datetime.now().isoformat(timespec="seconds"),
                   last_success=False, last_error=msg)
        print(f"❌ Respaldo PG fallido: {msg}")
        return False
    except subprocess.CalledProcessError as e:
        try:
            if os.path.exists(zip_path):
                os.remove(zip_path)
        except OSError:
            pass
        err = (e.stderr or b"").decode("utf-8", errors="ignore")[:400] if e.stderr else str(e)
        _set_state(running=False, last_run=datetime.now().isoformat(timespec="seconds"),
                   last_success=False, last_error=err)
        print(f"❌ PG 备份失败: {err}")
        return False
    except Exception as e:
        try:
            if os.path.exists(zip_path):
                os.remove(zip_path)
        except OSError:
            pass
        _set_state(running=False, last_run=datetime.now().isoformat(timespec="seconds"),
                   last_success=False, last_error=str(e)[:400])
        print(f"❌ 备份失败: {e}")
        return False
    finally:
        _set_state(running=False)


async def auto_backup_task():
    """后台常驻协程：启动 10 秒后备份一次，之后每 24 小时一次。"""
    await asyncio.sleep(10)
    while True:
        next_run = (datetime.now() + timedelta(hours=24)).isoformat(timespec="seconds")
        _set_state(next_run=next_run)
        try:
            from app.services.db_restore import is_restore_running
            if is_restore_running():
                print("[AUTO_BACKUP] 恢复进行中，跳过本次自动备份")
            else:
                await asyncio.to_thread(perform_backup)
        except Exception as e:
            _set_state(last_success=False, last_error=str(e)[:400])
            print(f"[AUTO_BACKUP] 失败: {e}")
        await asyncio.sleep(86400)
