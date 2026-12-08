"""PR7-A 代扣凭证：手工、Excel/CSV 导入、外部适配器骨架与幂等。

边界：
- 只写 `tax_withholding_record`，不改账本金额、订单、发票或库存。
- 凭证号 + 代扣主体 RIF + 被扣主体 RIF 是业务唯一键；重复且核心字段一致时
  幂等返回原记录，核心字段冲突时拒绝。
- 外部接入额外用 `source_channel=INTEGRATION + external_id` 做幂等键；当前只
  是适配器骨架，真实签名/认证/接口规范等 D8 确认后再接。
- 服务层不 commit，事务由调用方控制。
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping, Optional, Sequence

from openpyxl import load_workbook
from sqlmodel import Session, select

from app.fiscal.models import TaxWithholdingRecord
from app.services.tax_book_service import TaxBookError, is_valid_rif

DIRECTION_SALES = "SALES"
DIRECTION_PURCHASES = "PURCHASES"
DIRECTIONS = {DIRECTION_SALES, DIRECTION_PURCHASES}

CHANNEL_MANUAL = "MANUAL"
CHANNEL_IMPORT = "IMPORT"
CHANNEL_INTEGRATION = "INTEGRATION"
CHANNELS = {CHANNEL_MANUAL, CHANNEL_IMPORT, CHANNEL_INTEGRATION}

STATUS_PENDING = "PENDING"
STATUS_RECEIVED = "RECEIVED"
STATUS_ISSUED = "ISSUED"
STATUS_VOID = "VOID"
STATUSES = {STATUS_PENDING, STATUS_RECEIVED, STATUS_ISSUED, STATUS_VOID}

DIRECTION_ALIASES = {
    "SALES": DIRECTION_SALES,
    "SALE": DIRECTION_SALES,
    "VENTA": DIRECTION_SALES,
    "VENTAS": DIRECTION_SALES,
    "EMITIDA": DIRECTION_SALES,
    "PURCHASES": DIRECTION_PURCHASES,
    "PURCHASE": DIRECTION_PURCHASES,
    "COMPRA": DIRECTION_PURCHASES,
    "COMPRAS": DIRECTION_PURCHASES,
    "RECIBIDA": DIRECTION_PURCHASES,
}
STATUS_ALIASES = {
    "PENDIENTE": STATUS_PENDING,
    "PENDING": STATUS_PENDING,
    "RECIBIDO": STATUS_RECEIVED,
    "RECIBIDA": STATUS_RECEIVED,
    "RECEIVED": STATUS_RECEIVED,
    "EMITIDO": STATUS_ISSUED,
    "EMITIDA": STATUS_ISSUED,
    "ISSUED": STATUS_ISSUED,
    "ANULADO": STATUS_VOID,
    "ANULADA": STATUS_VOID,
    "VOID": STATUS_VOID,
}

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
PCT = Decimal("0.0001")


class WithholdingError(TaxBookError):
    """带导入行号的代扣凭证错误。"""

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
class WithholdingSaveResult:
    record: TaxWithholdingRecord
    created: bool
    warnings: list[str] = field(default_factory=list)


_HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "direction": (
        "direction",
        "direccion",
        "sentido",
        "tipo",
        "tipo_retencion",
    ),
    "agent_rif": (
        "agent_rif",
        "rif_agente",
        "agente_rif",
        "rif_del_agente",
        "rif_agente_retenedor",
    ),
    "agent_name": (
        "agent_name",
        "nombre_agente",
        "agente_nombre",
        "razon_social_agente",
    ),
    "subject_rif": (
        "subject_rif",
        "rif_sujeto",
        "sujeto_rif",
        "rif_del_sujeto",
        "rif_sujeto_retenido",
    ),
    "subject_name": (
        "subject_name",
        "nombre_sujeto",
        "sujeto_nombre",
        "razon_social_sujeto",
    ),
    "base_bs": ("base_bs", "base", "base_imponible", "monto_base"),
    "iva_bs": ("iva_bs", "iva", "impuesto", "monto_iva", "iva_retenido"),
    "retencion_pct": (
        "retencion_pct",
        "porcentaje_retencion",
        "pct_retencion",
        "pct_retencion_iva",
        "retencion_pct_iva",
        "pct_retencion_%",
        "retencion_%",
        "alicuota",
        "porcentaje",
        "pct",
    ),
    "retencion_bs": (
        "retencion_bs",
        "monto_retenido",
        "retencion_monto",
        "total_retenido",
        "retencion_iva_bs",
    ),
    "certificate_no": (
        "certificate_no",
        "comprobante",
        "certificado",
        "comprobante_no",
        "nro_comprobante",
        "numero_comprobante",
        "nro_certificado",
        "certificado_no",
        "numero_certificado",
    ),
    "certificate_date": (
        "certificate_date",
        "fecha_comprobante",
        "fecha_certificado",
        "fecha",
    ),
    "period_start": (
        "period_start",
        "periodo_desde",
        "desde",
        "inicio_periodo",
        "periodo_inicio",
    ),
    "period_end": (
        "period_end",
        "periodo_hasta",
        "hasta",
        "fin_periodo",
        "periodo_fin",
    ),
    "status": ("status", "estado", "situacion"),
    "external_id": (
        "external_id",
        "id_externo",
        "referencia_externa",
        "ref_externa",
        "id_integracion",
    ),
    "source_type": ("source_type", "tipo_origen"),
    "source_id": ("source_id", "id_origen"),
    "attachment_path": ("attachment_path", "adjunto", "archivo_adjunto"),
}

_HEADER_LOOKUP = {
    alias: canonical
    for canonical, aliases in _HEADER_ALIASES.items()
    for alias in aliases
}
_REQUIRED_HEADERS = {"certificate_no", "agent_rif", "subject_rif"}


def _now_ve() -> datetime:
    from app.utils.timezone import VENEZUELA_TZ

    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _normalize_header(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("%", " pct ")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower())
    return text.strip("_")


def _text(value: Any) -> str:
    return str(value or "").strip()


def _rif(value: Any, *, field_name: str) -> str:
    rif = _text(value).upper().replace(" ", "")
    if not rif:
        raise WithholdingError(
            "WITHHOLDING_RIF_MISSING", f"Falta {field_name}."
        )
    if not is_valid_rif(rif):
        raise WithholdingError(
            "WITHHOLDING_RIF_INVALID", f"{field_name} no es un RIF válido: {rif}."
        )
    return rif


def _direction(value: Any) -> str:
    normalized = _text(value).upper()
    result = DIRECTION_ALIASES.get(normalized)
    if result is None:
        raise WithholdingError(
            "WITHHOLDING_DIRECTION_INVALID",
            f"Dirección no soportada: {value!r}.",
        )
    return result


def _status(value: Any) -> str:
    normalized = _text(value).upper() or STATUS_RECEIVED
    result = STATUS_ALIASES.get(normalized)
    if result is None:
        raise WithholdingError(
            "WITHHOLDING_STATUS_INVALID", f"Estado no soportado: {value!r}."
        )
    return result


def _date(value: Any, *, field_name: str, required: bool = True) -> Optional[date]:
    if value is None or _text(value) == "":
        if required:
            raise WithholdingError(
                "WITHHOLDING_DATE_MISSING", f"Falta {field_name}."
            )
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = _text(value)
    if "T" in raw:
        raw = raw.split("T", 1)[0]
    if " " in raw:
        raw = raw.split(" ", 1)[0]
    raw = raw.replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    raise WithholdingError(
        "WITHHOLDING_DATE_INVALID",
        f"{field_name} no es una fecha válida: {value!r}.",
    )


def _money(value: Any, *, field_name: str) -> Optional[Decimal]:
    if value is None or _text(value) == "":
        return None
    if isinstance(value, Decimal):
        return value.quantize(CENT, rounding=ROUND_HALF_UP)
    if isinstance(value, (int, float)):
        return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    raw = _text(value).replace("\u00a0", " ")
    if raw.lower() in {"-", "—", "n/a", "na", "null", "none"}:
        return None
    negative = raw.startswith("(") and raw.endswith(")")
    if negative:
        raw = raw[1:-1]
    raw = re.sub(r"[^\d,.\-+]", "", raw)
    if raw in {"", "-", "+", ".", ","}:
        return None
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        parts = raw.split(",")
        if len(parts) == 2 and 0 < len(parts[1]) <= 2:
            raw = raw.replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif raw.count(".") == 1:
        left, right = raw.split(".", 1)
        if len(right) == 3 and 1 <= len(left) <= 3 and left.isdigit():
            raw = left + right
    elif raw.count(".") > 1:
        parts = raw.split(".")
        if all(len(part) == 3 for part in parts[1:]):
            raw = "".join(parts)
        else:
            raw = "".join(parts[:-1]) + "." + parts[-1]
    try:
        result = Decimal(raw)
    except InvalidOperation as exc:
        raise WithholdingError(
            "WITHHOLDING_AMOUNT_INVALID",
            f"{field_name} no es un monto válido: {value!r}.",
        ) from exc
    if negative:
        result = -result
    return result.quantize(CENT, rounding=ROUND_HALF_UP)


def _percent(value: Any) -> Optional[Decimal]:
    if value is None or _text(value) == "":
        return None
    if isinstance(value, (int, float, Decimal)):
        raw = str(value).strip()
        has_percent_sign = False
    else:
        raw = _text(value)
        has_percent_sign = raw.endswith("%")
        if has_percent_sign:
            raw = raw[:-1].strip()
    raw = raw.replace(",", ".")
    raw = re.sub(r"[^\d.\-+]", "", raw)
    if raw in {"", "-", "+", ".", "-.", "+."}:
        return None
    try:
        result = Decimal(raw)
    except InvalidOperation as exc:
        raise WithholdingError(
            "WITHHOLDING_PERCENT_INVALID",
            f"Porcentaje no válido: {value!r}.",
        ) from exc
    # Excel suele exportar 75% como 0,75; 0,75% explícito se respeta por el signo %.
    if not has_percent_sign and 0 < result <= 1:
        result *= 100
    if result < 0 or result > 100:
        raise WithholdingError(
            "WITHHOLDING_PERCENT_INVALID",
            f"Porcentaje fuera de 0–100: {value!r}.",
        )
    return result.quantize(PCT, rounding=ROUND_HALF_UP)


def _normalize_payload(
    payload: Mapping[str, Any],
    *,
    channel: str,
    actor: str,
) -> dict:
    channel = _text(channel).upper()
    if channel not in CHANNELS:
        raise WithholdingError("WITHHOLDING_CHANNEL_INVALID", channel)

    direction = _direction(payload.get("direction"))
    agent_rif = _rif(payload.get("agent_rif"), field_name="RIF del agente")
    subject_rif = _rif(payload.get("subject_rif"), field_name="RIF del sujeto")
    certificate_no = _text(payload.get("certificate_no"))
    if not certificate_no:
        raise WithholdingError(
            "WITHHOLDING_CERTIFICATE_MISSING", "Falta el número de comprobante."
        )
    external_id = _text(payload.get("external_id")) or None
    if channel == CHANNEL_INTEGRATION and not external_id:
        raise WithholdingError(
            "WITHHOLDING_EXTERNAL_ID_MISSING",
            "La integración requiere external_id para idempotencia.",
        )

    period_start = _date(payload.get("period_start"), field_name="periodo desde")
    period_end = _date(payload.get("period_end"), field_name="periodo hasta")
    assert period_start is not None and period_end is not None
    if period_end < period_start:
        raise WithholdingError(
            "WITHHOLDING_PERIOD_INVALID", "El período termina antes de empezar."
        )

    base = _money(payload.get("base_bs"), field_name="base imponible") or ZERO
    iva = _money(payload.get("iva_bs"), field_name="IVA") or ZERO
    if base < 0 or iva < 0:
        raise WithholdingError(
            "WITHHOLDING_AMOUNT_INVALID", "La base y el IVA no pueden ser negativos."
        )
    if base == 0 and iva == 0:
        raise WithholdingError(
            "WITHHOLDING_AMOUNT_INVALID", "La base y el IVA no pueden ser ambos cero."
        )

    pct = _percent(payload.get("retencion_pct"))
    ret = _money(payload.get("retencion_bs"), field_name="retención")
    if pct is None:
        if ret is None or iva <= 0:
            raise WithholdingError(
                "WITHHOLDING_PERCENT_MISSING",
                "Indique el porcentaje de retención o el monto retenido.",
            )
        pct = (ret * 100 / iva).quantize(PCT, rounding=ROUND_HALF_UP)
        if pct < 0 or pct > 100:
            raise WithholdingError(
                "WITHHOLDING_PERCENT_INVALID", "El porcentaje calculado está fuera de 0–100."
            )
    expected = (iva * pct / 100).quantize(CENT, rounding=ROUND_HALF_UP)
    if ret is None:
        ret = expected
    elif abs(ret - expected) > Decimal("0.05"):
        raise WithholdingError(
            "WITHHOLDING_AMOUNT_MISMATCH",
            f"La retención {ret} no coincide con IVA {iva} × {pct}% = {expected}.",
        )

    certificate_date = _date(
        payload.get("certificate_date"), field_name="fecha del comprobante", required=False
    )
    try:
        source_id = int(payload.get("source_id") or 0)
    except (TypeError, ValueError) as exc:
        raise WithholdingError(
            "WITHHOLDING_SOURCE_INVALID", "source_id debe ser un entero."
        ) from exc
    return {
        "direction": direction,
        "source_type": _text(payload.get("source_type")) or channel,
        "source_id": source_id,
        "agent_rif": agent_rif,
        "agent_name": _text(payload.get("agent_name")) or None,
        "subject_rif": subject_rif,
        "subject_name": _text(payload.get("subject_name")) or None,
        "base_bs": base,
        "iva_bs": iva,
        "retencion_pct": pct,
        "retencion_bs": ret,
        "certificate_no": certificate_no,
        "certificate_date": certificate_date,
        "period_start": period_start,
        "period_end": period_end,
        "source_channel": channel,
        "external_id": external_id,
        "status": _status(payload.get("status")),
        "attachment_path": _text(payload.get("attachment_path")) or None,
        "created_by": actor,
    }


def _same_core(record: TaxWithholdingRecord, payload: Mapping[str, Any]) -> bool:
    def dec(value: Any) -> Decimal:
        return Decimal(str(value or 0)).quantize(CENT)

    return (
        record.direction == payload["direction"]
        and record.agent_rif == payload["agent_rif"]
        and record.subject_rif == payload["subject_rif"]
        and record.certificate_no == payload["certificate_no"]
        and record.period_start == payload["period_start"]
        and record.period_end == payload["period_end"]
        and dec(record.base_bs) == dec(payload["base_bs"])
        and dec(record.iva_bs) == dec(payload["iva_bs"])
        and Decimal(str(record.retencion_pct or 0)).quantize(PCT)
        == Decimal(str(payload["retencion_pct"] or 0)).quantize(PCT)
        and dec(record.retencion_bs) == dec(payload["retencion_bs"])
        and record.certificate_date == payload["certificate_date"]
    )


def _same_payload(left: Mapping[str, Any], right: Mapping[str, Any]) -> bool:
    keys = (
        "direction",
        "agent_rif",
        "subject_rif",
        "certificate_no",
        "period_start",
        "period_end",
        "base_bs",
        "iva_bs",
        "retencion_pct",
        "retencion_bs",
        "certificate_date",
    )
    return all(left.get(key) == right.get(key) for key in keys)


def _find_existing(
    session: Session, payload: Mapping[str, Any]
) -> Optional[TaxWithholdingRecord]:
    by_cert = session.exec(
        select(TaxWithholdingRecord).where(
            TaxWithholdingRecord.certificate_no == payload["certificate_no"],
            TaxWithholdingRecord.agent_rif == payload["agent_rif"],
            TaxWithholdingRecord.subject_rif == payload["subject_rif"],
        )
    ).first()
    if by_cert is not None:
        return by_cert
    if payload["source_channel"] == CHANNEL_INTEGRATION and payload["external_id"]:
        return session.exec(
            select(TaxWithholdingRecord).where(
                TaxWithholdingRecord.source_channel == CHANNEL_INTEGRATION,
                TaxWithholdingRecord.external_id == payload["external_id"],
            )
        ).first()
    return None


def _apply_metadata(record: TaxWithholdingRecord, payload: Mapping[str, Any]) -> list[str]:
    warnings: list[str] = []
    if record.status != payload["status"]:
        record.status = payload["status"]
    if payload["attachment_path"] and not record.attachment_path:
        record.attachment_path = payload["attachment_path"]
    if payload["external_id"] and not record.external_id:
        record.external_id = payload["external_id"]
    elif (
        payload["source_channel"] == CHANNEL_INTEGRATION
        and record.external_id
        and record.external_id != payload["external_id"]
    ):
        warnings.append("EXTERNAL_ID_DIFFERENT")
    record.updated_at = _now_ve()
    return warnings


def _new_record(payload: Mapping[str, Any]) -> TaxWithholdingRecord:
    return TaxWithholdingRecord(**payload)


def record_withholding(
    session: Session,
    payload: Mapping[str, Any],
    *,
    actor: str,
    source_channel: str = CHANNEL_MANUAL,
) -> WithholdingSaveResult:
    """手工/导入/外部接入共用的单条写入；重复核心字段幂等。"""
    normalized = _normalize_payload(payload, channel=source_channel, actor=actor)
    existing = _find_existing(session, normalized)
    if existing is not None:
        if not _same_core(existing, normalized):
            raise WithholdingError(
                "WITHHOLDING_CONFLICT",
                f"El comprobante {normalized['certificate_no']} ya existe con otros datos.",
            )
        warnings = _apply_metadata(existing, normalized)
        session.add(existing)
        session.flush()
        return WithholdingSaveResult(existing, False, warnings)

    record = _new_record(normalized)
    session.add(record)
    session.flush()
    return WithholdingSaveResult(record, True, [])


def _rows_from_matrix(matrix: Sequence[Sequence[Any]]) -> list[dict]:
    header_index = None
    header_map: dict[int, str] = {}
    for index, row in enumerate(matrix[:20]):
        mapped = {
            position: _HEADER_LOOKUP[_normalize_header(value)]
            for position, value in enumerate(row)
            if _normalize_header(value) in _HEADER_LOOKUP
        }
        if _REQUIRED_HEADERS.issubset(set(mapped.values())):
            header_index = index
            header_map = mapped
            break
    if header_index is None:
        raise WithholdingError(
            "WITHHOLDING_IMPORT_HEADER_MISSING",
            "No se encontraron las columnas de comprobante, RIF agente y RIF sujeto.",
        )

    rows: list[dict] = []
    for offset, row in enumerate(matrix[header_index + 1 :], start=header_index + 2):
        if not any(value not in (None, "") for value in row):
            continue
        item: dict[str, Any] = {"__row__": offset}
        for position, canonical in header_map.items():
            if position < len(row):
                item[canonical] = row[position]
        rows.append(item)
    return rows


def _read_xls(content: bytes) -> list[list[Any]]:
    """旧版 .xls 读取；xlrd 2.x 只支持 BIFF，不支持 .xlsx。"""
    try:
        import xlrd
    except ImportError as exc:  # pragma: no cover - 依赖缺失时给出可读错误
        raise WithholdingError(
            "WITHHOLDING_IMPORT_FORMAT",
            "Este equipo no tiene soporte para archivos .xls; use CSV o XLSX.",
        ) from exc
    try:
        workbook = xlrd.open_workbook(file_contents=content)
        sheet = workbook.sheet_by_index(0)
        matrix: list[list[Any]] = []
        for row_index in range(sheet.nrows):
            row: list[Any] = []
            for column_index in range(sheet.ncols):
                cell = sheet.cell(row_index, column_index)
                if cell.ctype == xlrd.XL_CELL_DATE:
                    row.append(
                        xlrd.xldate_as_datetime(cell.value, workbook.datemode).date()
                    )
                else:
                    row.append(cell.value)
            matrix.append(row)
        return matrix
    except Exception as exc:  # noqa: BLE001 - xlrd 的异常类型较多
        raise WithholdingError(
            "WITHHOLDING_IMPORT_FORMAT",
            f"No se pudo leer el archivo .xls: {exc}",
        ) from exc


def _read_csv(content: bytes, filename: str) -> list[list[Any]]:
    text = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise WithholdingError("WITHHOLDING_IMPORT_ENCODING", "No se pudo leer el archivo.")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,	")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    return [row for row in csv.reader(io.StringIO(text), delimiter=delimiter)]


def parse_withholding_file(
    content: bytes | str,
    filename: str,
    *,
    default_direction: Optional[str] = None,
) -> list[dict]:
    """解析 CSV/TXT/XLSX；表头支持西语/英语，金额与日期兼容本地格式。"""
    if isinstance(content, str):
        content = content.encode("utf-8")
    suffix = (filename or "").lower().rsplit(".", 1)[-1]
    if suffix in {"xlsx", "xlsm"}:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        matrix = [list(row) for row in workbook.active.iter_rows(values_only=True)]
        workbook.close()
    elif suffix == "xls":
        matrix = _read_xls(content)
    else:
        matrix = _read_csv(content, filename)

    rows = _rows_from_matrix(matrix)
    if default_direction:
        normalized = _direction(default_direction)
        for row in rows:
            row.setdefault("direction", normalized)
    if not rows:
        raise WithholdingError(
            "WITHHOLDING_IMPORT_EMPTY", "El archivo no contiene filas de datos."
        )
    return rows


def import_withholdings(
    session: Session,
    rows: Sequence[Mapping[str, Any]],
    *,
    actor: str,
) -> dict:
    """批量导入：先全量校验；重复同数据跳过，字段冲突整批不写入。"""
    if not rows:
        raise WithholdingError(
            "WITHHOLDING_IMPORT_EMPTY", "No hay filas para importar."
        )

    errors: list[dict] = []
    prepared: list[tuple[int, dict]] = []
    for index, raw in enumerate(rows, start=2):
        row_number = int(raw.get("__row__") or index)
        try:
            payload = _normalize_payload(
                raw, channel=CHANNEL_IMPORT, actor=actor
            )
            prepared.append((row_number, payload))
        except WithholdingError as exc:
            errors.append(
                {
                    "row": exc.row_number or row_number,
                    "code": exc.code,
                    "message": exc.message,
                }
            )

    if errors:
        return {
            "status": "error",
            "created": 0,
            "skipped": 0,
            "records": [],
            "warnings": [],
            "errors": errors,
        }

    seen: dict[tuple[str, str, str], tuple[int, dict]] = {}
    to_create: list[tuple[int, dict]] = []
    skipped = 0
    warnings: list[str] = []
    for index, payload in prepared:
        key = (
            payload["certificate_no"],
            payload["agent_rif"],
            payload["subject_rif"],
        )
        if key in seen:
            previous_row, previous = seen[key]
            if _same_payload(previous, payload):
                skipped += 1
                warnings.append(f"Fila {index}: duplicada de fila {previous_row}; omitida.")
            else:
                errors.append(
                    {
                        "row": index,
                        "code": "WITHHOLDING_CONFLICT",
                        "message": f"Comprobante {key[0]} entra en conflicto con la fila {previous_row}.",
                    }
                )
            continue
        seen[key] = (index, payload)

        existing = _find_existing(session, payload)
        if existing is not None:
            if not _same_core(existing, payload):
                errors.append(
                    {
                        "row": index,
                        "code": "WITHHOLDING_CONFLICT",
                        "message": f"El comprobante {key[0]} ya existe con otros datos.",
                    }
                )
                continue
            skipped += 1
            continue
        to_create.append((index, payload))

    if errors:
        return {
            "status": "error",
            "created": 0,
            "skipped": 0,
            "records": [],
            "warnings": [],
            "errors": errors,
        }

    created: list[TaxWithholdingRecord] = []
    for _, payload in to_create:
        record = _new_record(payload)
        session.add(record)
        created.append(record)
    session.flush()
    return {
        "status": "ok",
        "created": len(created),
        "skipped": skipped,
        "records": created,
        "warnings": warnings,
        "errors": [],
    }
