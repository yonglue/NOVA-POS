"""A4 工资条：单个员工、一页两份、裁切与内容边界。"""
from sqlmodel import select

from app.models import Employee
from app.services.payroll_slips import slip_amount, slip_fit, slip_wrap


class _Canvas:
    def stringWidth(self, text, font, size):
        return len(str(text)) * float(size) * 0.01


def test_shared_slip_format_helpers():
    canvas = _Canvas()
    assert slip_amount(0, "$") == "—"
    assert slip_amount(135.48, "$") == "$ 135.48"
    assert slip_amount(135.48, "") == "135.48"
    assert slip_fit(canvas, "A", "Helvetica", 8, 100) == "A"
    assert isinstance(
        slip_wrap(canvas, "one two three", "Helvetica", 8, 100, max_lines=2),
        list,
    )


def _seed_item(client, session):
    from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters

    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=3)
    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-001")).one()
    period = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-21",
            "employee_ids": [employee.id],
            "bcv_rate": 100,
        },
    )
    assert period.status_code == 200, period.text
    pid = period.json()["id"]
    assert client.put(f"/api/payroll/periods/{pid}", json={"status": "APPROVED"}).status_code == 200
    return pid, client.get(f"/api/payroll/periods/{pid}").json()["items"][0]


def test_individual_payslip_is_one_page_a4_two_copies(client, session):
    import fitz

    pid, item = _seed_item(client, session)
    res = client.get(f"/api/payroll/periods/{pid}/items/{item['id']}/payslip")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF")
    assert len(res.content) > 2000
    assert "recibo_DEMO-001_2026-11-01.pdf" in res.headers.get("content-disposition", "")
    doc = fitz.open(stream=res.content, filetype="pdf")
    assert doc.page_count == 1
    text = doc[0].get_text()
    assert "ORIGINAL — TRABAJADOR" in text
    assert "COPIA — EMPRESA" in text
    assert "LÍNEA DE CORTE" in text
    assert "NETO A PAGAR" in text
    assert "$" not in text


def test_individual_payslip_rejects_unknown_item(client, session):
    pid, _item = _seed_item(client, session)
    res = client.get(f"/api/payroll/periods/{pid}/items/999999/payslip")
    assert res.status_code == 404


def test_prorated_foreign_bonus_component_matches_net_usd(client, session):
    from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters

    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=10)
    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-009")).one()
    res = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-10-01",
            "period_end": "2026-10-21",
            "employee_ids": [employee.id],
            "bcv_rate": 100,
        },
    )
    assert res.status_code == 200, res.text
    pid = res.json()["id"]
    item = client.get(f"/api/payroll/periods/{pid}").json()["items"][0]
    assert round(item["net_usd"], 2) == 135.48
    components = item.get("components") or []
    bonus = next(c for c in components if c["code"] == "BONO_EXTRANJERO")
    assert round(float(bonus["amount_usd"]), 2) == 135.48
    assert round(float(bonus["amount_ves"]), 2) == 13548.00


def test_many_concepts_are_not_truncated_and_split_original_copy(client, session, tmp_path):
    from types import SimpleNamespace
    from app.models import PayrollItem, PayrollItemComponent
    from app.services.config_service import read_system_settings
    from app.services.doc_pdf import build_payroll_slip_pdf

    pid, item = _seed_item(client, session)
    period = session.get(__import__("app.models", fromlist=["PayrollPeriod"]).PayrollPeriod, pid)
    real_item = session.get(PayrollItem, item["id"])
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
            amount_usd=0.01,
        )
        for i in range(1, 21)
    ]
    out = tmp_path / "overflow.pdf"
    build_payroll_slip_pdf(
        pdf_path=str(out),
        period=period,
        item=real_item,
        components=list(components) + extras,
        settings=read_system_settings(session),
        operator_label="admin",
    )
    import fitz

    doc = fitz.open(out)
    assert doc.page_count == 2
    first, second = doc[0].get_text(), doc[1].get_text()
    assert "ORIGINAL — TRABAJADOR" in first and "COPIA — EMPRESA" not in first
    assert "COPIA — EMPRESA" in second and "ORIGINAL — TRABAJADOR" not in second
    assert "Concepto adicional 20" in first
    assert "Concepto adicional 20" in second


def test_payslip_download_is_audited_with_copy_number_and_hash(client, session):
    pid, item = _seed_item(client, session)
    url = f"/api/payroll/periods/{pid}/items/{item['id']}/payslip"
    first = client.get(url)
    assert first.status_code == 200
    assert first.headers["x-payslip-copy"] == "1"
    assert len(first.headers["x-payslip-sha256"]) == 64
    second = client.get(url)
    assert second.status_code == 200
    assert second.headers["x-payslip-copy"] == "2"
    issues = client.get(url + "/issues").json()
    assert [row["copy_no"] for row in issues] == [2, 1]
    assert all(len(row["pdf_sha256"]) == 64 for row in issues)
    assert all(row["issued_by"] for row in issues)
