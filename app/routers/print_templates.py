"""打印格式模板（除税控发票外）：单据 × 纸张 × 渲染器的版式配置 API。

- 读取：任意已登录账号（收银端打印小票时需要拉取生效模板）
- 写入：settings:manage（与系统设置同权）
- 变更写审计日志：PRINT_TEMPLATE_SAVE / _ACTIVATE / _RESET / _DELETE_DRAFT
"""

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor
from app.i18n import t
from app.services import print_templates as svc
from app.services.print_template_presets import template_presets
from app.services.print_samples import build_sample_pdf
from app.services.audit import audit_detail, log_action

router = APIRouter(prefix="/api/print-templates", tags=["打印格式模板"])


class TemplateSavePayload(BaseModel):
    body: dict[str, Any]
    name: str = ""
    note: str = ""
    activate: bool = False


class TemplateActivatePayload(BaseModel):
    version: int


class TemplateSamplePayload(BaseModel):
    body: Optional[dict[str, Any]] = None


def _raise_not_found(exc: LookupError):
    raise HTTPException(status_code=404, detail=str(exc))


def _raise_validation(exc: svc.TemplateValidationError):
    raise HTTPException(
        status_code=400,
        detail={"code": exc.code, "message": exc.message},
    )


@router.get("/meta")
def get_meta(actor: Actor = Depends(get_current_actor)):
    """编辑器目录：单据、纸张、渲染器、区块与选项定义、标签尺寸限制。"""
    return svc.get_meta()


