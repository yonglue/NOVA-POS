"""P1 预支/POS 借支：台账创建、建期抵扣、双币和审计明细。"""
from sqlmodel import select

from app.models import (
    Employee,
    PayrollAdvance,
    PayrollAdvanceApplication,
)


def _seed_employee(session, code="DEMO-001"):
    from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters

    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=3)
    return session.exec(select(Employee).where(Employee.employee_code == code)).one()


def test_ves_advance_is_deducted_from_net_ves_without_touching_statutory_bases(client, session):
    employee = _seed_employee(session, "DEMO-001")
    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 50,
            "currency": "VES",
            "advance_date": "2026-11-15",
            "payment_method": "TRANSFER",
            "reference": "ADV-001",
        },
    )
    assert created.status_code == 200, created.text
    advance_id = created.json()["id"]
    assert created.json()["status"] == "OPEN"
    assert created.json()["outstanding_amount"] == 50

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
    item = client.get(f"/api/payroll/periods/{period.json()['id']}").json()["items"][0]

    assert item["net_ves"] == 36.04
    assert item["net_usd"] == 0
    assert item["advance_deduction_ves"] == 50
    assert item["deductions"] == 4.96
    assert any(component["code"] == f"ANTICIPO_{advance_id}" for component in item["components"])
    assert any(detail["concept_code"] == "ANTICIPO" for detail in item["details"])

    session.expire_all()
    advance = session.get(PayrollAdvance, advance_id)
    assert advance.status == "APPLIED"
    assert float(advance.deducted_amount or 0) == 50
    application = session.exec(
        select(PayrollAdvanceApplication).where(PayrollAdvanceApplication.advance_id == advance_id)
    ).one()
    assert float(application.amount_ves) == 50


def test_usd_advance_is_deducted_from_net_usd_and_keeps_deductions_separate(client, session):
    employee = _seed_employee(session, "DEMO-003")
    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 10,
            "currency": "USD",
            "advance_date": "2026-11-15",
            "bcv_rate": 100,
            "payment_method": "TRANSFER",
        },
    )
    assert created.status_code == 200, created.text
    advance_id = created.json()["id"]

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
    item = client.get(f"/api/payroll/periods/{period.json()['id']}").json()["items"][0]

    assert item["net_usd"] == 18.0
    assert item["advance_deduction_usd"] == 10.0
    component = next(c for c in item["components"] if c["code"] == f"ANTICIPO_{advance_id}")
    assert component["currency"] == "USD"
    assert component["amount_original"] == 10.0
    assert component["affects_ivss"] is False

    session.expire_all()
    advance = session.get(PayrollAdvance, advance_id)
    assert advance.status == "APPLIED"
    assert float(advance.deducted_amount or 0) == 10


def test_advance_larger_than_net_stays_partial_for_next_period(client, session):
    employee = _seed_employee(session, "DEMO-001")
    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 200,
            "currency": "VES",
            "advance_date": "2026-11-01",
            "payment_method": "TRANSFER",
        },
    )
    assert created.status_code == 200, created.text
    advance_id = created.json()["id"]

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
    item = client.get(f"/api/payroll/periods/{period.json()['id']}").json()["items"][0]
    assert item["net_ves"] == 0
    assert item["advance_deduction_ves"] == 86.04

    session.expire_all()
    advance = session.get(PayrollAdvance, advance_id)
    assert advance.status == "PARTIAL"
    assert float(advance.deducted_amount or 0) == 86.04
    assert round(float(advance.amount or 0) - float(advance.deducted_amount or 0), 2) == 113.96


def test_cash_advance_requires_open_shift_and_writes_cash_out(client, session):
    from app.models import CashMovement, CashRegisterSession

    employee = _seed_employee(session, "DEMO-001")

    no_shift = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 10,
            "currency": "VES",
            "advance_date": "2026-11-15",
            "payment_method": "CASH_BS",
        },
    )
    assert no_shift.status_code == 400
    assert "caja" in no_shift.json()["detail"].lower()

    opened = client.post("/api/pos/shifts/open", json={"opening_float_usd": 50})
    assert opened.status_code == 200, opened.text
    shift_id = opened.json()["shift"]["id"]

    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 10,
            "currency": "VES",
            "advance_date": "2026-11-15",
            "payment_method": "CASH_BS",
            "shift_id": shift_id,
            "reference": "POS-ADV-1",
        },
    )
    assert created.status_code == 200, created.text
    assert created.json()["source"] == "POS_CASH"
    assert created.json()["affects_cash"] is True
    assert created.json()["shift_id"] == shift_id

    session.expire_all()
    movement = session.exec(
        select(CashMovement).where(CashMovement.reference.like("ANTICIPO DEMO-001%"))
    ).one()
    assert movement.movement_type == "CASH_OUT"
    assert movement.amount == 10
    assert movement.currency == "BS"

    # 班次仍打开，关闭时可正常盘点；预支现金流出会计入现金抽屉。
    current = client.get("/api/pos/shifts/current").json()
    assert current["shift"]["id"] == shift_id
    assert session.get(CashRegisterSession, shift_id).status == "OPEN"


