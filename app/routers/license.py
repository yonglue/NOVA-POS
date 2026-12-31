"""License 状态、机器码与原地激活接口。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor, has_permission
from app.license import LicenseError
from app.services import entitlements, license_state
from app.services.audit import audit_detail, log_action

router = APIRouter(tags=["license"])


class LicenseDocument(BaseModel):
    payload: dict
    signature: str = Field(min_length=1)


@router.get("/api/license/status")
def license_status():
    data = license_state.status()
    data["trial"] = data.get("edition") == "trial"
    ent = entitlements.status_fields()
    data["features"] = ent["features"]
    data["limits"] = ent["limits"]
    return data


@router.get("/api/license/machine_id")
def get_machine_id_api(actor: Actor = Depends(get_current_actor)):
    from app.license.fingerprint import compute_machine_id
    machine_id, sources = compute_machine_id()
    # 激活弹窗只对 users:manage 开放；普通已登录用户不需要看到指纹来源细节。
    visible_sources = sources if has_permission(actor, "users:manage") else []
    return {"machine_id": machine_id, "sources": visible_sources}


@router.post("/api/license/activate")
def activate_license(
    document: LicenseDocument,
    actor: Actor = Depends(RequirePermission("users:manage")),
    session: Session = Depends(get_session),
):
    try:
        result = license_state.activate_document(document.model_dump())
    except LicenseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    edition = result.get("edition") or "unknown"
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="LICENSE_ACTIVATE",
        details=audit_detail('Licencia activada: edición={edition}', edition=edition),
    )
    session.commit()
    result["trial"] = edition == "trial"
    return result
