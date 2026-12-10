#!/usr/bin/env python3
"""Datos demo adicionales para el entorno de desarrollo.

El generador principal (`seed_year_standard.py`) cubre ventas, compras,
inventario, clientes, proveedores, cobros, pagos, gastos, cotizaciones,
apartados, cierres y auditoría. Este módulo completa dos áreas que el
generador principal no crea:

1. Nómina: parámetros, conceptos, empleados, perfiles, períodos en DRAFT /
   APPROVED / PAID, recibos, pagos, anticipos, prestaciones, liquidación,
   constancias de recibo y exportación bancaria.
2. Fiscal Mock: terminal, binding, agente, facturas, nota de crédito,
   eventos y Reporte Z. Todos los documentos quedan en estado ISSUED/FAILED
   de demostración; no tocan una máquina fiscal real.

Uso:
    .venv/bin/python -m scripts.seed_demo_extras
"""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import hashlib
import json
from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

from sqlmodel import Session, select

from app.database import engine
from app.fiscal.models import (
    FiscalAgent,
    FiscalDocument,
    FiscalDocumentLine,
    FiscalEvent,
    FiscalTerminal,
    FiscalTerminalBinding,
    FiscalZReport,
)
from app.models import (
    CashDailySettlement,
    CashMovement,
    CashRegisterSession,
    DailyExchangeRate,
    Employee,
    Order,
    PayrollAdvance,
    PayrollAdvanceApplication,
    PayrollBankExport,
    PayrollBenefitLedger,
    PayrollConcept,
    PayrollCost,
    PayrollItem,
    PayrollItemComponent,
    PayrollItemDetail,
    PayrollPayment,
    PayrollPayslipIssue,
    PayrollPeriod,
    PayrollProfile,
    PayrollSettlement,
    PayrollSettlementPayment,
    SystemSettings,
)
from app.services.payroll_seed import (
    seed_demo_employees,
    seed_reference_concepts,
    seed_reference_parameters,
)
from app.utils.timezone import VENEZUELA_TZ

RATE_FALLBACK = 900.0
PAYROLL_ACTOR = "admin"


def _q2(value: float | Decimal) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _now() -> datetime:
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M")


def _month_start(offset: int) -> date:
    today = _now().date().replace(day=1)
    year = today.year
    month = today.month + offset
    while month <= 0:
        month += 12
        year -= 1
    while month > 12:
        month -= 12
        year += 1
    return date(year, month, 1)


def _month_end(start: date) -> date:
    return date(start.year, start.month, monthrange(start.year, start.month)[1])


def _rate(session: Session) -> float:
    settings = session.get(SystemSettings, 1)
    value = float(settings.bcv_rate or 0) if settings else 0.0
    return value if value > 0 else RATE_FALLBACK




def seed_daily_rates(session: Session) -> dict[str, int]:
    """Histórico corto de tasa BCV para que Reportes no quede vacío."""
    rate = _rate(session)
    today = _now().date()
    created = 0
    for offset in range(1, 8):
        day = today - timedelta(days=offset)
        exists = session.exec(
            select(DailyExchangeRate).where(
                DailyExchangeRate.rate_date == day.isoformat(),
                DailyExchangeRate.kind == "bcv",
            )
        ).first()
        if exists:
            continue
        session.add(DailyExchangeRate(
            rate_date=day.isoformat(),
            kind="bcv",
            rate=rate,
            source="seed",
            operator=PAYROLL_ACTOR,
            created_at=datetime.combine(day, time(9, 0)),
            updated_at=datetime.combine(day, time(9, 0)),
        ))
        created += 1
    session.commit()
    return {"daily_rates": created}



