import os
import sqlite3
import asyncio
import subprocess
from datetime import datetime
from app.database import engine

# 设定备份文件夹（存放在项目根目录的 backups 下）
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
os.makedirs(BACKUP_DIR, exist_ok=True)

def _cleanup_old_backups(ext: str):
    """清理旧备份：只保留最近 30 天的"""
    backups = [os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR) if f.endswith(ext)]
    backups.sort(key=os.path.getmtime)
    if len(backups) > 30:
        for old_file in backups[:-30]:
            os.remove(old_file)

def perform_backup():
    """执行备份的核心函数，根据方言自动选择 SQLite 原生或 pg_dump"""
    db_url = str(engine.url)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if db_url.startswith("sqlite:///"):
        db_path = db_url.replace("sqlite:///", "")
        if not os.path.isabs(db_path):
            db_path = os.path.join(BASE_DIR, db_path)

        if not os.path.exists(db_path):
            print(f"❌ 备份失败：找不到数据库文件 {db_path}")
            return False
        
        backup_filename = f"backup_{timestamp}.db"
        backup_filepath = os.path.join(BACKUP_DIR, backup_filename)
        
        try:
            source_conn = sqlite3.connect(db_path)
            target_conn = sqlite3.connect(backup_filepath)
            with target_conn:
                source_conn.backup(target_conn)
            source_conn.close()
            target_conn.close()
            _cleanup_old_backups('.db')
            print(f"✅ SQLite 备份成功: {backup_filename}")
            return True
        except Exception as e:
            print(f"❌ SQLite 备份失败: {e}")
            return False

    elif db_url.startswith("postgresql"):
        backup_filename = f"backup_{timestamp}.sql"
        backup_filepath = os.path.join(BACKUP_DIR, backup_filename)
        
        env = os.environ.copy()
        if engine.url.password:
            env["PGPASSWORD"] = engine.url.password
            
        cmd = [
            "pg_dump",
            "-h", engine.url.host or "localhost",
            "-p", str(engine.url.port or 5432),
            "-U", engine.url.username,
            "-d", engine.url.database,
            "-f", backup_filepath
        ]
        
        try:
            subprocess.run(cmd, env=env, check=True, capture_output=True)
            _cleanup_old_backups('.sql')
            print(f"✅ PostgreSQL 备份成功: {backup_filename}")
            return True
        except FileNotFoundError:
            print("❌ PG 备份失败：系统中未找到 pg_dump 命令。请在终端执行 brew install postgresql 安装。")
            return False
        except subprocess.CalledProcessError as e:
            err_msg = e.stderr.decode('utf-8') if e.stderr else str(e)
            print(f"❌ PG 备份失败: {err_msg}")
            return False
    else:
        print(f"❌ 不支持的数据库类型: {db_url}")
        return False

async def auto_backup_task():
    """后台常驻协程，每天自动备份"""
    await asyncio.sleep(10)
    perform_backup()
    
    while True:
        # 每隔 24 小时执行一次
        await asyncio.sleep(86400)
        perform_backup()