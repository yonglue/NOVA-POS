from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
import os
import shutil
import tempfile
from datetime import datetime

from app.services.backup import perform_backup, BACKUP_DIR
from app.services.db_restore import start_restore_async, get_restore_state
from app.i18n import t
from app.deps import require_admin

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
        if f.lower().endswith(('.sql', '.db', '.dump', '.zip')):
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

    suffix = ".sql" if file.filename.endswith(".sql") else ".dump"
    fd, temp_filepath = tempfile.mkstemp(prefix="restore_upload_", suffix=suffix)
    os.close(fd)
    try:
        with open(temp_filepath, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception:
        try:
            os.remove(temp_filepath)
        except OSError:
            pass
        raise

    if not start_restore_async(temp_filepath, source_label=file.filename):
        try:
            os.remove(temp_filepath)
        except OSError:
            pass
        raise HTTPException(status_code=409, detail="Ya hay una restauración en curso.")

    return {"status": "success", "message": "El proceso de restauración se ha iniciado en segundo plano."}


@router.post("/api/backup/restore/{filename}", dependencies=[Depends(require_admin)])
def restore_backup(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail=t("BACKUP_INVALID_FILENAME"))
    filepath = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail=t("BACKUP_NOT_FOUND"))

    suffix = ".sql" if filename.endswith(".sql") else ".dump"
    fd, temp_copy = tempfile.mkstemp(prefix="restore_copy_", suffix=suffix)
    os.close(fd)
    shutil.copy2(filepath, temp_copy)

    if not start_restore_async(temp_copy, source_label=filename):
        try:
            os.remove(temp_copy)
        except OSError:
            pass
        raise HTTPException(status_code=409, detail="Ya hay una restauración en curso.")

    return {"status": "success", "message": "El proceso de restauración se ha iniciado en segundo plano."}


@router.get("/api/backup/restore-status", dependencies=[Depends(require_admin)])
def restore_status():
    return get_restore_state()
