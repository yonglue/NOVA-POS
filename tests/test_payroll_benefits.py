"""P2 法定福利台账与离职结算。"""
from sqlmodel import select

from app.models import Employee, PayrollBenefitLedger, PayrollSettlement
from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters


def _seed(session):
    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=3)
    return session.exec(select(Employee).where(Employee.employee_code == "DEMO-001")).one()


def test_benefit_summary_uses_normal_daily_for_vacation_and_utilidades(client, session):
    _seed(session)
    res = client.get("/api/payroll/benefits?as_of=2026-11-30")
    assert res.status_code == 200, res.text
    rows = res.json()
    ana = next(row for row in rows if row["employee_code"] == "DEMO-001")
    assert ana["monthly_normal_ves"] == 130.0
    assert ana["vacation_days"] == 15
    assert ana["vacation_amount_ves"] == 65.0
    assert ana["vacation_bonus_amount_ves"] == 65.0
    assert ana["utilidades_amount_ves"] == 130.0
    assert ana["prestaciones_ledger_ves"] == 0
    assert ana["advances_open_ves"] == 0


def test_prestaciones_quarter_is_idempotent_and_updates_ledger(client, session):
    _seed(session)
    payload = {"period_start": "2026-10-01", "period_end": "2026-12-31", "deposit_date": "2026-12-31"}
    first = client.post("/api/payroll/benefits/prestaciones", json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["created"] == 3

    second = client.post("/api/payroll/benefits/prestaciones", json=payload)
    assert second.status_code == 200, second.text
    assert second.json()["created"] == 0

    session.expire_all()
    rows = session.exec(select(PayrollBenefitLedger)).all()
    assert len(rows) == 3
    ana = session.exec(
        select(PayrollBenefitLedger).where(PayrollBenefitLedger.employee_id == 1)
    ).one()
    assert ana.days == 15
    assert float(ana.amount_ves) == 65.27
    assert ana.status == "ACCRUED"

    summary = client.get("/api/payroll/benefits?as_of=2026-12-31").json()
    ana_summary = next(row for row in summary if row["employee_code"] == "DEMO-001")
    assert ana_summary["prestaciones_ledger_ves"] == 65.27
    assert ana_summary["prestaciones_entries"] == 1


def test_settlement_preview_uses_ledger_vs_statutory_and_deducts_advance(client, session):
    _seed(session)
    client.post(
        "/api/payroll/advances",
        json={
            "employee_id": 1,
            "amount": 50,
            "currency": "VES",
            "advance_date": "2026-11-15",
            "payment_method": "TRANSFER",
        },
    )
    preview = client.post(
        "/api/payroll/settlements/preview",
        json={
            "employee_id": 1,
            "termination_date": "2026-11-30",
            "reason": "RENUNCIA",
            "vacation_days": 15,
            "vacation_bonus_days": 15,
            "utilidades_days": 30,
        },
    )
    assert preview.status_code == 200, preview.text
    data = preview.json()
    assert data["years_of_service"] == 3.8741
    assert data["vacation_amount_ves"] == 65.0
    assert data["vacation_bonus_amount_ves"] == 65.0
    assert data["utilidades_amount_ves"] == 130.0
    assert data["prestaciones_statutory_ves"] == 522.16
    assert data["prestaciones_ledger_ves"] == 0
    assert data["prestaciones_payable_ves"] == 522.16
    assert data["advances_ves"] == 50.0
    assert data["total_ves"] == 732.16
    assert "ISLR" in data["calculation_snapshot_json"]


def test_settlement_draft_list_and_confirm(client, session):
    _seed(session)
    created = client.post(
        "/api/payroll/settlements",
        json={
            "employee_id": 1,
            "termination_date": "2026-11-30",
            "reason": "MUTUO_ACUERDO",
            "pending_salary_ves": 130,
            "vacation_days": 15,
            "vacation_bonus_days": 15,
            "utilidades_days": 30,
            "other_income_ves": 10,
            "other_deductions_ves": 5,
            "notes": "Entrega de llaves",
        },
    )
    assert created.status_code == 200, created.text
    data = created.json()
    assert data["status"] == "DRAFT"
    assert data["total_ves"] == 917.16  # 65+65+130+522.16+130+10-5
    assert data["notes"] == "Entrega de llaves"

    listing = client.get("/api/payroll/settlements?status=DRAFT")
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    confirmed = client.post(f"/api/payroll/settlements/{data['id']}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "CONFIRMED"
    assert confirmed.json()["approved_by"]

    session.expire_all()
    assert session.get(PayrollSettlement, data["id"]).status == "CONFIRMED"


def _create_settlement(client, **overrides):
    payload = {
        "employee_id": 1,
        "termination_date": "2026-11-30",
        "reason": "RENUNCIA",
        "vacation_days": 15,
        "vacation_bonus_days": 15,
        "utilidades_days": 30,
    }
    payload.update(overrides)
    res = client.post("/api/payroll/settlements", json=payload)
    assert res.status_code == 200, res.text
    return res.json()


def test_settlement_payment_requires_confirm_and_tracks_balance(client, session):
    _seed(session)
    row = _create_settlement(client)

    early = client.post(f"/api/payroll/settlements/{row['id']}/payment", json={"amount": 100, "currency": "VES"})
    assert early.status_code == 400, early.text

    confirmed = client.post(f"/api/payroll/settlements/{row['id']}/confirm")
    assert confirmed.status_code == 200, confirmed.text

    partial = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={"amount": 200, "currency": "VES", "payment_method": "TRANSFER", "reference": "TRF-1"},
    )
    assert partial.status_code == 200, partial.text
    body = partial.json()
    assert body["settlement"]["status"] == "CONFIRMED"
    assert body["settlement"]["paid_ves"] == 200.0
    assert body["settlement"]["remaining_ves"] == 582.16
    assert body["payment"]["amount_ves"] == 200.0

    final = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={"currency": "VES", "payment_method": "TRANSFER"},
    )
    assert final.status_code == 200, final.text
    paid = final.json()
    assert paid["settlement"]["status"] == "PAID"
    assert paid["settlement"]["remaining_ves"] == 0.0
    assert paid["settlement"]["paid_ves"] == 782.16

    payments = client.get(f"/api/payroll/settlements/{row['id']}/payments")
    assert payments.status_code == 200
    assert len(payments.json()) == 2


