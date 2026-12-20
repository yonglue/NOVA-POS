"""Z 报告手工录入与 CSV/XLSX 导入服务。

边界：
- 只写 `FiscalZReport`，不改发票、订单或账本金额。
- Z 金额以税控机报表为准；`total_bs` 必填，组件缺失不反推。
- `terminal_id + z_no` 唯一；重复且核心字段一致时幂等，冲突则拒绝。
- `erp_total_bs` 默认按同一终端“上一份 Z 到本份 Z”之间的有效税控单据汇总；
  首个 Z 从当天 00:00 起算，调用方可显式传入覆盖值。
- 服务层不 commit，事务由调用方控制。
"""

from __future__ import annotations

import csv
import io
import json
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from openpyxl import load_workbook
from sqlalchemy import func
from sqlmodel import Session, select

from app.fiscal.constants import (
    FISCAL_STATUS_ISSUED,
    FISCAL_STATUS_MANUAL_ENTERED,
)
from app.fiscal.models import FiscalDocument, FiscalTerminal, FiscalZReport
from app.services.tax_book_service import TaxBookError
from app.services.money import require_amount
from app.utils.timezone import VENEZUELA_TZ

Z_STATUS_CLOSED = "CLOSED"
Z_STATUS_ISSUED = "ISSUED"
Z_STATUS_RECONCILED = "RECONCILED"
Z_STATUS_DIFF = "DIFF"
Z_ENTRY_STATUSES = {
    Z_STATUS_CLOSED,
    Z_STATUS_ISSUED,
    Z_STATUS_RECONCILED,
    Z_STATUS_DIFF,
}
Z_STATUS_ALIASES = {
    "EMITIDO": Z_STATUS_ISSUED,
    "EMITIDA": Z_STATUS_ISSUED,
    "CERRADO": Z_STATUS_CLOSED,
    "CERRADA": Z_STATUS_CLOSED,
    "CONCILIADO": Z_STATUS_RECONCILED,
    "CONCILIADA": Z_STATUS_RECONCILED,
    "DIFERENCIA": Z_STATUS_DIFF,
    "CON_DIFERENCIA": Z_STATUS_DIFF,
}
Z_BOUNDARY_EXCLUDED_STATUSES = ("VOID", "FAILED")
Z_ERP_DOCUMENT_STATUSES = (FISCAL_STATUS_ISSUED, FISCAL_STATUS_MANUAL_ENTERED)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
MAX_Z_IMPORT_BYTES = 5 * 1024 * 1024
MAX_Z_IMPORT_ROWS = 5000
MAX_Z_XLSX_ENTRIES = 500
MAX_Z_XLSX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024


class ZReportError(TaxBookError):
    """带导入行号的 Z 报告错误。"""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        row_number: Optional[int] = None,
    ):
        super().__init__(code, message)
        self.row_number = row_number


@dataclass
class ZReportSaveResult:
    report: FiscalZReport
    created: bool
    warnings: list[str] = field(default_factory=list)


