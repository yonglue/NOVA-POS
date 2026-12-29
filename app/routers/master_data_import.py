"""客户 / 供应商主数据导入。

安全契约：
  * 先 dry_run 预览，再执行写库；
  * 已存在的客户/供应商默认跳过，不静默覆盖；
  * 期初余额只有显式 overwrite_balances=true 才覆盖；
  * 期初余额生成 `OPENING` 应收/应付单据，进入账龄与核销；
  * 已有经营单据的客户/供应商禁止重置期初余额，避免抹掉真实欠款；
  * 支持 CSV 与 Excel (.xlsx)；CSV 自动识别逗号/分号分隔与 UTF-8 BOM。
"""

from __future__ import annotations

import csv
import io
import logging
import re
import unicodedata
import zipfile
from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from openpyxl import load_workbook
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import Client, Order, PurchaseOrder, Supplier, VENEZUELA_TZ
from app.services.audit import audit_detail, log_action
from app.services.client_tax import ClientTaxIdentityError, normalize_client_tax_identity
from app.services.fx import get_effective_rate
from app.services.opening_balances import (
    build_client_opening_order,
    build_supplier_opening_po,
    update_client_opening_order,
    update_supplier_opening_po,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["主数据导入"])

MAX_IMPORT_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMPORT_ROWS = 5000
MAX_IMPORT_XLSX_ENTRIES = 2000
MAX_IMPORT_XLSX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_IMPORT_XLSX_RATIO = 100
_IMPORT_READ_CHUNK_BYTES = 1024 * 1024

_CLIENT_ALIASES = {
    "client_code": ["client_code", "codigo", "código", "codigo cliente", "código cliente", "客户编号"],
    "name": ["name", "nombre", "cliente", "nombre cliente", "客户名称", "客户"],
    "store_name": ["store_name", "nombre comercial", "tienda", "店铺名"],
    "phone": ["phone", "telefono", "teléfono", "电话"],
    "address": ["address", "direccion", "dirección", "地址"],
    "rif_or_cedula": [
        "rif_or_cedula", "rif", "cedula", "cédula", "rif/ci", "税号",
        "rif/cedula", "rif/cédula", "证件号",
    ],
    "client_type": ["client_type", "tipo", "tipo cliente", "客户类型"],
    "discount_percent": ["discount_percent", "descuento", "descuento cliente", "descuento_cliente", "descuento (%)", "折扣", "客户折扣"],
    "debt": ["debt", "deuda", "saldo", "saldo inicial", "deuda inicial", "期初欠款", "欠款"],
    "credit_limit": ["credit_limit", "limite credito", "límite de crédito", "limite", "信用额度"],
    "payment_terms": ["payment_terms", "dias credito", "días crédito", "plazo", "账期"],
    "is_special_taxpayer": ["is_special_taxpayer", "contribuyente especial", "especial", "特殊纳税人"],
    "tax_agent_type": [
        "tax_agent_type", "condicion fiscal", "condición fiscal",
        "condicion_contribuyente", "condición contribuyente",
        "税务身份", "纳税人类型",
    ],
    "spe_valid_until": [
        "spe_valid_until", "vigencia spe", "vigencia_spe",
        "spe有效期", "SPE有效期",
    ],
    "notes": ["notes", "notas", "observaciones", "备注"],
    "opening_date": ["opening_date", "fecha_saldo_inicial", "fecha inicial", "fecha de corte", "期初日期"],
}

_SUPPLIER_ALIASES = {
    "name": ["name", "nombre", "proveedor", "nombre proveedor", "供应商", "供应商名称"],
    "contact_person": ["contact_person", "contacto", "persona contacto", "联系人"],
    "phone": ["phone", "telefono", "teléfono", "电话"],
    "rif_or_cedula": [
        "rif_or_cedula", "rif", "cedula", "cédula", "rif/ci", "税号",
        "rif/cedula", "rif/cédula", "证件号",
    ],
    "address": ["address", "direccion", "dirección", "地址"],
    "debt_usd": ["debt_usd", "debt", "deuda", "saldo", "saldo inicial", "deuda inicial", "期初应付", "应付"],
    "payment_terms": ["payment_terms", "dias credito", "días crédito", "plazo", "账期"],
    "credit_limit": ["credit_limit", "limite credito", "límite de crédito", "limite", "信用额度"],
    "opening_date": ["opening_date", "fecha_saldo_inicial", "fecha inicial", "fecha de corte", "期初日期"],
}

