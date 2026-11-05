import os
import sys
import time
import subprocess
import shutil
import re

# 确保能找到 app 模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import DATABASE_URL

def log(msg):
    print(f"[DB_RESTORE_WORKER] {msg}", flush=True)

def run_restore(sql_filepath):
    if not DATABASE_URL.startswith("postgresql"):
        log("Solo se soporta PostgreSQL.")
        return

    m = re.search(r"://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)", DATABASE_URL)
    if not m:
        log("DATABASE_URL parsing failed.")
        return
    db_user, password, db_host, db_port, db_name = m.groups()

    env = os.environ.copy()
    env["PGPASSWORD"] = password
    psql_cmd = shutil.which("psql") or "psql"

    log("1. Limpiando archivo SQL de parametros incompatibles...")
    clean_file = sql_filepath + ".clean.sql"
    try:
        with open(sql_filepath, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        content = re.sub(r"SET transaction_timeout = 0;\n?", "", content)
        content = re.sub(r"SET idle_in_transaction_session_timeout = 0;\n?", "", content)
        with open(clean_file, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        log(f"Error al limpiar archivo: {e}")
        return

    log("2. Forzando desconexión de todos los clientes (kill connections)...")
    kill_cmd = [
        psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-c",
        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{db_name}' AND pid <> pg_backend_pid();"
    ]
    subprocess.run(kill_cmd, env=env, capture_output=True)

    log("3. Borrando schema public...")
    drop_cmd = [
        psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-c",
        "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
    ]
    subprocess.run(drop_cmd, env=env, capture_output=True)

    log("4. Importando SQL...")
    restore_cmd = [
        psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name,
        "-v", "ON_ERROR_STOP=1", "-f", clean_file
    ]
    res = subprocess.run(restore_cmd, env=env, capture_output=True, text=True)

    if res.returncode != 0:
        log(f"❌ psql falló: {res.stderr[:200]}")
    else:
        log("✅ Base de datos restaurada exitosamente.")

    log("5. Limpiando temporales...")
    if os.path.exists(sql_filepath):
        os.remove(sql_filepath)
    if os.path.exists(clean_file):
        os.remove(clean_file)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        log("Falta el parámetro de archivo .sql")
        sys.exit(1)
    run_restore(sys.argv[1])
