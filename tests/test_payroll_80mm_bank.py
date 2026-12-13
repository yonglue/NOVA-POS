"""80mm 工资条与银行 TXT：窄版不截断、付款文件可核对、导出有审计。"""
from decimal import Decimal

import fitz
from sqlmodel import select

from app.models import Employee, PayrollBankExport, PayrollPayslipIssue, PayrollProfile


def _seed(client, session, *, count=1, approve=True, start="2026-11-01", end="2026-11-21"):
    from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters

    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=count)
    employees = session.exec(select(Employee).order_by(Employee.employee_code)).all()[:count]
    res = client.post(
        "/api/payroll/periods",
        json={
            "period_start": start,
            "period_end": end,
            "employee_ids": [employee.id for employee in employees],
            "bcv_rate": 100,
        },
    )
    assert res.status_code == 200, res.text
    pid = res.json()["id"]
    if approve:
        assert client.put(f"/api/payroll/periods/{pid}", json={"status": "APPROVED"}).status_code == 200
    return pid, client.get(f"/api/payroll/periods/{pid}").json()


def _set_bank_data(session, codes):
    for code in codes:
        employee = session.exec(select(Employee).where(Employee.employee_code == code)).one()
        employee.id_number = f"V-{employee.id:08d}"
        profile = session.exec(select(PayrollProfile).where(PayrollProfile.employee_id == employee.id)).one()
        profile.bank_name = "Banco de Venezuela"
        profile.bank_account = f"0102{employee.id:016d}"
        profile.account_holder = employee.full_name
        profile.payment_method = "TRANSFER"
        session.add(employee)
        session.add(profile)
    session.commit()


def test_80mm_payslip_is_narrow_and_keeps_all_concepts(client, session):
    pid, period = _seed(client, session, count=1)
    item = period["items"][0]
    res = client.get(f"/api/payroll/periods/{pid}/items/{item['id']}/payslip80")
    assert res.status_code == 200, res.text
    assert res.headers["x-payslip-template"] == "80MM_V1"
    assert res.headers["x-payslip-copy"] == "1"
    assert "recibo80_DEMO-001_2026-11-01.pdf" in res.headers.get("content-disposition", "")
    doc = fitz.open(stream=res.content, filetype="pdf")
    assert doc.page_count == 1
    page = doc[0]
    assert abs(page.rect.width - 80 * 72 / 25.4) < 2
    text = page.get_text()
    assert "RECIBO DE PAGO" in text
    assert "ORIGINAL — TRABAJADOR" in text
    assert "NETO A PAGAR" in text
    assert "Total asignaciones" in text
    assert "Total deducciones" in text
    assert "No calcula ISLR" in text
    issue = session.exec(
        select(PayrollPayslipIssue).where(PayrollPayslipIssue.item_id == item["id"])
    ).one()
    assert issue.template_version == "80MM_V1"


def test_80mm_payslip_keeps_foreign_currency_net(client, session):
    pid, period = _seed(client, session, count=10, start="2026-10-01", end="2026-10-21", approve=False)
    item = next(row for row in period["items"] if row["employee_code"] == "DEMO-009")
    res = client.get(f"/api/payroll/periods/{pid}/items/{item['id']}/payslip80")
    assert res.status_code == 200, res.text
    text = fitz.open(stream=res.content, filetype="pdf")[0].get_text()
    assert "$ 135.48" in text
    assert "Bs 1,653.99" in text
    assert "Total asignaciones: Bs 1,693.50 · $ 135.48" in text
    assert "Bs 15,241.50" not in text


def test_bank_txt_ves_is_reconcilable_and_audited(client, session):
    pid, period = _seed(client, session, count=3)
    _set_bank_data(session, ["DEMO-001", "DEMO-002", "DEMO-003"])
    res = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("text/plain")
    assert res.headers["x-bank-txt-count"] == "3"
    assert len(res.headers["x-bank-txt-sha256"]) == 64
    body = res.text
    lines = body.strip().splitlines()
    assert lines[0] == "TOSERP;NOMINA_VE;TOS_NOMINA_VE_V1"
    assert lines[1].startswith("EMPRESA;")
    assert "MONEDA;VES" in body
    assert "REGISTROS;3" in body
    details = [line for line in lines if line.startswith("DETALLE;")]
    assert len(details) == 3
    assert all("Banco de Venezuela" in line for line in details)
    assert all("V-" in line for line in details)
    header_total = Decimal(next(line for line in lines if line.startswith("TOTAL;")).split(";")[1])
    detail_total = sum(Decimal(line.split(";")[7]) for line in details)
    assert header_total == detail_total == Decimal(res.headers["x-bank-txt-total"])
    audit = session.exec(select(PayrollBankExport).where(PayrollBankExport.period_id == pid)).one()
    assert audit.currency == "VES"
    assert audit.row_count == 3
    assert float(audit.total_amount) == float(header_total)
    assert audit.sha256 == res.headers["x-bank-txt-sha256"]