_CLIENT_TEMPLATE = [
    "codigo_cliente", "nombre", "nombre_comercial", "rif", "telefono", "direccion",
    "tipo_cliente", "descuento_cliente", "limite_credito", "dias_credito", "deuda_inicial",
    "fecha_saldo_inicial", "contribuyente_especial", "condicion_fiscal", "vigencia_spe", "notas",
]
_SUPPLIER_TEMPLATE = [
    "nombre", "rif", "contacto", "telefono", "direccion", "dias_credito",
    "limite_credito", "deuda_inicial", "fecha_saldo_inicial",
]


def _norm_header(value: Any) -> str:
    normalized = unicodedata.normalize("NFKD", str(value or "")).lower()
    ascii_text = normalized.encode("ascii", "ignore").decode()
    cjk_text = "".join(ch for ch in normalized if "\u4e00" <= ch <= "\u9fff")
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", ascii_text + cjk_text)


def _alias_map(aliases: dict[str, list[str]]) -> dict[str, str]:
    return {_norm_header(alias): field for field, names in aliases.items() for alias in names}


_CLIENT_HEADER_MAP = _alias_map(_CLIENT_ALIASES)
_SUPPLIER_HEADER_MAP = _alias_map(_SUPPLIER_ALIASES)


def _canonical_row(raw: dict[str, Any], header_map: dict[str, str]) -> dict[str, Any]:
    row: dict[str, Any] = {}
    for key, value in raw.items():
        field = header_map.get(_norm_header(key))
        if field:
            row[field] = value
    return row


async def _read_upload_limited(file: UploadFile) -> bytes:
    """流式读取上传内容并限制体积，避免 await file.read() 把内存打满。"""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_IMPORT_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_IMPORT_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"El archivo supera el límite de {MAX_IMPORT_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )
        chunks.append(chunk)
    if total == 0:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    return b"".join(chunks)


def _validate_xlsx_archive(contents: bytes) -> None:
    """解析 Excel（ZIP 容器）前限制条目数、解压体积与压缩比，防内存耗尽。"""
    try:
        zf = zipfile.ZipFile(io.BytesIO(contents))
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="El archivo Excel no es un .xlsx válido.") from exc
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_IMPORT_XLSX_ENTRIES:
            raise HTTPException(status_code=400, detail="El archivo Excel contiene demasiados componentes.")
        total_declared = 0
        total_compressed = 0
        for info in infos:
            declared = int(info.file_size or 0)
            compressed = max(int(info.compress_size or 0), 1)
            if declared > MAX_IMPORT_XLSX_UNCOMPRESSED_BYTES:
                raise HTTPException(status_code=400, detail="El contenido del Excel supera el límite permitido.")
            total_declared += declared
            total_compressed += compressed
            if total_declared > MAX_IMPORT_XLSX_UNCOMPRESSED_BYTES:
                raise HTTPException(status_code=400, detail="El contenido del Excel supera el límite permitido.")
            if declared >= 1024 * 1024 and declared / compressed > MAX_IMPORT_XLSX_RATIO:
                raise HTTPException(status_code=400, detail="El Excel tiene una tasa de compresión sospechosa.")
        if (
            total_declared > 0
            and total_declared / max(total_compressed, 1) > MAX_IMPORT_XLSX_RATIO * 2
        ):
            raise HTTPException(status_code=400, detail="El Excel tiene una tasa de compresión sospechosa.")


