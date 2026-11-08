from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
import os
import shutil
import subprocess
from datetime import datetime
from app.services.backup import perform_backup, BACKUP_DIR
from app.i18n import t
from app.deps import require_admin
from app.config import DATABASE_URL

router = APIRouter(tags=["备份"])

@router.post("/api/backup/trigger", dependencies=[Depends(require_admin)])
def trigger_manual_backup():
    success = perform_backup()
    if success:
        return {"status": "success", "message": "Backup manual exitoso"}
    raise HTTPException(status_code=500, detail=t("BACKUP_CREATE_FAILED"))

@router.get("/api/backup/list", dependencies=[Depends(require_admin)])
def list_backups():
    if not os.path.exists(BACKUP_DIR):
        return []
    files = []
    for f in os.listdir(BACKUP_DIR):
        if f.endswith('.sql') or f.endswith('.db'):
            filepath = os.path.join(BACKUP_DIR, f)
            if os.path.isfile(filepath):
                stat = os.stat(filepath)
                files.append({
                    "filename": f,
                    "size_mb": round(stat.st_size / (1024 * 1024), 2),
                    "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                })
    return sorted(files, key=lambda x: x['created_at'], reverse=True)

@router.get("/api/backup/download/{filename}", dependencies=[Depends(require_admin)])
def download_backup(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail=t("BACKUP_INVALID_FILENAME"))
    filepath = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail=t("BACKUP_NOT_FOUND"))
    return FileResponse(filepath, media_type="application/octet-stream", filename=filename)

@router.post("/api/backup/upload-restore", dependencies=[Depends(require_admin)])
async def upload_restore_backup(file: UploadFile = File(...)):
    if not file.filename or not (file.filename.endswith('.sql') or file.filename.endswith('.dump')):
        raise HTTPException(status_code=400, detail=t("BACKUP_ONLY_SQL"))
    
    temp_filepath = f"/tmp/restore_upload_{int(datetime.now().timestamp())}.sql"
    with open(temp_filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # 🌟 核心重构：启动一个完全独立的后台进程去做恢复
    # 不阻塞当前 FastAPI，也不受当前 FastAPI 并发请求的影响
    subprocess.Popen(
        ["python", "scripts/db_restore_worker.py", temp_filepath],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True # 让它脱离当前进程组
    )
    
    return {"status": "success", "message": "El proceso de restauración se ha iniciado en segundo plano."}

@router.post("/api/backup/restore/{filename}", dependencies=[Depends(require_admin)])
def restore_backup(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail=t("BACKUP_INVALID_FILENAME"))
    filepath = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail=t("BACKUP_NOT_FOUND"))
        
    # 🌟 同样交给后台独立进程处理
    subprocess.Popen(
        ["python", "scripts/db_restore_worker.py", filepath],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True
    )
    return {"status": "success", "message": "El proceso de restauración se ha iniciado en segundo plano."}
