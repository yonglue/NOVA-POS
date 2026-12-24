"""批量标签名单：Excel/CSV 解析接口。"""

import io

from openpyxl import Workbook


def _post_csv(client, body: str, filename="labels.csv"):
    return client.post(
        "/api/parts/labels/parse",
        files={"file": (filename, body.encode("utf-8"), "text/csv")},
    )


def test_parse_label_csv_with_header(client):
    res = _post_csv(
        client,
        "Código,Cantidad,Marca\nTK-12345,3,GENERAL\nTK-67890,2\n",
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["count"] == 2
    assert data["rows"][0] == {
        "code": "TK-12345",
        "quantity": 3,
        "brand": "GENERAL",
        "line": 2,
    }
    assert data["rows"][1]["quantity"] == 2
    assert data["rows"][1]["brand"] is None


def test_parse_label_xlsx_with_header(client):
    wb = Workbook()
    ws = wb.active
    ws.append(["Código", "Unidades", "Marca"])
    ws.append(["TK-12345", 4, "GENERAL"])
    buf = io.BytesIO()
    wb.save(buf)
    res = client.post(
        "/api/parts/labels/parse",
        files={
            "file": (
                "labels.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res.status_code == 200, res.text
    rows = res.json()["rows"]
    assert len(rows) == 1
    assert rows[0]["code"] == "TK-12345"
    assert rows[0]["quantity"] == 4
    assert rows[0]["brand"] == "GENERAL"


def test_parse_label_csv_without_header_and_invalid_quantity(client):
    res = _post_csv(client, "TK-12345;5;GENERAL\nTK-67890;0\n")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["count"] == 1
    assert data["rows"][0]["quantity"] == 5
    assert data["errors"][0]["line"] == 2
    assert "Cantidad inválida" in data["errors"][0]["message"]


def test_parse_label_rejects_legacy_xls(client):
    res = client.post(
        "/api/parts/labels/parse",
        files={"file": ("labels.xls", b"not-an-xls", "application/vnd.ms-excel")},
    )
    assert res.status_code == 400
    assert ".xlsx" in res.json()["detail"]
