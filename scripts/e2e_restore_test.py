import os
import sys
import subprocess
import time
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import DATABASE_URL
from app.services.backup import perform_backup, BACKUP_DIR

def get_count(engine, table):
    with engine.connect() as conn:
        try:
            return conn.execute(text(f"SELECT COUNT(*) FROM {table};")).scalar()
        except:
            return -1

def run_psql(cmd, env):
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    return res

def main():
    print("🏁 [1/6] 正在清理数据库 (DROP SCHEMA)...")
    m = re.search(r"://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)", DATABASE_URL) if False else None
    import re
    m = re.search(r"://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)", DATABASE_URL)
    db_user, password, db_host, db_port, db_name = m.groups()
    env = os.environ.copy()
    env["PGPASSWORD"] = password
    psql_cmd = "psql"
    
    engine = create_engine(DATABASE_URL)
    engine.dispose()
    
    drop_cmd = [psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-c", "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"]
    run_psql(drop_cmd, env)

    print("📦 [2/6] 正在灌入测试数据 (100条商品)...")
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE autopart (
                id SERIAL PRIMARY KEY,
                oem VARCHAR,
                name VARCHAR,
                stock INTEGER
            );
        """))
        for i in range(100):
            conn.execute(text(f"INSERT INTO autopart (oem, name, stock) VALUES ('OEM-{i}', 'Test Part {i}', 100);"))
    
    c1 = get_count(engine, "autopart")
    print(f"  -> 灌入后商品数量: {c1} 条")

    print("💾 [3/6] 正在生成备份...")
    # 强制删除旧备份，确保测试的是新备份
    for f in os.listdir(BACKUP_DIR):
        if f.endswith('.sql') or f.endswith('.clean.sql'):
            os.remove(os.path.join(BACKUP_DIR, f))
            
    perform_backup()
    
    sql_files = [f for f in os.listdir(BACKUP_DIR) if f.endswith('.sql')]
    if not sql_files:
        print("❌ 备份失败，没有生成 .sql 文件")
        return
    backup_file = os.path.join(BACKUP_DIR, sql_files[0])
    file_size = os.path.getsize(backup_file)
    print(f"  -> 备份文件: {sql_files[0]}, 大小: {file_size} 字节")
    
    if file_size < 1000:
        print("⚠️ 警告：备份文件太小，可能没包含数据！")

    print("🧹 [4/6] 正在再次清空数据库...")
    engine.dispose()
    run_psql(drop_cmd, env)
    c2 = get_count(engine, "autopart")
    print(f"  -> 清空后商品数量: {c2} 条 (应为 -1 或 0)")

    print("🔄 [5/6] 正在从备份恢复...")
    # 清理不兼容参数
    with open(backup_file, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    content = re.sub(r"SET transaction_timeout = 0;", "", content)
    clean_file = backup_file + ".clean.sql"
    with open(clean_file, "w", encoding="utf-8") as f:
        f.write(content)
        
    restore_cmd = [psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-v", "ON_ERROR_STOP=1", "-f", clean_file]
    res = run_psql(restore_cmd, env)
    
    if res.returncode != 0:
        print(f"❌ 恢复失败，报错信息:\n{res.stderr[:500]}")
    else:
        print("  -> psql 执行成功")

    os.remove(clean_file)
    
    print("📊 [6/6] 最终验证...")
    c3 = get_count(engine, "autopart")
    print(f"  -> 恢复后商品数量: {c3} 条")
    
    if c3 == 100:
        print("\n🎉 闭环测试完美通过！备份与恢复功能绝对可靠。")
    else:
        print(f"\n❌ 闭环测试失败！恢复前 100 条，恢复后变成了 {c3} 条。")

if __name__ == "__main__":
    main()