@router.get("/package")
def export_template_package(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """整店模板包：导出全部已保存的自定义打印格式（生效版本 + 最新草稿）。"""
    return svc.export_template_package(session)


@router.post("/package/preview")
def preview_template_package(
    payload: dict[str, Any],
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """整店模板包：仅校验并返回导入摘要（新增 / 覆盖 / 无变化），不写数据库。"""
    try:
        return svc.preview_template_package(session, payload)
    except svc.TemplateValidationError as exc:
        _raise_validation(exc)


@router.post("/package")
def import_template_package(
    payload: dict[str, Any],
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """整店模板包：一键导入全部自定义打印格式；全部通过校验后才写入并发布 active 项。"""
    try:
        result = svc.import_template_package(session, payload, username=actor.username)
    except svc.TemplateNotFoundError as exc:
        session.rollback()
        _raise_not_found(exc)
    except svc.TemplateValidationError as exc:
        session.rollback()
        _raise_validation(exc)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="PRINT_TEMPLATE_PACKAGE_IMPORT",
        details=(
            audit_detail(
                'Importar paquete de formatos de impresión: {imported} importadas, {skipped} sin cambios',
                imported=result['imported'],
                skipped=result['skipped'],
            )
        ),
        after={
            "total": result["total"],
            "imported": result["imported"],
            "created": result["created"],
            "updated": result["updated"],
            "skipped": result["skipped"],
            "active": result["active"],
            "draft": result["draft"],
        },
    )
    session.commit()
    return result


@router.get("/presets/{doc_type}/{paper}/{renderer}")
def get_presets(
    doc_type: str,
    paper: str,
    renderer: str,
    actor: Actor = Depends(get_current_actor),
):
    """该组合的内置预设库（经典 / 紧凑 / 极简 / 详细），应用后进入草稿再保存。"""
    try:
        return {"items": template_presets(doc_type, paper, renderer)}
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)


@router.get("")
def list_templates(
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """全部组合的状态摘要（默认 / 自定义版本 / 是否有草稿）。"""
    return {"items": svc.list_combos(session)}


@router.get("/{doc_type}/{paper}/{renderer}/versions")
def list_versions(
    doc_type: str,
    paper: str,
    renderer: str,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    try:
        return {"items": svc.list_versions(session, doc_type, paper, renderer)}
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)


@router.get("/{doc_type}/{paper}/{renderer}")
def get_template(
    doc_type: str,
    paper: str,
    renderer: str,
    version: Optional[int] = Query(None, ge=1),
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """取某组合当前生效模板（无自定义 → 内置默认），或 ?version=N 取指定历史版本。"""
    try:
        if version is not None:
            row = svc.get_version_detail(session, doc_type, paper, renderer, version)
            return {
                "doc_type": doc_type,
                "paper": paper,
                "renderer": renderer,
                "source": "custom",
                "version": row["version"],
                "name": row["name"],
                "updated_at": row["updated_at"],
                "updated_by": row["updated_by"],
                "status": row["status"],
                "body": row["body"],
                "default_body": svc.default_body(doc_type, paper, renderer),
            }
        resolved = svc.resolve_template(session, doc_type, paper, renderer)
        return {
            "doc_type": doc_type,
            "paper": paper,
            "renderer": renderer,
            **resolved,
            "default_body": svc.default_body(doc_type, paper, renderer),
        }
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)


@router.put("/{doc_type}/{paper}/{renderer}")
def save_template(
    doc_type: str,
    paper: str,
    renderer: str,
    payload: TemplateSavePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """校验并存为新版本；activate=true 直接发布（同 key 原生效版本归档）。"""
    try:
        row = svc.save_template(
            session,
            doc_type,
            paper,
            renderer,
            payload.body,
            name=payload.name,
            note=payload.note,
            activate=payload.activate,
            username=actor.username,
        )
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)
    except svc.TemplateValidationError as exc:
        _raise_validation(exc)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="PRINT_TEMPLATE_SAVE",
        details=audit_detail(
            'Plantilla de impresión {doc_type}/{paper}/{renderer} v{version} ({status})',
            doc_type=doc_type,
            paper=paper,
            renderer=renderer,
            version=row.version,
            status=row.status,
        ),
        after={"doc_type": doc_type, "paper": paper, "renderer": renderer, "version": row.version, "status": row.status},
    )
    session.commit()
    session.refresh(row)
    return _row_response(row, renderer)


@router.post("/{doc_type}/{paper}/{renderer}/activate")
def activate_template(
    doc_type: str,
    paper: str,
    renderer: str,
    payload: TemplateActivatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """发布 / 回滚到指定版本。"""
    try:
        row = svc.activate_version(
            session, doc_type, paper, renderer, payload.version, username=actor.username
        )
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="PRINT_TEMPLATE_ACTIVATE",
        details=audit_detail(
            'Activar plantilla de impresión {doc_type}/{paper}/{renderer} v{version}',
            doc_type=doc_type,
            paper=paper,
            renderer=renderer,
            version=row.version,
        ),
        after={"doc_type": doc_type, "paper": paper, "renderer": renderer, "version": row.version},
    )
    session.commit()
    session.refresh(row)
    return _row_response(row, renderer)


@router.post("/{doc_type}/{paper}/{renderer}/reset")
def reset_template(
    doc_type: str,
    paper: str,
    renderer: str,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """恢复内置默认（停用当前生效的自定义版本，历史保留）。"""
    try:
        deactivated = svc.reset_template(
            session, doc_type, paper, renderer, username=actor.username
        )
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="PRINT_TEMPLATE_RESET",
        details=audit_detail(
            'Restablecer plantilla de impresión {doc_type}/{paper}/{renderer} (default)',
            doc_type=doc_type,
            paper=paper,
            renderer=renderer,
        ),
        after={"doc_type": doc_type, "paper": paper, "renderer": renderer, "source": "builtin"},
    )
    session.commit()
    resolved = svc.resolve_template(session, doc_type, paper, renderer)
    return {
        "doc_type": doc_type,
        "paper": paper,
        "renderer": renderer,
        "deactivated": deactivated,
        **resolved,
        "default_body": svc.default_body(doc_type, paper, renderer),
    }


@router.delete("/{doc_type}/{paper}/{renderer}/draft")
def delete_draft_template(
    doc_type: str,
    paper: str,
    renderer: str,
    version: Optional[int] = Query(None, ge=1),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """删除草稿版本（不传 version 时删除该组合全部草稿；不影响已发布/历史版本）。"""
    try:
        deleted_versions = svc.delete_drafts(
            session, doc_type, paper, renderer, version=version
        )
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)

    if deleted_versions:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="PRINT_TEMPLATE_DELETE_DRAFT",
            details=(
                audit_detail(
                    'Eliminar borrador de plantilla de impresión {doc_type}/{paper}/{renderer} v{join}',
                    doc_type=doc_type,
                    paper=paper,
                    renderer=renderer,
                    join=','.join(str(v) for v in deleted_versions),
                )
            ),
            after={
                "doc_type": doc_type,
                "paper": paper,
                "renderer": renderer,
                "deleted_versions": deleted_versions,
            },
        )
    session.commit()
    resolved = svc.resolve_template(session, doc_type, paper, renderer)
    return {
        "doc_type": doc_type,
        "paper": paper,
        "renderer": renderer,
        "deleted_versions": deleted_versions,
        "deleted": len(deleted_versions),
        **resolved,
        "default_body": svc.default_body(doc_type, paper, renderer),
    }


def _row_response(row, renderer: str | None = None) -> dict[str, Any]:
    return {
        "id": row.id,
        "doc_type": row.doc_type,
        "paper": row.paper,
        "renderer": renderer or row.renderer,
        "version": row.version,
        "status": row.status,
        "name": row.name,
        "note": row.note,
        "updated_by": row.updated_by,
        "created_at": row.created_at.strftime("%Y-%m-%d %H:%M:%S") if row.created_at else None,
        "updated_at": row.updated_at.strftime("%Y-%m-%d %H:%M:%S") if row.updated_at else None,
    }

@router.post("/sample/{doc_type}/{paper}/{renderer}")
def sample_template(
    doc_type: str,
    paper: str,
    renderer: str,
    payload: TemplateSamplePayload,
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    """用未保存的草稿 body 试打 PDF 样张（假数据，不落账不占号）。"""
    try:
        pdf = build_sample_pdf(doc_type, paper, renderer, payload.body)
    except svc.TemplateNotFoundError as exc:
        _raise_not_found(exc)
    except svc.TemplateValidationError as exc:
        _raise_validation(exc)
    except KeyError:
        raise HTTPException(status_code=404, detail=t("PT_SAMPLE_UNSUPPORTED"))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="muestra-{doc_type}-{paper}.pdf"'},
    )