def seed_cash_ops(session: Session) -> dict[str, int]:
    """Completa movimientos de caja y cierres diarios sobre los turnos del core."""
    rate = _rate(session)
    shifts = session.exec(
        select(CashRegisterSession)
        .where(CashRegisterSession.status == "CLOSED")
        .order_by(CashRegisterSession.closed_at.desc())
        .limit(18)
    ).all()
    if not shifts:
        return {"movements": 0, "settlements": 0}

    movements = 0
    for index, shift in enumerate(shifts):
        if index % 2 == 0:
            movement_type, category = "CASH_IN", "OPENING_FLOAT"
            amount = 20.0 + (index % 4) * 10
            notes = "Fondo adicional demo"
        else:
            movement_type, category = "CASH_OUT", "DEPOSIT"
            amount = 35.0 + (index % 3) * 15
            notes = "Depósito parcial demo"
        session.add(CashMovement(
            shift_id=shift.id,
            movement_type=movement_type,
            category=category,
            terminal_id=shift.terminal_id,
            authorized_by=PAYROLL_ACTOR,
            amount=amount,
            currency="USD",
            exchange_rate=rate,
            reference=f"DEMO-CAJA-{shift.id}-{index}",
            notes=notes,
            created_by=PAYROLL_ACTOR,
            created_at=datetime.combine(
                date.fromisoformat((shift.closed_at or _now().strftime("%Y-%m-%d"))[:10]),
                time(12, 30),
            ),
        ))
        movements += 1

    groups: dict[tuple[str, str], list[CashRegisterSession]] = {}
    for shift in shifts:
        day = (shift.closed_at or "")[:10]
        if not day:
            continue
        groups.setdefault((day, shift.terminal_id or "caja-demo"), []).append(shift)

    settlements = 0
    for (day, terminal_id), rows in groups.items():
        rows.sort(key=lambda row: row.id or 0)
        expected = _q2(sum(float(row.actual_cash_usd or row.system_cash_usd or 0) for row in rows))
        diff = 0.0 if settlements % 3 else -1.25
        status = "CONFIRMED" if settlements % 2 == 0 else "DRAFT"
        session.add(CashDailySettlement(
            business_date=day,
            terminal_id=terminal_id,
            terminal_label=rows[0].terminal_label or "Caja Demo",
            expected_usd=expected,
            expected_bs=_q2(expected * rate),
            counted_usd=_q2(expected + diff),
            counted_bs=_q2((expected + diff) * rate),
            difference_usd=diff,
            difference_bs=_q2(diff * rate),
            shift_count=len(rows),
            first_shift_id=rows[0].id,
            last_shift_id=rows[-1].id,
            status=status,
            confirmed_by=PAYROLL_ACTOR if status == "CONFIRMED" else "",
            confirmed_at=_stamp(datetime.combine(date.fromisoformat(day), time(19, 30))) if status == "CONFIRMED" else None,
            notes="Cierre diario demo",
            created_at=datetime.combine(date.fromisoformat(day), time(19, 30)),
        ))
        settlements += 1
    session.commit()
    return {"movements": movements, "settlements": settlements}



