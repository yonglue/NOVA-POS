from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
import os
import shutil
import tempfile
from datetime import datetime
from sqlmodel import Session

from app.services.backup import perform_backup, BACKUP_DIR, get_backup_state
from app.services.db_restore import start_restore_async, get_restore_state
from app.i18n import t
from app.deps import Actor, get_current_actor, RequirePermission
from app.database import get_session
from app.services.audit import audit_detail, log_action

router = APIRouter(tags=["备份"])

MAX_RESTORE_UPLOAD_BYTES = 500 * 1024 * 1024
_RESTORE_READ_CHUNK = 1024 * 1024


def _safe_file_label(name: str | None) -> str:
    """写入审计/状态前去掉控制字符并限制长度，避免日志伪造。"""
    cleaned = "".join(ch for ch in str(name or "") if ch.isprintable()).strip()
    cleaned = " ".join(cleaned.split())
    return cleaned[:120] or "archivo"


@router.post("/api/backup/trigger", dependencies=[Depends(RequirePermission("db:maintenance"))])
def trigger_manual_backup(
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    success = perform_backup()
    if success:
        log_action(
            session=session, username=actor.username, role=actor.role,
            action="BACKUP_CREATE", details=audit_detail('Ejecutó un respaldo manual completo (base + imágenes)'),
        )
        session.commit()
        return {"status": "success", "message": "Backup manual exitoso"}
    raise HTTPException(status_code=500, detail=t("BACKUP_CREATE_FAILED"))


@router.get("/api/backup/list", dependencies=[Depends(RequirePermission("db:maintenance"))])
def list_backups():
    if not os.path.exists(BACKUP_DIR):
        return []
    files = []
    for f in os.listdir(BACKUP_DIR):
        # 明文 .sql 备份不再作为候选（含 password_hash / 客户 PII）。
        if not f.startswith("backup_") or not f.lower().endswith((".zip", ".zip.enc")):
            continue
        filepath = os.path.join(BACKUP_DIR, f)
        if not os.path.isfile(filepath):
            continue
        stat = os.stat(filepath)
        files.append({
            "filename": f,
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            "kind": "full",
        })
    return sorted(files, key=lambda x: x["created_at"], reverse=True)


@router.get("/api/backup/status", dependencies=[Depends(RequirePermission("db:maintenance"))])
def backup_status():
    """自动备份与恢复的实时状态，供前端展示和轮询。"""
    return {"backup": get_backup_state(), "restore": get_restore_state()}


@router.get("/api/backup/download/{filename}", dependencies=[Depends(RequirePermission("db:maintenance"))])
def download_backup(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail=t("BACKUP_INVALID_FILENAME"))
    # 只允许下载加密/全量归档；明文 .sql（含 pre_restore 快照、遗留 dump）
    # 即使仍在磁盘上也不通过下载接口暴露。
    if not filename.lower().startswith("backup_") or not filename.lower().endswith(
        (".zip", ".zip.enc")
    ):
        raise HTTPException(status_code=400, detail=t("BACKUP_INVALID_FILENAME"))
    filepath = os.path.join(BACKUP_DIR, filename)
    if not os.path.isfile(filepath):
        raise HTTPException(status_code=404, detail=t("BACKUP_NOT_FOUND"))
    return FileResponse(filepath, media_type="application/octet-stream", filename=filename)


@router.post("/api/backup/upload-restore", dependencies=[Depends(RequirePermission("db:maintenance"))])
async def upload_restore_backup(
    file: UploadFile = File(...),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    name = (file.filename or "").lower()
    if not name.endswith(('.sql', '.zip', '.enc')):
        raise HTTPException(status_code=400, detail=t("BACKUP_ONLY_SQL"))

    suffix = ".enc" if name.endswith(".enc") else (".zip" if name.endswith(".zip") else ".sql")
    fd, temp_filepath = tempfile.mkstemp(prefix="restore_upload_", suffix=suffix)
    os.close(fd)
    try:
        total = 0
        with open(temp_filepath, "wb") as buffer:
            while chunk := await file.read(_RESTORE_READ_CHUNK):
                total += len(chunk)
                if total > MAX_RESTORE_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "El archivo de respaldo supera el límite de "
                            f"{MAX_RESTORE_UPLOAD_BYTES // (1024 * 1024)} MB."
                        ),
                    )
                buffer.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="El archivo de respaldo está vacío.")
    except Exception:
        try:
            os.remove(temp_filepath)
        except OSError:
            pass
        raise

    safe_name = _safe_file_label(file.filename)
    if not start_restore_async(temp_filepath, source_label=safe_name):
        try:
            os.remove(temp_filepath)
        except OSError:
            pass
        raise HTTPException(status_code=409, detail="Ya hay una restauración en curso.")

    log_action(
        session=session, username=actor.username, role=actor.role,
        action="BACKUP_RESTORE_UPLOAD",
        details=audit_detail('Inició restauración desde archivo: {safe_name}', safe_name=safe_name),
    )
    session.commit()

    return {"status": "success", "message": "El proceso de restauración se ha iniciado en segundo plano."}


@router.post("/api/backup/restore/{filename}", dependencies=[Depends(RequirePermission("db:maintenance"))])
def restore_backup(
    filename: str,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail=t("BACKUP_INVALID_FILENAME"))
    filepath = os.path.join(BACKUP_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail=t("BACKUP_NOT_FOUND"))

    if not filename.lower().endswith((".sql", ".zip", ".enc")):
        raise HTTPException(status_code=400, detail=t("BACKUP_ONLY_SQL"))
    suffix = ".enc" if filename.lower().endswith(".enc") else (".zip" if filename.lower().endswith(".zip") else ".sql")
    fd, temp_copy = tempfile.mkstemp(prefix="restore_copy_", suffix=suffix)
    os.close(fd)
    shutil.copy2(filepath, temp_copy)

    safe_name = _safe_file_label(filename)
    if not start_restore_async(temp_copy, source_label=safe_name):
        try:
            os.remove(temp_copy)
        except OSError:
            pass
        raise HTTPException(status_code=409, detail="Ya hay una restauración en curso.")

    log_action(
        session=session, username=actor.username, role=actor.role,
        action="BACKUP_RESTORE",
        details=audit_detail('Inició restauración desde respaldo: {safe_name}', safe_name=safe_name),
    )
    session.commit()

    return {"status": "success", "message": "El proceso de restauración se ha iniciado en segundo plano."}


@router.get("/api/backup/restore-status", dependencies=[Depends(RequirePermission("db:maintenance"))])
def restore_status():
    return get_restore_state()
