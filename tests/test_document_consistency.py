"""A4 单据一致性：报价单客户 RIF 字段、订单付款标签 mixto、报价单列对齐与订单一致。"""
import json
import types

import fitz

from app.services.doc_pdf import ITEM_COLUMNS, build_order_pdf
from app.services.quotation_pdf import build_quotation_pdf


class _Item:
    def __init__(self, oem="P1", name="Servicio", price=10.0, quantity=1, unit_label=""):
        self.oem = oem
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
