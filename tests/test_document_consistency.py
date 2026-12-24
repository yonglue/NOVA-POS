"""A4 单据一致性：报价单客户 RIF 字段、订单付款标签 mixto、报价单列对齐与订单一致。"""
import json
import types

import fitz

from app.services.doc_pdf import ITEM_COLUMNS, build_order_pdf
from app.services.quotation_pdf import build_quotation_pdf


class _Item:
    def __init__(self, code="P1", name="Servicio", price=10.0, quantity=1, unit_label=""):
        self.code = code
        self.name = name
        self.price = price
        self.quantity = quantity
        self.unit_label = unit_label
        self.subtotal = price * quantity


def _settings():
    return types.SimpleNamespace(
        company_name="VALERY C.A.",
        rif="J-12345678-9",
        address="Valera",
        phone="+58 271-0000000",
        email="a@b.com",
        issuer_phone="+58 414-0000000",
    )


def _client():
    return types.SimpleNamespace(
        client_code="C001",
        name="Cliente Prueba",
        rif_or_cedula="V-12345678",
        address="Av. Bolivar",
        phone="+58 414-1234567",
    )


def test_quotation_pdf_uses_client_rif_or_cedula(tmp_path):
    path = tmp_path / "quote.pdf"
    build_quotation_pdf(
        pdf_path=str(path),
        quotation_no="QT-TEST-1",
        client_name="Cliente Prueba",
        client_obj=_client(),
        items=[_Item()],
        total_usd=10.0,
        total_bs=1000.0,
        lang="es",
        settings=_settings(),
        vendor_name="admin",
    )
    text = fitz.open(path)[0].get_text()
    assert "V-12345678" in text
    assert "RIF: -" not in text


def test_order_pdf_prints_mixto_payment_label(tmp_path):
    order = types.SimpleNamespace(
        order_no="D-MIXTO-1",
        client_name="Cliente Prueba",
        bcv_rate=100.0,
        total_usd=10.0,
        total_bs=1000.0,
        base_amount_usd=10.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        gross_amount_usd=10.0,
        discount_amount_usd=0.0,
        client_discount_percent=0.0,
        payment_splits=json.dumps({"mixto": 10.0}),
        payment_reference="",
        change_usd=0.0,
        created_at=None,
    )
    path = tmp_path / "order.pdf"
    build_order_pdf(
        pdf_path=str(path),
        order=order,
        items=[_Item()],
        client_obj=_client(),
        settings=_settings(),
        vendor_name="admin",
        lang="es",
    )
    text = fitz.open(path)[0].get_text()
    assert "Pago Mixto" in text


def test_quotation_item_columns_align_like_order():
    aligns = {label: align for label, _, align in ITEM_COLUMNS}
    assert aligns["P. Unit."] == "center"
    assert aligns["Total"] == "center"


def test_quotation_pdf_layout_aligns_with_forma_libre(tmp_path):
    path = tmp_path / "quote-layout.pdf"
    items = [
        _Item(code=f"P{i:02d}", name=f"Producto {i}", unit_label="Caja")
        for i in range(1, 27)
    ]
    build_quotation_pdf(
        pdf_path=str(path),
        quotation_no="QT-LAYOUT-1",
        client_name="Cliente Prueba",
        client_obj=_client(),
        items=items,
        total_usd=260.0,
        total_bs=26000.0,
        lang="es",
        settings=_settings(),
        vendor_name="admin",
    )
    doc = fitz.open(path)
    assert len(doc) == 2
    first = doc[0].get_text()
    # 标题区保持报价单自身：COTIZACIÓN，不改 FORMA LIBRE
    assert "COTIZACIÓN" in first
    assert "FORMA LIBRE" not in first
    # 6 列明细（含序号）、客户/公司 5 行结构
    for header in ("Item", "Código", "Descripción", "P. Unit.", "Cant.", "Total"):
        assert header in first
    assert "Código: C001" in first
    assert "Tel. vendedor: +58 414-0000000" in first
    assert "1\nP01\nProducto 1" in first
    # 每页固定页底汇总与条件块，不显示页码
    for page in doc:
        text = page.get_text()
        assert "TOTAL USD:" in text
        assert "TOTAL BS:" in text
        assert "CONDICIONES" in text
        assert "Precios sujetos a disponibilidad" in text
        assert "Página" not in text
        assert "IVA" not in text
        assert "PAGOS" not in text
    assert doc[1].get_text().count("Producto ") == 1
