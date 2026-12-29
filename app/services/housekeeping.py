import os
from pathlib import Path
from datetime import datetime, timedelta
import logging

# 备份目录统一走 config.BACKUP_DIR（冻结后是 exe 同级）
from app.config import BACKUP_DIR as _CFG_BACKUP_DIR
BASE_DIR = _CFG_BACKUP_DIR.parent
BACKUP_DIR = _CFG_BACKUP_DIR

logger = logging.getLogger("housekeeping")

def cleanup_old_backups(retention_days=30):
    try:
        from app.services.backup import cleanup_legacy_backup_files
        cleanup_legacy_backup_files()
    except Exception as e:
        logger.warning(f"[HOUSEKEEPING] 旧格式备份清理失败: {e}")

    """清理过期的数据库备份文件，保留最近 30 天以及每月 1 号的备份"""
    if not BACKUP_DIR.exists():
        return

    now = datetime.now()
    cutoff_date = now - timedelta(days=retention_days)
    
    deleted_count = 0
    
    # 遍历 backups 目录下所有 .db 文件
    for file_path in BACKUP_DIR.glob("backup_*"):
        # 只处理自动备份，接受 .db / .sql / .dump / .zip
        if file_path.suffix.lower() not in (".db", ".sql", ".dump", ".zip"):
            continue
            
        try:
            # 从文件名提取时间，例如 backup_20261022_223030.db
            # 提取出 20261022
            date_str = file_path.name.split("_")[1]
            file_date = datetime.strptime(date_str, "%Y%m%d")
            
            # 1. 如果是 30 天内的，无条件保留
            if file_date > cutoff_date:
                continue
                
            # 2. 如果是每月 1 号的备份，作为月度归档永久保留
            if file_date.day == 1:
                continue
                
            # 3. 其他情况，说明是 30 天前且非 1 号的冗余备份，删除
            file_path.unlink()
            deleted_count += 1
            logger.info(f"[Housekeeping] 已清理过期备份: {file_path.name}")
            
        except Exception as e:
            # 如果文件名不符合规范或解析失败，跳过并记录警告，绝不误删
            logger.warning(f"[Housekeeping] 跳过无法解析的文件: {file_path.name} ({e})")
            
    if deleted_count > 0:
        logger.info(f"🧹 [Housekeeping] 数据库备份清理完成，共删除了 {deleted_count} 个过期文件。")
    else:
        logger.info("✨ [Housekeeping] 数据库备份检查完成，无需清理。")