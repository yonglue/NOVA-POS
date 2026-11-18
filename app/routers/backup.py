from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
import os
import shutil
import tempfile
from datetime import datetime

from app.services.backup import perform_backup, BACKUP_DIR, get_backup_state
from app.services.db_restore import start_restore_async, get_restore_state, is_restore_running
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
        if not f.startswith("backup_") or not f.lower().endswith((".sql", ".zip")):
            continue
        filepath = os.path.join(BACKUP_DIR, f)
        if not os.path.isfile(filepath):
            continue
        stat = os.stat(filepath)
        files.append({
            "filename": f,
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "kind": "full" if f.lower().endswith(".zip") else "database",
        })
    return sorted(files, key=lambda x: x["created_at"], reverse=True)


@router.get("/api/backup/status", dependencies=[Depends(require_admin)])
def backup_status():
    """自动备份与恢复的实时状态，供前端展示和轮询。"""
    return {"backup": get_backup_state(), "restore": get_restore_state()}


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
    name = (file.filename or "").lower()
    if not name.endswith(('.sql', '.zip')):
        raise HTTPException(status_code=400, detail=t("BACKUP_ONLY_SQL"))

    suffix = ".zip" if name.endswith(".zip") else ".sql"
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

    if not filename.lower().endswith((".sql", ".zip")):
        raise HTTPException(status_code=400, detail=t("BACKUP_ONLY_SQL"))
    suffix = ".zip" if filename.lower().endswith(".zip") else ".sql"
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
