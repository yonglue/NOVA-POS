import os
import sys
import re
import subprocess
import shutil
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import DATABASE_URL

def get_counts(engine):
    counts = {}
    with engine.connect() as conn:
        for table in ["autopart", "client", "orders", "order_items"]:
            try:
                res = conn.execute(text(f"SELECT COUNT(*) FROM {table};"))
                counts[table] = res.scalar()
            except Exception:
                counts[table] = "Error/No existe"
    return counts

def main():
    backup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backups")
    sql_files = [f for f in os.listdir(backup_dir) if f.endswith('.sql')]
    if not sql_files:
        print("No se encontraron archivos .sql")
        return
    
    sql_files.sort(key=lambda x: os.path.getmtime(os.path.join(backup_dir, x)), reverse=True)
    target_file = sql_files[0]
    filepath = os.path.join(backup_dir, target_file)
    
    print(f"Backup elegido: {target_file}")
    print(f"Size: {os.path.getsize(filepath)} bytes")

    m = re.search(r"://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)", DATABASE_URL)
    if not m:
        print("DATABASE_URL parsing failed")
        return
    db_user, password, db_host, db_port, db_name = m.groups()

    engine = create_engine(DATABASE_URL)
    print("\n--- Conteo ANTES de restaurar ---")
    print(get_counts(engine))

    # 🌟 核心修复：预处理 SQL 文件，剔除不兼容的 PG17 参数
    clean_filepath = filepath + ".clean.sql"
    print("\n--> Preprocesando SQL...")
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    
    # 去掉 transaction_timeout 和 idle_in_transaction_session_timeout
    content = re.sub(r"SET transaction_timeout = 0;", "", content)
    content = re.sub(r"SET idle_in_transaction_session_timeout = 0;", "", content)
    
    with open(clean_filepath, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  -> Archivo limpio guardado en: {clean_filepath}")

    env = os.environ.copy()
    env["PGPASSWORD"] = password
    psql_cmd = shutil.which("psql") or "psql"
    
    engine.dispose()
    
    print("\n--> Borrando schema public...")
    drop_cmd = [psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-c", "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"]
    subprocess.run(drop_cmd, env=env, capture_output=True)

    print("\n--> Importando SQL limpio...")
    restore_cmd = [psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-v", "ON_ERROR_STOP=1", "-f", clean_filepath]
    res = subprocess.run(restore_cmd, env=env, capture_output=True, text=True)
    
    if res.returncode != 0:
        print(f"❌ psql falló con código {res.returncode}")
        print("Salida STDERR:", res.stderr[:500])
    else:
        print("✅ psql se ejecutó sin errores.")

    # 清理临时文件
    if os.path.exists(clean_filepath):
        os.remove(clean_filepath)

    engine = create_engine(DATABASE_URL)
    print("\n--- Conteo DESPUÉS de restaurar ---")
    print(get_counts(engine))

if __name__ == "__main__":
    main()