def test_settlement_usd_payment_uses_bcv_and_zero_remaining(client, session):
    _seed(session)
    row = _create_settlement(client)
    client.post(f"/api/payroll/settlements/{row['id']}/confirm")

    usd = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={"currency": "USD", "bcv_rate": 100, "payment_method": "ZELLE"},
    )
    assert usd.status_code == 200, usd.text
    body = usd.json()
    assert body["settlement"]["status"] == "PAID"
    assert body["settlement"]["paid_usd"] == 7.8216
    assert body["settlement"]["paid_equiv_ves"] == 782.16
    assert body["settlement"]["remaining_ves"] == 0.0
    assert body["payment"]["amount_ves"] == 782.16


def test_settlement_void_only_unpaid(client, session):
    _seed(session)
    row = _create_settlement(client)
    client.post(f"/api/payroll/settlements/{row['id']}/confirm")
    voided = client.post(f"/api/payroll/settlements/{row['id']}/void", json={"reason": "Error de captura"})
    assert voided.status_code == 200, voided.text
    assert voided.json()["status"] == "VOID"
    assert voided.json()["void_reason"] == "Error de captura"

    paid_row = _create_settlement(client)
    client.post(f"/api/payroll/settlements/{paid_row['id']}/confirm")
    client.post(f"/api/payroll/settlements/{paid_row['id']}/payment", json={"amount": 10, "currency": "VES"})
    blocked = client.post(f"/api/payroll/settlements/{paid_row['id']}/void", json={"reason": "No aplica"})
    assert blocked.status_code == 400, blocked.text


def test_settlement_cash_payment_requires_open_shift_and_writes_cash_out(client, session):
    from app.models import CashMovement

    _seed(session)
    row = _create_settlement(client)
    client.post(f"/api/payroll/settlements/{row['id']}/confirm")

    no_shift = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={"amount": 100, "currency": "VES", "payment_method": "CASH_BS"},
    )
    assert no_shift.status_code == 400
    assert "caja" in no_shift.json()["detail"].lower()

    opened = client.post("/api/pos/shifts/open", json={"opening_float_usd": 50})
    assert opened.status_code == 200, opened.text
    shift_id = opened.json()["shift"]["id"]

    paid = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={
            "amount": 100,
            "currency": "VES",
            "payment_method": "CASH_BS",
            "shift_id": shift_id,
            "reference": "LIQ-1",
        },
    )
    assert paid.status_code == 200, paid.text
    assert paid.json()["payment"]["affects_cash"] is True
    assert paid.json()["payment"]["shift_id"] == shift_id

    session.expire_all()
    movement = session.exec(
        select(CashMovement).where(CashMovement.reference.like("LIQUIDACION DEMO-001%"))
    ).one()
    assert movement.movement_type == "CASH_OUT"
    assert movement.amount == 100
    assert movement.currency == "BS"


