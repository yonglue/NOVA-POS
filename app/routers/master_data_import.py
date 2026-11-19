"""客户 / 供应商主数据导入。

安全契约：
  * 先 dry_run 预览，再执行写库；
  * 已存在的客户/供应商默认跳过，不静默覆盖；
  * 期初欠款/应付只有显式 overwrite_balances=true 才覆盖；
  * 支持 CSV 与 Excel；CSV 自动识别逗号/分号分隔与 UTF-8 BOM。
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from openpyxl import load_workbook
from sqlmodel import Session, select
from sqlalchemy.exc import IntegrityError

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import Client, Supplier
from app.services.audit import log_action

router = APIRouter(tags=["主数据导入"])

_CLIENT_ALIASES = {
    "client_code": ["client_code", "codigo", "código", "codigo cliente", "código cliente", "客户编号"],
    "name": ["name", "nombre", "cliente", "nombre cliente", "客户名称", "客户"],
    "store_name": ["store_name", "nombre comercial", "tienda", "店铺名"],
    "phone": ["phone", "telefono", "teléfono", "电话"],
    "address": ["address", "direccion", "dirección", "地址"],
    "rif_or_cedula": ["rif_or_cedula", "rif", "cedula", "cédula", "rif/cedula", "rif/cédula", "证件号"],
    "client_type": ["client_type", "tipo", "tipo cliente", "客户类型"],
    "debt": ["debt", "deuda", "saldo", "saldo inicial", "deuda inicial", "期初欠款", "欠款"],
    "credit_limit": ["credit_limit", "limite credito", "límite de crédito", "limite", "信用额度"],
    "payment_terms": ["payment_terms", "dias credito", "días crédito", "plazo", "账期"],
    "is_special_taxpayer": ["is_special_taxpayer", "contribuyente especial", "especial", "特殊纳税人"],
    "notes": ["notes", "notas", "observaciones", "备注"],
}

_SUPPLIER_ALIASES = {
    "name": ["name", "nombre", "proveedor", "nombre proveedor", "供应商", "供应商名称"],
    "contact_person": ["contact_person", "contacto", "persona contacto", "联系人"],
    "phone": ["phone", "telefono", "teléfono", "电话"],
    "address": ["address", "direccion", "dirección", "地址"],
    "debt_usd": ["debt_usd", "debt", "deuda", "saldo", "saldo inicial", "deuda inicial", "期初应付", "应付"],
    "payment_terms": ["payment_terms", "dias credito", "días crédito", "plazo", "账期"],
    "credit_limit": ["credit_limit", "limite credito", "límite de crédito", "limite", "信用额度"],
}

_CLIENT_TEMPLATE = [
    "codigo_cliente", "nombre", "nombre_comercial", "rif", "telefono", "direccion",
    "tipo_cliente", "limite_credito", "dias_credito", "deuda_inicial",
    "contribuyente_especial", "notas",
]
_SUPPLIER_TEMPLATE = [
    "nombre", "contacto", "telefono", "direccion", "dias_credito",
    "limite_credito", "deuda_inicial",
]


def _norm_header(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", text.lower())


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


def _read_rows(contents: bytes, filename: str, header_map: dict[str, str]) -> list[tuple[int, dict[str, Any]]]:
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xls")):
        try:
            wb = load_workbook(io.BytesIO(contents), data_only=True)
            ws = wb.active
            headers = [cell.value for cell in ws[1]]
            raw_rows = [
                dict(zip(headers, values))
                for values in ws.iter_rows(min_row=2, values_only=True)
                if any(v is not None and str(v).strip() != "" for v in values)
            ]
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"No se pudo leer el Excel: {exc}")
    else:
        try:
            text = contents.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = contents.decode("latin-1")
        sample = text[:2048]
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        try:
            reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
            raw_rows = [row for row in reader if any(str(v or "").strip() for v in row.values())]
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"No se pudo leer el CSV: {exc}")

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


def _add_error(errors: list[dict], row_no: int, message: str) -> None:
    if len(errors) < 200:
        errors.append({"row": row_no, "error": message})


def _result(dry_run: bool, total: int, created: int, updated: int, skipped: int, errors: list[dict], preview: list[dict]) -> dict:
    return {
        "dry_run": dry_run,
        "total_rows": total,
        "created_count": created,
        "updated_count": updated,
        "skipped_count": skipped,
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
        ["CLI-001", "Cliente Ejemplo", "Repuestos Ejemplo", "J-12345678-9", "0414-0000000",
         "Valencia, Carabobo", "Regular", "500", "30", "0", "No", "Cliente de prueba"],
        "plantilla_clientes.csv",
    )


@router.get("/api/import/template/suppliers")
def suppliers_template(actor: Actor = Depends(RequirePermission("procurement:suppliers"))):
    return _csv_response(
        _SUPPLIER_TEMPLATE,
        ["Proveedor Ejemplo", "Ana Pérez", "0414-0000000", "Valencia, Carabobo", "30", "5000", "0"],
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
    rows = _read_rows(await file.read(), file.filename or "", _CLIENT_HEADER_MAP)
    errors: list[dict] = []
    created = updated = skipped = 0
    seen: set[str] = set()
    preview: list[dict] = []

    clients = session.exec(select(Client)).all()
    by_code = {c.client_code: c for c in clients if c.client_code}
    by_rif = {c.rif_or_cedula: c for c in clients if c.rif_or_cedula}
    by_name = {c.name.lower(): c for c in clients if c.name}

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

        existing = (by_code.get(code) if code else None) or (by_rif.get(rif) if rif else None) or by_name.get(name.lower())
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
        if row.get("notes") not in (None, ""):
            values["notes"] = _text(row.get("notes"))
        if row.get("is_special_taxpayer") not in (None, ""):
            values["is_special_taxpayer"] = _boolean(row.get("is_special_taxpayer"))
        credit_limit = _number(row.get("credit_limit"))
        payment_terms = _integer(row.get("payment_terms"))
        opening_debt = _number(row.get("debt"))

        if existing:
            if not update_existing:
                skipped += 1
                preview.append({"row": row_no, "name": existing.name, "action": "skip"})
                continue
            if code:
                existing.client_code = code
            if rif:
                existing.rif_or_cedula = rif
            for field, value in values.items():
                if value not in (None, ""):
                    setattr(existing, field, value)
            if row.get("credit_limit") not in (None, ""):
                existing.credit_limit = credit_limit
            if row.get("payment_terms") not in (None, ""):
                existing.payment_terms = max(0, payment_terms)
            if overwrite_balances and row.get("debt") not in (None, ""):
                existing.debt = max(0.0, opening_debt)
            updated += 1
            preview.append({"row": row_no, "name": existing.name, "action": "update"})
            continue

        client = Client(
            client_code=code or None,
            name=name,
            store_name=values.get("store_name"),
            phone=values.get("phone", ""),
            address=values.get("address", ""),
            client_type=values.get("client_type", "Regular"),
            notes=values.get("notes", ""),
            is_special_taxpayer=values.get("is_special_taxpayer", False),
            debt=max(0.0, opening_debt),
            credit_limit=max(0.0, credit_limit) if row.get("credit_limit") not in (None, "") else 500.0,
            payment_terms=max(0, payment_terms) if row.get("payment_terms") not in (None, "") else 30,
        )
        if not dry_run:
            session.add(client)
        by_name[name.lower()] = client
        if code:
            by_code[code] = client
        if rif:
            by_rif[rif] = client
        created += 1
        preview.append({"row": row_no, "name": name, "action": "create"})

    if not dry_run and (created or updated):
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=f"No se pudo guardar: {exc}")
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="IMPORT_CLIENTS",
            details=f"Importación de clientes: creados={created}, actualizados={updated}, omitidos={skipped}, errores={len(errors)}",
        )
    return _result(dry_run, len(rows), created, updated, skipped, errors, preview)


@router.post("/api/import/suppliers")
async def import_suppliers(
    file: UploadFile = File(...),
    dry_run: bool = Query(False),
    update_existing: bool = Query(False),
    overwrite_balances: bool = Query(False),
    actor: Actor = Depends(RequirePermission("procurement:suppliers")),
    session: Session = Depends(get_session),
):
    rows = _read_rows(await file.read(), file.filename or "", _SUPPLIER_HEADER_MAP)
    errors: list[dict] = []
    created = updated = skipped = 0
    seen: set[str] = set()
    preview: list[dict] = []

    suppliers = session.exec(select(Supplier)).all()
    by_name = {s.name.lower(): s for s in suppliers if s.name}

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

        existing = by_name.get(key)
        values = {
            "contact_person": _text(row.get("contact_person")) or None,
            "phone": _text(row.get("phone")) or None,
            "address": _text(row.get("address")) or None,
        }
        credit_limit = _number(row.get("credit_limit"))
        payment_terms = _integer(row.get("payment_terms"))
        opening_debt = _number(row.get("debt_usd"))

        if existing:
            if not update_existing:
                skipped += 1
                preview.append({"row": row_no, "name": existing.name, "action": "skip"})
                continue
            for field, value in values.items():
                if value:
                    setattr(existing, field, value)
            if row.get("credit_limit") not in (None, ""):
                existing.credit_limit = max(0.0, credit_limit)
            if row.get("payment_terms") not in (None, ""):
                existing.payment_terms = max(0, payment_terms)
            if overwrite_balances and row.get("debt_usd") not in (None, ""):
                existing.debt_usd = max(0.0, opening_debt)
            updated += 1
            preview.append({"row": row_no, "name": existing.name, "action": "update"})
            continue

        supplier = Supplier(
            name=name,
            **values,
            debt_usd=max(0.0, opening_debt),
            credit_limit=max(0.0, credit_limit) if row.get("credit_limit") not in (None, "") else 5000.0,
            payment_terms=max(0, payment_terms) if row.get("payment_terms") not in (None, "") else 30,
        )
        if not dry_run:
            session.add(supplier)
        by_name[key] = supplier
        created += 1
        preview.append({"row": row_no, "name": name, "action": "create"})

    if not dry_run and (created or updated):
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=f"No se pudo guardar: {exc}")
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="IMPORT_SUPPLIERS",
            details=f"Importación de proveedores: creados={created}, actualizados={updated}, omitidos={skipped}, errores={len(errors)}",
        )
    return _result(dry_run, len(rows), created, updated, skipped, errors, preview)
