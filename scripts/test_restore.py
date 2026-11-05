import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import subprocess
import shutil
import re
from app.config import DATABASE_URL

def test_restore():
    # 1. 找最新的 SQL 文件
    backup_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backups")
    sql_files = [f for f in os.listdir(backup_dir) if f.endswith('.sql')]
    if not sql_files:
        print("❌ 没有找到 .sql 备份文件！")
        return
    
    sql_files.sort(key=lambda x: os.path.getmtime(os.path.join(backup_dir, x)), reverse=True)
    target_file = sql_files[0]
    filepath = os.path.join(backup_dir, target_file)
    
    print(f"🔍 找到最新备份: {target_file}")
    
    # 2. 读取并清理不兼容的 PG 参数
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    
    content = re.sub(r"SET transaction_timeout = 0;\n?", "", content)
    content = re.sub(r"SET idle_in_transaction_session_timeout = 0;\n?", "", content)
    
    clean_path = filepath + ".clean.sql"
    with open(clean_path, "w", encoding="utf-8") as f:
        f.write(content)
        
    print(f"✅ 已清理高版本参数，生成临时文件: {clean_path}")
    
    # 3. 解析数据库连接信息 (假设是 postgresql+psycopg://user:pass@host:port/dbname)
    # 这里为了简单，我们直接通过 psql 使用 .env 里的密码
    db_host = "localhost"
    db_port = "5434"
    db_user = "tos"
    db_name = "tos_erp"
    
    # 从 .env 读取密码 (简单解析)
    password = "tos_dev_pw"
    with open(os.path.join(os.path.dirname(backup_dir), ".env"), "r") as f:
        for line in f:
            if line.startswith("TK_DATABASE_URL"):
                match = re.search(r"://([^:]+):([^@]+)@([^:]+):(\d+)/(.+)", line)
                if match:
                    db_user, password, db_host, db_port, db_name = match.groups()
                    break

    env = os.environ.copy()
    env["PGPASSWORD"] = password

    # 4. 执行 drop schema
    print("🚀 正在清理现有表结构...")
    psql_cmd = shutil.which("psql") or "psql"
    drop_cmd = [psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-c", "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"]
    subprocess.run(drop_cmd, env=env)
    
    # 5. 执行恢复
    print(f"🚀 正在导入 SQL 文件...")
    restore_cmd = [psql_cmd, "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name, "-f", clean_path]
    res = subprocess.run(restore_cmd, env=env, capture_output=True, text=True)
    
    if res.returncode == 0 or "already exists" in res.stderr:
        print("🎉 数据库恢复成功！请刷新前端，用之前的账号密码登录看看数据有没有回来。")
    else:
        print("❌ 恢复失败，错误信息如下：")
        print(res.stderr)
        
    os.remove(clean_path)

if __name__ == "__main__":
    test_restore()
