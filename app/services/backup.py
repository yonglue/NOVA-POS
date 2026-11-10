import os
import asyncio
import subprocess
from datetime import datetime
from app.database import engine

# 备份目录统一走 config.BACKUP_DIR（冻结后是 exe 同级），
# 与 backup_daily.bat 的 C:\TOS-ERP\backups 保持一致。
from app.config import BACKUP_DIR as _CFG_BACKUP_DIR
BASE_DIR = str(_CFG_BACKUP_DIR.parent)
BACKUP_DIR = str(_CFG_BACKUP_DIR)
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

    if db_url.startswith("postgresql"):
        backup_filename = f"backup_{timestamp}.sql"
        backup_filepath = os.path.join(BACKUP_DIR, backup_filename)
        
        env = os.environ.copy()
        if engine.url.password:
            env["PGPASSWORD"] = engine.url.password
            
        # 🌟 智能探测 pg_dump 路径，优先使用 Homebrew 安装的 pg18，避免与本地旧版本冲突
        import shutil
        pg_dump_bin = "pg_dump"
        
        # 常见 Mac 本地开发环境的 pg18 路径
        pg18_path = "/opt/homebrew/opt/postgresql@18/bin/pg_dump"
        if os.path.exists(pg18_path):
            pg_dump_bin = pg18_path
        elif shutil.which("pg_dump"):
            pg_dump_bin = shutil.which("pg_dump")

        cmd = [
            pg_dump_bin,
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
            print("❌ Respaldo PG fallido: pg_dump no encontrado. Verifique que PostgreSQL esté instalado y pg_dump en PATH.")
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
    # 🌟 使用 to_thread 丢入线程池，防止阻塞 FastAPI 事件循环
    await asyncio.to_thread(perform_backup)
    
    while True:
        # 每隔 24 小时执行一次
        await asyncio.sleep(86400)
        await asyncio.to_thread(perform_backup)