def test_settlement_payment_reversal_restores_balance_and_allows_void(client, session):
    _seed(session)
    row = _create_settlement(client)
    client.post(f"/api/payroll/settlements/{row['id']}/confirm")

    paid = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={"amount": 200, "currency": "VES", "payment_method": "TRANSFER", "reference": "TRF-REV"},
    )
    assert paid.status_code == 200, paid.text
    payment_id = paid.json()["payment"]["id"]

    reversed_ = client.post(
        f"/api/payroll/settlements/{row['id']}/payments/{payment_id}/reverse",
        json={"reason": "Transferencia rechazada"},
    )
    assert reversed_.status_code == 200, reversed_.text
    body = reversed_.json()
    assert body["payment"]["status"] == "REVERSED"
    assert body["payment"]["reversal_reason"] == "Transferencia rechazada"
    assert body["settlement"]["status"] == "CONFIRMED"
    assert body["settlement"]["paid_ves"] == 0.0
    assert body["settlement"]["remaining_ves"] == 782.16

    again = client.post(
        f"/api/payroll/settlements/{row['id']}/payments/{payment_id}/reverse",
        json={"reason": "重复操作"},
    )
    assert again.status_code == 400

    voided = client.post(f"/api/payroll/settlements/{row['id']}/void", json={"reason": "Error de captura"})
    assert voided.status_code == 200, voided.text


def test_settlement_usd_full_reversal_returns_to_confirmed(client, session):
    _seed(session)
    row = _create_settlement(client)
    client.post(f"/api/payroll/settlements/{row['id']}/confirm")

    usd = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={"currency": "USD", "bcv_rate": 100, "payment_method": "ZELLE"},
    )
    assert usd.status_code == 200, usd.text
    payment_id = usd.json()["payment"]["id"]
    assert usd.json()["settlement"]["status"] == "PAID"

    reversed_ = client.post(
        f"/api/payroll/settlements/{row['id']}/payments/{payment_id}/reverse",
        json={"reason": "Zelle no acreditado"},
    )
    assert reversed_.status_code == 200, reversed_.text
    body = reversed_.json()
    assert body["settlement"]["status"] == "CONFIRMED"
    assert body["settlement"]["paid_usd"] == 0.0
    assert body["settlement"]["paid_equiv_ves"] == 0.0
    assert body["settlement"]["paid_at"] is None


def test_settlement_cash_reversal_requires_open_shift_and_writes_cash_in(client, session):
    from app.models import CashMovement

    _seed(session)
    row = _create_settlement(client)
    client.post(f"/api/payroll/settlements/{row['id']}/confirm")
    opened = client.post("/api/pos/shifts/open", json={"opening_float_usd": 50})
    assert opened.status_code == 200, opened.text
    shift_id = opened.json()["shift"]["id"]

    paid = client.post(
        f"/api/payroll/settlements/{row['id']}/payment",
        json={"amount": 100, "currency": "VES", "payment_method": "CASH_BS", "shift_id": shift_id},
    )
    assert paid.status_code == 200, paid.text
    payment_id = paid.json()["payment"]["id"]

    reversed_ = client.post(
        f"/api/payroll/settlements/{row['id']}/payments/{payment_id}/reverse",
        json={"reason": "Efectivo devuelto", "shift_id": shift_id},
    )
    assert reversed_.status_code == 200, reversed_.text
    assert reversed_.json()["settlement"]["paid_equiv_ves"] == 0.0

    session.expire_all()
    movement = session.exec(
        select(CashMovement).where(CashMovement.reference.like("REV LIQUIDACION DEMO-001%"))
    ).one()
    assert movement.movement_type == "CASH_IN"
    assert movement.amount == 100
    assert movement.currency == "BS"
    assert movement.shift_id == shift_id
