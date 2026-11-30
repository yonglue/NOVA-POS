"""Nómina VE 银行付款 TXT：通用分号格式，先解决“可导出、可核对”，不绑定某一家银行。

格式是 TOSERP NOMINA VE V1，列顺序固定；银行专属格式以后只替换 renderer，不改数据来源。
"""
from __future__ import annotations

import hashlib
from decimal import Decimal

from sqlmodel import Session, select

from app.models import Employee, PayrollItem, PayrollPeriod, PayrollProfile
from app.services.doc_pdf import company_from_settings
from app.services.payroll_ve import dec, q2
from app.services.config_service import read_system_settings

BANK_TXT_VERSION = "TOS_NOMINA_VE_V1"
BANK_METHODS = {"TRANSFER", "TRANSFERENCIA", "BANK_TRANSFER", "ACH", "WIRE", "PAGO_MOVIL", "ZELLE", "USDT"}
HEADER_FIELDS = [
    "EMPLEADO",
    "CEDULA",
    "NOMBRE",
    "BANCO",
    "CUENTA",
    "TITULAR",
    "MONTO",
    "MONEDA",
    "REFERENCIA",
]


def _clean(value) -> str:
    text = "" if value is None else str(value)
    return text.replace(";", ",").replace("\r", " ").replace("\n", " ").strip()


def _amount(value, currency: str) -> Decimal:
    return q2(dec(value))


def build_payroll_bank_txt(
    session: Session,
    period: PayrollPeriod,
    *,
    currency: str,
) -> dict:
    """返回 content / rows / total / sha256；调用方负责权限、状态和审计落库。"""
    currency = (currency or "VES").upper()
    if currency not in {"VES", "USD"}:
        raise ValueError("Moneda de archivo bancario inválida")

    items = session.exec(
        select(PayrollItem)
        .where(PayrollItem.period_id == period.id)
        .order_by(PayrollItem.employee_code, PayrollItem.id)
    ).all()
    employees = {
        row.id: row
        for row in session.exec(
            select(Employee).where(Employee.id.in_([item.employee_id for item in items if item.employee_id]))
        ).all()
    }
    profiles = {
        row.employee_id: row
        for row in session.exec(
            select(PayrollProfile).where(
                PayrollProfile.employee_id.in_([item.employee_id for item in items if item.employee_id])
            )
        ).all()
    }

    company = company_from_settings(read_system_settings(session))
    rows = []
    total = Decimal("0.00")
    skipped = 0
    for item in items:
        amount = _amount(item.net_usd if currency == "USD" else item.net_ves, currency)
        if amount <= 0:
            continue
        employee = employees.get(item.employee_id)
        profile = profiles.get(item.employee_id)
        method = ((getattr(profile, "payment_method", None) or getattr(item, "payment_method", None) or "")).upper()
        account = getattr(profile, "bank_account", None) or ""
        if method not in BANK_METHODS or not str(account).strip():
            skipped += 1
            continue
        reference = f"NOM-{period.id}-{item.id}-{currency}"
        rows.append(
            [
                _clean(item.employee_code or item.staff_username or item.id),
                _clean(getattr(employee, "id_number", "") or ""),
                _clean(item.employee_name or item.staff_full_name or item.staff_username or ""),
                _clean(getattr(profile, "bank_name", "") or ""),
                _clean(account),
                _clean(getattr(profile, "account_holder", "") or ""),
                f"{amount:.2f}",
                currency,
                reference,
            ]
        )
        total += amount

    lines = [
        f"TOSERP;NOMINA_VE;{BANK_TXT_VERSION}",
        f"EMPRESA;{_clean(company.get('name'))};{_clean(company.get('rif'))}",
        f"PERIODO;{period.period_start};{period.period_end};{period.id}",
        f"MONEDA;{currency}",
        f"REGISTROS;{len(rows)}",
        f"TOTAL;{total:.2f}",
        f"OMITIDOS;{skipped}",
        f"CABECERA;{';'.join(HEADER_FIELDS)}",
    ]
    for row in rows:
        lines.append("DETALLE;" + ";".join(row))
    lines.append(f"FIN;{len(rows)};{total:.2f}")

    content = "\n".join(lines) + "\n"
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    return {
        "content": content,
        "rows": rows,
        "row_count": len(rows),
        "skipped": skipped,
        "total": total,
        "sha256": digest,
        "filename": f"nomina_{period.period_start}_{period.period_end}_{currency.lower()}.txt",
        "currency": currency,
        "version": BANK_TXT_VERSION,
    }