# 官方/手工模板常见表头。键统一成内部字段名，值会在读取时做去重音、去符号处理。
_HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "terminal_id": ("terminal_id", "id_terminal", "terminalid"),
    "terminal_code": (
        "terminal_code",
        "codigo_terminal",
        "codigo_de_terminal",
        "terminal",
        "caja",
        "codigo_caja",
        "cod_caja",
        "cod_terminal",
    ),
    "z_no": (
        "z_no",
        "nro_z",
        "numero_z",
        "numero_de_z",
        "reporte_z",
        "nro_reporte_z",
        "n_z",
        "z",
    ),
    "business_date": (
        "business_date",
        "fecha",
        "fecha_z",
        "fecha_reporte",
        "fecha_cierre",
        "fecha_hora",
        "fecha_y_hora",
    ),
    "shift_id": ("shift_id", "id_turno", "turno_id", "turno"),
    "invoice_from": (
        "invoice_from",
        "factura_desde",
        "desde",
        "nro_factura_desde",
        "numero_factura_desde",
    ),
    "invoice_to": (
        "invoice_to",
        "factura_hasta",
        "hasta",
        "nro_factura_hasta",
        "numero_factura_hasta",
    ),
    "invoice_count": (
        "invoice_count",
        "cantidad_facturas",
        "cantidad_de_facturas",
        "facturas",
        "cantidad",
        "nro_facturas",
    ),
    "gross_bs": ("gross_bs", "bruto", "total_bruto", "monto_bruto", "bruto_bs"),
    "exempt_bs": ("exempt_bs", "exento", "exento_bs", "monto_exento"),
    "base_bs": ("base_bs", "base", "base_imponible", "base_imponible_bs"),
    "tax_bs": ("tax_bs", "iva", "iva_bs", "impuesto", "impuesto_iva"),
    "igtf_bs": ("igtf_bs", "igtf", "monto_igtf"),
    "total_bs": ("total_bs", "total", "total_general", "monto_total"),
    "erp_total_bs": ("erp_total_bs", "total_erp", "erp", "total_sistema"),
    "status": ("status", "estado", "situacion"),
    "raw_response": ("raw_response", "respuesta", "respuesta_cruda", "raw"),
    "diff_detail": ("diff_detail", "detalle_diferencia", "detalle", "observacion"),
    "closed_by": ("closed_by", "cerrado_por", "operador", "usuario"),
}

_HEADER_LOOKUP = {
    alias: canonical
    for canonical, aliases in _HEADER_ALIASES.items()
    for alias in aliases
}


def _now_ve() -> datetime:
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _money(value: Any, *, field_name: str = "monto") -> Decimal:
    """解析 Bs 金额，兼容 1.234,56 / 1,234.56 / 1 234,56。"""
    return require_amount(
        value,
        field_name=field_name,
        error_type=ZReportError,
        code="Z_AMOUNT_INVALID",
        default=ZERO,
    )


def _integer(value: Any, *, field_name: str) -> int:
    if value is None or value == "":
        return 0
    amount = _money(value, field_name=field_name)
    if amount != amount.to_integral_value():
        raise ZReportError(
            "Z_INTEGER_INVALID",
            f"{field_name} debe ser un número entero: {value!r}.",
        )
    return int(amount)


def _parse_business_date(value: Any) -> datetime:
    """Z 业务时间统一存委内瑞拉本地 naive 时间；纯日期按当天 23:59:59。"""
    if isinstance(value, datetime):
        dt = value
        date_only = dt.time() == time.min
    elif isinstance(value, date):
        dt = datetime.combine(value, time(23, 59, 59))
        date_only = True
    else:
        text = str(value or "").strip()
        if not text:
            raise ZReportError("Z_DATE_REQUIRED", "La fecha del Reporte Z es obligatoria.")
        date_only = ":" not in text and "T" not in text
        normalized = text.replace("Z", "+00:00")
        dt = None
        try:
            dt = datetime.fromisoformat(normalized)
        except ValueError:
            for fmt in (
                "%d/%m/%Y %H:%M:%S",
                "%d/%m/%Y %H:%M",
                "%d/%m/%Y",
                "%d-%m-%Y %H:%M:%S",
                "%d-%m-%Y %H:%M",
                "%d-%m-%Y",
                "%Y/%m/%d %H:%M:%S",
                "%Y/%m/%d %H:%M",
                "%Y/%m/%d",
            ):
                try:
                    dt = datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
        if dt is None:
            raise ZReportError(
                "Z_DATE_INVALID",
                f"Fecha del Reporte Z inválida: {value!r}.",
            )

    if dt.tzinfo is not None:
        dt = dt.astimezone(VENEZUELA_TZ).replace(tzinfo=None)
    if date_only:
        dt = dt.replace(hour=23, minute=59, second=59, microsecond=0)
    return dt


