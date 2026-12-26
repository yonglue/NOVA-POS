"""打印格式模板 × PDF 渲染器金样测试（sales_order / quotation / control_interno）。

G1 默认模板 = 改造前输出；G2/G3 自定义模板的字段开关与分页生效。
"""

from __future__ import annotations

import copy
import json
import types

import fitz

from app.services import print_templates as svc
from app.services.control_interno_pdf import build_control_interno_pdf
from app.services.doc_pdf import _element_draw_qr, _element_qr_payload, _qr_items_summary, build_order_pdf
from app.services.quotation_pdf import build_quotation_pdf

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


def _order(item_count=30):
    base = 10.0 * item_count
    return types.SimpleNamespace(
        order_no="000532",
        client_name="Cliente Prueba",
        bcv_rate=36.5,
        total_usd=base,
        total_bs=base * 36.5,
        base_amount_usd=base,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        gross_amount_usd=base,
        discount_amount_usd=0.0,
        client_discount_percent=0.0,
        payment_splits=json.dumps({"cashUsd": base}),
        payment_reference="REF-123",
        change_usd=0.0,
        payment_status="PAID",
        status="COMPLETED",
        created_at=None,
        payment_terms_days=0,
        due_date=None,
        delivery_date=None,
        delivery_address=None,
        client_ref=None,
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


def _pages(path):
    doc = fitz.open(path)
    try:
        return [page.get_text() for page in doc]
    finally:
        doc.close()


def _layout(doc_type, paper, renderer, tweak=None):
    body = svc.default_body(doc_type, paper, renderer)
    if tweak:
        tweak(body)
    return body


def _block(body, block_type):
    return next(b for b in body["blocks"] if b["type"] == block_type)


def _render_order(path, *, item_count=30, layout=None, lang="es", paper="a4"):
    build_order_pdf(
        pdf_path=str(path),
        order=_order(item_count),
        items=_items(item_count),
        client_obj=_client(),
        settings=_settings(),
        vendor_name="Elias",
        lang=lang,
        layout=layout,
        paper=paper,
    )
    return str(path)


# ---------------------------------------------------------------------------
# G1 默认模板 = 改造前输出
# ---------------------------------------------------------------------------


def test_order_default_template_matches_legacy(tmp_path):
    legacy = _pages(_render_order(tmp_path / "legacy.pdf", item_count=30))
    templated = _pages(
        _render_order(
            tmp_path / "default.pdf",
            item_count=30,
            layout=_layout("sales_order", "a4", "pdf"),
        )
    )
    assert templated == legacy
    assert len(templated) == 2


def test_quotation_default_template_matches_legacy(tmp_path):
    items = _items(5)
    common = dict(
        quotation_no="QT-1",
        client_name="Cliente Prueba",
        client_obj=_client(),
        items=items,
        total_usd=50.0,
        total_bs=1825.0,
        lang="es",
        settings=_settings(),
        vendor_name="admin",
    )
    build_quotation_pdf(pdf_path=str(tmp_path / "q_legacy.pdf"), **common)
    build_quotation_pdf(
        pdf_path=str(tmp_path / "q_default.pdf"),
        layout=_layout("quotation", "a4", "pdf"),
        **common,
    )
    assert _pages(tmp_path / "q_default.pdf") == _pages(tmp_path / "q_legacy.pdf")


def test_control_interno_default_template_matches_legacy(tmp_path):
    order = types.SimpleNamespace(
        order_no="M-CI-1",
        client_name="COMERCIAL DIEGO LUCKY C.A.",
        client_rif="J409316932",
        bcv_rate=947.4028,
        base_amount_usd=300.0,
        tax_amount_usd=48.0,
        total_usd=348.0,
        total_bs=329696.17,
        operator="admin",
        salesperson="Luis Pérez",
    )
    items = [
        types.SimpleNamespace(
            code=f"SKU-{i:03d}",
            name=f"Producto de prueba {i:02d}",
            quantity=1,
            unit_label="Caja",
            price=100.0 + i,
            subtotal=100.0 + i,
            tax_rate=0.16,
        )
        for i in range(1, 26)
    ]
    common = dict(
        order=order,
        items=items,
        client_obj=_client(),
        vendor_name="admin",
    )
    build_control_interno_pdf(pdf_path=str(tmp_path / "ci_legacy.pdf"), **common)
    build_control_interno_pdf(
        pdf_path=str(tmp_path / "ci_default.pdf"),
        layout=_layout("control_interno", "preprint", "pdf"),
        **common,
    )
    assert _pages(tmp_path / "ci_default.pdf") == _pages(tmp_path / "ci_legacy.pdf")


# ---------------------------------------------------------------------------
# G2 / G3 自定义模板生效
# ---------------------------------------------------------------------------


def test_order_template_hides_unit_price_column(tmp_path):
    def tweak(body):
        _block(body, "items")["options"]["show_unit_price"] = False

    legacy_text = "\n".join(_pages(_render_order(tmp_path / "legacy.pdf", item_count=5)))
    assert "P. Unit." in legacy_text

    text = "\n".join(
        _pages(
            _render_order(
                tmp_path / "noprice.pdf",
                item_count=5,
                layout=_layout("sales_order", "a4", "pdf", tweak),
            )
        )
    )
    assert "P. Unit." not in text
    # 其它列与合计不受影响
    assert "Descripción" in text
    assert "TOTAL USD" in text
    assert "50.00" in text  # 总额 5 × 10


def test_order_template_rows_per_page(tmp_path):
    default = _render_order(
        tmp_path / "d.pdf", item_count=40, layout=_layout("sales_order", "a4", "pdf")
    )
    assert len(_pages(default)) == 2

    def tweak(body):
        _block(body, "items")["options"]["rows_per_page"] = 18

    custom = _render_order(
        tmp_path / "r18.pdf",
        item_count=40,
        layout=_layout("sales_order", "a4", "pdf", tweak),
    )
    pages = _pages(custom)
    assert len(pages) == 3
    assert [p.count("Producto de prueba") for p in pages] == [18, 18, 4]


def test_order_template_hides_bcv_rate_and_payment_reference(tmp_path):
    def tweak(body):
        _block(body, "totals")["options"]["show_bcv_rate"] = False
        _block(body, "payments")["options"]["show_reference"] = False

    legacy = "\n".join(_pages(_render_order(tmp_path / "legacy.pdf", item_count=3)))
    assert "BCV" in legacy
    assert "REF-123" in legacy

    text = "\n".join(
        _pages(
            _render_order(
                tmp_path / "custom.pdf",
                item_count=3,
                layout=_layout("sales_order", "a4", "pdf", tweak),
            )
        )
    )
    assert "BCV" not in text
    assert "REF-123" not in text
    assert "TOTAL USD" in text


def test_order_template_header_parties_switch(tmp_path):
    def tweak(body):
        _block(body, "header")["enabled"] = False
        _block(body, "parties")["enabled"] = False

    text = "\n".join(
        _pages(
            _render_order(
                tmp_path / "bare.pdf",
                item_count=3,
                layout=_layout("sales_order", "a4", "pdf", tweak),
            )
        )
    )
    assert "VALERY" not in text
    assert "CLIENTE" not in text
    assert "TOTAL USD" in text  # 页脚汇总仍在


def test_order_template_signatures_footer_text_page_numbers(tmp_path):
    def tweak(body):
        _block(body, "signatures")["enabled"] = True
        _block(body, "footer")["options"]["text"] = "Gracias por su compra"
        _block(body, "footer")["options"]["show_page_numbers"] = True

    pages = _pages(
        _render_order(
            tmp_path / "sig.pdf",
            item_count=30,
            layout=_layout("sales_order", "a4", "pdf", tweak),
        )
    )
    assert len(pages) == 2
    text = "\n".join(pages)
    assert "Recibido por" in text
    assert "Gracias por su compra" in pages[0]
    assert "Página 1 de 2" in pages[0]
    assert "Página 2 de 2" in pages[1]


def test_order_template_unpin_totals_to_body(tmp_path):
    def tweak(body):
        _block(body, "totals")["options"]["pin_to_footer"] = False

    pages = _pages(
        _render_order(
            tmp_path / "unpinned.pdf",
            item_count=3,
            layout=_layout("sales_order", "a4", "pdf", tweak),
        )
    )
    text = "\n".join(pages)
    assert len(pages) == 1
    assert "Subtotal USD" in text
    assert "Tasa BCV" in text


def test_quotation_template_hides_client_block(tmp_path):
    def tweak(body):
        _block(body, "parties")["options"]["show_client"] = False

    common = dict(
        quotation_no="QT-2",
        client_name="Cliente Prueba",
        client_obj=_client(),
        items=_items(3),
        total_usd=30.0,
        total_bs=1095.0,
        lang="es",
        settings=_settings(),
        vendor_name="admin",
    )
    build_quotation_pdf(
        pdf_path=str(tmp_path / "q.pdf"),
        layout=_layout("quotation", "a4", "pdf", tweak),
        **common,
    )
    text = "\n".join(_pages(tmp_path / "q.pdf"))
    assert "Cliente Prueba" not in text
    assert "CLIENTE" not in text
    assert "EMPRESA" in text
    assert "COTIZACIÓN" in text


def test_control_interno_template_rows_per_page_and_notes_switch(tmp_path):
    order = types.SimpleNamespace(
        order_no="M-CI-2",
        client_name="COMERCIAL DIEGO LUCKY C.A.",
        client_rif="J409316932",
        bcv_rate=947.4028,
        base_amount_usd=300.0,
        tax_amount_usd=48.0,
        total_usd=348.0,
        total_bs=329696.17,
        operator="admin",
        salesperson="Luis Pérez",
    )
    items = [
        types.SimpleNamespace(
            code=f"SKU-{i:03d}",
            name=f"Producto de prueba {i:02d}",
            quantity=1,
            unit_label="Caja",
            price=100.0 + i,
            subtotal=100.0 + i,
            tax_rate=0.16,
        )
        for i in range(1, 26)
    ]
    common = dict(order=order, items=items, client_obj=_client(), vendor_name="admin")

    build_control_interno_pdf(pdf_path=str(tmp_path / "ci2.pdf"), **common)
    assert len(_pages(tmp_path / "ci2.pdf")) == 2
    assert "OBSERVACIONES" in "\n".join(_pages(tmp_path / "ci2.pdf"))

    def tweak(body):
        _block(body, "items")["options"]["rows_per_page"] = 10
        _block(body, "notes")["enabled"] = False

    build_control_interno_pdf(
        pdf_path=str(tmp_path / "ci10.pdf"),
        layout=_layout("control_interno", "preprint", "pdf", tweak),
        **common,
    )
    pages = _pages(tmp_path / "ci10.pdf")
    assert len(pages) == 3
    assert [p.count("Producto de prueba") for p in pages] == [10, 10, 5]
    assert "OBSERVACIONES" not in "\n".join(pages)
    # 合计只画在最后一页
    assert "Total Bs" in pages[-1]
    assert "Total Bs" not in pages[0]


def test_validate_body_accepts_default_bodies_for_every_combo():
    """所有注册组合的内置默认模板必须能通过自己的校验器（幂等）。"""
    for doc_type, paper, renderer in svc.iterate_combos():
        body = svc.default_body(doc_type, paper, renderer)
        normalized = svc.validate_body(
            copy.deepcopy(body), doc_type=doc_type, paper=paper, renderer=renderer
        )
        assert normalized == body

def test_items_table_font_align_and_column_width_options():
    from app.services.doc_pdf import CONTENT_W, _items_table, _styles

    columns = [("Código", 0.2, "left"), ("Descripción", 0.5, "left"), ("Cant.", 0.1, "right"), ("Total", 0.2, "right")]
    rows = [["P001", "Producto de ejemplo", "2", "20.00"]]

    auto = _items_table(columns, rows, _styles())
    assert [round(w, 2) for w in auto._colWidths] == [round(CONTENT_W * r, 2) for _, r, _ in columns]

    equal = _items_table(columns, rows, _styles(), width_mode="equal")
    assert all(abs(w - CONTENT_W / 4) < 0.01 for w in equal._colWidths)

    wide = _items_table(columns, rows, _styles(), width_mode="first_wide")
    assert abs(wide._colWidths[0] - CONTENT_W * 0.42) < 0.01

    small = _items_table(columns, rows, _styles(), font_size="small")
    large = _items_table(columns, rows, _styles(), font_size="large")
    small_size = small._cellvalues[1][1].style.fontSize
    large_size = large._cellvalues[1][1].style.fontSize
    assert small_size < large_size

    centered = _items_table(columns, rows, _styles(), text_align="center")
    assert centered._cellvalues[1][3].style.alignment == 1


def test_order_paper_a5_and_letter(tmp_path):
    a5_path = _render_order(tmp_path / "order_a5.pdf", item_count=2, paper="a5")
    with fitz.open(a5_path) as doc:
        assert abs(doc[0].rect.width - 419.53) < 1.0
        assert abs(doc[0].rect.height - 595.28) < 1.0
    letter_path = _render_order(tmp_path / "order_letter.pdf", item_count=2, paper="letter")
    with fitz.open(letter_path) as doc:
        assert abs(doc[0].rect.width - 612.0) < 1.0
        assert abs(doc[0].rect.height - 792.0) < 1.0
    a4_path = _render_order(tmp_path / "order_a4.pdf", item_count=2)
    with fitz.open(a4_path) as doc:
        assert abs(doc[0].rect.width - 595.28) < 1.0


def test_order_template_new_toggles(tmp_path):
    """标题、序号列、折扣/税费、找零、备注附加文案都可独立开关。"""
    order = _order(3)
    order.tax_amount_usd = 3.0
    order.igtf_amount_usd = 1.0
    order.gross_amount_usd = 30.0
    order.discount_amount_usd = 2.0
    order.client_discount_percent = 6.67
    order.base_amount_usd = 28.0
    order.change_usd = 0.5

    base = svc.default_body("sales_order", "a4", "pdf")
    _block(base, "header")["options"]["show_title"] = False
    _block(base, "items")["options"]["show_item_no"] = False
    _block(base, "totals")["options"].update(
        {"show_discount": False, "show_tax": False, "show_bcv_rate": False}
    )
    _block(base, "payments")["options"]["show_change"] = False
    _block(base, "notes")["options"]["text"] = "Garantia de 30 dias"
    layout = svc.validate_body(base, doc_type="sales_order", paper="a4", renderer="pdf")

    path = str(tmp_path / "order_toggles.pdf")
    build_order_pdf(
        pdf_path=path,
        order=order,
        items=_items(3),
        client_obj=_client(),
        settings=_settings(),
        vendor_name="Elias",
        lang="es",
        layout=layout,
    )
    text = "\n".join(_pages(path))
    assert "FORMA LIBRE" not in text
    assert "Nro: 000532" in text
    assert "Garantia de 30 dias" in text
    assert "Descuento cliente" not in text
    assert "IVA" not in text
    assert "IGTF" not in text
    assert "Tasa BCV" not in text
    assert "Vuelto" not in text
    assert "TOTAL USD" in text


def test_purchase_order_template_options(tmp_path):
    from app.services.doc_pdf import build_purchase_order_pdf

    po = types.SimpleNamespace(
        po_no="OC-000123",
        supplier_name="Proveedor Prueba",
        supplier_invoice_no="F-001",
        status="PENDING",
        expected_date=None,
        due_date=None,
        payment_terms_days=0,
        created_at=None,
        notes=None,
        received_items_json=None,
        bcv_rate=36.5,
        total_amount_usd=210.0,
        base_amount_usd=210.0,
        iva_amount_usd=0.0,
        igtf_amount_usd=0.0,
    )
    items = _items(2)
    for item in items:
        item.code = "SKU-001"
        item.price = 10.0

    base = svc.default_body("purchase_order", "a4", "pdf")
    _block(base, "items")["options"]["show_code"] = False
    _block(base, "meta")["options"].update({"show_status": False, "show_terms": False})
    _block(base, "totals")["options"].update(
        {"show_tax": False, "dual_currency": False, "show_bcv_rate": False}
    )
    layout = svc.validate_body(base, doc_type="purchase_order", paper="a4", renderer="pdf")
    path = str(tmp_path / "po_tpl.pdf")
    build_purchase_order_pdf(
        pdf_path=path,
        po=po,
        items=items,
        settings=_settings(),
        layout=layout,
    )
    text = "\n".join(_pages(path))
    assert "Estado:" not in text
    assert "SKU / Ref" not in text
    assert "IVA USD" not in text
    assert "Total Bs" not in text
    assert "Tasa aplicada" not in text
    assert "TOTAL USD" in text


def test_quotation_template_new_toggles(tmp_path):
    base = svc.default_body("quotation", "a4", "pdf")
    _block(base, "totals")["options"].update({"show_discount": False, "show_bcv_rate": False})
    _block(base, "header")["options"]["show_title"] = False
    _block(base, "notes")["options"]["text"] = "Validez 15 dias"
    layout = svc.validate_body(base, doc_type="quotation", paper="a4", renderer="pdf")
    path = str(tmp_path / "quot_tpl.pdf")
    build_quotation_pdf(
        pdf_path=path,
        quotation_no="COT-9",
        client_name="Cliente Prueba",
        client_obj=_client(),
        items=_items(2),
        total_usd=18.0,
        total_bs=18.0 * 36.5,
        lang="es",
        settings=_settings(),
        vendor_name="Elias",
        gross_total_usd=20.0,
        discount_amount_usd=2.0,
        client_discount_percent=10.0,
        layout=layout,
    )
    text = "\n".join(_pages(path))
    assert "COTIZACIÓN" not in text
    assert "Nro: COT-9" in text
    assert "Validez 15 dias" in text
    assert "Descuento cliente" not in text
    assert "Tasa BCV" not in text


def test_control_interno_client_meta_columns_and_totals_switches(tmp_path):
    order = types.SimpleNamespace(
        order_no="M-CI-3",
        client_name="COMERCIAL DIEGO LUCKY C.A.",
        client_rif="J409316932",
        bcv_rate=947.4028,
        base_amount_usd=300.0,
        tax_amount_usd=48.0,
        total_usd=348.0,
        total_bs=329696.17,
        operator="admin",
        salesperson="Luis Pérez",
    )
    items = [
        types.SimpleNamespace(
            code=f"SKU-{i:03d}",
            name=f"Producto de prueba {i:02d}",
            quantity=1,
            unit_label="Caja",
            price=100.0 + i,
            subtotal=100.0 + i,
            tax_rate=0.16,
        )
        for i in range(1, 4)
    ]
    common = dict(order=order, items=items, client_obj=_client(), vendor_name="admin")

    def tweak(body):
        _block(body, "client_block")["options"]["show_client"] = False
        _block(body, "client_block")["options"]["show_client_rif"] = False
        _block(body, "meta")["options"]["show_doc_no"] = False
        _block(body, "meta")["options"]["show_date"] = False
        _block(body, "items")["options"]["show_code"] = False
        _block(body, "items")["options"]["show_unit_price"] = False
        _block(body, "totals")["options"]["dual_currency"] = False
        _block(body, "totals")["options"]["show_rate"] = False

    build_control_interno_pdf(
        pdf_path=str(tmp_path / "ci_toggles.pdf"),
        layout=_layout("control_interno", "preprint", "pdf", tweak),
        **common,
    )
    text = "\n".join(_pages(tmp_path / "ci_toggles.pdf"))
    assert "COMERCIAL DIEGO LUCKY" not in text
    assert "RIF / C.I." not in text
    assert "M-CI-3" not in text
    assert "CÓDIGO" not in text
    # 只保留「TOTAL REF.」里的 REF.，单价列 REF. 表头已隐藏
    assert text.count("REF.") == 1
    assert "SKU-001" not in text
    assert "Tasa de cambio BCV" not in text
    assert "Total Bs" not in text
    assert "DESCRIPCIÓN" in text
    assert "Producto de prueba 01" in text
    assert "Total USD" in text

    def tweak_no_totals(body):
        _block(body, "totals")["enabled"] = False

    build_control_interno_pdf(
        pdf_path=str(tmp_path / "ci_no_totals.pdf"),
        layout=_layout("control_interno", "preprint", "pdf", tweak_no_totals),
        **common,
    )
    no_totals = "\n".join(_pages(tmp_path / "ci_no_totals.pdf"))
    assert "Total USD" not in no_totals
    assert "Subtotal USD" not in no_totals


def test_pdf_family_company_fields_watermark_signatures_subtotal(tmp_path):
    """公司字段开关 / 水印 / 自定义签名文案 / 去小计 / 去斑马纹 在单据上生效。"""
    base = svc.default_body("sales_order", "a4", "pdf")
    h = _block(base, "header")["options"]
    h["watermark_text"] = "CONFIDENCIAL"
    h["watermark_color"] = "#ef4444"
    p = _block(base, "parties")["options"]
    p.update({"show_rif": False, "show_address": False, "show_phone": False, "show_email": False})
    _block(base, "items")["options"]["striped"] = False
    _block(base, "totals")["options"]["show_subtotal"] = False
    _block(base, "signatures")["enabled"] = True
    _block(base, "signatures")["options"].update({"first_label": "Entrega", "second_label": "Recibe"})
    layout = svc.validate_body(base, doc_type="sales_order", paper="a4", renderer="pdf")

    path = _render_order(tmp_path / "family.pdf", item_count=3, layout=layout)
    text = "\n".join(_pages(path))
    assert "CONFIDENCIAL" in text
    assert "J-12345678-9" not in text  # 公司 RIF 隐藏
    assert "Valera, Trujillo" not in text  # 公司地址隐藏（客户地址保留）
    assert "Av. Bolivar, Valera" in text
    assert "Tel. empresa" not in text and "Tel. vendedor" not in text
    assert "Subtotal USD" not in text
    assert "Subtotal Bs" not in text
    assert "TOTAL USD" in text
    assert "Entrega" in text and "Recibe" in text
    assert "Recibido por" not in text
    pages_ok = _pages(tmp_path / "family.pdf")
    assert len(pages_ok) == 1


def test_purchase_order_hides_email_and_subtotal_and_uses_signature_labels(tmp_path):
    from app.services.doc_pdf import build_purchase_order_pdf

    po = types.SimpleNamespace(
        po_no="OC-000123",
        supplier_name="Proveedor Prueba",
        supplier_invoice_no="F-001",
        status="PENDING",
        expected_date=None,
        due_date=None,
        payment_terms_days=0,
        created_at=None,
        notes=None,
        received_items_json=None,
        bcv_rate=36.5,
        total_amount_usd=210.0,
        base_amount_usd=210.0,
        iva_amount_usd=0.0,
        igtf_amount_usd=0.0,
    )
    items = _items(2)
    for item in items:
        item.code = "SKU-001"
        item.price = 10.0

    base = svc.default_body("purchase_order", "a4", "pdf")
    _block(base, "parties")["options"]["show_email"] = False
    _block(base, "totals")["options"]["show_subtotal"] = False
    _block(base, "signatures")["options"].update({"first_label": "Firma entrega", "second_label": "Firma recibe"})
    layout = svc.validate_body(base, doc_type="purchase_order", paper="a4", renderer="pdf")
    path = str(tmp_path / "po_family.pdf")
    build_purchase_order_pdf(pdf_path=path, po=po, items=items, settings=_settings(), layout=layout)
    text = "\n".join(_pages(path))
    assert "a@b.com" not in text
    assert "Base USD" not in text
    assert "TOTAL USD" in text
    assert "Firma entrega" in text and "Firma recibe" in text
    assert "Firma quien entrega" not in text


def test_quotation_positioned_layout_renders_all_totals_rows(tmp_path):
    """自由排版（positions）会直接渲染报价单 totals；折扣/小计/汇率行都必须是三元组。"""
    body = svc.default_body("quotation", "a4", "pdf")
    body["positions"] = {
        "header": {"x_mm": 0, "w_mm": 178},
        "items": {"x_mm": 0, "w_mm": 178},
        "totals": {"x_mm": 100, "w_mm": 78},
    }
    layout = svc.validate_body(body, doc_type="quotation", paper="a4", renderer="pdf")
    path = str(tmp_path / "quote_positioned.pdf")
    build_quotation_pdf(
        pdf_path=path,
        quotation_no="COT-POS-1",
        client_name="Cliente Prueba",
        client_obj=_client(),
        items=_items(2),
        total_usd=18.0,
        total_bs=18.0 * 36.5,
        lang="es",
        settings=_settings(),
        vendor_name="Elias",
        gross_total_usd=20.0,
        discount_amount_usd=2.0,
        client_discount_percent=10.0,
        layout=layout,
    )
    text = "\n".join(_pages(path))
    assert "COTIZACIÓN" in text
    assert "Importe bruto USD" in text
    assert "Descuento cliente (10%)" in text
    assert "Subtotal USD" in text
    assert "Subtotal Bs" in text
    assert "Tasa BCV" in text
    assert "TOTAL USD:" in text


def test_quotation_subtotal_switch_and_custom_signatures(tmp_path):
    base = svc.default_body("quotation", "a4", "pdf")
    _block(base, "totals")["options"]["show_subtotal"] = False
    _block(base, "signatures")["enabled"] = True
    _block(base, "signatures")["options"].update({"first_label": "Cotizado por", "second_label": "Aprobado por"})
    layout = svc.validate_body(base, doc_type="quotation", paper="a4", renderer="pdf")
    path = str(tmp_path / "q_family.pdf")
    build_quotation_pdf(
        pdf_path=path,
        quotation_no="COT-10",
        client_name="Cliente Prueba",
        client_obj=_client(),
        items=_items(2),
        total_usd=20.0,
        total_bs=20.0 * 36.5,
        lang="es",
        settings=_settings(),
        vendor_name="Elias",
        layout=layout,
    )
    text = "\n".join(_pages(path))
    assert "Subtotal USD" not in text
    assert "Subtotal Bs" not in text
    assert "TOTAL USD" in text
    assert "Cotizado por" in text and "Aprobado por" in text


def test_header_show_logo_embeds_uploaded_image(tmp_path, monkeypatch):
    import base64

    from app.services import doc_pdf

    png_bytes = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir()
    (upload_dir / "logo_test.png").write_bytes(png_bytes)
    monkeypatch.setattr(doc_pdf, "UPLOAD_DIR", str(upload_dir))

    settings = _settings()
    settings.logo_url = "/uploads/logo_test.png"

    def render(name, show_logo):
        base = svc.default_body("sales_order", "a4", "pdf")
        _block(base, "header")["options"]["show_logo"] = show_logo
        layout = svc.validate_body(base, doc_type="sales_order", paper="a4", renderer="pdf")
        path = str(tmp_path / name)
        build_order_pdf(
            pdf_path=path,
            order=_order(2),
            items=_items(2),
            client_obj=_client(),
            settings=settings,
            vendor_name="Elias",
            lang="es",
            layout=layout,
        )
        with fitz.open(path) as doc:
            return len(doc[0].get_images())

    assert render("with_logo.pdf", True) >= 1
    assert render("without_logo.pdf", False) == 0


def test_control_interno_extra_columns_client_fields_and_offsets(tmp_path):
    from app.services.control_interno_pdf import build_control_interno_pdf

    order = types.SimpleNamespace(
        order_no="000777",
        client_name="COMERCIAL PRUEBA C.A.",
        client_rif="J-40931693-2",
        bcv_rate=36.5,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        total_usd=116.0,
        total_bs=4234.0,
        operator="admin",
        salesperson="Luis",
    )
    items = [
        types.SimpleNamespace(
            code="SKU-001",
            name="Producto de prueba",
            quantity=2,
            unit_label="Caja",
            price=50.0,
            subtotal=100.0,
            tax_rate=0.16,
        )
    ]
    common = dict(order=order, items=items, client_obj=_client(), vendor_name="admin")

    default_path = str(tmp_path / "ci_default_full.pdf")
    build_control_interno_pdf(
        pdf_path=default_path,
        layout=_layout("control_interno", "preprint", "pdf"),
        **common,
    )
    default_text = "\n".join(_pages(default_path))
    for token in ("TELÉFONO:", "DIRECCIÓN:", "IVA %", "REF.", "TOTAL"):
        assert token in default_text

    def tweak(body):
        _block(body, "client_block")["options"].update(
            {"show_client_phone": False, "show_client_address": False}
        )
        _block(body, "items")["options"].update(
            {"show_unit_price": False, "show_iva": False, "show_total_ref": False, "show_total_bs": False}
        )
        _block(body, "meta")["options"].update({"offset_x_mm": 4, "offset_y_mm": 3})

    custom_path = str(tmp_path / "ci_custom_extra.pdf")
    build_control_interno_pdf(
        pdf_path=custom_path,
        layout=_layout("control_interno", "preprint", "pdf", tweak),
        **common,
    )
    text = "\n".join(_pages(custom_path))
    assert "TELÉFONO:" not in text
    assert "DIRECCIÓN:" not in text
    assert "IVA %" not in text
    assert "REF." not in text
    assert "TOTAL" not in text
    assert "DESCRIPCIÓN" in text
    assert "Producto de prueba" in text
    assert "Total USD" in text
    assert "Subtotal USD" in text

    def word_box(path):
        with fitz.open(path) as doc:
            for word in doc[0].get_text("words"):
                if word[4] == "000777":
                    return word[:4]
        return None

    base_box = word_box(default_path)
    moved_box = word_box(custom_path)
    assert base_box and moved_box
    assert abs((moved_box[0] - base_box[0]) - 4 * MM) < 1.5
    assert abs((moved_box[1] - base_box[1]) - 3 * MM) < 1.5


def test_pdf_family_custom_item_column_headers(tmp_path):
    base = svc.default_body("sales_order", "a4", "pdf")
    opts = _block(base, "items")["options"]
    opts.update(
        label_item_no="Ítem",
        label_code="SKU",
        label_unit_price="P. Unitario",
        label_qty="Cantidad",
        label_total="Importe total",
    )
    layout = svc.validate_body(base, doc_type="sales_order", paper="a4", renderer="pdf")
    path = _render_order(tmp_path / "custom_headers.pdf", item_count=3, layout=layout)
    text = "\n".join(_pages(path))
    for label in ["Ítem", "SKU", "P. Unitario", "Cantidad", "Importe total"]:
        assert label in text


def test_pdf_family_template_copies_repeats_document(tmp_path):
    base = svc.default_body("sales_order", "a4", "pdf")
    base["settings"]["copies"] = 2
    layout = svc.validate_body(base, doc_type="sales_order", paper="a4", renderer="pdf")
    path = _render_order(tmp_path / "copies2.pdf", item_count=3, layout=layout)
    assert len(_pages(path)) == 2


def test_items_column_config_order_hide_width_align_and_header(tmp_path):
    from app.services.doc_pdf import _filter_item_columns

    columns = (
        ("Item", 0.06, "center"),
        ("Código", 0.11, "left"),
        ("Descripción", 0.37, "left"),
        ("P. Unit.", 0.14, "center"),
        ("Cant.", 0.17, "center"),
        ("Total", 0.15, "center"),
    )
    rows = [["1", "P001", "Producto de ejemplo", "10.00", "2", "20.00"]]
    opts = {
        "columns": [
            {"key": "item_no", "visible": False, "width": 0, "align": "auto", "label": ""},
            {"key": "code", "visible": True, "width": 20, "align": "left", "label": "SKU"},
            {"key": "desc", "visible": True, "width": 40, "align": "left", "label": ""},
            {"key": "unit_price", "visible": True, "width": 10, "align": "auto", "label": ""},
            {"key": "qty", "visible": True, "width": 10, "align": "auto", "label": ""},
            {"key": "total", "visible": True, "width": 20, "align": "right", "label": "Importe"},
        ]
    }
    new_cols, new_rows = _filter_item_columns(columns, rows, opts)
    assert [c[0] for c in new_cols] == ["SKU", "Descripción", "P. Unit.", "Cant.", "Importe"]
    assert [round(c[1], 2) for c in new_cols] == [0.2, 0.4, 0.1, 0.1, 0.2]
    assert new_cols[4][2] == "right"
    assert new_rows == [("P001", "Producto de ejemplo", "10.00", "2", "20.00")]

    # 实际 PDF 输出也按配置执行
    base = svc.default_body("sales_order", "a4", "pdf")
    _block(base, "items")["options"]["columns"] = opts["columns"]
    layout = svc.validate_body(base, doc_type="sales_order", paper="a4", renderer="pdf")
    path = _render_order(tmp_path / "cols.pdf", item_count=3, layout=layout)
    text = "\n".join(_pages(path))
    assert "SKU" in text and "Importe" in text
    assert "Cant." in text and "P. Unit." in text
    # 首列已变成 SKU（在描述左边），客户资料里的 Código 不影响表格判断
    with fitz.open(path) as doc:
        words = {w[4]: w[:4] for w in doc[0].get_text("words") if w[4] in ("SKU", "Descripción")}
    assert words["SKU"][0] < words["Descripción"][0]

def test_control_interno_columns_config(tmp_path):
    order = types.SimpleNamespace(
        order_no="000888",
        client_name="COMERCIAL PRUEBA C.A.",
        client_rif="J-40931693-2",
        bcv_rate=36.5,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        total_usd=116.0,
        total_bs=4234.0,
        operator="admin",
        salesperson="Luis",
    )
    items = [
        types.SimpleNamespace(
            code="SKU-001",
            name="Producto de prueba",
            quantity=2,
            unit_label="Caja",
            price=50.0,
            subtotal=100.0,
            tax_rate=0.16,
        )
    ]
    common = dict(order=order, items=items, client_obj=_client(), vendor_name="admin")

    def tweak(body):
        cols = _block(body, "items")["options"]["columns"]
        by_key = {c["key"]: c for c in cols}
        by_key["qty"]["label"] = "CANTIDAD"
        by_key["qty"]["align"] = "left"
        by_key["qty"]["width"] = 20
        by_key["unit_price"]["visible"] = False
        by_key["iva"]["visible"] = False
        by_key["total_bs"]["label"] = "TOTAL BOLIVARES"
        by_key["desc"]["width"] = 40
        _block(body, "items")["options"]["columns"] = [
            by_key["qty"], by_key["desc"], by_key["code"], by_key["unit"],
            by_key["total_ref"], by_key["total_bs"], by_key["unit_price"], by_key["iva"],
        ]

    layout = svc.validate_body(
        _layout("control_interno", "preprint", "pdf", tweak),
        doc_type="control_interno", paper="preprint", renderer="pdf",
    )
    path = str(tmp_path / "ci_columns.pdf")
    build_control_interno_pdf(pdf_path=path, layout=layout, **common)
    text = "\n".join(_pages(path))
    assert "CANTIDAD" in text
    assert "CANT." not in text
    assert "IVA %" not in text
    assert "TOTAL BOLIVARES" in text
    assert "SKU-001" in text
    assert "Producto de prueba" in text
    with fitz.open(path) as doc:
        page = doc[0]
        qty_rect = page.search_for("CANTIDAD")
        desc_rect = page.search_for("DESCRIPCIÓN")
    assert qty_rect and desc_rect
    assert qty_rect[0].x0 < desc_rect[0].x0  # 数量列移到描述列之前


def test_a4_positions_shift_header_and_resize_items(tmp_path):
    default_path = _render_order(tmp_path / "default.pdf", item_count=2)
    body = svc.default_body("sales_order", "a4", "pdf")
    body["positions"] = {
        "header": {"x_mm": 20, "w_mm": 120},
        "items": {"x_mm": 10, "w_mm": 120},
        "totals": {"x_mm": 100, "w_mm": 60},
    }
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    positioned_path = _render_order(tmp_path / "positioned.pdf", item_count=2, layout=layout)

    def valery_x(path):
        with fitz.open(path) as doc:
            words = [w for w in doc[0].get_text("words") if w[4] == "VALERY"]
        assert words, "header company name missing"
        return words[0][0]

    delta_pt = valery_x(positioned_path) - valery_x(default_path)
    assert abs(delta_pt - 20 * MM) < 4
    pos_text = "\n".join(_pages(positioned_path))
    assert "Producto de prueba" in pos_text
    assert "Cant." in pos_text
    assert "TOTAL USD:" in pos_text


def test_a4_positions_default_render_unchanged(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    without_positions = _render_order(tmp_path / "plain.pdf", item_count=2)
    hydrated = _render_order(tmp_path / "hydrated.pdf", item_count=2, layout=layout)
    assert _pages(without_positions) == _pages(hydrated)


def test_a4_positions_2d_move_resize_and_render_payments(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["positions"] = {
        "header": {"x_mm": 24, "y_mm": 22, "w_mm": 120, "h_mm": 28},
        "parties": {"x_mm": 10, "y_mm": 58, "w_mm": 168, "h_mm": 34},
        "items": {"x_mm": 8, "y_mm": 98, "w_mm": 160, "h_mm": 66},
        "totals": {"x_mm": 100, "y_mm": 176, "w_mm": 60, "h_mm": 42},
        "payments": {"x_mm": 10, "y_mm": 176, "w_mm": 70, "h_mm": 32},
        "notes": {"x_mm": 10, "y_mm": 222, "w_mm": 170, "h_mm": 18},
    }
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    path = _render_order(tmp_path / "positioned2d.pdf", item_count=2, layout=layout)
    pages = _pages(path)
    assert len(pages) >= 1
    text = "\n".join(pages)
    assert "VALERY" in text
    assert "Producto de prueba" in text
    assert "TOTAL USD:" in text
    assert "Efectivo USD" in text
    assert "Referencia" in text
    with fitz.open(path) as doc:
        page = doc[0]
        valery = [w for w in page.get_text("words") if w[4] == "VALERY"]
        assert valery
        # 坐标原点 = 页边距内左上角：x=16+24mm, y≈16+22mm
        assert abs(valery[0][0] - (16 + 24) * MM) < 6
        assert abs(valery[0][1] - (16 + 22) * MM) < 6


def test_a4_positions_2d_large_items_table_continues_to_next_page(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["positions"] = {
        "header": {"x_mm": 0, "y_mm": 0, "w_mm": 178, "h_mm": 24},
        "parties": {"x_mm": 0, "y_mm": 28, "w_mm": 178, "h_mm": 30},
        "items": {"x_mm": 0, "y_mm": 70, "w_mm": 150, "h_mm": 60},
        "totals": {"x_mm": 110, "y_mm": 190, "w_mm": 68, "h_mm": 46},
        "payments": {"x_mm": 0, "y_mm": 190, "w_mm": 70, "h_mm": 30},
        "notes": {"x_mm": 0, "y_mm": 226, "w_mm": 178, "h_mm": 16},
    }
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    path = _render_order(tmp_path / "positioned2d_multi.pdf", item_count=30, layout=layout)
    pages = _pages(path)
    assert len(pages) >= 2
    combined = "\n".join(pages)
    assert combined.count("Producto de prueba") >= 30
    assert "Producto de prueba" in pages[0] and "Producto de prueba" in pages[1]


def test_a4_positions_2d_rows_per_page_repeats_header_and_footer(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["positions"] = {
        "header": {"x_mm": 0, "y_mm": 0, "w_mm": 178, "h_mm": 24},
        "parties": {"x_mm": 0, "y_mm": 28, "w_mm": 178, "h_mm": 30},
        "items": {"x_mm": 0, "y_mm": 60, "w_mm": 150, "h_mm": 120},
        "totals": {"x_mm": 110, "y_mm": 190, "w_mm": 68, "h_mm": 46},
        "payments": {"x_mm": 0, "y_mm": 190, "w_mm": 70, "h_mm": 30},
        "notes": {"x_mm": 0, "y_mm": 226, "w_mm": 178, "h_mm": 16},
    }
    _block(body, "items")["options"]["rows_per_page"] = 18
    _block(body, "footer")["options"].update(text="PIE-UUID", show_page_numbers=True)
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    pages = _pages(_render_order(tmp_path / "positioned_rows18.pdf", item_count=40, layout=layout))

    assert [p.count("Producto de prueba") for p in pages] == [18, 18, 4]
    # 首页绘制自由排版区块；续页只重复明细表表头，不再重画公司抬头/客户/合计。
    assert "VALERY" in pages[0]
    for page in pages[1:]:
        assert "VALERY" not in page
        assert "Descripción" in page
    # 固定页脚文本与页码在每一页都保留。
    for idx, page in enumerate(pages, start=1):
        assert "PIE-UUID" in page
        assert f"Página {idx} de {len(pages)}" in page


def test_positions_2d_scale_on_a5_and_letter(tmp_path):
    positions = {
        "header": {"x_mm": 24, "y_mm": 22, "w_mm": 120, "h_mm": 28},
        "parties": {"x_mm": 10, "y_mm": 58, "w_mm": 168, "h_mm": 34},
        "items": {"x_mm": 8, "y_mm": 98, "w_mm": 160, "h_mm": 66},
        "totals": {"x_mm": 100, "y_mm": 176, "w_mm": 60, "h_mm": 42},
        "payments": {"x_mm": 10, "y_mm": 176, "w_mm": 70, "h_mm": 32},
        "notes": {"x_mm": 10, "y_mm": 222, "w_mm": 170, "h_mm": 18},
    }
    a5_body = svc.default_body("sales_order", "a5", "pdf")
    a5_body["positions"] = positions
    a5_layout = svc.validate_body(a5_body, doc_type="sales_order", paper="a5", renderer="pdf")
    a5_path = _render_order(tmp_path / "positioned2d_a5.pdf", item_count=2, layout=a5_layout, paper="a5")
    with fitz.open(a5_path) as doc:
        page = doc[0]
        assert abs(page.rect.width - 419.53) < 1.0
        assert abs(page.rect.height - 595.28) < 1.0
        valery = [w for w in page.get_text("words") if w[4] == "VALERY"]
        assert valery
        scale = min(page.rect.width / (210 * MM), page.rect.height / (297 * MM))
        offset_x = (page.rect.width - 210 * MM * scale) / 2
        offset_y = (page.rect.height - 297 * MM * scale) / 2
        expected_x = offset_x + (16 + 24) * MM * scale
        expected_y = offset_y + (16 + 22) * MM * scale
        assert abs(valery[0][0] - expected_x) < 6
        assert abs(valery[0][1] - expected_y) < 6
        text = page.get_text()
        assert "Efectivo USD" in text
        assert "TOTAL USD:" in text

    letter_body = svc.default_body("sales_order", "letter", "pdf")
    letter_body["positions"] = positions
    letter_layout = svc.validate_body(letter_body, doc_type="sales_order", paper="letter", renderer="pdf")
    letter_path = _render_order(
        tmp_path / "positioned2d_letter.pdf", item_count=2, layout=letter_layout, paper="letter"
    )
    with fitz.open(letter_path) as doc:
        page = doc[0]
        assert abs(page.rect.width - 612.0) < 1.0
        assert abs(page.rect.height - 792.0) < 1.0
        assert "VALERY" in page.get_text()
        assert "Efectivo USD" in page.get_text()


def test_positions_2d_block_style_applies_to_pdf(tmp_path):
    base_positions = {
        "header": {"x_mm": 10, "y_mm": 10, "w_mm": 150, "h_mm": 40},
        "parties": {"x_mm": 10, "y_mm": 56, "w_mm": 168, "h_mm": 34},
        "items": {"x_mm": 10, "y_mm": 96, "w_mm": 160, "h_mm": 70},
        "totals": {"x_mm": 100, "y_mm": 176, "w_mm": 70, "h_mm": 42},
        "payments": {"x_mm": 10, "y_mm": 176, "w_mm": 70, "h_mm": 32},
        "notes": {"x_mm": 10, "y_mm": 222, "w_mm": 170, "h_mm": 18},
    }
    base_body = svc.default_body("sales_order", "a4", "pdf")
    base_body["positions"] = base_positions
    base_layout = svc.validate_body(base_body, doc_type="sales_order", paper="a4", renderer="pdf")
    base_path = _render_order(tmp_path / "styled_base.pdf", item_count=2, layout=base_layout)

    styled_positions = json.loads(json.dumps(base_positions))
    styled_positions["header"].update({
        "font_scale": 130,
        "align": "center",
        "padding_mm": 4,
        "border": True,
        "border_width_mm": 0.8,
        "border_color": "#cc0000",
        "background_color": "#fff2cc",
    })
    styled_positions["payments"].update({
        "font_scale": 120,
        "align": "right",
        "padding_mm": 2,
        "border": True,
        "border_width_mm": 0.5,
        "border_color": "#2563eb",
        "background_color": "#e0f2fe",
    })
    styled_body = svc.default_body("sales_order", "a4", "pdf")
    styled_body["positions"] = styled_positions
    styled_layout = svc.validate_body(styled_body, doc_type="sales_order", paper="a4", renderer="pdf")
    styled_path = _render_order(tmp_path / "styled_header.pdf", item_count=2, layout=styled_layout)

    def header_span(page, text):
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    if text in span.get("text", ""):
                        return span
        return None

    with fitz.open(base_path) as doc_base, fitz.open(styled_path) as doc_styled:
        base_page, styled_page = doc_base[0], doc_styled[0]
        base_span = header_span(base_page, "VALERY")
        styled_span = header_span(styled_page, "VALERY")
        assert base_span and styled_span
        # 130% 字号明显放大
        assert styled_span["size"] > base_span["size"] * 1.2
        # 4mm 内边距 + 边框让文字从区块左上角向右下缩进
        assert styled_span["bbox"][0] - base_span["bbox"][0] > 3 * MM
        assert styled_span["bbox"][1] - base_span["bbox"][1] > 2 * MM
        drawings = styled_page.get_drawings()
        fills = [d.get("fill") for d in drawings if d.get("fill")]
        strokes = [d.get("color") for d in drawings if d.get("color")]
        assert any(
            abs(c[0] - 1.0) < 0.02 and abs(c[1] - 242 / 255) < 0.02 and abs(c[2] - 204 / 255) < 0.02
            for c in fills
        )
        assert any(
            abs(c[0] - 0.8) < 0.02 and c[1] < 0.02 and c[2] < 0.02
            for c in strokes
        )
        # 付款列表区块同样套用样式且内容完整
        styled_text = styled_page.get_text()
        assert "Producto de prueba" in styled_text
        assert "TOTAL USD:" in styled_text
        assert "Efectivo USD" in styled_text
        assert any(
            abs(c[0] - 224 / 255) < 0.03 and abs(c[1] - 242 / 255) < 0.03 and abs(c[2] - 254 / 255) < 0.03
            for c in fills
        )

def test_a4_free_elements_render_text_fields_line_rect_and_row_group(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["elements"] = [
        {"id": "titulo", "type": "text", "text": "ELEMENTO-TEXTO", "x_mm": 12, "y_mm": 10, "w_mm": 90, "h_mm": 8, "font_weight": "bold", "font_size": 11},
        {"id": "num", "type": "field", "field": "doc_no", "x_mm": 12, "y_mm": 21, "w_mm": 60, "h_mm": 8},
        {"id": "linea", "type": "line", "line_style": "dashed", "x_mm": 12, "y_mm": 33, "w_mm": 80, "h_mm": 3},
        {"id": "caja", "type": "group", "group_layout": "row", "gap_mm": 2, "padding_mm": 1, "border": True, "x_mm": 12, "y_mm": 42, "w_mm": 150, "h_mm": 16},
        {"id": "empresa", "type": "field", "field": "company_name", "parent_id": "caja", "w_mm": 0, "h_mm": 0},
        {"id": "hijo", "type": "text", "text": "GRUPO-HIJO", "parent_id": "caja", "w_mm": 0, "h_mm": 0},
        {"id": "libre", "type": "group", "group_layout": "free", "x_mm": 100, "y_mm": 70, "w_mm": 70, "h_mm": 24, "background_color": "#f8fafc", "border": True},
        {"id": "libre_hijo", "type": "text", "text": "DENTRO-LIBRE", "parent_id": "libre", "x_mm": 4, "y_mm": 5, "w_mm": 55, "h_mm": 8},
        {"id": "oculto", "type": "text", "text": "NO-DEBE-SALIR", "enabled": False, "x_mm": 12, "y_mm": 90, "w_mm": 60, "h_mm": 8},
    ]
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    path = _render_order(tmp_path / "elements.pdf", item_count=2, layout=layout)
    text = "\n".join(_pages(path))
    assert "ELEMENTO-TEXTO" in text
    assert "000532" in text
    assert "VALERY C.A." in text
    assert "GRUPO-HIJO" in text
    assert "DENTRO-LIBRE" in text
    assert "NO-DEBE-SALIR" not in text
    with fitz.open(path) as doc:
        page = doc[0]
        rects = page.search_for("ELEMENTO-TEXTO")
        assert rects
        assert abs(rects[0].x0 - (16 + 12) * MM) < 8
        assert abs(rects[0].y0 - (16 + 10) * MM) < 8


def test_a4_free_elements_draw_on_first_page_only_without_positions(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["elements"] = [
        {"id": "marca", "type": "text", "text": "SOLO-PRIMERA", "x_mm": 12, "y_mm": 10, "w_mm": 80, "h_mm": 8},
    ]
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    pages = _pages(_render_order(tmp_path / "elements_flow.pdf", item_count=30, layout=layout))
    assert len(pages) >= 2
    assert "SOLO-PRIMERA" in pages[0]
    for page in pages[1:]:
        assert "SOLO-PRIMERA" not in page


def test_a4_free_elements_page_scope_first_all_last_flow(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["elements"] = [
        {"id": "solo_primera", "type": "text", "text": "SOLO-PRIMERA", "page_scope": "first", "x_mm": 12, "y_mm": 190, "w_mm": 80, "h_mm": 8},
        {"id": "todas", "type": "text", "text": "SOLO-TODAS", "page_scope": "all", "x_mm": 12, "y_mm": 200, "w_mm": 80, "h_mm": 8},
        {"id": "solo_ultima", "type": "text", "text": "SOLO-ULTIMA", "page_scope": "last", "x_mm": 12, "y_mm": 210, "w_mm": 80, "h_mm": 8},
    ]
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    pages = _pages(_render_order(tmp_path / "elements_scope_flow.pdf", item_count=30, layout=layout))
    assert len(pages) >= 2
    assert "SOLO-PRIMERA" in pages[0]
    assert all("SOLO-PRIMERA" not in page for page in pages[1:])
    assert all("SOLO-TODAS" in page for page in pages)
    assert "SOLO-ULTIMA" in pages[-1]
    assert all("SOLO-ULTIMA" not in page for page in pages[:-1])


def test_a4_free_elements_page_scope_in_absolute_layout(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["positions"] = {
        "header": {"x_mm": 24, "y_mm": 22, "w_mm": 120, "h_mm": 28},
        "parties": {"x_mm": 10, "y_mm": 58, "w_mm": 168, "h_mm": 34},
        "items": {"x_mm": 8, "y_mm": 98, "w_mm": 160, "h_mm": 66},
        "totals": {"x_mm": 100, "y_mm": 176, "w_mm": 60, "h_mm": 42},
    }
    body["elements"] = [
        {"id": "todas", "type": "text", "text": "ABS-TODAS", "page_scope": "all", "x_mm": 12, "y_mm": 190, "w_mm": 80, "h_mm": 8},
        {"id": "solo_ultima", "type": "text", "text": "ABS-ULTIMA", "page_scope": "last", "x_mm": 12, "y_mm": 200, "w_mm": 80, "h_mm": 8},
    ]
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    pages = _pages(_render_order(tmp_path / "elements_scope_abs.pdf", item_count=30, layout=layout))
    assert len(pages) >= 2
    assert all("ABS-TODAS" in page for page in pages)
    assert "ABS-ULTIMA" in pages[-1]
    assert all("ABS-ULTIMA" not in page for page in pages[:-1])


def test_a4_free_elements_render_shapes_symbols_and_flip(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["elements"] = [
        {"id": "rect1", "type": "shape", "shape": "rectangle", "x_mm": 10, "y_mm": 90, "w_mm": 18, "h_mm": 12, "background_color": "#dbeafe", "border": True},
        {"id": "round1", "type": "shape", "shape": "rounded_rect", "corner_radius_mm": 3, "x_mm": 32, "y_mm": 90, "w_mm": 18, "h_mm": 12, "background_color": "#fee2e2", "border": True},
        {"id": "circ1", "type": "shape", "shape": "circle", "x_mm": 54, "y_mm": 90, "w_mm": 18, "h_mm": 12, "background_color": "#dcfce7", "border": True},
        {"id": "ell1", "type": "shape", "shape": "ellipse", "x_mm": 76, "y_mm": 90, "w_mm": 18, "h_mm": 12, "background_color": "#fef3c7", "border": True},
        {"id": "tri1", "type": "shape", "shape": "triangle", "x_mm": 10, "y_mm": 108, "w_mm": 18, "h_mm": 12, "background_color": "#e0e7ff", "border": True},
        {"id": "dia1", "type": "shape", "shape": "diamond", "x_mm": 32, "y_mm": 108, "w_mm": 18, "h_mm": 12, "background_color": "#fce7f3", "border": True},
        {"id": "chk1", "type": "shape", "shape": "check", "x_mm": 54, "y_mm": 108, "w_mm": 18, "h_mm": 12, "color": "#16a34a", "border_width_mm": 0.8},
        {"id": "cross1", "type": "shape", "shape": "cross", "x_mm": 76, "y_mm": 108, "w_mm": 18, "h_mm": 12, "color": "#dc2626", "border_width_mm": 0.8},
        {"id": "arrow1", "type": "shape", "shape": "arrow_right", "x_mm": 10, "y_mm": 126, "w_mm": 24, "h_mm": 12, "color": "#2563eb", "border_width_mm": 0.8},
        {"id": "arrow2", "type": "shape", "shape": "arrow_right", "x_mm": 44, "y_mm": 126, "w_mm": 24, "h_mm": 12, "color": "#2563eb", "border_width_mm": 0.8, "flip_h": True},
    ]
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    assert layout["elements"][9]["flip_h"] is True
    path = _render_order(tmp_path / "elements_shapes.pdf", item_count=2, layout=layout)
    with fitz.open(path) as doc:
        page = doc[0]
        assert len(page.get_drawings()) >= 10

    body2 = svc.default_body("sales_order", "a4", "pdf")
    body2["elements"] = [
        {"id": "other", "type": "shape", "shape": "rectangle", "x_mm": 10, "y_mm": 90, "w_mm": 18, "h_mm": 12, "background_color": "#dbeafe", "border": True},
        {"id": "arrow1", "type": "shape", "shape": "arrow_right", "x_mm": 44, "y_mm": 126, "w_mm": 24, "h_mm": 12, "color": "#2563eb", "border_width_mm": 0.8, "flip_h": True},
    ]
    body3 = svc.default_body("sales_order", "a4", "pdf")
    body3["elements"] = [
        {"id": "other", "type": "shape", "shape": "rectangle", "x_mm": 10, "y_mm": 90, "w_mm": 18, "h_mm": 12, "background_color": "#dbeafe", "border": True},
        {"id": "arrow1", "type": "shape", "shape": "arrow_right", "x_mm": 44, "y_mm": 126, "w_mm": 24, "h_mm": 12, "color": "#2563eb", "border_width_mm": 0.8},
    ]
    path_flip = _render_order(tmp_path / "elements_arrow_flip.pdf", item_count=2, layout=svc.validate_body(body2, doc_type="sales_order", paper="a4", renderer="pdf"))
    path_plain = _render_order(tmp_path / "elements_arrow_plain.pdf", item_count=2, layout=svc.validate_body(body3, doc_type="sales_order", paper="a4", renderer="pdf"))
    clip = fitz.Rect(44 * MM, (16 + 124) * MM, 68 * MM, (16 + 140) * MM)
    with fitz.open(path_flip) as doc_flip, fitz.open(path_plain) as doc_plain:
        pix_flip = doc_flip[0].get_pixmap(clip=clip, matrix=fitz.Matrix(3, 3), alpha=False)
        pix_plain = doc_plain[0].get_pixmap(clip=clip, matrix=fitz.Matrix(3, 3), alpha=False)
    assert bytes(pix_flip.samples) != bytes(pix_plain.samples)
    # 翻转后箭头仍落原占位内，不是空白
    assert any(v < 250 for v in pix_flip.samples)

def test_a4_free_elements_render_qr_field_payloads_and_styles(tmp_path):
    ctx = {
        "company_name": "VALERY C.A.",
        "company_rif": "J-12345678-9",
        "company_address": "Valera, Trujillo",
        "company_phone": "+58 271-0000000",
        "company_email": "a@b.com",
        "doc_title": "COTIZACION",
        "doc_no": "COT-000456",
        "doc_date": "26/12/2026",
        "client_name": "Cliente Prueba",
        "client_rif": "V-12345678",
        "total_usd": "210.00",
        "total_bs": "7,665.00",
        "exchange_rate": "36.50",
    }
    assert _element_qr_payload({"qr_content": "summary"}, ctx) == (
        "COTIZACION COT-000456\nFecha: 26/12/2026\nCliente: Cliente Prueba\n"
        "RIF: V-12345678\nTotal USD: 210.00\nTotal Bs: 7,665.00"
    )
    assert _element_qr_payload({"qr_content": "doc_no"}, ctx) == "COT-000456"
    assert _element_qr_payload({"qr_content": "items"}, {**ctx, "items_summary": "Prod A x2 = 20.00"}) == "Prod A x2 = 20.00"
    assert _element_qr_payload({"qr_content": "company"}, ctx).startswith("VALERY C.A.\nRIF: J-12345678-9")
    assert _element_qr_payload({"qr_content": "client"}, ctx).startswith("Cliente Prueba\nRIF: V-12345678")
    assert _element_qr_payload({"qr_content": "totals"}, ctx) == "Total USD: 210.00\nTotal Bs: 7,665.00\nTasa: 36.50"
    pay_ctx = {**ctx, "payment_lines": "Estado: Parcial\nCondición: Crédito 30 días\nSaldo: 110.00"}
    assert _element_qr_payload({"qr_content": "payment"}, pay_ctx) == (
        "COTIZACION COT-000456\nEstado: Parcial\nCondición: Crédito 30 días\nSaldo: 110.00\n"
        "Total USD: 210.00\nTotal Bs: 7,665.00"
    )
    assert _element_qr_payload({"qr_content": "payment"}, ctx) == "COTIZACION COT-000456\nTotal USD: 210.00\nTotal Bs: 7,665.00"
    assert _element_qr_payload({"qr_content": "custom", "qr_text": "  HOLA-QR  "}, ctx) == "HOLA-QR"
    assert _element_qr_payload({"qr_content": "custom", "qr_text": "   "}, ctx) == ""

    def make_body(element):
        body = svc.default_body("sales_order", "a4", "pdf")
        body["elements"] = [element]
        return svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")

    layout_a = make_body({
        "id": "qr", "type": "field", "field": "qr_code", "qr_content": "doc_no",
        "x_mm": 110, "y_mm": 90, "w_mm": 30, "h_mm": 22, "align": "center", "valign": "middle",
    })
    layout_b = make_body({
        "id": "qr", "type": "field", "field": "qr_code", "qr_content": "custom", "qr_text": "OTRO-CONTENIDO",
        "x_mm": 110, "y_mm": 90, "w_mm": 30, "h_mm": 22, "align": "center", "valign": "middle",
    })
    path_a = _render_order(tmp_path / "elements_qr_a.pdf", item_count=2, layout=layout_a)
    path_b = _render_order(tmp_path / "elements_qr_b.pdf", item_count=2, layout=layout_b)
    clip = fitz.Rect(108 * MM, (16 + 88) * MM, 142 * MM, (16 + 114) * MM)
    with fitz.open(path_a) as doc_a, fitz.open(path_b) as doc_b:
        page_a = doc_a[0]
        pix_a = page_a.get_pixmap(clip=clip, matrix=fitz.Matrix(3, 3), alpha=False)
        pix_b = doc_b[0].get_pixmap(clip=clip, matrix=fitz.Matrix(3, 3), alpha=False)
        assert len(page_a.get_drawings()) >= 20
    assert any(v < 80 for v in pix_a.samples)
    assert bytes(pix_a.samples) != bytes(pix_b.samples)
    # 二维码内容只编码进图形，不额外输出为普通文本
    assert "OTRO-CONTENIDO" not in "\n".join(_pages(path_b))

def test_a4_free_elements_qr_items_summary_and_oversize_fallback(tmp_path):
    columns = [("Item", 0.06, "center"), ("Descripción", 0.37, "left"), ("Cant.", 0.17, "center"), ("Total", 0.15, "center")]
    rows = [["1", f"Producto {i}", str(i), f"{i * 10:.2f}"] for i in range(1, 7)]
    summary = _qr_items_summary(columns, rows)
    assert summary.splitlines() == [
        "Producto 1 x1 = 10.00",
        "Producto 2 x2 = 20.00",
        "Producto 3 x3 = 30.00",
        "Producto 4 x4 = 40.00",
        "Producto 5 x5 = 50.00",
        "... +1",
    ]
    assert _qr_items_summary([("Código", 1, "left")], rows) == ""

    # 直接传超容量内容也不得抛异常：后端降级为占位块，整单 PDF 仍可生成
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    out = tmp_path / "qr_oversize.pdf"
    canv = canvas.Canvas(str(out), pagesize=A4)
    _element_draw_qr(
        canv,
        {"field": "qr_code", "qr_content": "custom", "qr_text": "中" * 500, "qr_ec": "H"},
        50,
        700,
        80,
        80,
        {},
    )
    canv.save()
    with fitz.open(out) as doc:
        assert len(doc[0].get_drawings()) >= 1



def test_a4_free_elements_layer_order_follows_elements_array(tmp_path):
    """前端预览按 elements 数组顺序叠放；真实 PDF 必须同样由后一个元素覆盖前一个。"""
    blue = {"id": "bg_blue", "type": "shape", "shape": "rectangle", "x_mm": 20, "y_mm": 20, "w_mm": 50, "h_mm": 24, "background_color": "#2563eb", "border": False}
    red = {"id": "over_red", "type": "shape", "shape": "rectangle", "x_mm": 45, "y_mm": 30, "w_mm": 50, "h_mm": 24, "background_color": "#dc2626", "border": False}
    results = {}
    for name, elements in (("red_top", [blue, red]), ("blue_top", [red, blue])):
        body = svc.default_body("sales_order", "a4", "pdf")
        body["elements"] = elements
        layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
        path = _render_order(tmp_path / f"layers_{name}.pdf", item_count=2, layout=layout)
        with fitz.open(path) as doc:
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(3, 3), alpha=False)
            # 两块矩形的重叠区域（页面内容区原点 = 页边距 16mm）且无其他内容干扰。
            px = int((65 + 16) * MM * 3)
            py = int((40 + 16) * MM * 3)
            results[name] = pix.pixel(px, py)
    r, g, b = results["red_top"]
    assert r > 180 and g < 90 and b < 90, results
    r, g, b = results["blue_top"]
    assert b > 180 and r < 90, results


def test_pdf_templates_support_portrait_and_landscape_page_sizes():
    from app.services.print_samples import build_sample_pdf

    cases = (
        ("sales_order", "a4"),
        ("sales_order", "a5"),
        ("quotation", "letter"),
        ("purchase_order", "a4"),
        ("client_statement", "a4"),
        ("shift_close", "a4"),
        ("daily_close", "a4"),
        ("payroll_slip", "a4"),
    )
    for doc_type, paper in cases:
        for orientation in ("portrait", "landscape"):
            body = svc.default_body(doc_type, paper, "pdf")
            body["orientation"] = orientation
            data = build_sample_pdf(doc_type, paper, "pdf", body)
            with fitz.open(stream=data, filetype="pdf") as doc:
                assert doc.page_count >= 1
                rect = doc[0].rect
                if orientation == "landscape":
                    assert rect.width > rect.height, (doc_type, paper, rect)
                    assert abs(rect.width - max(rect.width, rect.height)) < 0.01
                else:
                    assert rect.height > rect.width, (doc_type, paper, rect)
                if paper in ("a4", "letter"):
                    expected_long = 841.89 if paper == "a4" else 792.0
                    assert abs(max(rect.width, rect.height) - expected_long) < 1.5
                elif paper == "a5":
                    assert abs(max(rect.width, rect.height) - 595.28) < 1.5


def test_sales_order_landscape_keeps_free_positions_and_elements_in_new_canvas(tmp_path):
    body = svc.default_body("sales_order", "a4", "pdf")
    body["orientation"] = "landscape"
    body["positions"] = {
        "header": {"x_mm": 0, "y_mm": 0, "w_mm": 250, "h_mm": 28},
        "items": {"x_mm": 0, "y_mm": 40, "w_mm": 260, "h_mm": 70},
    }
    body["elements"] = [
        {"id": "land_tag", "type": "text", "text": "LANDSCAPE MARK", "x_mm": 235, "y_mm": 120, "w_mm": 30, "h_mm": 8, "font_size": 9}
    ]
    layout = svc.validate_body(body, doc_type="sales_order", paper="a4", renderer="pdf")
    path = _render_order(tmp_path / "landscape.pdf", item_count=2, layout=layout)
    with fitz.open(path) as doc:
        page = doc[0]
        assert page.rect.width > page.rect.height
        text = page.get_text()
        assert "LANDSCAPE MARK" in text
        assert "FORMA LIBRE" in text