def test_ve_payroll_pdf_shows_dual_net_advance_and_uncalculated_taxes(client, session):
    import fitz

    employee = _seed_employee(session, "DEMO-003")
    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 10,
            "currency": "USD",
            "advance_date": "2026-11-15",
            "bcv_rate": 100,
            "payment_method": "TRANSFER",
        },
    )
    assert created.status_code == 200, created.text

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

    pdf = client.get(f"/api/payroll/periods/{period.json()['id']}/pdf")
    assert pdf.status_code == 200, pdf.text[:500]
    assert pdf.headers["content-type"].startswith("application/pdf")

    doc = fitz.open(stream=pdf.content, filetype="pdf")
    text = "\n".join(page.get_text() for page in doc)
    doc.close()

    assert "Anticipo" in text
    assert "Neto USD" in text
    assert "VE_LEGAL" in text
    assert "Anticipos descontados" in text
    assert "ISLR" in text and "LOPCYMAT" in text
    assert "$" not in text


def test_void_manual_advance_marks_void_and_keeps_reason(client, session):
    employee = _seed_employee(session, "DEMO-001")
    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 75,
            "currency": "VES",
            "advance_date": "2026-11-16",
            "payment_method": "TRANSFER",
            "reference": "ADV-VOID",
        },
    )
    assert created.status_code == 200, created.text
    advance_id = created.json()["id"]

    voided = client.post(
        f"/api/payroll/advances/{advance_id}/void",
        json={"reason": "Registro duplicado"},
    )
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "VOID"
    assert voided.json()["void_reason"] == "Registro duplicado"
    assert voided.json()["voided_by"]

    again = client.post(
        f"/api/payroll/advances/{advance_id}/void",
        json={"reason": "Repetir"},
    )
    assert again.status_code == 400
    open_rows = client.get("/api/payroll/advances?status=OPEN").json()
    assert all(row["id"] != advance_id for row in open_rows)


def test_void_advance_blocked_when_already_deducted(client, session):
    employee = _seed_employee(session, "DEMO-001")
    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 30,
            "currency": "VES",
            "advance_date": "2026-11-16",
            "payment_method": "TRANSFER",
        },
    )
    assert created.status_code == 200, created.text
    advance_id = created.json()["id"]

    session.expire_all()
    advance = session.get(PayrollAdvance, advance_id)
    advance.deducted_amount = 30
    advance.status = "APPLIED"
    session.add(advance)
    session.commit()

    blocked = client.post(
        f"/api/payroll/advances/{advance_id}/void",
        json={"reason": "No debe anular"},
    )
    assert blocked.status_code == 400
    assert "deducc" in blocked.json()["detail"].lower()


def test_void_cash_advance_writes_cash_in(client, session):
    from app.models import CashMovement

    employee = _seed_employee(session, "DEMO-001")
    opened = client.post("/api/pos/shifts/open", json={"opening_float_usd": 50})
    assert opened.status_code == 200, opened.text
    shift_id = opened.json()["shift"]["id"]

    created = client.post(
        "/api/payroll/advances",
        json={
            "employee_id": employee.id,
            "amount": 25,
            "currency": "VES",
            "advance_date": "2026-11-16",
            "payment_method": "CASH_BS",
            "shift_id": shift_id,
        },
    )
    assert created.status_code == 200, created.text
    advance_id = created.json()["id"]

    voided = client.post(
        f"/api/payroll/advances/{advance_id}/void",
        json={"reason": "Entrega cancelada", "shift_id": shift_id},
    )
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "VOID"

    session.expire_all()
    movement = session.exec(
        select(CashMovement).where(CashMovement.reference.like(f"REV ANTICIPO DEMO-001 #{advance_id}%"))
    ).one()
    assert movement.movement_type == "CASH_IN"
    assert movement.amount == 25
    assert movement.currency == "BS"
    assert movement.shift_id == shift_id
