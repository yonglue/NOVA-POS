"""设置页「试打样张」：用固定假数据按给定模板 body 生成一份 PDF 样张。

不落账、不占号、不写库。支持全部 PDF 家族单据（a4 / a5 / letter）。
"""

from __future__ import annotations

import json
import os
import tempfile
import types
from datetime import datetime

from app.services import print_templates as svc
from app.services.client_statement_pdf import generate_client_statement
from app.services.control_interno_pdf import build_control_interno_pdf
from app.services.doc_pdf import (
    _fit_pdf_to_paper,
    build_daily_close_pdf,
    build_order_pdf,
    build_payroll_slip_pdf,
    build_purchase_order_pdf,
    build_shift_close_pdf,
)
from app.services.quotation_pdf import build_quotation_pdf

SAMPLE_DOCS = (
    "sales_order",
    "quotation",
    "control_interno",
    "purchase_order",
    "client_statement",
    "shift_close",
    "daily_close",
    "payroll_slip",
)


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
        store_name="Bodega Prueba",
        rif_or_cedula="V-12345678",
        address="Av. Bolivar, Valera",
        phone="+58 414-1234567",
        debt=75.0,
    )


def _items(n=6):
    return [
        types.SimpleNamespace(
            product_code=f"SKU-{i:03d}",
            code=f"SKU-{i:03d}",
            name=f"Producto de prueba {i}",
            unit="UND",
            quantity=i,
            base_qty=i,
            base_price=10.0,
            unit_price=10.0,
            unit_price_usd=10.0,
            price=10.0,
            subtotal=10.0 * i,
            line_total=10.0 * i,
            line_total_usd=10.0 * i,
        )
        for i in range(1, n + 1)
    ]