def test_bank_txt_each_export_leaves_its_own_audit_row(client, session):
    """导出是留痕动作：同一期间导两次就有两条记录，内容哈希一致。"""
    pid, _period = _seed(client, session, count=2)
    _set_bank_data(session, ["DEMO-001", "DEMO-002"])

    first = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    second = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    assert first.status_code == second.status_code == 200

    session.expire_all()
    rows = session.exec(
        select(PayrollBankExport)
        .where(PayrollBankExport.period_id == pid)
        .order_by(PayrollBankExport.id)
    ).all()
    assert len(rows) == 2
    assert {row.sha256 for row in rows} == {first.headers["x-bank-txt-sha256"]}

    listing = client.get(f"/api/payroll/periods/{pid}/bank-exports")
    assert listing.status_code == 200
    body = listing.json()
    assert [row["id"] for row in body] == [row.id for row in reversed(rows)]
    assert body[0]["row_count"] == int(first.headers["x-bank-txt-count"])
    assert body[0]["sha256"] == first.headers["x-bank-txt-sha256"]


def test_bank_txt_draft_rejection_leaves_no_audit_row(client, session):
    """未审批直接拒绝，且不能在拒绝路径上写留痕。"""
    pid, _period = _seed(client, session, count=1, approve=False)
    res = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    assert res.status_code == 400
    session.expire_all()
    assert session.exec(select(PayrollBankExport)).all() == []


def test_bank_txt_empty_rejection_leaves_no_audit_row(client, session):
    """没有可转账行时返回 400，同样不留痕。"""
    pid, _period = _seed(client, session, count=1)
    res = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    assert res.status_code == 400
    session.expire_all()
    assert session.exec(select(PayrollBankExport)).all() == []


def test_bank_txt_usd_only_includes_usd_net(client, session):
    pid, _period = _seed(client, session, count=10, start="2026-10-01", end="2026-10-21")
    _set_bank_data(session, [f"DEMO-{index:03d}" for index in range(1, 11)])
    res = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=USD")
    assert res.status_code == 200, res.text
    details = [line for line in res.text.strip().splitlines() if line.startswith("DETALLE;")]
    assert len(details) == int(res.headers["x-bank-txt-count"])
    assert len(details) >= 1
    assert "MONEDA;USD" in res.text
    assert "135.48" in res.text
    assert "DEMO-009" in res.text
    assert all(line.split(";")[8] == "USD" for line in details)
    assert sum(Decimal(line.split(";")[7]) for line in details) == Decimal(res.headers["x-bank-txt-total"])


def test_80mm_payslip_does_not_truncate_many_concepts(client, session, tmp_path):
    from types import SimpleNamespace
    from app.models import PayrollItem, PayrollItemComponent
    from app.services.config_service import read_system_settings
    from app.services.doc_pdf import build_payroll_slip_80mm_pdf

    _pid, period = _seed(client, session, count=1)
    item_payload = period["items"][0]
    real_item = session.get(PayrollItem, item_payload["id"])
    period_row = session.get(__import__("app.models", fromlist=["PayrollPeriod"]).PayrollPeriod, period["id"])
    components = session.exec(
        select(PayrollItemComponent).where(PayrollItemComponent.item_id == real_item.id)
    ).all()
    extras = [
        SimpleNamespace(
            kind="EARNING",
            name=f"Concepto adicional {i:02d}",
            code=f"X{i}",
            currency="VES",
            amount_ves=1.0,
            amount_usd=0.0,
        )
        for i in range(1, 21)
    ]
    out = tmp_path / "recibo80_many.pdf"
    build_payroll_slip_80mm_pdf(
        pdf_path=str(out),
        period=period_row,
        item=real_item,
        components=list(components) + extras,
        settings=read_system_settings(session),
        operator_label="admin",
    )
    doc = fitz.open(out)
    assert doc.page_count == 1
    assert doc[0].rect.height > 150 * 72 / 25.4
    assert "Concepto adicional 20" in doc[0].get_text()


def test_bank_txt_skips_cash_or_missing_bank_rows(client, session):
    pid, _period = _seed(client, session, count=1)
    res = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    assert res.status_code == 400
    assert "transferibles" in res.json()["detail"]


def test_bank_txt_rejects_draft_period(client, session):
    pid, _period = _seed(client, session, count=1, approve=False)
    res = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=VES")
    assert res.status_code == 400
    assert "Aprueba" in res.json()["detail"]


def test_bank_txt_rejects_unknown_currency(client, session):
    pid, _period = _seed(client, session, count=1)
    res = client.get(f"/api/payroll/periods/{pid}/bank-txt?currency=EUR")
    assert res.status_code == 400


def test_80mm_copy_number_is_independent_from_a4(client, session):
    pid, period = _seed(client, session, count=1)
    item = period["items"][0]
    a4 = client.get(f"/api/payroll/periods/{pid}/items/{item['id']}/payslip")
    assert a4.status_code == 200
    assert a4.headers["x-payslip-copy"] == "1"
    small = client.get(f"/api/payroll/periods/{pid}/items/{item['id']}/payslip80")
    assert small.status_code == 200
    assert small.headers["x-payslip-copy"] == "1"
    a4_issues = client.get(
        f"/api/payroll/periods/{pid}/items/{item['id']}/payslip/issues?template=A4_2UP_V2"
    ).json()
    assert len(a4_issues) == 1
    assert a4_issues[0]["template_version"] == "A4_2UP_V2"
    small_issues = client.get(
        f"/api/payroll/periods/{pid}/items/{item['id']}/payslip/issues?template=80MM_V1"
    ).json()
    assert len(small_issues) == 1
    assert small_issues[0]["template_version"] == "80MM_V1"
