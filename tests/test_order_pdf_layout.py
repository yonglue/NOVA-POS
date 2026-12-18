"""Detal/Mayor A4：25 行/页、Item 序号列、左右并排 PAGOS 与页脚安全区。"""
import json
import types

import fitz

from app.services.doc_pdf import build_order_pdf

MM = 72 / 25.4


def _settings():
    return types.SimpleNamespace(
        company_name="VALERY C.A.",
        rif="J-12345678-9",
        address="Valera, Trujillo",
        phone="+58 271-0000000",
        email="a@b.com",
        issuer_phone="+58 414-0000000",
    )


def _client():
    return types.SimpleNamespace(
        client_code="C001",
        name="Cliente Prueba",
        rif_or_cedula="V-12345678",
        address="Av. Bolivar, Valera",
        phone="+58 414-1234567",
    )


def _order(item_count, *, discount=0.0, igtf=0.0, splits=None):
    base = 10.0 * item_count
    return types.SimpleNamespace(
        order_no="000532",
        client_name="Cliente Prueba",
        bcv_rate=36.5,
        total_usd=base + igtf,
        total_bs=(base + igtf) * 36.5,
        base_amount_usd=base,
        tax_amount_usd=0.0,
        igtf_amount_usd=igtf,
        gross_amount_usd=base,
        discount_amount_usd=discount,
        client_discount_percent=10.0,
        payment_splits=json.dumps(splits or {"cashUsd": base}),
        payment_reference="REF-123",
        change_usd=0.0,
        created_at=None,
    )


def _items(n, name="Producto de prueba"):
    return [
        types.SimpleNamespace(
            product_code=f"P{i:03d}",
            name=name,
            unit="UND",
            quantity=1,
            base_qty=1,
            base_price=10.0,
            unit_price=10.0,
            unit_price_usd=10.0,
            line_total=10.0,
            line_total_usd=10.0,
        )
        for i in range(1, n + 1)
    ]


def _render(tmp_path, item_count, *, discount=0.0, igtf=0.0, splits=None):
    path = tmp_path / f"order_{item_count}_{discount}_{igtf}.pdf"
    build_order_pdf(
        pdf_path=str(path),
        order=_order(item_count, discount=discount, igtf=igtf, splits=splits),
        items=_items(item_count),
        client_obj=_client(),
        settings=_settings(),
        vendor_name="Elias",
        lang="zh",
    )
    return fitz.open(path)


def test_order_a4_25_rows_per_page_without_blank_pages(tmp_path):
    doc = _render(tmp_path, 50)
    assert len(doc) == 2
    assert [p.get_text().count("Producto de prueba") for p in doc] == [25, 25]

    doc_25 = _render(tmp_path, 25)
    assert len(doc_25) == 1
    assert doc_25[0].get_text().count("Producto de prueba") == 25


def test_order_a4_discount_igtf_multi_payments_keep_25_rows_on_one_page(tmp_path):
    doc = _render(
        tmp_path,
        25,
        discount=18.0,
        igtf=10.0,
        splits={
            "cashUsd": 50,
            "cashBs": 50,
            "cardPos": 30,
            "pagoMovil": 20,
            "biopago": 10,
        },
    )
    # 9 行合计 + 付款方式 + 参考号左右并排：25 个商品仍应完整放下，且没有空白尾页。
    assert len(doc) == 1
    assert doc[0].get_text().count("Producto de prueba") == 25


def test_order_a4_many_payments_still_fit_25_rows_on_one_page(tmp_path):
    doc = _render(
        tmp_path,
        25,
        discount=18.0,
        igtf=10.0,
        splits={
            "cashUsd": 20,
            "cashBs": 20,
            "cardPos": 20,
            "pagoMovil": 20,
            "biopago": 10,
            "transferBs": 10,
            "zelle": 10,
            "usdt": 10,
        },
    )
    assert len(doc) == 1
    assert doc[0].get_text().count("Producto de prueba") == 25


def test_order_a4_footer_band_at_least_30mm_from_bottom(tmp_path):
    doc = _render(tmp_path, 25)
    page = doc[0]
    page_h = page.rect.height
    bands = [
        d["rect"]
        for d in page.get_drawings()
        if d.get("fill") is not None and d["rect"].width > 450 and d["rect"].height > 50
    ]
    assert bands, "TOTAL USD/BS 色带未绘制"
    lowest = max(rect.y1 for rect in bands)
    assert lowest <= page_h - 30 * MM + 1.5


def test_order_a4_has_sequential_row_numbers_left_of_code(tmp_path):
    doc = _render(tmp_path, 50)
    assert len(doc) == 2
    first = [line.strip() for line in doc[0].get_text().splitlines()]
    second = [line.strip() for line in doc[1].get_text().splitlines()]
    num_header = "序号" if "序号" in first else "Item"
    code_header = "代码" if "代码" in first else "Código"
    header_idx = first.index(num_header)
    code_idx = first.index(code_header)
    assert header_idx < code_idx
    # 表头共 6 列先连续输出，其后才是第一行数据。
    assert first[header_idx + 6] == "1"
    assert "25" in first and "26" in second and "50" in second
    assert second[second.index(num_header) + 6] == "26"


def test_order_a4_visual_hierarchy_page_border_and_real_bold(tmp_path):
    doc = _render(tmp_path, 25)
    page = doc[0]
    # 字体修复：NotoSans / NotoSans-Bold 必须是两份独立字体，粗体才会生效。
    embedded = {f[3] for f in page.get_fonts(full=True)}
    assert any("NotoSans-Bold" in f for f in embedded), embedded
    assert any(f.endswith("+NotoSans") for f in embedded), embedded

    spans = [s for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"]]
    company = [s for s in spans if "VALERY" in s["text"]]
    assert company and max(s["size"] for s in company) >= 20 and "Bold" in company[0]["font"]
    titles = {s["text"].strip(): s["size"] for s in spans}
    assert max(titles.get("公司", 0), titles.get("EMPRESA", 0)) >= 9
    assert max(titles.get("客户", 0), titles.get("CLIENTE", 0)) >= 9
    assert any("RIF" in s["text"] and "Bold" in s["font"] for s in spans)

    # 整页外框（仅描边、贯穿正文高度）
    borders = [
        d for d in page.get_drawings()
        if d.get("fill") is None and d["rect"].width > 500 and d["rect"].height > 700
    ]
    assert borders, "整页外框未绘制"
