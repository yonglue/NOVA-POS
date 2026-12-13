"""商品导入的解析层：上传文件 → 行字典。

只负责格式识别（CSV/XLSX）、分隔符推断与表头校验，不碰数据库。
表头别名与「Código + Nombre 至少各一列」的要求与原路由实现保持一致，
错误码沿用 EXPORT_* 系列，前端提示不需要改。
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata

from fastapi import HTTPException
from openpyxl import load_workbook

from app.i18n import t

# 新版导出统一使用“Código”；同时保留旧 OEM 表头别名，避免历史 Excel/CSV 模板失效。
PART_CODE_HEADERS = (
    "Código",
    "Codigo",
    "Código Producto",
    "Codigo Producto",
    "Referencia",
    "Código Artículo",
    "Codigo Articulo",
    "SKU",
    "N° OEM",
    "OEM编号",
    "oem",
    "OEM",
    "OEM 编码",
)
PART_NAME_HEADERS = (
    "Nombre",
    "商品名称",
    "name",
    "Name",
    "Producto",
    "Descripción",
    "Descripcion",
)


def norm_key(value) -> str:
    """表头/字段归一化：去重音、大小写、空格和符号，中文保留。"""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", text)


PART_CODE_KEYS = {norm_key(h) for h in PART_CODE_HEADERS}
PART_NAME_KEYS = {norm_key(h) for h in PART_NAME_HEADERS}


def _require_headers(header_keys: set[str], *, excel: bool) -> None:
    if not (PART_CODE_KEYS & header_keys):
        raise HTTPException(
            status_code=400,
            detail=t("EXPORT_EXCEL_HEADER" if excel else "EXPORT_CSV_HEADER"),
        )
    if not (PART_NAME_KEYS & header_keys):
        raise HTTPException(status_code=400, detail=t("EXPORT_NAME_HEADER"))


def parse_parts_file(contents: bytes, filename: str) -> list[dict]:
    """把上传的 CSV/XLSX 解析成行字典；格式或表头不对直接 400。"""
    name = (filename or "").lower()
    rows: list[dict] = []
    try:
        if name.endswith(".xls") and not name.endswith(".xlsx"):
            raise HTTPException(status_code=400, detail=t("EXPORT_XLS_UNSUPPORTED"))
        if name.endswith(".xlsx"):
            workbook = load_workbook(io.BytesIO(contents), data_only=True)
            sheet = workbook.active
            headers = [
                str(cell.value).strip() if cell.value else "" for cell in sheet[1]
            ]
            _require_headers({norm_key(h) for h in headers}, excel=True)
            for row in sheet.iter_rows(min_row=2, values_only=True):
                if not any(row):
                    continue
                rows.append(dict(zip(headers, row)))
            return rows

        decoded = contents.decode("utf-8-sig", errors="ignore")
        sample = decoded[:2048]
        comma_count = sample.count(",")
        semicolon_count = sample.count(";")
        tab_count = sample.count("\t")
        if tab_count > max(comma_count, semicolon_count):
            delimiter = "\t"
        elif semicolon_count > comma_count:
            delimiter = ";"
        else:
            delimiter = ","
        reader = csv.DictReader(io.StringIO(decoded), delimiter=delimiter)
        fieldnames = [f.strip() for f in reader.fieldnames] if reader.fieldnames else []
        _require_headers({norm_key(h) for h in fieldnames}, excel=False)
        for row in reader:
            if any(row.values()):
                rows.append(row)
        return rows
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=t("EXPORT_PARSE_FAILED", error=str(exc))
        )