def _order():
    total = 210.0
    return types.SimpleNamespace(
        order_no="000532",
        client_name="Cliente Prueba",
        bcv_rate=36.5,
        total_usd=total,
        total_bs=total * 36.5,
        base_amount_usd=total,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        gross_amount_usd=total,
        discount_amount_usd=0.0,
        client_discount_percent=0.0,
        payment_splits=json.dumps({"cashUsd": total}),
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


def _purchase_order():
    return types.SimpleNamespace(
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


def _supplier():
    return types.SimpleNamespace(
        name="Proveedor Prueba",
        contact_person="Carlos",
        phone="+58 414-0000000",
        address="Zona Industrial, Valera",
    )


def _shift_record():
    return types.SimpleNamespace(
        id=7,
        bcv_rate_snapshot=36.5,
        system_cash_usd=100,
        actual_cash_usd=95,
        system_cash_bs=1000,
        actual_cash_bs=1000,
        system_pago_movil=0,
        actual_pago_movil=0,
        system_card_pos=0,
        actual_card_pos=0,
        system_biopago=0,
        actual_biopago=0,
        system_transfer_bs=0,
        actual_transfer_bs=0,
        system_zelle=0,
        actual_zelle=0,
        system_usdt=0,
        actual_usdt=0,
        opened_at="2026-12-23 08:00",
        closed_at="2026-12-23 18:00",
        operator="Ana",
        closed_by="Ana",
        authorized_by="",
        difference_reason="Faltante",
        notes="Ninguna",
        opening_float_usd=50,
        opening_float_bs=0,
        total_revenue_usd=200,
        total_base_amount_usd=180,
        total_iva_amount_usd=20,
        total_igtf_amount_usd=0,
    )


class _EmptyExec:
    def all(self):
        return []


class _StubSession:
    def __init__(self, settings):
        self._settings = settings

    def get(self, model, pk):
        return self._settings

    def exec(self, stmt):
        return _EmptyExec()


def build_sample_pdf(
    doc_type: str,
    paper: str,
    renderer: str,
    body: dict | None = None,
) -> bytes:
    """按给定 body（未保存草稿）生成 PDF 样张字节；body 为空用内置默认模板。"""
    if doc_type not in SAMPLE_DOCS:
        raise KeyError(doc_type)
    svc.ensure_combo(doc_type, paper, renderer)
    if body is None:
        body = svc.default_body(doc_type, paper, renderer)
    layout = svc.validate_body(body, doc_type=doc_type, paper=paper, renderer=renderer)
    settings = _settings()
    items = _items()
    work_paper = paper if paper in ("a4", "a5", "letter") else "a4"

    fd, path = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    try:
        if doc_type == "sales_order":
            build_order_pdf(
                pdf_path=path,
                order=_order(),
                items=items,
                client_obj=_client(),
                settings=settings,
                lang="es",
                layout=layout,
                paper=work_paper,
            )
        elif doc_type == "quotation":
            total = 210.0
            build_quotation_pdf(
                pdf_path=path,
                quotation_no="COT-000456",
                client_name="Cliente Prueba",
                client_obj=_client(),
                items=items,
                total_usd=total,
                total_bs=total * 36.5,
                lang="es",
                settings=settings,
                layout=layout,
                paper=work_paper,
            )
        elif doc_type == "control_interno":
            build_control_interno_pdf(
                pdf_path=path,
                order=_order(),
                items=items,
                client_obj=_client(),
                include_preprint=False,
                preprint_settings=settings,
                printed_at=datetime(2026, 12, 23, 10, 0),
                layout=layout,
            )
            if work_paper != "a4":
                _fit_pdf_to_paper(path, work_paper)
        elif doc_type == "purchase_order":
            build_purchase_order_pdf(
                pdf_path=path,
                po=_purchase_order(),
                supplier_obj=_supplier(),
                items=items,
                settings=settings,
                layout=layout,
                paper=work_paper,
            )
        elif doc_type == "shift_close":
            build_shift_close_pdf(
                pdf_path=path,
                record=_shift_record(),
                settings=settings,
                operator_label="admin",
                layout=layout,
            )
            if work_paper != "a4":
                _fit_pdf_to_paper(path, work_paper)
        elif doc_type == "daily_close":
            rows = [
                {
                    "status": "CLOSED",
                    "id": 7,
                    "operator": "Ana",
                    "closed_at": "2026-12-23 18:00",
                    "system_total_usd": 100,
                    "actual_total_usd": 95,
                    "difference_usd": -5,
                }
            ]
            totals = {
                "closed_shift_count": 1,
                "total_revenue_usd": 200,
                "total_base_amount_usd": 180,
                "total_iva_amount_usd": 20,
                "total_igtf_amount_usd": 0,
                "system_total_usd": 100,
                "actual_total_usd": 95,
                "difference_usd": -5,
            }
            build_daily_close_pdf(
                pdf_path=path,
                date="2026-12-23",
                rows=rows,
                totals=totals,
                settings=settings,
                layout=layout,
            )
            if work_paper != "a4":
                _fit_pdf_to_paper(path, work_paper)
        elif doc_type == "payroll_slip":
            period = types.SimpleNamespace(
                id=3,
                calculation_mode="INTERNAL",
                bcv_rate=36.5,
                period_start="2026-12-01",
                period_end="2026-12-15",
            )
            item = types.SimpleNamespace(
                id=9,
                employee_name="Luis Perez",
                employee_code="E001",
                base_salary=100,
                bonus=20,
                currency="USD",
                net_usd=110,
                net_ves=4015,
                net_salary=110,
                payment_status="PAID",
                payment_method="CASH_USD",
                employer_contributions=0,
            )
            components = [
                types.SimpleNamespace(
                    kind="EARNING",
                    name="Salario base",
                    code="BASE",
                    amount_ves=3650,
                    amount_usd=100,
                    currency="USD",
                )
            ]
            build_payroll_slip_pdf(
                pdf_path=path,
                period=period,
                item=item,
                components=components,
                settings=settings,
                operator_label="admin",
                layout=layout,
            )
            if work_paper != "a4":
                _fit_pdf_to_paper(path, work_paper)
        else:  # client_statement（返回 bytes）
            client = _client()
            order = types.SimpleNamespace(
                id=1,
                order_no="000532",
                status="COMPLETED",
                payment_status="UNPAID",
                total_usd=100.0,
                paid_amount_usd=25.0,
                due_date=datetime(2026, 12, 1),
                created_at=datetime(2026, 11, 20),
            )
            data = generate_client_statement(
                client, [order], [], lang="es", db_session=_StubSession(settings), layout=layout
            )
            if work_paper == "a4":
                return data
            with open(path, "wb") as fh:
                fh.write(data)
            _fit_pdf_to_paper(path, work_paper)
        with open(path, "rb") as fh:
            return fh.read()
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
