"""G4：其余单据（客户对账单 / 班结 Z / 日结 / 工资条）接入模板后的金样回归。

默认模板（layout=None）与改造前一致、不报错；自定义模板的区块开关与
页脚文本在真实 PDF 上生效。
"""

from __future__ import annotations

import types
from datetime import date, datetime
from zoneinfo import ZoneInfo

import fitz

from app.services import print_templates as svc
from app.services.client_statement_pdf import generate_client_statement
from app.services.doc_pdf import (
    build_daily_close_pdf,
    build_payroll_slip_pdf,
    build_shift_close_pdf,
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


def _text(path):
    with fitz.open(path) as doc:
        return "\n".join(page.get_text() for page in doc)


def _layout(doc_type, mutations):
    body = svc.default_body(doc_type, "a4", "pdf")
    for block in body["blocks"]:
        spec = mutations.get(block["type"])
        if not spec:
            continue
        for key, value in spec.items():
            if key == "enabled":
                block["enabled"] = value
            else:
                block["options"][key] = value
    return svc.validate_body(body, doc_type=doc_type, paper="a4", renderer="pdf")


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


def test_g4_shift_close_default_and_template(tmp_path):
    default_path = str(tmp_path / "z_default.pdf")
    build_shift_close_pdf(
        pdf_path=default_path,
        record=_shift_record(),
        settings=_settings(),
        operator_label="admin",
    )
    text = _text(default_path)
    assert "ACTA DE CIERRE DE CAJA" in text
    assert "Faltante" in text
    assert "Contado por" in text

    custom_path = str(tmp_path / "z_custom.pdf")
    layout = _layout(
        "shift_close",
        {
            "signatures": {"enabled": False},
            "footer": {"enabled": True, "text": "Plantilla propia Z"},
        },
    )
    build_shift_close_pdf(
        pdf_path=custom_path,
        record=_shift_record(),
        settings=_settings(),
        operator_label="admin",
        layout=layout,
    )
    custom = _text(custom_path)
    assert "Plantilla propia Z" in custom
    assert "Contado por" not in custom


def test_g4_daily_close_default_and_template(tmp_path):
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
    default_path = str(tmp_path / "day_default.pdf")
    build_daily_close_pdf(
        pdf_path=default_path,
        date="2026-12-23",
        rows=rows,
        totals=totals,
        settings=_settings(),
    )
    text = _text(default_path)
    assert "ACTA DE CIERRE DIARIO" in text
    assert "Ana" in text

    custom_path = str(tmp_path / "day_custom.pdf")
    layout = _layout(
        "daily_close",
        {"items": {"enabled": False}, "footer": {"enabled": True, "text": "Resumen diario propio"}},
    )
    build_daily_close_pdf(
        pdf_path=custom_path,
        date="2026-12-23",
        rows=rows,
        totals=totals,
        settings=_settings(),
        layout=layout,
    )
    custom = _text(custom_path)
    assert "Resumen diario propio" in custom
    assert "Ana" not in custom


def _payroll_inputs():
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
    return period, item, components


def test_g4_payroll_slip_default_and_template(tmp_path):
    period, item, components = _payroll_inputs()
    default_path = str(tmp_path / "payslip_default.pdf")
    build_payroll_slip_pdf(
        pdf_path=default_path,
        period=period,
        item=item,
        components=components,
        settings=_settings(),
        operator_label="admin",
    )
    text = _text(default_path)
    assert "RECIBO DE PAGO" in text
    assert "Luis Perez" in text
    assert "NETO A PAGAR" in text
    assert "Operador:" in text

    custom_path = str(tmp_path / "payslip_custom.pdf")
    layout = _layout(
        "payroll_slip",
        {
            "header": {"show_company": False},
            "items": {"enabled": False},
            "totals": {"enabled": False},
            "signatures": {"enabled": False},
            "footer": {"enabled": True, "text": "Recibo propio nomina"},
        },
    )
    build_payroll_slip_pdf(
        pdf_path=custom_path,
        period=period,
        item=item,
        components=components,
        settings=_settings(),
        operator_label="admin",
        layout=layout,
    )
    custom = _text(custom_path)
    assert "Recibo propio nomina" in custom
    assert "VALERY C.A." not in custom
    assert "Concepto" not in custom
    assert "NETO A PAGAR" not in custom
    assert "Firma del trabajador" not in custom
    assert "Operador:" in custom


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


def _statement_inputs():
    client = types.SimpleNamespace(
        client_code="C001",
        name="Cliente Prueba",
        store_name="Bodega Prueba",
        rif_or_cedula="V-12345678",
        address="Av. Bolivar, Valera",
        phone="+58 414-1234567",
        debt=75.0,
    )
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
    return client, [order]


def test_g4_client_statement_default_and_template():
    client, orders = _statement_inputs()
    session = _StubSession(_settings())

    default_pdf = generate_client_statement(client, orders, [], lang="es", db_session=session)
    with fitz.open(stream=default_pdf, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Estado de Cuenta de Cobro" in text
    assert "000532" in text
    assert "Deuda Total" in text

    layout = _layout(
        "client_statement",
        {
            "items": {"enabled": False},
            "totals": {"enabled": False},
            "footer": {"enabled": True, "text": "Pie de estado propio"},
        },
    )
    custom_pdf = generate_client_statement(client, orders, [], lang="es", db_session=session, layout=layout)
    with fitz.open(stream=custom_pdf, filetype="pdf") as doc:
        custom = "\n".join(page.get_text() for page in doc)
    assert "Pie de estado propio" in custom
    assert "000532" not in custom
    assert "Deuda Total" not in custom


def test_g4_client_statement_header_title_date_switches():
    client, orders = _statement_inputs()
    session = _StubSession(_settings())
    layout = _layout(
        "client_statement",
        {"header": {"show_title": False, "show_date": False}},
    )
    pdf = generate_client_statement(client, orders, [], lang="es", db_session=session, layout=layout)
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Estado de Cuenta de Cobro" not in text
    assert "Fecha de Emisión" not in text
    # 其余区块仍在
    assert "000532" in text
    assert "Deuda Total" in text


def test_g4_client_statement_columns_totals_and_page_numbers_switches():
    client, orders = _statement_inputs()
    session = _StubSession(_settings())
    default_pdf = generate_client_statement(client, orders, [], lang="es", db_session=session)
    with fitz.open(stream=default_pdf, filetype="pdf") as doc:
        default_text = "\n".join(page.get_text() for page in doc)
    assert "Vencimiento" in default_text
    assert "Pagado" in default_text
    assert "Monto Vencido" in default_text
    assert "Página 1 de 1" in default_text

    layout = _layout(
        "client_statement",
        {
            "items": {
                "show_due_date": False,
                "show_days_overdue": False,
                "show_paid": False,
            },
            "totals": {"show_overdue": False},
            "footer": {"show_page_numbers": False},
        },
    )
    pdf = generate_client_statement(client, orders, [], lang="es", db_session=session, layout=layout)
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Vencimiento" not in text
    assert "Pagado" not in text
    assert "Monto Vencido" not in text
    assert "Deuda Total" in text
    assert "Página" not in text
    assert "000532" in text


def test_g4_payroll_slip_extra_switches(tmp_path):
    period, item, components = _payroll_inputs()
    layout = _layout(
        "payroll_slip",
        {
            "header": {"show_doc_no": False},
            "items": {"show_employer_contributions": False},
            "totals": {"show_payment_status": False},
            "signatures": {"left_label": "Recibi conforme", "right_label": "Pagado por"},
        },
    )
    path = str(tmp_path / "payslip_extra.pdf")
    build_payroll_slip_pdf(
        pdf_path=path,
        period=period,
        item=item,
        components=components,
        settings=_settings(),
        operator_label="admin",
        layout=layout,
    )
    text = _text(path)
    assert "RECIBO DE PAGO" in text
    assert "Recibi conforme" in text
    assert "Pagado por" in text
    assert "Firma del trabajador" not in text
    assert "Aportes patronales" not in text
    assert "Estado del pago" not in text


def test_g4_report_column_notes_and_signature_switches(tmp_path):
    layout = _layout(
        "shift_close",
        {
            "items": {
                "show_system": False,
                "show_real": False,
                "show_difference": False,
            },
            "notes": {"text": "Nota adicional de cierre"},
            "signatures": {"first_label": "Cajero respons.", "third_label": "Gerente"},
        },
    )
    path = str(tmp_path / "z_cols.pdf")
    build_shift_close_pdf(
        pdf_path=path,
        record=_shift_record(),
        settings=_settings(),
        operator_label="admin",
        layout=layout,
    )
    text = _text(path)
    assert "Canal" in text
    assert "Efectivo USD" in text
    assert "95.00" not in text
    assert "Nota adicional de cierre" in text
    assert "Cajero respons." in text
    assert "Gerente" in text
    assert "Revisado por" in text
    assert "Contado por" not in text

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
    day_layout = _layout(
        "daily_close",
        {
            "items": {
                "show_cashier": False,
                "show_closed_at": False,
                "show_system": False,
                "show_real": False,
                "show_difference": False,
            }
        },
    )
    day_path = str(tmp_path / "day_cols.pdf")
    build_daily_close_pdf(
        pdf_path=day_path,
        date="2026-12-23",
        rows=rows,
        totals=totals,
        settings=_settings(),
        layout=day_layout,
    )
    day_text = _text(day_path)
    assert "Turno" in day_text
    assert "Z-7" in day_text
    assert "Cajero" not in day_text
    assert "Sistema USD" not in day_text
    assert "Real USD" not in day_text
    assert "\nDiferencia\n" not in day_text


def test_statement_title_date_format_client_fields_and_overdue_highlight():
    client, orders = _statement_inputs()
    session = _StubSession(_settings())

    default_pdf = generate_client_statement(client, orders, [], lang="es", db_session=session)
    overdue_days = str(
        (datetime.now(ZoneInfo("America/Caracas")).date() - date(2026, 12, 1)).days
    )
    with fitz.open(stream=default_pdf, filetype="pdf") as doc:
        colors = [
            span["color"]
            for page in doc
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["text"].strip() == overdue_days
        ]
    assert 16711680 in colors  # 默认逾期天数标红

    layout = _layout(
        "client_statement",
        {
            "header": {"title_text": "Estado Personalizado", "date_format": "DD/MM/YYYY"},
            "parties": {"show_client_address": False, "show_client_phone": False},
            "items": {"highlight_overdue": False},
        },
    )
    custom_pdf = generate_client_statement(client, orders, [], lang="es", db_session=session, layout=layout)
    with fitz.open(stream=custom_pdf, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
        colors = [
            span["color"]
            for page in doc
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["text"].strip() == "23"
        ]
    assert "Estado Personalizado" in text
    assert "Estado de Cuenta de Cobro" not in text
    assert "20/11/2026" in text
    assert "01/12/2026" in text
    assert "2026-11-20" not in text
    assert "Av. Bolivar, Valera" not in text
    assert "+58 414-1234567" not in text
    assert "C001" in text and "V-12345678" in text
    assert 16711680 not in colors  # 关闭标红后不再出现红字

    dashed = _layout("client_statement", {"header": {"date_format": "DD-MM-YYYY"}})
    dash_pdf = generate_client_statement(client, orders, [], lang="es", db_session=session, layout=dashed)
    with fitz.open(stream=dash_pdf, filetype="pdf") as doc:
        dash_text = "\n".join(page.get_text() for page in doc)
    assert "20-11-2026" in dash_text
    assert "01-12-2026" in dash_text


def test_payroll_slip_columns_header_fields_and_net_emphasis(tmp_path):
    period, item, components = _payroll_inputs()
    default_path = str(tmp_path / "slip_default.pdf")
    build_payroll_slip_pdf(
        pdf_path=default_path,
        period=period,
        item=item,
        components=components,
        settings=_settings(),
        operator_label="admin",
    )
    default_text = _text(default_path)
    for header in ("Concepto", "Asig. Bs", "Asig. USD", "Ded. Bs", "Ded. USD"):
        assert header in default_text
    assert "Valera, Trujillo" in default_text
    assert "Tel: +58 271-0000000" in default_text
    assert "NETO A PAGAR" in default_text

    mm = 72 / 25.4
    with fitz.open(default_path) as doc:
        bands = [
            d
            for page in doc
            for d in page.get_drawings()
            if d.get("fill") and abs(d["rect"].height - 10.5 * mm) < 1 and d["rect"].width > 150 * mm
        ]
    assert len(bands) == 2  # 上下两份都有净额强调底色带

    layout = _layout(
        "payroll_slip",
        {
            "header": {"show_address": False, "show_phone": False},
            "items": {"show_asig_bs": False, "show_ded_bs": False},
            "totals": {"emphasize_net": False},
        },
    )
    custom_path = str(tmp_path / "slip_custom.pdf")
    build_payroll_slip_pdf(
        pdf_path=custom_path,
        period=period,
        item=item,
        components=components,
        settings=_settings(),
        operator_label="admin",
        layout=layout,
    )
    text = _text(custom_path)
    assert "Asig. Bs" not in text
    assert "Ded. Bs" not in text
    assert "Asig. USD" in text
    assert "Ded. USD" in text
    assert "Valera, Trujillo" not in text
    assert "+58 271-0000000" not in text
    assert "Total asignaciones Bs" not in text
    assert "Total deducciones Bs" not in text
    assert "Total asignaciones USD" in text
    assert "NETO A PAGAR" in text
    with fitz.open(custom_path) as doc:
        bands = [
            d
            for page in doc
            for d in page.get_drawings()
            if d.get("fill") and abs(d["rect"].height - 10.5 * mm) < 1 and d["rect"].width > 150 * mm
        ]
    assert len(bands) == 0


def test_g4_report_totals_meta_and_fiscal_summary_switches(tmp_path):
    shift_path = str(tmp_path / "z_switches.pdf")
    shift_layout = _layout(
        "shift_close",
        {
            "meta": {"show_closing": False, "show_internal_note": False},
            "parties": {"show_fiscal_base": False, "show_fiscal_iva": False},
            "totals": {"show_bcv_rate": False, "show_opening_float": False},
        },
    )
    build_shift_close_pdf(
        pdf_path=shift_path,
        record=_shift_record(),
        settings=_settings(),
        operator_label="admin",
        layout=shift_layout,
    )
    shift_text = _text(shift_path)
    assert "Apertura:" in shift_text
    assert "Cierre:" not in shift_text
    assert "Operador: Ana / Cerró:" in shift_text
    assert "arqueo de caja" not in shift_text
    assert "Tasa BCV" not in shift_text
    assert "Ventas del día (USD)" in shift_text
    assert "Diferencia total" in shift_text
    assert "Base imponible:" not in shift_text
    assert "IVA:" not in shift_text
    assert "IGTF:" in shift_text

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
    day_path = str(tmp_path / "day_switches.pdf")
    day_layout = _layout(
        "daily_close",
        {
            "meta": {
                "show_operation_date": False,
                "show_issued_at": False,
                "show_closed_shifts": False,
            },
            "parties": {"show_daily_sales": False, "show_fiscal_igtf": False},
            "totals": {
                "show_shifts": False,
                "show_system_total": False,
                "show_real_total": False,
            },
        },
    )
    build_daily_close_pdf(
        pdf_path=day_path,
        date="2026-12-23",
        rows=rows,
        totals=totals,
        settings=_settings(),
        layout=day_layout,
    )
    day_text = _text(day_path)
    assert "Fecha de operación:" not in day_text
    assert "Emitido:" not in day_text
    assert "Turnos cerrados:" not in day_text
    assert "Ventas del día:" not in day_text
    assert "Base imponible:" in day_text
    assert "IVA:" in day_text
    assert "IGTF:" not in day_text
    assert "Turnos consolidados" not in day_text
    assert "Sistema total" not in day_text
    assert "Real total" not in day_text
    assert "Diferencia total" in day_text


def test_g4_client_statement_columns_config_reorder_hide_rename():
    client, orders = _statement_inputs()
    session = _StubSession(_settings())
    layout = _layout(
        "client_statement",
        {
            "items": {
                "columns": [
                    {"key": "order_no", "visible": True, "width": 0, "align": "auto", "label": ""},
                    {"key": "date", "visible": True, "width": 0, "align": "auto", "label": ""},
                    {"key": "due_date", "visible": True, "width": 0, "align": "auto", "label": "Vence"},
                    {"key": "days_overdue", "visible": False, "width": 0, "align": "auto", "label": ""},
                    {"key": "total", "visible": True, "width": 0, "align": "auto", "label": "Monto total"},
                    {"key": "paid", "visible": False, "width": 0, "align": "auto", "label": ""},
                    {"key": "pending", "visible": True, "width": 0, "align": "auto", "label": ""},
                ]
            }
        },
    )
    pdf = generate_client_statement(client, orders, [], lang="es", db_session=session, layout=layout)
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        text = "\n".join(page.get_text() for page in doc)
    assert "Monto total" in text
    assert "Vence" in text
    assert "Días" not in text and "Pagado" not in text
    assert "Vencimiento" not in text

def test_payroll_slip_column_config_and_custom_title(tmp_path):
    period, item, components = _payroll_inputs()
    body = svc.default_body("payroll_slip", "a4", "pdf")
    blocks = {b["type"]: b for b in body["blocks"]}
    blocks["header"]["options"]["title_text"] = "RECIBO PERSONALIZADO"
    blocks["items"]["options"]["row_height_mm"] = 8
    blocks["items"]["options"]["header_height_mm"] = 7
    cols = blocks["items"]["options"]["columns"]
    by_key = {c["key"]: c for c in cols}
    by_key["concept"]["label"] = "Rubro"
    by_key["asig_bs"]["visible"] = False
    by_key["asig_usd"]["width"] = 40
    by_key["ded_bs"]["align"] = "center"
    blocks["items"]["options"]["columns"] = [
        by_key["asig_usd"], by_key["concept"], by_key["ded_bs"],
        by_key["ded_usd"], by_key["asig_bs"],
    ]
    layout = svc.validate_body(body, doc_type="payroll_slip", paper="a4", renderer="pdf")
    path = str(tmp_path / "payslip_columns.pdf")
    build_payroll_slip_pdf(
        pdf_path=path,
        period=period,
        item=item,
        components=components,
        settings=_settings(),
        operator_label="admin",
        layout=layout,
    )
    text = _text(path)
    assert "RECIBO PERSONALIZADO" in text
    assert "RECIBO DE PAGO" not in text
    assert "Rubro" in text
    assert "Concepto" not in text
    assert "Asig. Bs" not in text
    assert "Total asignaciones Bs" not in text
    assert "Total asignaciones USD" in text
    with fitz.open(path) as doc:
        page = doc[0]
        usd_rect = page.search_for("Asig. USD")
        rubro_rect = page.search_for("Rubro")
    assert usd_rect and rubro_rect
    assert usd_rect[0].x0 < rubro_rect[0].x0  # 列顺序跟随配置


def test_pdf_header_title_page_margin_and_row_heights(tmp_path):
    default_path = str(tmp_path / "z_default.pdf")
    build_shift_close_pdf(
        pdf_path=default_path,
        record=_shift_record(),
        settings=_settings(),
        operator_label="admin",
    )
    layout = _layout(
        "shift_close",
        {
            "header": {"title_text": "ACTA PERSONALIZADA", "page_margin_mm": 20},
            "items": {"row_height_mm": 10, "header_height_mm": 8},
        },
    )
    custom_path = str(tmp_path / "z_custom.pdf")
    build_shift_close_pdf(
        pdf_path=custom_path,
        record=_shift_record(),
        settings=_settings(),
        operator_label="admin",
        layout=layout,
    )
    default_text = _text(default_path)
    custom_text = _text(custom_path)
    assert "ACTA DE CIERRE DE CAJA" in default_text
    assert "ACTA PERSONALIZADA" in custom_text
    assert "ACTA DE CIERRE DE CAJA" not in custom_text

    def first_gap(path):
        with fitz.open(path) as doc:
            page = doc[0]
            head = page.search_for("Canal")
            rows = page.search_for("Efectivo USD")
            assert head and rows
            head_rect = head[0]
            below = [r for r in rows if r.y0 > head_rect.y1]
            assert below
            return head_rect.x0, min(r.y0 for r in below) - head_rect.y1

    default_x, default_gap = first_gap(default_path)
    custom_x, custom_gap = first_gap(custom_path)
    assert custom_x > default_x + 5  # 20mm 边距大于默认 16mm
    assert custom_gap > default_gap + 5  # 表头/行高增大
