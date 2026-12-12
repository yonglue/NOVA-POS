"""商品批量标签：名单解析接口（Excel/CSV），只读不写库。"""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.deps import Actor, RequirePermission
from app.services.part_label_list import LABEL_LIST_MAX_BYTES, parse_label_rows


router = APIRouter(tags=["配件"])


@router.post("/api/parts/labels/parse")
async def parse_label_list(
    file: UploadFile = File(...),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """读取标签名单（Excel/CSV），只解析，不写库；返回 OEM/数量/可选品牌。"""
    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    if len(contents) > LABEL_LIST_MAX_BYTES:
        raise HTTPException(status_code=400, detail="El archivo supera el límite de 2 MB.")
    rows, errors = parse_label_rows(contents, file.filename or "")
    return {"rows": rows, "errors": errors, "count": len(rows)}