def _read_rows(contents: bytes, filename: str, header_map: dict[str, str]) -> list[tuple[int, dict[str, Any]]]:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        _validate_xlsx_archive(contents)
        wb = None
        try:
            wb = load_workbook(io.BytesIO(contents), data_only=True, read_only=True)
            ws = wb.active
            if ws is None:
                raise HTTPException(status_code=400, detail="El archivo no contiene hojas de datos.")
            iterator = ws.iter_rows(values_only=True)
            try:
                header_row = next(iterator)
            except StopIteration:
                raise HTTPException(status_code=400, detail="El archivo no contiene filas de datos.")
            headers = list(header_row or [])
            raw_rows = []
            for values in iterator:
                if not any(v is not None and str(v).strip() != "" for v in values):
                    continue
                if len(raw_rows) >= MAX_IMPORT_ROWS:
                    raise HTTPException(
                        status_code=400,
                        detail=f"El archivo supera el máximo de {MAX_IMPORT_ROWS} filas de datos.",
                    )
                raw_rows.append(dict(zip(headers, values)))
        except HTTPException:
            raise
        except Exception:
            logger.warning("Error al leer Excel en importación", exc_info=True)
            raise HTTPException(status_code=400, detail="No se pudo leer el archivo Excel. Verifique que no esté dañado.")
        finally:
            if wb is not None:
                wb.close()
    else:
        try:
            text = contents.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = contents.decode("latin-1")
        sample = text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        try:
            reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
            raw_rows = []
            for row in reader:
                if not any(str(v or "").strip() for v in row.values()):
                    continue
                if len(raw_rows) >= MAX_IMPORT_ROWS:
                    raise HTTPException(
                        status_code=400,
                        detail=f"El archivo supera el máximo de {MAX_IMPORT_ROWS} filas de datos.",
                    )
                raw_rows.append(row)
        except HTTPException:
            raise
        except Exception:
            logger.warning("Error al leer CSV en importación", exc_info=True)
            raise HTTPException(status_code=400, detail="No se pudo leer el archivo CSV. Verifique el formato y la codificación.")

    rows = [(idx, _canonical_row(raw, header_map)) for idx, raw in enumerate(raw_rows, start=2)]
    if not rows:
        raise HTTPException(status_code=400, detail="El archivo no contiene filas de datos.")
    if not any("name" in row for _idx, row in rows):
        raise HTTPException(status_code=400, detail="Falta la columna obligatoria: nombre / name.")
    return rows


def _text(value: Any) -> str:
    return str(value or "").strip()


def _number(value: Any) -> float:
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    raw = _text(value).replace(" ", "")
    negative = raw.startswith("(") and raw.endswith(")")
    raw = re.sub(r"[^0-9,.\-]", "", raw)
    if not raw or raw == "-":
        return 0.0
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(",", ".")
    try:
        result = float(raw)
    except ValueError:
        result = 0.0
    return -abs(result) if negative else result


def _integer(value: Any) -> int:
    return int(round(_number(value)))


def _boolean(value: Any) -> bool:
    text = _norm_header(value)
    return text in {"1", "true", "si", "sí", "yes", "y", "especial", "是"}


def _date(value: Any, default: date) -> date:
    if value in (None, ""):
        return default
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = _text(value)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError("Fecha inválida; use AAAA-MM-DD o DD/MM/AAAA.")


def _today() -> date:
    return datetime.now(VENEZUELA_TZ).date()


def _rate(session: Session) -> float:
    try:
        return float(get_effective_rate(session=session).rate or 1.0)
    except Exception:
        logger.warning("No se pudo obtener la tasa BCV para importación; usando 1.0")
        return 1.0


def _add_error(errors: list[dict], row_no: int, message: str) -> None:
    if len(errors) < 200:
        errors.append({"row": row_no, "error": message})


def _result(
    dry_run: bool,
    total: int,
    created: int,
    updated: int,
    skipped: int,
    opening: int,
    errors: list[dict],
    preview: list[dict],
) -> dict:
    return {
        "dry_run": dry_run,
        "total_rows": total,
        "created_count": created,
        "updated_count": updated,
        "skipped_count": skipped,
        "opening_count": opening,
        "error_count": len(errors),
        "errors": errors,
        "preview": preview[:10],
    }


