"""数据库恢复：前置快照 + 失败自动回滚 + 支持 zip（SQL + uploads）。

- .sql：仅恢复数据库
- .zip：database.sql + uploads/，数据库恢复成功后替换 uploads
恢复期间由 main.py 的维护中间件阻断业务请求；结束后释放连接池。
"""
import logging

logger = logging.getLogger(__name__)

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

MAX_ARCHIVE_FILES = 20_000
MAX_EXTRACTED_TOTAL_BYTES = 1024 * 1024 * 1024  # 解压后总大小上限 1GB
MAX_EXTRACTED_FILE_BYTES = 512 * 1024 * 1024
MAX_COMPRESSION_RATIO = 100
_EXTRACT_CHUNK_BYTES = 1024 * 1024
_DB_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")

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
    logger.info(f"[DB_RESTORE] {msg}")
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


def _valid_db_name(name: str) -> bool:
    return bool(_DB_NAME_RE.fullmatch(name or ""))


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
        return False, "No se encontró pg_dump (revise la ruta de instalación de PostgreSQL o el PATH)"
    except subprocess.CalledProcessError as e:
        return False, f"Falló pg_dump: {(e.stderr or '')[:300]}"


def _clean_sql(src, dst):
    with open(src, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    content = re.sub(r"SET transaction_timeout = 0;\n?", "", content)
    content = re.sub(r"SET idle_in_transaction_session_timeout = 0;\n?", "", content)
    with open(dst, "w", encoding="utf-8") as f:
        f.write(content)


def _apply_sql(sql_file, parsed):
    db_user, password, db_host, db_port, db_name = parsed
    if not _valid_db_name(db_name):
        return False, "Nombre de base de datos inválido en DATABASE_URL"
    base = ["-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name]

    _run_psql(base + [
        "-c",
        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
        f"WHERE datname = '{db_name}' AND pid <> pg_backend_pid();",
    ], password)

    r = _run_psql(base + ["-c", "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"], password)
    if r.returncode != 0:
        return False, f"Falló DROP SCHEMA: {(r.stderr or '')[:300]}"

    r = _run_psql(base + ["-v", "ON_ERROR_STOP=1", "-f", sql_file], password)
    if r.returncode != 0:
        return False, f"Falló la importación con psql: {(r.stderr or '')[:500]}"
    return True, "import_ok"


def _dispose_engine():
    try:
        from app.database import engine
        engine.dispose()
        _log("Pool de conexiones liberado")
    except Exception as e:
        _log(f"No se pudo liberar el pool de conexiones: {e}")


def _replace_uploads(src_dir):
    """用备份里的 uploads 替换当前目录；失败时回滚目录，不影响数据库。"""
    src = Path(src_dir)
    if not src.is_dir():
        return True, "Los uploads no venían en el respaldo; se mantienen como estaban"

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
        _log("Uploads reemplazados")
    except Exception as e:
        if not target.exists() and old.exists():
            try:
                old.rename(target)
            except Exception as rollback_exc:
                _log(f"Aviso: no se pudo restaurar el directorio de uploads anterior: {rollback_exc}")
        shutil.rmtree(staging, ignore_errors=True)
        return False, f"Falló el reemplazo de uploads: {e}"

    # 只保留最近 3 份旧图片目录
    olds = sorted(target.parent.glob(".uploads_old_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in olds[3:]:
        shutil.rmtree(p, ignore_errors=True)
    return True, "uploads_ok"


def _extract_archive(path):
    """从 zip 中安全解出 database.sql 与 uploads/，返回 (sql_path, uploads_dir, temp_dir)。

    解压前校验条目数量、声明大小与压缩比；解压时流式计数，防止 zip bomb
    与路径穿越；异常时清理临时目录。
    """
    tmp_dir = tempfile.mkdtemp(prefix="restore_zip_")
    try:
        root_real = os.path.realpath(tmp_dir)
        with zipfile.ZipFile(path) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ARCHIVE_FILES:
                raise ValueError("El paquete contiene demasiados archivos")

            total_declared = 0
            total_compressed = 0
            for info in infos:
                member = info.filename or ""
                if not member or "\x00" in member:
                    raise ValueError("El paquete contiene una ruta no válida")
                member_path = os.path.realpath(os.path.join(tmp_dir, member))
                if not member_path.startswith(root_real + os.sep):
                    raise ValueError(f"El paquete contiene una ruta no válida: {member}")
                if info.is_dir():
                    continue
                declared = int(info.file_size or 0)
                compressed = max(int(info.compress_size or 0), 1)
                if declared > MAX_EXTRACTED_FILE_BYTES:
                    raise ValueError(f"El archivo {member} supera el tamaño máximo permitido")
                total_declared += declared
                total_compressed += compressed
                if total_declared > MAX_EXTRACTED_TOTAL_BYTES:
                    raise ValueError("El contenido descomprimido supera el límite permitido")
                if declared >= 1024 * 1024 and declared / compressed > MAX_COMPRESSION_RATIO:
                    raise ValueError(f"El archivo {member} tiene una tasa de compresión sospechosa")
            if (
                total_declared > 0
                and total_declared / max(total_compressed, 1) > MAX_COMPRESSION_RATIO * 2
            ):
                raise ValueError("El paquete tiene una tasa de compresión sospechosa")

            extracted_total = 0
            for info in infos:
                member_path = os.path.realpath(os.path.join(tmp_dir, info.filename))
                if not member_path.startswith(root_real + os.sep):
                    raise ValueError(f"El paquete contiene una ruta no válida: {info.filename}")
                if info.is_dir():
                    os.makedirs(member_path, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(member_path), exist_ok=True)
                with zf.open(info) as src, open(member_path, "wb") as dst:
                    while chunk := src.read(_EXTRACT_CHUNK_BYTES):
                        extracted_total += len(chunk)
                        if extracted_total > MAX_EXTRACTED_TOTAL_BYTES:
                            raise ValueError("El contenido descomprimido supera el límite permitido")
                        dst.write(chunk)

        sql_candidates = [
            os.path.join(tmp_dir, "database.sql"),
            *[os.path.join(tmp_dir, f) for f in os.listdir(tmp_dir) if f.lower().endswith(".sql")],
        ]
        sql_path = next((p for p in sql_candidates if os.path.isfile(p)), None)
        if not sql_path:
            raise ValueError("No se encontró database.sql dentro del paquete")
        uploads_dir = os.path.join(tmp_dir, "uploads")
        return sql_path, (uploads_dir if os.path.isdir(uploads_dir) else None), tmp_dir
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise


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
        _log("No se pudo interpretar DATABASE_URL")
        return False, list(_LOG), {"partial": False, "uploads_ok": True}
    db_name = parsed[4]
    if not _valid_db_name(db_name):
        _log("DATABASE_URL contiene un nombre de base de datos inválido")
        return False, list(_LOG), {"partial": False, "uploads_ok": True}

    if not os.path.exists(sql_filepath):
        _log(f"El archivo de origen no existe: {sql_filepath}")
        return False, list(_LOG), {"partial": False, "uploads_ok": True}

    original_path = sql_filepath
    temp_dir = None
    dec_path = None
    uploads_src = None

    def cleanup(clean_file=None):
        _cleanup_temp(clean_file, temp_dir, dec_path, original_path)

    try:
        if original_path.lower().endswith(".enc"):
            _log("Descifrando el paquete de respaldo")
            dec_path = os.path.join(
                tempfile.gettempdir(),
                f"restore_dec_{os.getpid()}_{int(datetime.now().timestamp())}.zip",
            )
            decrypt_file(original_path, dec_path)
            sql_filepath = dec_path

        if sql_filepath.lower().endswith(".zip"):
            _log("Descomprimiendo el paquete de respaldo")
            sql_to_apply, uploads_src, temp_dir = _extract_archive(sql_filepath)
            _log(f"Contenido del respaldo: SQL={os.path.basename(sql_to_apply)}, uploads={'sí' if uploads_src else 'no'}")
        else:
            sql_to_apply = sql_filepath
    except Exception as e:
        _log(f"No se pudo leer el respaldo: {e}")
        cleanup()
        return False, list(_LOG), {"partial": False, "uploads_ok": True}

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot_path = os.path.join(BACKUP_DIR, f"pre_restore_{ts}_{db_name}.sql")
    _log(f"Generando instantánea previa: {os.path.basename(snapshot_path)}")
    ok, msg = _dump_snapshot(snapshot_path, parsed)
    if not ok:
        _log(f"Falló la instantánea previa, restauración cancelada: {msg}")
        cleanup()
        return False, list(_LOG), {"partial": False, "uploads_ok": True}
    try:
        os.chmod(snapshot_path, 0o600)
        _log("Permisos de la instantánea previa restringidos a 0600")
    except OSError as exc:
        _log(f"Aviso: no se pudieron restringir los permisos de la instantánea previa (Windows o sin permisos POSIX): {exc}")
    _log("Instantánea previa completada")

    clean_file = os.path.join(
        tempfile.gettempdir(),
        f"restore_clean_{os.getpid()}_{int(datetime.now().timestamp())}.sql",
    )
    try:
        _log("Limpiando parámetros del SQL")
        _clean_sql(sql_to_apply, clean_file)
    except Exception as e:
        _log(f"Falló la limpieza del SQL: {e}")
        cleanup(clean_file)
        return False, list(_LOG), {"partial": False, "uploads_ok": True}

    _log("Ejecutando la restauración")
    ok, msg = _apply_sql(clean_file, parsed)
    if ok:
        _log("Base de datos restaurada correctamente")
        uploads_ok = True
        if uploads_src:
            up_ok, up_msg = _replace_uploads(uploads_src)
            _log(up_msg)
            if not up_ok:
                uploads_ok = False
                _log("Aviso: la base de datos se restauró, pero falló el reemplazo de uploads. El resultado es parcialmente exitoso.")
        _dispose_engine()
        cleanup(clean_file)
        return True, list(_LOG), {"partial": not uploads_ok, "uploads_ok": uploads_ok}

    _log(f"Falló la importación: {msg}")
    _log(f"Intentando revertir con la instantánea previa: {os.path.basename(snapshot_path)}")
    rb_ok, rb_msg = _apply_sql(snapshot_path, parsed)
    if rb_ok:
        _log("Reversión exitosa: la base de datos volvió al estado previo")
    else:
        _log(f"Falló la reversión: {rb_msg}")
        _log(f"Restaure manualmente desde {snapshot_path}")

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
                "message": f"Excepción: {e}",
            })
        finally:
            _RESTORE_LOCK.release()

    try:
        threading.Thread(target=runner, daemon=True, name="db-restore").start()
    except Exception:
        with _STATE_LOCK:
            _STATE.update({"running": False, "success": False, "partial": False, "uploads_ok": False, "message": "No se pudo iniciar el hilo de restauración"})
        _RESTORE_LOCK.release()
        raise
    return True
