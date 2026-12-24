"""商品导入解析层：分隔符、表头别名与格式校验。"""

import io

import pytest
from fastapi import HTTPException
from openpyxl import Workbook

from app.services.parts_import import parse_parts_file


def _xlsx(rows):
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_csv_semicolon_and_alias_headers():
    contents = "Código;商品名称;Marca\nABC-1;Producto;GENERAL\n".encode("utf-8")

    rows = parse_parts_file(contents, "parts.csv")

    assert len(rows) == 1
    assert rows[0]["Código"] == "ABC-1"
    assert rows[0]["商品名称"] == "Producto"


def test_csv_comma_and_new_headers():
    contents = "Código,Nombre\nXYZ,Correa\n".encode("utf-8")

    rows = parse_parts_file(contents, "parts.csv")

    assert [row["Código"] for row in rows] == ["XYZ"]


def test_xlsx_is_read_from_first_sheet():
    contents = _xlsx([["Código", "Nombre"], ["A-1", "Producto"], [None, None] if False else ["A-2", "Cable"]])

    rows = parse_parts_file(contents, "parts.xlsx")

    assert [row["Código"] for row in rows] == ["A-1", "A-2"]


def test_missing_name_header_is_rejected():
    contents = "Código\nA-1\n".encode("utf-8")

    with pytest.raises(HTTPException) as exc:
        parse_parts_file(contents, "parts.csv")

    assert exc.value.status_code == 400


def test_legacy_xls_is_rejected():
    with pytest.raises(HTTPException) as exc:
        parse_parts_file(b"binary", "parts.xls")

    assert exc.value.status_code == 400


def test_empty_csv_returns_no_rows():
    contents = "Código,Nombre\n".encode("utf-8")

    assert parse_parts_file(contents, "parts.csv") == []
