"""License 状态、机器码与原地激活接口。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.deps import Actor, RequirePermission
from app.license import LicenseError
from app.services import license_state

router = APIRouter(tags=["license"])


class LicenseDocument(BaseModel):
    payload: dict
    signature: str = Field(min_length=1)


@router.get("/api/license/status")
def license_status():
    data = license_state.status()
    data["trial"] = data.get("edition") == "trial"
    return data


@router.get("/api/license/machine_id")
def get_machine_id_api():
    from app.license.fingerprint import compute_machine_id
    machine_id, sources = compute_machine_id()
    return {"machine_id": machine_id, "sources": sources}


@router.post("/api/license/activate")
def activate_license(
    document: LicenseDocument,
    _actor: Actor = Depends(RequirePermission("users:manage")),
):
    try:
        result = license_state.activate_document(document.model_dump())
    except LicenseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    result["trial"] = result.get("edition") == "trial"
    return result