def _csv_response(headers: list[str], sample: list[str], filename: str) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerow(sample)
    body = "\ufeff" + buf.getvalue()
    return Response(
        content=body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/import/template/clients")
def clients_template(actor: Actor = Depends(RequirePermission("clients:manage"))):
    return _csv_response(
        _CLIENT_TEMPLATE,
        ["CLI-001", "Cliente Ejemplo", "Comercial Ejemplo", "J-12345678-9", "0414-0000000",
         "Valencia, Carabobo", "Regular", "5", "500", "30", "0", "2025-12-31", "No",
         "NONE", "", "Cliente de prueba"],
        "plantilla_clientes.csv",
    )


@router.get("/api/import/template/suppliers")
def suppliers_template(actor: Actor = Depends(RequirePermission("procurement:suppliers"))):
    return _csv_response(
        _SUPPLIER_TEMPLATE,
        ["Proveedor Ejemplo", "J-12345678-9", "Ana Pérez", "0414-0000000", "Valencia, Carabobo", "30", "5000", "0", "2025-12-31"],
        "plantilla_proveedores.csv",
    )


@router.post("/api/import/clients")
async def import_clients(
    file: UploadFile = File(...),
    dry_run: bool = Query(False),
    update_existing: bool = Query(False),
    overwrite_balances: bool = Query(False),
    actor: Actor = Depends(RequirePermission("clients:manage")),
    session: Session = Depends(get_session),
):
    rows = _read_rows(await _read_upload_limited(file), file.filename or "", _CLIENT_HEADER_MAP)
    errors: list[dict] = []
    created = updated = skipped = opening_count = 0
    seen: set[str] = set()
    preview: list[dict] = []
    today = _today()
    rate = _rate(session)

    clients_stmt = select(Client)
    if overwrite_balances and not dry_run:
        clients_stmt = clients_stmt.order_by(Client.id).with_for_update()
    clients = session.exec(clients_stmt).all()
    by_code = {c.client_code.strip().lower(): c for c in clients if c.client_code}
    by_rif = {c.rif_or_cedula.strip().lower(): c for c in clients if c.rif_or_cedula}
    by_name = {c.name.lower(): c for c in clients if c.name}

    opening_orders_stmt = select(Order).where(Order.status == "OPENING")
    if overwrite_balances and not dry_run:
        opening_orders_stmt = opening_orders_stmt.order_by(Order.id).with_for_update()
    opening_orders = {
        o.client_id: o
        for o in session.exec(opening_orders_stmt).all()
        if o.client_id is not None
    }
    active_ids = {
        o.client_id
        for o in session.exec(select(Order).where(Order.status != "OPENING")).all()
        if o.client_id is not None
    }
    active_names = {
        o.client_name.lower()
        for o in session.exec(select(Order).where(Order.status != "OPENING")).all()
        if o.client_name
    }

    new_with_opening: list[tuple[Client, float, date, int]] = []

    for row_no, row in rows:
        name = _text(row.get("name"))
        if not name:
            _add_error(errors, row_no, "El nombre es obligatorio.")
            continue

        code = _text(row.get("client_code"))
        rif = _text(row.get("rif_or_cedula"))
        key = (code or rif or name).lower()
        if key in seen:
            _add_error(errors, row_no, f"Registro duplicado dentro del archivo: {name}")
            skipped += 1
            continue
        seen.add(key)

        try:
            opening_date = _date(row.get("opening_date"), today)
            spe_valid_until = (
                _date(row.get("spe_valid_until"), date.today())
                if row.get("spe_valid_until") not in (None, "")
                else None
            )
        except ValueError as exc:
            _add_error(errors, row_no, str(exc))
            continue

        existing = (
            (by_code.get(code.lower()) if code else None)
            or (by_rif.get(rif.lower()) if rif else None)
            or by_name.get(name.lower())
        )
        opening_debt = max(0.0, _number(row.get("debt")))
        credit_limit = _number(row.get("credit_limit"))
        payment_terms = max(0, _integer(row.get("payment_terms")))
        discount_percent = min(100.0, max(0.0, _number(row.get("discount_percent"))))

        # 更新已有记录时只覆盖文件中实际提供的列，避免缺列把旧值重置为默认值。
        values = {}
        if row.get("store_name") not in (None, ""):
            values["store_name"] = _text(row.get("store_name")) or None
        if row.get("phone") not in (None, ""):
            values["phone"] = _text(row.get("phone"))
        if row.get("address") not in (None, ""):
            values["address"] = _text(row.get("address"))
        if row.get("client_type") not in (None, ""):
            values["client_type"] = _text(row.get("client_type"))
        if row.get("discount_percent") not in (None, ""):
            values["discount_percent"] = discount_percent
        if row.get("notes") not in (None, ""):
            values["notes"] = _text(row.get("notes"))
        if row.get("tax_agent_type") not in (None, ""):
            values["tax_agent_type"] = _text(row.get("tax_agent_type")).upper()
        if spe_valid_until is not None:
            values["spe_valid_until"] = spe_valid_until
        if row.get("is_special_taxpayer") not in (None, ""):
            values["is_special_taxpayer"] = _boolean(row.get("is_special_taxpayer"))
            # 旧模板只有布尔列：true 视为 SPE，false 视为 NONE；
            # 新模板显式给出 condicion_fiscal 时以新列为准。
            if row.get("tax_agent_type") in (None, ""):
                values["tax_agent_type"] = "SPE" if values["is_special_taxpayer"] else "NONE"

        if existing:
            if not update_existing:
                skipped += 1
                preview.append({"row": row_no, "name": existing.name, "action": "skip"})
                continue

            has_activity = existing.id in active_ids or existing.name.lower() in active_names
            opening = opening_orders.get(existing.id)

            if overwrite_balances:
                if has_activity:
                    _add_error(
                        errors, row_no,
                        "El cliente ya tiene operaciones registradas; no se puede sobrescribir el saldo inicial.",
                    )
                    skipped += 1
                    continue
                if opening and (
                    float(opening.paid_amount_usd or 0.0) > 0.009
                    or float(opening.paid_at_sale_usd or 0.0) > 0.009
                    or opening.payment_status != "UNPAID"
                ):
                    _add_error(
                        errors, row_no,
                        "El saldo inicial ya tiene pagos aplicados; no se puede sobrescribir.",
                    )
                    skipped += 1
                    continue

            code_owner = by_code.get(code.lower()) if code else None
            if code_owner is not None and code_owner is not existing:
                _add_error(errors, row_no, f"Código de cliente duplicado: {code}")
                skipped += 1
                continue
            rif_owner = by_rif.get(rif.lower()) if rif else None
            if rif_owner is not None and rif_owner is not existing:
                _add_error(errors, row_no, f"RIF/Cédula duplicado: {rif}")
                skipped += 1
                continue

            snapshot = {
                "client_code": existing.client_code,
                "rif_or_cedula": existing.rif_or_cedula,
                "is_special_taxpayer": existing.is_special_taxpayer,
                "tax_agent_type": existing.tax_agent_type,
                "spe_valid_until": existing.spe_valid_until,
            }
            for field, value in values.items():
                if value not in (None, ""):
                    snapshot.setdefault(field, getattr(existing, field))
            if code:
                existing.client_code = code
            if rif:
                existing.rif_or_cedula = rif
            for field, value in values.items():
                if value not in (None, ""):
                    setattr(existing, field, value)
            if values:
                try:
                    normalize_client_tax_identity(
                        existing,
                        legacy_boolean_fallback=("tax_agent_type" not in values),
                    )
                except ClientTaxIdentityError as exc:
                    for field, prev_val in snapshot.items():
                        setattr(existing, field, prev_val)
                    _add_error(errors, row_no, str(exc))
                    skipped += 1
                    continue
            if code:
                old_code = (snapshot["client_code"] or "").strip().lower()
                if old_code and old_code != code.lower() and by_code.get(old_code) is existing:
                    by_code.pop(old_code, None)
                by_code[code.lower()] = existing
            if rif:
                old_rif = (snapshot["rif_or_cedula"] or "").strip().lower()
                if old_rif and old_rif != rif.lower() and by_rif.get(old_rif) is existing:
                    by_rif.pop(old_rif, None)
                by_rif[rif.lower()] = existing
            if row.get("credit_limit") not in (None, ""):
                existing.credit_limit = max(0.0, credit_limit)
            if row.get("payment_terms") not in (None, ""):
                existing.payment_terms = payment_terms

            if overwrite_balances:
                terms = existing.payment_terms if row.get("payment_terms") in (None, "") else payment_terms
                if opening:
                    if not dry_run:
                        update_client_opening_order(opening, existing, opening_debt, opening_date, terms, rate)
                    opening_count += 1
                elif opening_debt > 0:
                    if not dry_run:
                        session.add(build_client_opening_order(existing, opening_debt, opening_date, terms, rate, actor.username))
                        session.add(existing)
                    opening_count += 1
                existing.debt = opening_debt

            updated += 1
            preview.append({"row": row_no, "name": existing.name, "action": "update"})
            continue

        client = Client(
            client_code=code or None,
            name=name,
            rif_or_cedula=rif or None,
            store_name=values.get("store_name"),
            phone=values.get("phone", ""),
            address=values.get("address", ""),
            client_type=values.get("client_type", "Normal"),
            notes=values.get("notes", ""),
            is_special_taxpayer=values.get("is_special_taxpayer", False),
            tax_agent_type=values.get("tax_agent_type", "NONE"),
            spe_valid_until=values.get("spe_valid_until"),
            discount_percent=values.get("discount_percent", 0.0),
            debt=opening_debt,
            credit_limit=max(0.0, credit_limit) if row.get("credit_limit") not in (None, "") else 500.0,
            payment_terms=payment_terms if row.get("payment_terms") not in (None, "") else 30,
        )
        try:
            normalize_client_tax_identity(
                client,
                legacy_boolean_fallback=("tax_agent_type" not in values),
            )
        except ClientTaxIdentityError as exc:
            _add_error(errors, row_no, str(exc))
            skipped += 1
            continue
        if not dry_run:
            session.add(client)
        by_name[name.lower()] = client
        if code:
            by_code[code.lower()] = client
        if rif:
            by_rif[rif.lower()] = client

        # 新客户的期初单据要等 flush 拿到 id 后再建；dry-run 只计数。
        if opening_debt > 0:
            opening_count += 1
            new_with_opening.append((client, opening_debt, opening_date, client.payment_terms))
        created += 1
        preview.append({"row": row_no, "name": name, "action": "create"})

    if not dry_run:
        try:
            session.flush()
            for client, amount, opening_date, terms in new_with_opening:
                session.add(build_client_opening_order(client, amount, opening_date, terms, rate, actor.username))
            if created or updated:
                log_action(
                    session=session,
                    username=actor.username,
                    role=actor.role,
                    action="IMPORT_CLIENTS",
                    details=(
                        audit_detail(
                            'Importación de clientes: creados={created}, actualizados={updated}, omitidos={skipped}, documentos_iniciales={opening_count}, errores={errors_len}',
                            created=created,
                            updated=updated,
                            skipped=skipped,
                            opening_count=opening_count,
                            errors_len=len(errors),
                        )
                    ),
                )
                session.commit()
        except IntegrityError:
            session.rollback()
            logger.warning("IntegrityError al importar clientes", exc_info=True)
            raise HTTPException(status_code=409, detail="No se pudo guardar por un conflicto de datos duplicados o restricciones.")

    return _result(dry_run, len(rows), created, updated, skipped, opening_count, errors, preview)


@router.post("/api/import/suppliers")
async def import_suppliers(
    file: UploadFile = File(...),
    dry_run: bool = Query(False),
    update_existing: bool = Query(False),
    overwrite_balances: bool = Query(False),
    actor: Actor = Depends(RequirePermission("procurement:suppliers")),
    session: Session = Depends(get_session),
):
    rows = _read_rows(await _read_upload_limited(file), file.filename or "", _SUPPLIER_HEADER_MAP)
    errors: list[dict] = []
    created = updated = skipped = opening_count = 0
    seen: set[str] = set()
    preview: list[dict] = []
    today = _today()
    rate = _rate(session)

    suppliers_stmt = select(Supplier)
    if overwrite_balances and not dry_run:
        suppliers_stmt = suppliers_stmt.order_by(Supplier.id).with_for_update()
    suppliers = session.exec(suppliers_stmt).all()
    by_name = {s.name.lower(): s for s in suppliers if s.name}

    opening_pos_stmt = select(PurchaseOrder).where(PurchaseOrder.status == "OPENING")
    if overwrite_balances and not dry_run:
        opening_pos_stmt = opening_pos_stmt.order_by(PurchaseOrder.id).with_for_update()
    opening_pos = {
        po.supplier_id: po
        for po in session.exec(opening_pos_stmt).all()
        if po.supplier_id is not None
    }
    active_supplier_ids = {
        po.supplier_id
        for po in session.exec(select(PurchaseOrder).where(PurchaseOrder.status != "OPENING")).all()
        if po.supplier_id is not None
    }

    new_with_opening: list[tuple[Supplier, float, date, int]] = []

    for row_no, row in rows:
        name = _text(row.get("name"))
        if not name:
            _add_error(errors, row_no, "El nombre es obligatorio.")
            continue
        key = name.lower()
        if key in seen:
            _add_error(errors, row_no, f"Proveedor duplicado dentro del archivo: {name}")
            skipped += 1
            continue
        seen.add(key)

        try:
            opening_date = _date(row.get("opening_date"), today)
        except ValueError as exc:
            _add_error(errors, row_no, str(exc))
            continue

        existing = by_name.get(key)
        opening_debt = max(0.0, _number(row.get("debt_usd")))
        credit_limit = _number(row.get("credit_limit"))
        payment_terms = max(0, _integer(row.get("payment_terms")))

        values = {
            "contact_person": _text(row.get("contact_person")) or None,
            "phone": _text(row.get("phone")) or None,
            "rif_or_cedula": _text(row.get("rif_or_cedula")) or None,
            "address": _text(row.get("address")) or None,
        }

        if existing:
            if not update_existing:
                skipped += 1
                preview.append({"row": row_no, "name": existing.name, "action": "skip"})
                continue

            opening = opening_pos.get(existing.id)
            if overwrite_balances:
                if existing.id in active_supplier_ids:
                    _add_error(
                        errors, row_no,
                        "El proveedor ya tiene compras registradas; no se puede sobrescribir el saldo inicial.",
                    )
                    skipped += 1
                    continue
                if opening and (
                    float(opening.paid_amount_usd or 0.0) > 0.009
                    or opening.payment_status != "UNPAID"
                ):
                    _add_error(
                        errors, row_no,
                        "El saldo inicial ya tiene pagos aplicados; no se puede sobrescribir.",
                    )
                    skipped += 1
                    continue

            for field, value in values.items():
                if value:
                    setattr(existing, field, value)
            if row.get("credit_limit") not in (None, ""):
                existing.credit_limit = max(0.0, credit_limit)
            if row.get("payment_terms") not in (None, ""):
                existing.payment_terms = payment_terms

            if overwrite_balances:
                terms = existing.payment_terms if row.get("payment_terms") in (None, "") else payment_terms
                if opening:
                    if not dry_run:
                        update_supplier_opening_po(opening, existing, opening_debt, opening_date, terms)
                    opening_count += 1
                elif opening_debt > 0:
                    if not dry_run:
                        session.add(build_supplier_opening_po(existing, opening_debt, opening_date, terms))
                        session.add(existing)
                    opening_count += 1
                existing.debt_usd = opening_debt

            updated += 1
            preview.append({"row": row_no, "name": existing.name, "action": "update"})
            continue

        supplier = Supplier(
            name=name,
            **values,
            debt_usd=opening_debt,
            credit_limit=max(0.0, credit_limit) if row.get("credit_limit") not in (None, "") else 5000.0,
            payment_terms=payment_terms if row.get("payment_terms") not in (None, "") else 30,
        )
        if not dry_run:
            session.add(supplier)
        by_name[key] = supplier
        if opening_debt > 0:
            opening_count += 1
            new_with_opening.append((supplier, opening_debt, opening_date, supplier.payment_terms))
        created += 1
        preview.append({"row": row_no, "name": name, "action": "create"})

    if not dry_run:
        try:
            session.flush()
            for supplier, amount, opening_date, terms in new_with_opening:
                session.add(build_supplier_opening_po(supplier, amount, opening_date, terms))
            if created or updated:
                log_action(
                    session=session,
                    username=actor.username,
                    role=actor.role,
                    action="IMPORT_SUPPLIERS",
                    details=(
                        audit_detail(
                            'Importación de proveedores: creados={created}, actualizados={updated}, omitidos={skipped}, documentos_iniciales={opening_count}, errores={errors_len}',
                            created=created,
                            updated=updated,
                            skipped=skipped,
                            opening_count=opening_count,
                            errors_len=len(errors),
                        )
                    ),
                )
                session.commit()
        except IntegrityError:
            session.rollback()
            logger.warning("IntegrityError al importar proveedores", exc_info=True)
            raise HTTPException(status_code=409, detail="No se pudo guardar por un conflicto de datos duplicados o restricciones.")

    return _result(dry_run, len(rows), created, updated, skipped, opening_count, errors, preview)