def _normalize_header(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _canonical_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """把 Excel/CSV/调用方字典的键统一成内部字段名。"""
    result: dict[str, Any] = {}
    for key, value in row.items():
        if key is None:
            continue
        canonical = _HEADER_LOOKUP.get(_normalize_header(key))
        if canonical:
            result[canonical] = value
    return result


def _has_value(value: Any) -> bool:
    return value is not None and str(value).strip() != ""


def _terminal(
    session: Session,
    *,
    terminal_id: int | None,
    terminal_code: str | None,
) -> FiscalTerminal:
    if terminal_id:
        terminal = session.get(FiscalTerminal, int(terminal_id))
        if terminal is None:
            raise ZReportError(
                "Z_TERMINAL_NOT_FOUND",
                f"No existe el terminal fiscal {terminal_id}.",
            )
        return terminal
    code = (terminal_code or "").strip()
    if not code:
        raise ZReportError(
            "Z_TERMINAL_REQUIRED",
            "Indique terminal_id o código de terminal.",
        )
    terminal = session.exec(
        select(FiscalTerminal).where(func.lower(FiscalTerminal.code) == code.lower())
    ).first()
    if terminal is None:
        raise ZReportError(
            "Z_TERMINAL_NOT_FOUND",
            f"No existe el terminal fiscal {code}.",
        )
    return terminal


def _normalize_payload(
    row: Mapping[str, Any],
    *,
    row_number: Optional[int] = None,
    default_status: str = Z_STATUS_CLOSED,
) -> dict[str, Any]:
    z_no = str(row.get("z_no") or "").strip()
    if not z_no:
        raise ZReportError(
            "Z_NO_REQUIRED",
            "El número de Reporte Z es obligatorio.",
            row_number=row_number,
        )
    if len(z_no) > 40:
        raise ZReportError(
            "Z_NO_TOO_LONG",
            "El número de Reporte Z supera 40 caracteres.",
            row_number=row_number,
        )

    status = str(row.get("status") or default_status).strip().upper()
    status = Z_STATUS_ALIASES.get(status, status)
    if status not in Z_ENTRY_STATUSES:
        raise ZReportError(
            "Z_STATUS_INVALID",
            f"Estado de Reporte Z no admitido para carga: {status}.",
            row_number=row_number,
        )

    business_date = _parse_business_date(row.get("business_date"))
    invoice_count = _integer(
        row.get("invoice_count"), field_name="cantidad de facturas"
    )
    if invoice_count < 0:
        raise ZReportError(
            "Z_INVOICE_COUNT_INVALID",
            "La cantidad de facturas no puede ser negativa.",
            row_number=row_number,
        )

    amounts = {
        "gross_bs": _money(row.get("gross_bs"), field_name="bruto"),
        "exempt_bs": _money(row.get("exempt_bs"), field_name="exento"),
        "base_bs": _money(row.get("base_bs"), field_name="base imponible"),
        "tax_bs": _money(row.get("tax_bs"), field_name="IVA"),
        "igtf_bs": _money(row.get("igtf_bs"), field_name="IGTF"),
    }
    for field_name, amount in amounts.items():
        if amount < 0:
            raise ZReportError(
                "Z_AMOUNT_NEGATIVE",
                f"{field_name} no puede ser negativo.",
                row_number=row_number,
            )

    if _has_value(row.get("total_bs")):
        total_bs = _money(row.get("total_bs"), field_name="total")
    else:
        total_bs = sum(amounts.values(), ZERO)
        if total_bs == ZERO:
            raise ZReportError(
                "Z_TOTAL_REQUIRED",
                "Indique el total del Reporte Z.",
                row_number=row_number,
            )
    if total_bs < 0:
        raise ZReportError(
            "Z_AMOUNT_NEGATIVE",
            "total_bs no puede ser negativo.",
            row_number=row_number,
        )

    components = sum(amounts.values(), ZERO)
    warnings: list[str] = []
    if components != ZERO and components != total_bs:
        warnings.append(
            "Z_TOTAL_COMPONENT_MISMATCH: "
            f"componentes {components} / total {total_bs}"
        )

    erp_total_bs = None
    if _has_value(row.get("erp_total_bs")):
        erp_total_bs = _money(row.get("erp_total_bs"), field_name="total ERP")
        if erp_total_bs < 0:
            raise ZReportError(
                "Z_AMOUNT_NEGATIVE",
                "erp_total_bs no puede ser negativo.",
                row_number=row_number,
            )

    shift_id = row.get("shift_id")
    if _has_value(shift_id):
        shift_id = _integer(shift_id, field_name="turno")
        if shift_id <= 0:
            raise ZReportError(
                "Z_SHIFT_INVALID",
                "shift_id debe ser un entero positivo.",
                row_number=row_number,
            )
    else:
        shift_id = None

    terminal_id = row.get("terminal_id")
    if _has_value(terminal_id):
        terminal_id = _integer(terminal_id, field_name="terminal_id")
        if terminal_id <= 0:
            raise ZReportError(
                "Z_TERMINAL_INVALID",
                "terminal_id debe ser un entero positivo.",
                row_number=row_number,
            )
    else:
        terminal_id = None

    raw_response = row.get("raw_response")
    if not _has_value(raw_response):
        raw_response = None
    elif not isinstance(raw_response, str):
        raw_response = json.dumps(raw_response, ensure_ascii=False, default=str)

    return {
        "terminal_id": terminal_id,
        "terminal_code": str(row.get("terminal_code") or "").strip() or None,
        "z_no": z_no,
        "business_date": business_date,
        "shift_id": shift_id,
        "invoice_from": str(row.get("invoice_from") or "").strip() or None,
        "invoice_to": str(row.get("invoice_to") or "").strip() or None,
        "invoice_count": invoice_count,
        **amounts,
        "total_bs": total_bs,
        "erp_total_bs": erp_total_bs,
        "status": status,
        "raw_response": raw_response,
        "diff_detail": str(row.get("diff_detail") or "").strip() or None,
        "closed_by": str(row.get("closed_by") or "").strip() or None,
        "warnings": warnings,
    }


def _previous_z_report(
    session: Session,
    *,
    terminal_id: int,
    before: datetime,
) -> Optional[FiscalZReport]:
    return session.exec(
        select(FiscalZReport)
        .where(
            FiscalZReport.terminal_id == terminal_id,
            FiscalZReport.business_date < before,
            FiscalZReport.status.not_in(Z_BOUNDARY_EXCLUDED_STATUSES),
        )
        .order_by(FiscalZReport.business_date.desc(), FiscalZReport.id.desc())
        .limit(1)
    ).first()


def _invoice_number(value: Any) -> Optional[int]:
    digits = re.findall(r"\d+", str(value or ""))
    return int(digits[-1]) if digits else None


def erp_total_for_z(
    session: Session,
    *,
    terminal_id: int,
    business_date: datetime,
    start_override: Optional[datetime] = None,
    invoice_from: Optional[str] = None,
    invoice_to: Optional[str] = None,
) -> Decimal:
    """按终端汇总上一份 Z 到本份 Z 之间的有效税控单据总额。

    有上一份 Z 时，从上一份 Z 的业务时间起算；没有上一份 Z 时，优先按本份
    Z 的发票号区间筛，缺区间则汇总该终端截至本份 Z 的全部有效单据。
    贷项单在 `FiscalDocument.total_bs` 已是负数，直接相加；
    `VOIDED` / `TEST_ISSUED` / 草稿不计。
    """
    previous = None
    if start_override is None:
        previous = _previous_z_report(
            session, terminal_id=terminal_id, before=business_date
        )
    start = start_override or (previous.business_date if previous else None)

    effective_ts = func.coalesce(
        FiscalDocument.fiscal_issued_at,
        FiscalDocument.created_at,
    )
    stmt = select(FiscalDocument).where(
        FiscalDocument.terminal_id == terminal_id,
        FiscalDocument.status.in_(Z_ERP_DOCUMENT_STATUSES),
        effective_ts <= business_date,
    )
    if start is not None:
        stmt = stmt.where(effective_ts > start)
    documents = session.exec(stmt).all()

    first_no = _invoice_number(invoice_from)
    last_no = _invoice_number(invoice_to)
    if start is None and first_no is not None and last_no is not None:
        lower, upper = sorted((first_no, last_no))
        documents = [
            doc
            for doc in documents
            if (number := _invoice_number(doc.fiscal_invoice_no)) is not None
            and lower <= number <= upper
        ]

    return sum((_money(doc.total_bs) for doc in documents), ZERO).quantize(CENT)


def _same_core(existing: FiscalZReport, payload: Mapping[str, Any]) -> bool:
    return all(
        (
            existing.business_date == payload["business_date"],
            (existing.invoice_from or "") == (payload["invoice_from"] or ""),
            (existing.invoice_to or "") == (payload["invoice_to"] or ""),
            existing.invoice_count == payload["invoice_count"],
            _money(existing.gross_bs) == payload["gross_bs"],
            _money(existing.exempt_bs) == payload["exempt_bs"],
            _money(existing.base_bs) == payload["base_bs"],
            _money(existing.tax_bs) == payload["tax_bs"],
            _money(existing.igtf_bs) == payload["igtf_bs"],
            _money(existing.total_bs) == payload["total_bs"],
            existing.status == payload["status"],
        )
    )


def _build_report(
    session: Session,
    *,
    terminal: FiscalTerminal,
    payload: Mapping[str, Any],
    actor: str,
) -> tuple[FiscalZReport, list[str]]:
    warnings = list(payload["warnings"])
    erp_total = payload["erp_total_bs"]
    if erp_total is None:
        erp_total = erp_total_for_z(
            session,
            terminal_id=terminal.id,
            business_date=payload["business_date"],
            invoice_from=payload["invoice_from"],
            invoice_to=payload["invoice_to"],
        )
        warnings.append("ERP_TOTAL_CALCULATED")
    diff = (erp_total - payload["total_bs"]).quantize(CENT)
    report = FiscalZReport(
        terminal_id=terminal.id,
        z_no=payload["z_no"],
        business_date=payload["business_date"],
        shift_id=payload["shift_id"],
        invoice_from=payload["invoice_from"],
        invoice_to=payload["invoice_to"],
        invoice_count=payload["invoice_count"],
        gross_bs=payload["gross_bs"],
        exempt_bs=payload["exempt_bs"],
        base_bs=payload["base_bs"],
        tax_bs=payload["tax_bs"],
        igtf_bs=payload["igtf_bs"],
        total_bs=payload["total_bs"],
        erp_total_bs=erp_total,
        diff_bs=diff,
        diff_detail=payload["diff_detail"],
        status=payload["status"],
        raw_response=payload["raw_response"],
        closed_by=payload["closed_by"] or actor,
        created_at=_now_ve(),
    )
    return report, warnings


def record_z_report(
    session: Session,
    *,
    z_no: str,
    business_date: datetime | date | str,
    actor: str,
    terminal_id: Optional[int] = None,
    terminal_code: Optional[str] = None,
    shift_id: Optional[int] = None,
    invoice_from: Optional[str] = None,
    invoice_to: Optional[str] = None,
    invoice_count: int = 0,
    gross_bs: Any = ZERO,
    exempt_bs: Any = ZERO,
    base_bs: Any = ZERO,
    tax_bs: Any = ZERO,
    igtf_bs: Any = ZERO,
    total_bs: Any = None,
    erp_total_bs: Any = None,
    status: str = Z_STATUS_CLOSED,
    raw_response: Any = None,
    diff_detail: Optional[str] = None,
    closed_by: Optional[str] = None,
) -> ZReportSaveResult:
    """单份 Z 报告手工录入；同一 terminal + z_no 重复提交时幂等。"""
    payload = _normalize_payload(
        {
            "terminal_id": terminal_id,
            "terminal_code": terminal_code,
            "z_no": z_no,
            "business_date": business_date,
            "shift_id": shift_id,
            "invoice_from": invoice_from,
            "invoice_to": invoice_to,
            "invoice_count": invoice_count,
            "gross_bs": gross_bs,
            "exempt_bs": exempt_bs,
            "base_bs": base_bs,
            "tax_bs": tax_bs,
            "igtf_bs": igtf_bs,
            "total_bs": total_bs,
            "erp_total_bs": erp_total_bs,
            "status": status,
            "raw_response": raw_response,
            "diff_detail": diff_detail,
            "closed_by": closed_by,
        }
    )
    terminal = _terminal(
        session,
        terminal_id=payload["terminal_id"],
        terminal_code=payload["terminal_code"],
    )
    existing = session.exec(
        select(FiscalZReport).where(
            FiscalZReport.terminal_id == terminal.id,
            FiscalZReport.z_no == payload["z_no"],
        )
    ).first()
    if existing is not None:
        if not _same_core(existing, payload):
            raise ZReportError(
                "Z_REPORT_CONFLICT",
                f"Ya existe el Z {payload['z_no']} del terminal {terminal.code} "
                "con otros datos.",
            )
        warnings: list[str] = []
        if payload["erp_total_bs"] is None:
            erp_total = erp_total_for_z(
                session,
                terminal_id=terminal.id,
                business_date=payload["business_date"],
                invoice_from=payload["invoice_from"],
                invoice_to=payload["invoice_to"],
            )
            new_diff = (erp_total - payload["total_bs"]).quantize(CENT)
            if erp_total != _money(existing.erp_total_bs) or new_diff != _money(
                existing.diff_bs
            ):
                existing.erp_total_bs = erp_total
                existing.diff_bs = new_diff
                session.add(existing)
                session.flush()
                warnings.append("ERP_TOTAL_REFRESHED")
        return ZReportSaveResult(report=existing, created=False, warnings=warnings)

    report, warnings = _build_report(
        session, terminal=terminal, payload=payload, actor=actor
    )
    session.add(report)
    session.flush()
    return ZReportSaveResult(report=report, created=True, warnings=warnings)


def _rows_from_matrix(matrix: Sequence[Sequence[Any]]) -> list[dict[str, Any]]:
    header_index = None
    header_map: dict[int, str] = {}
    for index, row in enumerate(matrix[:20]):
        mapped = {
            position: _HEADER_LOOKUP[_normalize_header(value)]
            for position, value in enumerate(row)
            if _normalize_header(value) in _HEADER_LOOKUP
        }
        if "z_no" in mapped.values() and len(mapped) >= 2:
            header_index = index
            header_map = mapped
            break
    if header_index is None:
        raise ZReportError(
            "Z_IMPORT_HEADER_MISSING",
            "No se encontró la columna Nro. Z en el archivo.",
        )

    rows: list[dict[str, Any]] = []
    for row in matrix[header_index + 1 :]:
        if not any(value not in (None, "") for value in row):
            continue
        if len(rows) >= MAX_Z_IMPORT_ROWS:
            raise ZReportError(
                "Z_IMPORT_TOO_MANY_ROWS",
                f"El archivo supera el máximo permitido de {MAX_Z_IMPORT_ROWS} filas.",
            )
        item: dict[str, Any] = {}
        for position, canonical in header_map.items():
            if position < len(row):
                item[canonical] = row[position]
        rows.append(item)
    if not rows:
        raise ZReportError("Z_IMPORT_EMPTY", "El archivo no contiene filas de datos.")
    return rows


def _csv_matrix(content: bytes) -> list[list[str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    if "\t" in first_line:
        delimiter = "\t"
    elif first_line.count(";") >= first_line.count(","):
        delimiter = ";"
    else:
        delimiter = ","
    try:
        return [list(row) for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    except csv.Error as exc:
        raise ZReportError("Z_IMPORT_CSV_INVALID", f"CSV inválido: {exc}") from exc


def _validate_xlsx_archive(content: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_Z_XLSX_ENTRIES:
                raise ZReportError(
                    "Z_IMPORT_XLSX_INVALID",
                    "El archivo Excel contiene demasiadas entradas internas.",
                )
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_Z_XLSX_UNCOMPRESSED_BYTES:
                raise ZReportError(
                    "Z_IMPORT_XLSX_INVALID",
                    "El archivo Excel excede el tamaño descomprimido permitido.",
                )
    except ZReportError:
        raise
    except zipfile.BadZipFile as exc:
        raise ZReportError("Z_IMPORT_XLSX_INVALID", f"Excel inválido: {exc}") from exc


def _xlsx_matrix(content: bytes) -> list[list[Any]]:
    _validate_xlsx_archive(content)
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            sheet = workbook.active
            matrix: list[list[Any]] = []
            max_matrix_rows = MAX_Z_IMPORT_ROWS + 25
            for row in sheet.iter_rows(values_only=True):
                matrix.append(list(row))
                if len(matrix) > max_matrix_rows:
                    raise ZReportError(
                        "Z_IMPORT_TOO_MANY_ROWS",
                        f"El archivo supera el máximo permitido de {MAX_Z_IMPORT_ROWS} filas.",
                    )
            return matrix
        finally:
            workbook.close()
    except ZReportError:
        raise
    except Exception as exc:  # noqa: BLE001 - openpyxl 的异常类型不稳定
        raise ZReportError(
            "Z_IMPORT_XLSX_INVALID", f"Excel inválido: {exc}"
        ) from exc


def parse_z_report_file(content: bytes, filename: str) -> list[dict[str, Any]]:
    """解析 CSV/TXT/XLSX 为内部字段字典；XLS 老格式不支持。"""
    if not content:
        raise ZReportError("Z_IMPORT_EMPTY", "El archivo está vacío.")
    if len(content) > MAX_Z_IMPORT_BYTES:
        raise ZReportError(
            "Z_IMPORT_TOO_LARGE",
            f"El archivo supera el límite de {MAX_Z_IMPORT_BYTES // (1024 * 1024)} MB.",
        )
    suffix = Path(filename or "").suffix.lower()
    if suffix in {".csv", ".txt"}:
        matrix = _csv_matrix(content)
    elif suffix == ".xlsx":
        matrix = _xlsx_matrix(content)
    elif suffix == ".xls":
        raise ZReportError(
            "Z_IMPORT_FORMAT_UNSUPPORTED",
            "El formato .xls no está soportado; guarde como .xlsx o CSV.",
        )
    else:
        raise ZReportError(
            "Z_IMPORT_FORMAT_UNSUPPORTED",
            "Formato no soportado; use CSV, TXT o XLSX.",
        )
    return _rows_from_matrix(matrix)


def plan_z_report_import(
    session: Session,
    rows: Sequence[Mapping[str, Any]],
    *,
    terminal_id: Optional[int] = None,
    terminal_code: Optional[str] = None,
) -> dict[str, Any]:
    """校验全部行并生成导入计划；不写库。

    计划结构：`to_create`（按终端/业务时间升序的待建行）、`skipped`（已存在且一致）、
    `errors`（逐行错误）。任何一行有错都不会返回可执行计划。
    """
    if not rows:
        raise ZReportError("Z_IMPORT_EMPTY", "No hay filas para importar.")

    errors: list[dict[str, Any]] = []
    prepared: list[tuple[int, dict[str, Any], FiscalTerminal]] = []
    for index, raw in enumerate(rows, start=2):
        try:
            row = _canonical_row(raw)
            payload = _normalize_payload(row, row_number=index)
            terminal = _terminal(
                session,
                terminal_id=payload["terminal_id"] or terminal_id,
                terminal_code=payload["terminal_code"] or terminal_code,
            )
            prepared.append((index, payload, terminal))
        except ZReportError as exc:
            errors.append(
                {
                    "row": exc.row_number or index,
                    "code": exc.code,
                    "message": exc.message,
                }
            )

    if errors:
        return {"to_create": [], "skipped": 0, "errors": errors}

    existing_by_key: dict[tuple[int, str], FiscalZReport] = {}
    for _, payload, terminal in prepared:
        existing = session.exec(
            select(FiscalZReport).where(
                FiscalZReport.terminal_id == terminal.id,
                FiscalZReport.z_no == payload["z_no"],
            )
        ).first()
        if existing is not None:
            existing_by_key[(terminal.id, payload["z_no"])] = existing

    seen: dict[tuple[int, str], tuple[int, dict[str, Any]]] = {}
    to_create: list[tuple[int, dict[str, Any], FiscalTerminal]] = []
    skipped = 0
    for index, payload, terminal in prepared:
        key = (terminal.id, payload["z_no"])
        if key in seen:
            previous_row, previous_payload = seen[key]
            if previous_payload == payload:
                errors.append(
                    {
                        "row": index,
                        "code": "Z_IMPORT_DUPLICATE_IN_FILE",
                        "message": (
                            f"El Z {payload['z_no']} del terminal {terminal.code} "
                            f"repite la fila {previous_row}."
                        ),
                    }
                )
            else:
                errors.append(
                    {
                        "row": index,
                        "code": "Z_REPORT_CONFLICT",
                        "message": (
                            f"El Z {payload['z_no']} del terminal {terminal.code} "
                            f"entra en conflicto con la fila {previous_row}."
                        ),
                    }
                )
            continue
        seen[key] = (index, payload)

        existing = existing_by_key.get(key)
        if existing is not None:
            if not _same_core(existing, payload):
                errors.append(
                    {
                        "row": index,
                        "code": "Z_REPORT_CONFLICT",
                        "message": (
                            f"Ya existe el Z {payload['z_no']} del terminal "
                            f"{terminal.code} con otros datos."
                        ),
                    }
                )
                continue
            skipped += 1
            continue
        to_create.append((index, payload, terminal))

    if errors:
        return {"to_create": [], "skipped": 0, "errors": errors}

    return {"to_create": to_create, "skipped": skipped, "errors": []}


def apply_z_import_plan(
    session: Session,
    plan: Mapping[str, Any],
    *,
    actor: str,
) -> dict[str, Any]:
    """执行计划：按终端 + 业务时间升序建单，整批失败时返回逐行错误（不提交）。"""
    to_create = list(plan.get("to_create") or [])
    skipped = int(plan.get("skipped") or 0)
    errors: list[dict[str, Any]] = []
    created: list[FiscalZReport] = []
    warnings: list[str] = []

    to_create.sort(
        key=lambda item: (
            item[2].id,
            item[1]["business_date"],
            item[1]["z_no"],
        )
    )
    try:
        current_row = 2
        with session.begin_nested():
            for index, payload, terminal in to_create:
                current_row = index
                report, row_warnings = _build_report(
                    session, terminal=terminal, payload=payload, actor=actor
                )
                session.add(report)
                session.flush()
                created.append(report)
                warnings.extend(
                    f"fila {index}: {warning}" for warning in row_warnings
                )
    except ZReportError as exc:
        # 理论上已在预校验阶段拦住；保留行号，避免数据库/边界异常无上下文。
        errors.append(
            {
                "row": getattr(exc, "row_number", None) or current_row,
                "code": exc.code,
                "message": exc.message,
            }
        )

    if errors:
        return {
            "status": "error",
            "created": 0,
            "skipped": 0,
            "reports": [],
            "warnings": [],
            "errors": errors,
        }

    return {
        "status": "success",
        "created": len(created),
        "skipped": skipped,
        "reports": created,
        "warnings": warnings,
        "errors": [],
    }


def import_z_reports(
    session: Session,
    rows: Sequence[Mapping[str, Any]],
    *,
    actor: str,
    terminal_id: Optional[int] = None,
    terminal_code: Optional[str] = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """批量导入 Z 报告：先计划、后应用。

    `dry_run=True` 只做校验与冲突检查，返回 `status="preview"` 与 `would_create`，
    不写库；财务可以先用它核对文件再真正导入。
    """
    plan = plan_z_report_import(
        session, rows, terminal_id=terminal_id, terminal_code=terminal_code
    )
    if plan["errors"]:
        return {
            "status": "error",
            "created": 0,
            "skipped": 0,
            "reports": [],
            "warnings": [],
            "errors": plan["errors"],
        }

    if dry_run:
        return {
            "status": "preview",
            "created": 0,
            "skipped": plan["skipped"],
            "would_create": len(plan["to_create"]),
            "reports": [],
            "warnings": [],
            "errors": [],
        }

    return apply_z_import_plan(session, plan, actor=actor)
