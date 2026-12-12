"""标签名单解析（Excel/CSV）：只读文件，不写库。

支持 .xlsx/.xlsm 与 CSV（自动判逗号/分号），表头可选：
识别到 OEM/数量/品牌列就按列取值，否则按「编码, 数量, 品牌」的位置约定。
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata

from fastapi import HTTPException
from openpyxl import load_workbook

LABEL_LIST_MAX_BYTES = 2 * 1024 * 1024
LABEL_LIST_MAX_ROWS = 2000
_LABEL_CODE_HEADERS = {
    "oem", "code", "codigo", "codigoproducto", "codigoparte", "codigointerno",
    "internalcode", "sku", "part", "producto", "productcode", "referencia",
}
_LABEL_QTY_HEADERS = {
    "qty", "quantity", "cantidad", "cant", "unidades", "piezas", "cantidadaimprimir",
}
_LABEL_BRAND_HEADERS = {"brand", "marca", "fabricante"}


def _label_norm(value) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _label_cell_text(value) -> str:
    return str(value if value is not None else "").strip()


def parse_label_rows(contents: bytes, filename: str) -> tuple[list[dict], list[dict]]:
    """把上传的名单解析成 [{code, quantity, brand, line}]，非法行进 errors。"""
    suffix = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if suffix in {"xlsx", "xlsm"}:
        try:
            workbook = load_workbook(io.BytesIO(contents), read_only=True, data_only=True)
            sheet = workbook.active
            raw_rows = [list(row) for row in sheet.iter_rows(values_only=True)]
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"No se pudo leer el Excel: {exc}")
    elif suffix == "xls":
        raise HTTPException(
            status_code=400,
            detail="El formato .xls antiguo no es compatible; guarde el archivo como .xlsx o CSV.",
        )
    else:
        try:
            text = contents.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = contents.decode("latin-1")
        sample = text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        try:
            raw_rows = [list(row) for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"No se pudo leer el CSV: {exc}")

    raw_rows = [
        row for row in raw_rows
        if any(_label_cell_text(cell) for cell in row)
    ]
    if not raw_rows:
        raise HTTPException(status_code=400, detail="El archivo no contiene filas de datos.")
    if len(raw_rows) > LABEL_LIST_MAX_ROWS + 1:
        raise HTTPException(
            status_code=400,
            detail=f"El archivo supera el límite de {LABEL_LIST_MAX_ROWS} filas.",
        )

    header = [_label_norm(cell) for cell in raw_rows[0]]
    code_idx = next((i for i, cell in enumerate(header) if cell in _LABEL_CODE_HEADERS), None)
    qty_idx = next((i for i, cell in enumerate(header) if cell in _LABEL_QTY_HEADERS), None)
    brand_idx = next((i for i, cell in enumerate(header) if cell in _LABEL_BRAND_HEADERS), None)
    has_header = code_idx is not None
    if not has_header:
        code_idx, qty_idx, brand_idx = 0, 1, 2
    start = 1 if has_header else 0

    rows: list[dict] = []
    errors: list[dict] = []
    for line_no, row in enumerate(raw_rows[start:], start=start + 1):
        def cell(index):
            return row[index] if index is not None and index < len(row) else None

        code = _label_cell_text(cell(code_idx))
        if not code:
            continue
        brand = _label_cell_text(cell(brand_idx))
        quantity = 1
        raw_qty = _label_cell_text(cell(qty_idx))
        if raw_qty:
            try:
                parsed_qty = int(float(raw_qty.replace(",", ".")))
            except ValueError:
                errors.append({"line": line_no, "message": f"Cantidad inválida: {raw_qty}"})
                continue
            if parsed_qty <= 0:
                errors.append({"line": line_no, "message": f"Cantidad inválida: {raw_qty}"})
                continue
            quantity = min(parsed_qty, 99)
        rows.append({
            "code": code,
            "quantity": quantity,
            "brand": brand or None,
            "line": line_no,
        })

    if not rows and not errors:
        raise HTTPException(status_code=400, detail="El archivo no contiene filas válidas.")
    return rows, errors