def seed_payroll(session: Session) -> dict[str, int]:
    """Crea una nómina demo completa, sin tocar empleados reales."""
    rate = _rate(session)

    params = seed_reference_parameters(session, activate=True, actor=PAYROLL_ACTOR)
    concepts = seed_reference_concepts(session, actor=PAYROLL_ACTOR)
    employees_created = seed_demo_employees(session, count=10, actor=PAYROLL_ACTOR)

    employees = session.exec(select(Employee).order_by(Employee.employee_code)).all()
    profiles = session.exec(select(PayrollProfile).order_by(PayrollProfile.employee_id)).all()
    profile_by_employee = {p.employee_id: p for p in profiles if p.employee_id}
    concept_by_code = {
        c.code: c for c in session.exec(select(PayrollConcept)).all()
    }

    periods: list[tuple[PayrollPeriod, str]] = []
    specs = [
        (-3, "PAID"),
        (-2, "APPROVED"),
        (-1, "DRAFT"),
    ]
    for offset, status in specs:
        start = _month_start(offset)
        end = _month_end(start)
        period = PayrollPeriod(
            period_start=start.isoformat(),
            period_end=end.isoformat(),
            period_type="REGULAR",
            calculation_mode="LEGACY",
            status=status,
            note="DEMO seed: nómina sintética para probar todos los estados.",
            bcv_rate=rate,
            internal_rate=rate,
            minimum_wage_ves=130,
            created_at=_stamp(datetime.combine(end, time(9, 0))),
            created_by=PAYROLL_ACTOR,
        )
        if status in ("APPROVED", "PAID"):
            period.approved_by = PAYROLL_ACTOR
            period.approved_at = _stamp(datetime.combine(end, time(17, 0)))
        if status == "PAID":
            period.paid_at = _stamp(datetime.combine(end, time(18, 0)))
        session.add(period)
        session.flush()
        periods.append((period, status))

    paid_items: list[PayrollItem] = []
    item_count = 0
    for period, status in periods:
        for index, employee in enumerate(employees, start=1):
            profile = profile_by_employee.get(employee.id)
            if profile is None:
                continue
            base_usd = float(profile.monthly_base_usd or 0) + float(profile.cestaticket_usd or 0) + float(profile.foreign_bonus_usd or 0)
            base_ves = float(profile.monthly_base_ves or 0) + base_usd * rate
            gross = _q2(base_ves)
            ivss = _q2(gross * 0.04)
            faov = _q2(gross * 0.01)
            deductions = _q2(ivss + faov)
            net = _q2(gross - deductions)
            employer_cost = _q2(gross * 0.12)
            total_cost = _q2(gross + employer_cost)

            payment_status = "UNPAID"
            paid_ves = 0.0
            paid_usd = 0.0
            if status == "PAID":
                payment_status = "PAID"
                paid_ves = net
                paid_usd = _q2(net / rate) if rate else 0.0
            elif status == "APPROVED" and index <= 4:
                payment_status = "PARTIAL"
                paid_ves = _q2(net * 0.5)
                paid_usd = _q2(paid_ves / rate) if rate else 0.0

            item = PayrollItem(
                period_id=period.id,
                employee_id=employee.id,
                employee_code=employee.employee_code,
                employee_name=employee.full_name,
                staff_username=employee.employee_code,
                staff_full_name=employee.full_name,
                salary_profile_id=profile.id,
                salary_type="MONTHLY",
                pay_frequency="MONTHLY",
                profile_base_salary=gross,
                snapshot_at=_stamp(datetime.combine(
                    date.fromisoformat(period.period_start), time(8, 0)
                )),
                base_salary=gross,
                bonus=0,
                deductions=deductions,
                manual_deductions=0,
                gross_salary=gross,
                employer_contributions=employer_cost,
                total_cost=total_cost,
                net_salary=net,
                currency="VES",
                normal_base_ves=gross,
                integral_base_ves=_q2(gross * 1.1),
                ivss_weeks=4,
                net_ves=net,
                net_usd=_q2(net / rate) if rate else 0.0,
                paid_ves=paid_ves,
                paid_usd=paid_usd,
                employer_cost_ves=employer_cost,
                internal_cost_ves=total_cost,
                bcv_rate=rate,
                payment_method="Transferencia",
                payment_status=payment_status,
                paid_amount=paid_ves if payment_status == "PAID" else 0.0,
                paid_at=_stamp(datetime.combine(
                    date.fromisoformat(period.period_end), time(18, 0)
                )) if payment_status == "PAID" else None,
                paid_by=PAYROLL_ACTOR if payment_status == "PAID" else None,
                payment_reference=f"NOM-{period.id}-{employee.employee_code}" if paid_ves else None,
                notes="DEMO nómina",
            )
            session.add(item)
            session.flush()
            item_count += 1
            if status == "PAID":
                paid_items.append(item)

            session.add(PayrollItemComponent(
                item_id=item.id,
                code="BASE",
                name="Sueldo base",
                kind="EARNING",
                amount_original=gross,
                currency="VES",
                bcv_rate=rate,
                amount_ves=gross,
                amount_usd=_q2(gross / rate) if rate else 0.0,
                is_salary=True,
                affects_normal=True,
                affects_integral=True,
                affects_ivss=True,
                affects_rpe=True,
                affects_faov=True,
                affects_inces=True,
                affects_prestaciones=True,
                affects_pension=True,
                legal_ref="LOTTT",
                source="DEMO",
            ))
            session.add(PayrollItemComponent(
                item_id=item.id,
                code="IVSS_EMP",
                name="IVSS empleado 4%",
                kind="DEDUCTION",
                amount_original=ivss,
                currency="VES",
                bcv_rate=rate,
                amount_ves=ivss,
                amount_usd=_q2(ivss / rate) if rate else 0.0,
                is_salary=False,
                legal_ref="LSS Art. 19",
                source="DEMO",
            ))
            session.add(PayrollItemComponent(
                item_id=item.id,
                code="FAOV_EMP",
                name="FAOV empleado 1%",
                kind="DEDUCTION",
                amount_original=faov,
                currency="VES",
                bcv_rate=rate,
                amount_ves=faov,
                amount_usd=_q2(faov / rate) if rate else 0.0,
                is_salary=False,
                legal_ref="Ley FAOV",
                source="DEMO",
            ))

            for code, rate_value, amount in (
                ("IVSS_EMP", 0.04, ivss),
                ("FAOV_EMP", 0.01, faov),
            ):
                concept = concept_by_code.get(code)
                session.add(PayrollItemDetail(
                    item_id=item.id,
                    concept_id=concept.id if concept else None,
                    concept_code=code,
                    concept_name=concept.name if concept else code,
                    kind="EMPLOYEE_DEDUCTION",
                    calculation="PERCENT",
                    base_type="GROSS",
                    calc_base="NORMAL" if code == "IVSS_EMP" else "INTEGRAL",
                    rule_version="DEMO-2026",
                    legal_ref=concept.legal_ref if concept else None,
                    weeks=4,
                    rate=rate_value,
                    base_normal_ves=gross,
                    base_integral_ves=_q2(gross * 1.1),
                    base_amount=gross,
                    amount=amount,
                    amount_ves=amount,
                    amount_usd=_q2(amount / rate) if rate else 0.0,
                    currency="VES",
                ))

            if paid_ves > 0:
                session.add(PayrollPayment(
                    period_id=period.id,
                    item_id=item.id,
                    employee_id=employee.id,
                    staff_username=employee.employee_code,
                    amount=paid_ves,
                    currency="VES",
                    amount_usd=paid_usd,
                    bcv_rate=rate,
                    payment_method="Transferencia",
                    reference=f"DEMO-{period.id}-{employee.employee_code}",
                    affects_cash=False,
                    status="ACTIVE",
                    paid_at=_stamp(datetime.combine(
                        date.fromisoformat(period.period_end), time(18, 0)
                    )),
                    paid_by=PAYROLL_ACTOR,
                ))

    # Cierre de costos para los períodos aprobado/pagado.
    for period, status in periods:
        items = session.exec(
            select(PayrollItem).where(PayrollItem.period_id == period.id)
        ).all()
        if not items:
            continue
        gross = _q2(sum(float(i.gross_salary or 0) for i in items))
        deductions = _q2(sum(float(i.deductions or 0) for i in items))
        employer = _q2(sum(float(i.employer_contributions or 0) for i in items))
        net = _q2(sum(float(i.net_salary or 0) for i in items))
        total = _q2(sum(float(i.total_cost or 0) for i in items))
        if status in ("APPROVED", "PAID"):
            session.add(PayrollCost(
                period_id=period.id,
                version=1,
                status="POSTED",
                gross_salary_usd=_q2(gross / rate) if rate else 0.0,
                bonus_usd=0,
                employee_deductions_usd=_q2(deductions / rate) if rate else 0.0,
                employer_contributions_usd=_q2(employer / rate) if rate else 0.0,
                net_payable_usd=_q2(net / rate) if rate else 0.0,
                total_cost_usd=_q2(total / rate) if rate else 0.0,
                total_cost_ves=total,
                bcv_rate=rate,
                posted_at=_stamp(datetime.combine(
                    date.fromisoformat(period.period_end), time(17, 30)
                )),
                posted_by=PAYROLL_ACTOR,
            ))
            period.cost_status = "POSTED"
            period.cost_total_usd = _q2(total / rate) if rate else 0.0
            period.cost_total_ves = total
            period.cost_posted_at = _stamp(datetime.combine(
                date.fromisoformat(period.period_end), time(17, 30)
            ))
            period.cost_posted_by = PAYROLL_ACTOR
            session.add(period)

    # Anticipos: uno abierto y uno ya aplicado.
    first_employee = employees[0]
    second_employee = employees[1] if len(employees) > 1 else employees[0]
    paid_period = periods[0][0]
    open_advance = PayrollAdvance(
        employee_id=first_employee.id,
        employee_code=first_employee.employee_code,
        employee_name=first_employee.full_name,
        advance_date=paid_period.period_end,
        currency="VES",
        amount=500,
        bcv_rate=rate,
        amount_ves=500,
        amount_usd=_q2(500 / rate) if rate else 0.0,
        status="OPEN",
        source="MANUAL",
        payment_method="Transferencia",
        affects_cash=False,
        reference="DEMO-ADV-OPEN",
        notes="Anticipo demo pendiente",
        created_by=PAYROLL_ACTOR,
    )
    applied_advance = PayrollAdvance(
        employee_id=second_employee.id,
        employee_code=second_employee.employee_code,
        employee_name=second_employee.full_name,
        advance_date=paid_period.period_end,
        currency="VES",
        amount=200,
        bcv_rate=rate,
        amount_ves=200,
        amount_usd=_q2(200 / rate) if rate else 0.0,
        deducted_amount=200,
        status="APPLIED",
        source="MANUAL",
        payment_method="Transferencia",
        affects_cash=False,
        reference="DEMO-ADV-APPLIED",
        notes="Anticipo demo ya descontado",
        created_by=PAYROLL_ACTOR,
    )
    session.add(open_advance)
    session.add(applied_advance)
    session.flush()
    applied_item = next(
        (i for i in paid_items if i.employee_id == second_employee.id),
        paid_items[0] if paid_items else None,
    )
    if applied_item is not None:
        session.add(PayrollAdvanceApplication(
            advance_id=applied_advance.id,
            payroll_item_id=applied_item.id,
            period_id=paid_period.id,
            employee_id=second_employee.id,
            currency="VES",
            amount=200,
            amount_ves=200,
            amount_usd=_q2(200 / rate) if rate else 0.0,
            bcv_rate=rate,
            applied_at=_stamp(datetime.combine(
                date.fromisoformat(paid_period.period_end), time(18, 0)
            )),
            applied_by=PAYROLL_ACTOR,
        ))

    # Prestaciones acumuladas de tres empleados.
    for employee in employees[:3]:
        session.add(PayrollBenefitLedger(
            employee_id=employee.id,
            employee_code=employee.employee_code,
            employee_name=employee.full_name,
            benefit_type="PRESTACIONES",
            period_start=paid_period.period_start,
            period_end=paid_period.period_end,
            deposit_date=paid_period.period_end,
            days=15,
            monthly_normal_ves=3000,
            integral_daily_ves=100,
            amount_ves=1500,
            status="ACCRUED",
            reference="DEMO-PRESTACIONES",
            notes="Acumulado demo",
            created_by=PAYROLL_ACTOR,
        ))

    # Liquidación demo de un empleado.
    settlement_employee = employees[-1]
    settlement = PayrollSettlement(
        employee_id=settlement_employee.id,
        employee_code=settlement_employee.employee_code,
        employee_name=settlement_employee.full_name,
        termination_date=paid_period.period_end,
        reason="RENUNCIA",
        years_of_service=3.5,
        monthly_normal_ves=5000,
        bcv_rate=rate,
        vacation_days=15,
        vacation_amount_ves=2500,
        vacation_bonus_days=15,
        vacation_bonus_amount_ves=2500,
        utilidades_days=30,
        utilidades_amount_ves=5000,
        pending_salary_ves=1500,
        other_income_ves=0,
        prestaciones_ledger_ves=1500,
        prestaciones_statutory_ves=2000,
        prestaciones_payable_ves=2000,
        advances_ves=0,
        other_deductions_ves=0,
        total_ves=15000,
        status="CONFIRMED",
        notes="Liquidación demo; no representa un caso real.",
        created_by=PAYROLL_ACTOR,
        approved_by=PAYROLL_ACTOR,
        approved_at=_stamp(datetime.combine(
            date.fromisoformat(paid_period.period_end), time(18, 0)
        )),
    )
    session.add(settlement)
    session.flush()
    session.add(PayrollSettlementPayment(
        settlement_id=settlement.id,
        employee_id=settlement_employee.id,
        amount=7500,
        currency="VES",
        amount_ves=7500,
        amount_usd=_q2(7500 / rate) if rate else 0.0,
        bcv_rate=rate,
        payment_method="Transferencia",
        reference="DEMO-SETTLEMENT",
        affects_cash=False,
        status="ACTIVE",
        paid_at=_stamp(datetime.combine(
            date.fromisoformat(paid_period.period_end), time(18, 30)
        )),
        paid_by=PAYROLL_ACTOR,
    ))

    # Constancia de recibo y exportación bancaria.
    if paid_items:
        item = paid_items[0]
        session.add(PayrollPayslipIssue(
            period_id=paid_period.id,
            item_id=item.id,
            employee_id=item.employee_id,
            employee_code=item.employee_code or "",
            doc_no=f"NOM-{paid_period.id}-{item.employee_code}",
            copy_no=1,
            issued_at=_stamp(datetime.combine(
                date.fromisoformat(paid_period.period_end), time(19, 0)
            )),
            issued_by=PAYROLL_ACTOR,
            pdf_sha256=hashlib.sha256(f"payslip-{item.id}".encode()).hexdigest(),
            template_version="A4_2UP_V1",
        ))
    session.add(PayrollBankExport(
        period_id=paid_period.id,
        currency="VES",
        filename=f"NOMINA_{paid_period.period_start}_{paid_period.period_end}.txt",
        sha256=hashlib.sha256(f"bank-{paid_period.id}".encode()).hexdigest(),
        row_count=len(paid_items),
        total_amount=_q2(sum(float(i.net_salary or 0) for i in paid_items)),
        exported_at=_stamp(datetime.combine(
            date.fromisoformat(paid_period.period_end), time(19, 15)
        )),
        exported_by=PAYROLL_ACTOR,
    ))

    session.commit()
    return {
        "params": params,
        "concepts": concepts,
        "employees": employees_created,
        "periods": len(periods),
        "items": item_count,
    }


