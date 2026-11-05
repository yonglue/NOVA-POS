from fastapi import APIRouter, Depends, HTTPException
from app.i18n import t
from fastapi.responses import FileResponse
import os
import shutil
from datetime import datetime
from app.services.backup import perform_backup, BACKUP_DIR
from app.deps import require_admin
from app.database import engine
from app.config import DATABASE_URL

router = APIRouter(tags=["备份"])

@router.post("/api/backup/trigger", dependencies=[Depends(require_admin)])
def trigger_manual_backup():
    """手动触发一次备份"""
    success = perform_backup()
    if success:
        return {"status": "success", "message": "手动备份成功"}
    raise HTTPException(status_code=500, detail=t("BACKUP_FAILED"))

@router.get("/api/backup/list", dependencies=[Depends(require_admin)])
def list_backups():
    """获取所有备份文件列表"""
    if not os.path.exists(BACKUP_DIR):
        return []
    
    files = []
    try:
        for f in os.listdir(BACKUP_DIR):
            if f.endswith('.db'):
                filepath = os.path.join(BACKUP_DIR, f)
                if os.path.isfile(filepath):
                    stat = os.stat(filepath)
                    files.append({
                        "filename": f,
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                    })
    except Exception as e:
        print(f"❌ 读取备份列表异常: {e}")
        raise HTTPException(status_code=500, detail=t("BACKUP_LIST_FAILED", error=str(e)))
        
    return sorted(files, key=lambda x: x['created_at'], reverse=True)

@router.get("/api/backup/download/{filename}", dependencies=[Depends(require_admin)])
def download_backup(filename: str):
    """下载指定的备份文件"""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail=t("BACKUP_BAD_FILENAME"))
        
    filepath = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(filepath) or not filename.endswith('.db'):
        raise HTTPException(status_code=404, detail=t("BACKUP_NOT_FOUND"))
        
    return FileResponse(filepath, media_type="application/x-sqlite3", filename=filename)

@router.post("/api/backup/restore/{filename}", dependencies=[Depends(require_admin)])
def restore_backup(filename: str):
    """恢复指定的备份文件"""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Nombre de archivo inválido")
        
    filepath = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(filepath) or not filename.endswith('.db'):
        raise HTTPException(status_code=404, detail="Respaldo no encontrado")
        
    if not DATABASE_URL.startswith("sqlite"):
        raise HTTPException(status_code=400, detail="Restauración solo soportada para SQLite")
    
    # 动态获取当前数据库文件路径
    db_path = engine.url.database
    if not db_path:
        raise HTTPException(status_code=500, detail="No se pudo determinar la ruta de la base de datos")
        
    try:
        # 1. 断开所有连接池，防止 database is locked
        engine.dispose()
        
        # 2. 临时备份当前数据
        if os.path.exists(db_path):
            shutil.copy2(db_path, db_path + ".pre_restore")
            
        # 3. 覆盖
        shutil.copy2(filepath, db_path)
        
        # 4. 成功后清理临时文件
        if os.path.exists(db_path + ".pre_restore"):
            os.remove(db_path + ".pre_restore")
            
        return {"status": "success", "message": "Base de datos restaurada. Por favor recargue la página."}
    except Exception as e:
        # 发生错误时回滚
        if os.path.exists(db_path + ".pre_restore"):
            try:
                shutil.copy2(db_path + ".pre_restore", db_path)
                os.remove(db_path + ".pre_restore")
            except:
                pass
        raise HTTPException(status_code=500, detail=f"Error al restaurar: {str(e)}")
