"""会计税务 API 的纯格式化规则。"""

import json
from datetime import date, datetime
from typing import Optional

from app.services.money import quantize_cent, quantize_rate


def money(value) -> float:
    return float(quantize_cent(value, default=0))


def percent(value) -> float:
    return float(quantize_rate(value, default=0))


def date_text(value: Optional[date]) -> Optional[str]:
    return value.isoformat() if value else None


def datetime_text(value: Optional[datetime]) -> Optional[str]:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else None


def flags(value: Optional[str]) -> list[str]:
    if not value:
        return []
    # TaxBookEntry.row_flags se guarda como JSON ("[\"EXEMPT\", ...]"):
    # split(",") devolvía fragmentos con corchetes/comillas y rompía la UI.
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return [item.strip() for item in str(value).split(",") if item.strip()]
    if isinstance(parsed, list):
        return [str(item) for item in parsed if item]
    return [str(parsed)] if parsed else []


def z_payload(report) -> dict:
    return {
        "id": report.id,
        "terminal_id": report.terminal_id,
        "z_no": report.z_no,
        "business_date": datetime_text(report.business_date),
        "invoice_from": report.invoice_from,
        "invoice_to": report.invoice_to,
        "invoice_count": report.invoice_count,
        "gross_bs": money(report.gross_bs),
        "exempt_bs": money(report.exempt_bs),
        "base_bs": money(report.base_bs),
        "tax_bs": money(report.tax_bs),
        "igtf_bs": money(report.igtf_bs),
        "total_bs": money(report.total_bs),
        "erp_total_bs": money(report.erp_total_bs),
        "diff_bs": money(report.diff_bs),
        "status": report.status,
        "diff_detail": report.diff_detail,
        "closed_by": report.closed_by,
        "created_at": datetime_text(report.created_at),
    }


def withholding_payload(record) -> dict:
    return {
        "id": record.id,
        "direction": record.direction,
        "source_type": record.source_type,
        "source_id": record.source_id,
        "agent_rif": record.agent_rif,
        "agent_name": record.agent_name,
        "subject_rif": record.subject_rif,
        "subject_name": record.subject_name,
        "base_bs": money(record.base_bs),
        "iva_bs": money(record.iva_bs),
        "retencion_pct": percent(record.retencion_pct),
        "retencion_bs": money(record.retencion_bs),
        "certificate_no": record.certificate_no,
        "certificate_date": date_text(record.certificate_date),
        "period_start": date_text(record.period_start),
        "period_end": date_text(record.period_end),
        "source_channel": record.source_channel,
        "external_id": record.external_id,
        "status": record.status,
        "attachment_path": record.attachment_path,
        "created_by": record.created_by,
        "created_at": datetime_text(record.created_at),
        "updated_at": datetime_text(record.updated_at),
    }