def seed_fiscal(session: Session) -> dict[str, int]:
    """Crea terminal Mock, facturas, una nota de crédito y un Reporte Z."""
    rate = _rate(session)
    terminal = FiscalTerminal(
        code="MOCK-DEMO",
        name="Caja Demo (Mock)",
        driver_key="mock",
        brand="NOVA",
        model="Mock Fiscal",
        fiscal_serial="DEMO-0001",
        connection_type="mock",
        connection_config=json.dumps({"mode": "training"}, ensure_ascii=False),
        capabilities=json.dumps(
            {
                "supports_invoice": True,
                "supports_credit_note": True,
                "supports_void": False,
                "supports_x_report": True,
                "supports_z_report": True,
            },
            ensure_ascii=False,
        ),
        status="READY",
        last_status_at=_now(),
        last_invoice_no="00000004",
        enabled=True,
        is_default=True,
    )
    session.add(terminal)
    session.flush()
    session.add(FiscalTerminalBinding(
        terminal_id="caja-demo",
        priority=1,
        label="Caja Demo",
        fiscal_terminal_id=terminal.id,
        bound_by=PAYROLL_ACTOR,
    ))
    session.add(FiscalAgent(
        terminal_id="caja-demo",
        name="Agente Demo",
        base_url="http://127.0.0.1:8899",
        version="4.12.4",
        upstream_driver_key="mock",
        serial_ports=json.dumps(["/dev/cu.usbmodemDEMO"], ensure_ascii=False),
        status="ONLINE",
        last_seen=_now(),
    ))

    orders = session.exec(
        select(Order)
        .where(Order.status == "COMPLETED", Order.total_usd > 0)
        .order_by(Order.id.desc())
        .limit(2)
    ).all()
    if len(orders) < 2:
        raise RuntimeError("No hay suficientes órdenes para crear documentos fiscales demo.")

    def add_document(
        order: Order,
        no: str,
        *,
        document_type: str = "INVOICE",
        status: str = "ISSUED",
        parent: FiscalDocument | None = None,
        sign: int = 1,
        error: str | None = None,
    ) -> FiscalDocument:
        order_rate = float(order.bcv_rate or rate) or rate
        base_bs = _q2(float(order.base_amount_usd or 0) * order_rate) * sign
        tax_bs = _q2(float(order.tax_amount_usd or 0) * order_rate) * sign
        igtf_bs = _q2(float(order.igtf_amount_usd or 0) * order_rate) * sign
        total_bs = _q2(float(order.total_usd or 0) * order_rate) * sign
        issued_at = datetime.combine(order.created_at.date(), time(10, 0))
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=order.id,
            parent_document_id=parent.id if parent else None,
            document_type=document_type,
            status=status,
            idempotency_key=f"demo-{document_type.lower()}-{no}",
            fiscal_invoice_no=no,
            fiscal_control_no=f"00-{no}",
            fiscal_serial=terminal.fiscal_serial,
            fiscal_issued_at=issued_at,
            client_name=order.client_name,
            client_rif=order.client_rif or "V-00000000",
            currency="VES",
            bcv_rate=Decimal(str(order_rate)),
            base_total_bs=Decimal(str(base_bs)),
            tax_total_bs=Decimal(str(tax_bs)),
            igtf_total_bs=Decimal(str(igtf_bs)),
            total_bs=Decimal(str(total_bs)),
            total_usd_reference=Decimal(str(_q2(total_bs / order_rate))) if order_rate else Decimal("0"),
            request_payload=json.dumps({"mock": True, "source": "seed_demo_extras", "order_no": order.order_no}, ensure_ascii=False),
            response_payload=json.dumps({"mock": True, "invoice_no": no, "status": status}, ensure_ascii=False),
            error_code="DEMO_ERROR" if status == "FAILED" else None,
            error_message=error,
            retryable=status == "FAILED",
            attempt_count=1 if status != "FAILED" else 3,
            created_at=issued_at,
            updated_at=issued_at,
        )
        session.add(doc)
        session.flush()
        for line_no, item in enumerate(order.items, start=1):
            base_line = _q2(float(item.base_subtotal_usd or 0) * order_rate) * sign
            tax_line = _q2(float(item.tax_subtotal_usd or 0) * order_rate) * sign
            total_line = _q2(base_line + tax_line)
            session.add(FiscalDocumentLine(
                document_id=doc.id,
                line_no=line_no,
                order_item_id=item.id,
                part_id=item.part_id,
                description=item.name,
                quantity=Decimal(str(item.quantity)),
                unit_price_bs=Decimal(str(_q2(float(item.price_usd or 0) * order_rate) * sign)),
                tax_code="IVA",
                tax_rate=Decimal(str(item.tax_rate or 0.16)),
                base_bs=Decimal(str(base_line)),
                tax_bs=Decimal(str(tax_line)),
                total_bs=Decimal(str(total_line)),
                source_line_id=item.id,
            ))
        session.add(FiscalEvent(
            terminal_id=terminal.id,
            document_id=doc.id,
            order_id=order.id,
            event_type="ISSUED" if status == "ISSUED" else "FAILED",
            payload=json.dumps({"mock": True, "invoice_no": no, "status": status}, ensure_ascii=False),
            actor=PAYROLL_ACTOR,
            created_at=issued_at,
        ))
        return doc

    invoice_1 = add_document(orders[0], "00000001")
    invoice_2 = add_document(orders[1], "00000002")
    credit_note = add_document(
        orders[0],
        "00000003",
        document_type="CREDIT_NOTE",
        parent=invoice_1,
        sign=-1,
    )
    failed = add_document(
        orders[1],
        "00000004",
        status="FAILED",
        error="DEMO: fallo simulado para probar la bandeja de errores.",
    )

    docs = [invoice_1, invoice_2, credit_note]
    total_base = _q2(sum(float(d.base_total_bs or 0) for d in docs))
    total_tax = _q2(sum(float(d.tax_total_bs or 0) for d in docs))
    total_igtf = _q2(sum(float(d.igtf_total_bs or 0) for d in docs))
    total = _q2(sum(float(d.total_bs or 0) for d in docs))
    z_date = datetime.combine(orders[0].created_at.date(), time(19, 45))
    session.add(FiscalZReport(
        terminal_id=terminal.id,
        z_no="0001",
        business_date=z_date,
        invoice_from=invoice_1.fiscal_invoice_no,
        invoice_to=credit_note.fiscal_invoice_no,
        invoice_count=2,
        gross_bs=Decimal(str(_q2(total + total_igtf))),
        exempt_bs=Decimal("0"),
        base_bs=Decimal(str(total_base)),
        tax_bs=Decimal(str(total_tax)),
        igtf_bs=Decimal(str(total_igtf)),
        total_bs=Decimal(str(total)),
        erp_total_bs=Decimal(str(total)),
        diff_bs=Decimal("0"),
        diff_detail="DEMO: sin diferencia",
        status="CLOSED",
        closed_by=PAYROLL_ACTOR,
        created_at=z_date,
    ))
    session.commit()
    return {
        "terminal": terminal.id,
        "documents": 4,
        "credit_notes": 1,
        "z_reports": 1,
        "failed_documents": 1,
        "last_invoice_no": failed.fiscal_invoice_no,
    }


def run() -> dict[str, object]:
    with Session(engine) as session:
        rates = seed_daily_rates(session)
        cash = seed_cash_ops(session)
        payroll = seed_payroll(session)
        fiscal = seed_fiscal(session)
    return {"rates": rates, "cash": cash, "payroll": payroll, "fiscal": fiscal}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
