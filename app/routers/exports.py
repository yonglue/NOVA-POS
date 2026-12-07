"""数据导入导出与数据库备份。"""

import csv
import io
import re
import unicodedata

from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from app.i18n import t
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy import case, func
from sqlmodel import Session, select

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment

from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor, require_admin, require_super_admin, can_view_cost, can_view_profit
from app.models import AuditLog, Product, Client, InventoryTransaction, QuotationRecord, SystemSettings
from app.services.export_builder import build_export, summary_labels, normalize_lang
from app.services.financial_export import build_financial_export
from app.services.audit import log_action
from app.services.code_normalize import normalize_brand, normalize_product_code
from app.services.inventory_kind import KIND_GROUPS
from app.services.search import search_clauses

router = APIRouter(tags=["导入导出"])


def _company_name(session: Session) -> str:
    """导出件上印客户自己的店铺名，没填就留空，不回退产品名。"""
    row = session.exec(select(SystemSettings)).first()
    return (getattr(row, "company_name", "") or "").strip()

# 新版导出统一使用“Código”；同时保留旧 OEM 表头别名，避免历史 Excel/CSV 模板失效。
PART_CODE_HEADERS = (
    "Código", "Codigo", "Código Producto", "Codigo Producto", "Referencia",
    "Código Artículo", "Codigo Articulo", "SKU",
    "N° OEM", "OEM编号", "oem", "OEM", "OEM 编码",
)
PART_NAME_HEADERS = ("Nombre", "商品名称", "name", "Name", "Producto", "Descripción", "Descripcion")


def _norm_key(value) -> str:
    """表头/字段归一化：去重音、大小写、空格和符号，中文保留。"""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", text)


_PART_CODE_KEYS = {_norm_key(h) for h in PART_CODE_HEADERS}
_PART_NAME_KEYS = {_norm_key(h) for h in PART_NAME_HEADERS}


def _csv_response(rows, header, filename: str) -> StreamingResponse:
    """把二维行数据渲染成带 UTF-8 BOM 的 CSV 下载响应。"""
    output = io.StringIO()
    output.write("\ufeff")  # UTF-8 BOM，Excel (Windows) 打开 CSV 才不乱码
    writer = csv.writer(output)
    writer.writerow(header)

    # 🌟 如果解析出来连一行数据都没有，直接抛错
    if not rows:
        raise HTTPException(status_code=400, detail=t("EXPORT_NO_DATA"))

    # 防御 CSV 注入攻击（防止 =, +, -, @ 开头导致 Excel 执行公式）
    safe_rows = []
    for row in rows:
        safe_row = []
        for cell in row:
            if isinstance(cell, str) and cell.startswith(("=", "+", "-", "@")):
                safe_row.append("'" + cell)
            else:
                safe_row.append(cell)
        safe_rows.append(safe_row)
        
    for row in safe_rows:
        writer.writerow(row)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/api/export/financial")
def export_financial_report(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    lang: str = Query("es"),
    format: str = Query("xlsx"),
    actor: Actor = Depends(RequirePermission("financial:view")),
    session: Session = Depends(get_session),
):
    """利润报表导出：后端统一聚合，Excel 双工作表 / CSV 三语表头。"""
    if not (can_view_cost(actor) and can_view_profit(actor)):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="data:cost_view | data:profit_view"),
        )
    try:
        response = build_financial_export(
            session, start_date, end_date, normalize_lang(lang), format
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_FINANCIAL",
        details=f"Exportó informe de ganancias ({format.upper()}, lang={normalize_lang(lang)}, {start_date}~{end_date})",
    )
    session.commit()
    return response


# 4.12 #18 用户拍板：流水导出同样恢复 transactions:history。
@router.get("/api/export/transactions", dependencies=[Depends(RequirePermission("transactions:history"))])
def export_transactions_excel(
    q: Optional[str] = None,
    tx_type: Optional[str] = None,
    kind: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    lang: str = Query("es"),
    format: str = Query("csv"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    if not can_view_cost(actor):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="data:cost_view"),
        )
    base = select(InventoryTransaction)

    if tx_type == "IN":
        base = base.where(InventoryTransaction.type.in_(["IN", "PURCHASE_RECEIVE"]))
    elif tx_type == "OUT":
        base = base.where(InventoryTransaction.type.notin_(["IN", "PURCHASE_RECEIVE"]))

    if kind and kind != "all":
        wanted = KIND_GROUPS.get(kind)
        if wanted is None:
            raise HTTPException(
                status_code=400,
                detail=f"Tipo de movimiento inválido: {kind}",
            )
        base = base.where(InventoryTransaction.kind.in_(tuple(wanted)))

    if q:
        clean_q = re.sub(r"[^A-Z0-9]", "", q.upper())
        search = f"%{clean_q}%"
        clean_oem = func.upper(func.replace(func.replace(InventoryTransaction.part_oem, "-", ""), " ", ""))
        clean_name = func.upper(func.replace(func.replace(InventoryTransaction.part_name, "-", ""), " ", ""))
        clean_cust = func.upper(func.replace(func.replace(InventoryTransaction.customer_or_supplier, "-", ""), " ", ""))
        base = base.where(clean_oem.like(search) | clean_name.like(search) | clean_cust.like(search))

    if start_date:
        base = base.where(InventoryTransaction.timestamp >= start_date)
    if end_date:
        base = base.where(InventoryTransaction.timestamp <= f"{end_date} 23:59:59")
    if min_amount is not None:
        base = base.where(InventoryTransaction.total_amount >= min_amount)
    if max_amount is not None:
        base = base.where(InventoryTransaction.total_amount <= max_amount)

    txs = session.exec(base.order_by(InventoryTransaction.id.desc())).all()
    rows = [
        {
            "id": t.id, "timestamp": t.timestamp, "part_oem": t.part_oem,
            "part_name": t.part_name, "type": t.type, "quantity": t.quantity,
            "unit_price": t.unit_price, "total_amount": t.total_amount,
            "customer_or_supplier": t.customer_or_supplier, "reason": t.reason,
            "operator": t.operator,
        }
        for t in txs
    ]
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_TRANSACTIONS",
        details=f"Exportó {len(rows)} movimientos ({fmt.upper()}, lang={lang_n})",
    )
    session.commit()
    labels = summary_labels("transactions", lang_n)
    summary = [(labels["rows"], "0", len(rows))]
    return build_export("transactions", lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.get("/api/export/quotations", dependencies=[Depends(RequirePermission("quotations:export"))])
def export_quotations_excel(
    lang: str = Query("es"),
    format: str = Query("csv"),
    session: Session = Depends(get_session),
):
    quotes = session.exec(select(QuotationRecord)).all()
    rows = [
        {
            "quotation_no": q.quotation_no, "timestamp": q.timestamp,
            "client_name": q.client_name, "total_usd": q.total_usd,
            "total_bs": q.total_bs, "bcv_rate": q.bcv_rate,
        }
        for q in quotes
    ]
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    labels = summary_labels("quotations", lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["total"], "#,##0.00", round(sum((q.total_usd or 0) for q in quotes), 2)),
    ]
    return build_export("quotations", lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.get("/api/export/audit-logs", dependencies=[Depends(require_super_admin)])
def export_audit_logs(
    lang: str = Query("es"),
    format: str = Query("csv"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_AUDIT_LOGS",
        details=f"Exportó el registro de auditoría ({fmt.upper()}, lang={lang_n})",
    )
    session.commit()
    logs = session.exec(select(AuditLog).order_by(AuditLog.id.desc())).all()
    rows = [
        {
            "id": l.id, "username": l.username, "role": l.role,
            "action": l.action, "details": l.details, "created_at": l.created_at,
        }
        for l in logs
    ]
    labels = summary_labels("audit_logs", lang_n)
    summary = [(labels["rows"], "0", len(rows))]
    return build_export("audit_logs", lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.get("/api/export/parts", dependencies=[Depends(RequirePermission("parts:view"))])
def export_parts_csv(
    lang: str = Query("es"),
    format: str = Query("csv"),
    include_archived: bool = Query(False),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    if not can_view_cost(actor):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="data:cost_view"),
        )
    stmt = select(Product)
    if not include_archived:
        stmt = stmt.where(Product.is_active == True)  # noqa: E712
    parts = session.exec(stmt).all()
    rows = [
        {
            "oem": p.oem, "name": p.name, "brand": p.brand, "category": p.category,
            "stock": p.stock, "price": p.price, "cost_price": p.cost_price,
            "mayorista_price": p.mayorista_price, "taller_price": p.taller_price,
            "mayor3_price": p.mayor3_price,
            "tax_rate": p.tax_rate, "base_unit": p.base_unit,
            "packaging_unit": p.packaging_unit, "packaging_qty": p.packaging_qty,
            "bin_location": p.bin_location, "cross_references": p.cross_references,
            "barcode": p.barcode, "min_stock": p.min_stock, "max_stock": p.max_stock,
            "is_active": p.is_active,
        }
        for p in parts
    ]
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_PARTS",
        details=f"Exportó {len(rows)} productos ({fmt.upper()}, lang={lang_n}, archived={include_archived})",
    )
    session.commit()
    labels = summary_labels("parts", lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["units"], "0", sum((p.stock or 0) for p in parts)),
        (labels["cost"], "#,##0.00", round(sum((p.stock or 0) * (p.cost_price or 0) for p in parts), 2)),
        (labels["retail"], "#,##0.00", round(sum((p.stock or 0) * (p.price or 0) for p in parts), 2)),
    ]
    return build_export("parts", lang_n, fmt, rows, summary, company_name=_company_name(session))


@router.get(
    "/api/export/low-stock",
    dependencies=[Depends(RequirePermission("parts:view"))],
)
def export_low_stock(
    lang: str = Query("es"),
    format: str = Query("csv"),
    q: Optional[str] = Query(None),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """低库存清单：补货线取 max(min_stock, 5)，与商品页/移动端口径一致。

    成本字段只在具备 data:cost_view 时出现；仓管可导出不含成本的收货/订货清单。
    """
    safe_stock = case((Product.min_stock > 5, Product.min_stock), else_=5)
    stmt = select(Product).where(
        Product.is_active == True,  # noqa: E712
        Product.stock <= safe_stock,
    )
    if q and q.strip():
        clauses = search_clauses(Product, q.strip())
        if clauses:
            stmt = stmt.where(*clauses)

    parts = session.exec(stmt.order_by(Product.stock.asc(), Product.name.asc())).all()
    show_cost = can_view_cost(actor)

    rows = []
    for p in parts:
        reorder_point = max(int(p.min_stock or 0), 5)
        stock = int(p.stock or 0)
        max_stock = int(p.max_stock or 0)
        if 0 < max_stock < 9999 and max_stock > stock:
            target_stock = max_stock
        else:
            target_stock = max(reorder_point * 2, stock + 20)
        suggested_qty = max(target_stock - stock, 0)
        cost_price = float(p.cost_price or 0)
        row = {
            "oem": p.oem,
            "name": p.name,
            "brand": p.brand,
            "category": p.category,
            "stock": stock,
            "min_stock": reorder_point,
            "suggested_qty": suggested_qty,
            "bin_location": p.bin_location,
            "barcode": p.barcode,
        }
        if show_cost:
            row["cost_price"] = cost_price
            row["estimated_cost"] = round(cost_price * suggested_qty, 2)
        rows.append(row)

    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    entity = "low_stock_cost" if show_cost else "low_stock"
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="EXPORT_LOW_STOCK",
        details=(
            f"Exportó {len(rows)} productos bajo stock "
            f"({fmt.upper()}, lang={lang_n}, cost={show_cost})"
        ),
    )
    session.commit()
    labels = summary_labels(entity, lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["units"], "0", sum(int(p.stock or 0) for p in parts)),
        (labels["suggested"], "0", sum(int(r["suggested_qty"]) for r in rows)),
    ]
    if show_cost:
        summary.append(
            (labels["cost"], "#,##0.00", round(sum(float(r.get("estimated_cost") or 0) for r in rows), 2))
        )
    return build_export(entity, lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.get("/api/export/clients", dependencies=[Depends(RequirePermission("clients:pii"))])
def export_clients_csv(
    lang: str = Query("es"),
    format: str = Query("csv"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    clients = session.exec(select(Client)).all()
    rows = [
        {
            "client_code": c.client_code, "name": c.name, "store_name": c.store_name,
            "phone": c.phone, "address": c.address, "rif_or_cedula": c.rif_or_cedula,
            "client_type": c.client_type, "discount_percent": c.discount_percent,
            "debt": c.debt, "credit_limit": c.credit_limit,
            "is_special_taxpayer": c.is_special_taxpayer, "notes": c.notes,
        }
        for c in clients
    ]
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_CLIENTS",
        details=f"Exportó {len(rows)} clientes ({fmt.upper()}, lang={lang_n})",
    )
    session.commit()
    labels = summary_labels("clients", lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["debt"], "#,##0.00", round(sum((c.debt or 0) for c in clients), 2)),
    ]
    return build_export("clients", lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.post("/api/import/parts", dependencies=[Depends(RequirePermission("parts:import"))])
async def import_parts_csv(
    file: UploadFile = File(...),
    update_stock: bool = Query(False, description="按差额同步库存并生成流水；默认只更新主数据"),
    dry_run: bool = Query(False, description="仅预览，不写库"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """商品导入。

    默认（update_stock=false）：只更新主数据，库存列被忽略，绝不静默覆盖库存。
    update_stock=true：按“目标库存 - 当前库存”的差额写 IN/OUT 流水，再改库存。
    新建商品允许带初始库存，并写一条 IN / Carga inicial (importación)。
    """
    contents = await file.read()
    filename = (file.filename or "").lower()

    rows: list[dict] = []
    try:
        if filename.endswith(".xls") and not filename.endswith(".xlsx"):
            raise HTTPException(status_code=400, detail=t("EXPORT_XLS_UNSUPPORTED"))
        if filename.endswith(".xlsx"):
            wb = load_workbook(io.BytesIO(contents), data_only=True)
            ws = wb.active
            headers = [str(cell.value).strip() if cell.value else "" for cell in ws[1]]
            header_keys = {_norm_key(h) for h in headers}
            if not (_PART_CODE_KEYS & header_keys):
                raise HTTPException(status_code=400, detail=t("EXPORT_EXCEL_HEADER"))
            if not (_PART_NAME_KEYS & header_keys):
                raise HTTPException(status_code=400, detail=t("EXPORT_NAME_HEADER"))
            for row in ws.iter_rows(min_row=2, values_only=True):
                if not any(row):
                    continue
                rows.append(dict(zip(headers, row)))
        else:
            decoded = contents.decode("utf-8-sig", errors="ignore")
            sample = decoded[:2048]
            comma_count = sample.count(",")
            semicolon_count = sample.count(";")
            tab_count = sample.count("\t")
            delimiter = "\t" if tab_count > max(comma_count, semicolon_count) else (";" if semicolon_count > comma_count else ",")
            reader = csv.DictReader(io.StringIO(decoded), delimiter=delimiter)
            fieldnames = [f.strip() for f in reader.fieldnames] if reader.fieldnames else []
            header_keys = {_norm_key(h) for h in fieldnames}
            if not (_PART_CODE_KEYS & header_keys):
                raise HTTPException(status_code=400, detail=t("EXPORT_CSV_HEADER"))
            if not (_PART_NAME_KEYS & header_keys):
                raise HTTPException(status_code=400, detail=t("EXPORT_NAME_HEADER"))
            for r in reader:
                if any(r.values()):
                    rows.append(r)
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=400, detail=t("EXPORT_PARSE_FAILED", error=str(e)))

    if not rows:
        raise HTTPException(status_code=400, detail=t("EXPORT_NO_ROWS"))

    def safe_float(val):
        return float(str(val).replace(",", ".").replace(" ", ""))

    def safe_int(val):
        return int(float(str(val).replace(",", ".").replace(" ", "")))

    def _ci(row, key):
        target = _norm_key(key)
        for k, v in row.items():
            if k is not None and _norm_key(k) == target:
                return v
        return None

    def _pick(row, *names, default=""):
        for n in names:
            v = _ci(row, n)
            if v is not None and str(v).strip() != "":
                return v
        return default

    def _number(row, names, default, cast, label, *, minimum=None, maximum=None):
        raw = _pick(row, *names, default=None)
        if raw is None:
            return default, None
        try:
            value = cast(raw)
        except Exception:
            return None, f"{label} inválido: {raw}"
        if minimum is not None and value < minimum:
            return None, f"{label} debe ser al menos {minimum}: {raw}"
        if maximum is not None and value > maximum:
            return None, f"{label} fuera de rango: {raw}"
        return value, None

    def _bool(raw):
        value = str(raw).strip().lower()
        if value in {"si", "sí", "s", "1", "true", "yes", "y", "activo", "activa"}:
            return True
        if value in {"no", "0", "false", "n", "inactivo", "inactiva"}:
            return False
        return None

    created_count = 0
    updated_count = 0
    skipped_count = 0
    stock_adjusted_count = 0
    deactivate_count = 0
    active_total_before = session.exec(
        select(func.count()).select_from(Product).where(Product.is_active == True)  # noqa: E712
    ).one()
    errors: list[str] = []
    preview: list[dict] = []
    seen_rows: dict[tuple[str, str], int] = {}
    seen_barcodes: dict[str, int] = {}
    max_errors = 20

    def add_error(message: str) -> None:
        if len(errors) < max_errors:
            errors.append(message)

    for idx, row in enumerate(rows, start=2):
        oem = normalize_product_code(_pick(row, *PART_CODE_HEADERS))
        name = str(_pick(row, *PART_NAME_HEADERS)).strip()
        if not oem or not name:
            skipped_count += 1
            add_error(f"Fila {idx}: falta Código o Nombre")
            continue

        brand = normalize_brand(_pick(row, "Marca", "品牌", "brand", default="GENERAL"))
        row_key = (_norm_key(oem), _norm_key(brand))
        if row_key in seen_rows:
            skipped_count += 1
            add_error(
                f"Fila {idx}: Código + Marca repetido en el archivo "
                f"(ya aparece en fila {seen_rows[row_key]}); se omite"
            )
            continue
        seen_rows[row_key] = idx

        row_errors: list[str] = []
        stock_raw = _pick(row, "Stock", "库存", "stock", default=None)
        stock_provided = stock_raw is not None
        stock_val, err = _number(row, ("Stock", "库存", "stock"), 0, safe_int, "Stock", minimum=0)
        if err:
            row_errors.append(err)

        category = str(_pick(row, "Categoría", "分类", "category", default="General")).strip() or "General"
        bin_loc = str(_pick(row, "Ubicación", "货位", "bin_location", default="")).strip()
        cross_refs = str(_pick(row, "Ref. Cruzada", "交叉参考", "cross_references", default="")).strip()

        price, err = _number(row, ("Precio Venta (USD)", "零售价 (USD)", "price"), 0.0, safe_float, "Precio Venta", minimum=0)
        if err:
            row_errors.append(err)
        cost_price, err = _number(row, ("Costo (USD)", "Precio Compra (USD)", "Costo", "成本价 (USD)", "cost_price"), 0.0, safe_float, "Costo", minimum=0)
        if err:
            row_errors.append(err)
        mayorista_price, err = _number(row, ("Precio Mayor 1 (USD)", "Precio Mayorista (USD)", "批发价 (USD)", "mayorista_price"), 0.0, safe_float, "Precio Mayor 1", minimum=0)
        if err:
            row_errors.append(err)
        taller_price, err = _number(row, ("Precio Mayor 2 (USD)", "Precio Especial (USD)", "特价 (USD)", "taller_price"), 0.0, safe_float, "Precio Mayor 2", minimum=0)
        if err:
            row_errors.append(err)
        mayor3_price, err = _number(row, ("Precio Mayor 3 (USD)", "Mayor 3", "mayor3_price"), 0.0, safe_float, "Precio Mayor 3", minimum=0)
        if err:
            row_errors.append(err)
        tax_raw, err = _number(row, ("IVA (%)", "IVA", "税率 (%)", "税率", "tax_rate"), 0.16, safe_float, "IVA", minimum=0, maximum=100)
        if err:
            row_errors.append(err)
        tax_rate = (tax_raw / 100 if tax_raw > 1 else tax_raw) if tax_raw is not None else None
        if tax_rate is not None and not (0 <= tax_rate <= 1):
            row_errors.append(f"IVA fuera de rango: {tax_raw}")
        packaging_qty, err = _number(row, ("Unidades por empaque", "每包装数量", "packaging_qty"), 1, safe_int, "Unidades por empaque", minimum=1)
        if err:
            row_errors.append(err)
        min_stock, err = _number(row, ("Punto de reposición", "补货线", "min_stock"), 0, safe_int, "Punto de reposición", minimum=0)
        if err:
            row_errors.append(err)
        max_stock, err = _number(row, ("Stock máximo", "最大库存", "max_stock"), 9999, safe_int, "Stock máximo", minimum=0)
        if err:
            row_errors.append(err)
        if max_stock == 0:
            max_stock = 9999

        active_raw = _pick(row, "Activo", "启用", "is_active", default=None)
        active_val = None
        if active_raw is not None:
            active_val = _bool(active_raw)
            if active_val is None:
                row_errors.append(f"Activo inválido: {active_raw}")

        # 空白单元格不代表“清空”，只更新文件里真正提供了值的字段
        if row_errors:
            skipped_count += 1
            for message in row_errors:
                add_error(f"Fila {idx}: {message}")
            continue

        # 条码单独预查：唯一索引在 products.barcode 上，冲突必须变成可读的 409，
        # 不能让 flush / autoflush 把它抛成 500「Error desconocido del servidor」。
        barcode_val = str(
            _pick(row, "Código de barras", "条码", "barcode", default="")
        ).strip() or None

        data = {
            "name": name,
            "category": category,
            "price": price,
            "cost_price": cost_price,
            "mayorista_price": mayorista_price,
            "taller_price": taller_price,
            "mayor3_price": mayor3_price,
            "tax_rate": tax_rate,
            "base_unit": str(_pick(row, "Unidad Base", "Unidad de venta", "销售单位", "base_unit", default="Unidad")).strip() or "Unidad",
            "packaging_unit": str(_pick(row, "Unidad de Empaque", "Empaque", "包装", "packaging_unit", default="Unidad")).strip() or "Unidad",
            "packaging_qty": packaging_qty,
            "bin_location": bin_loc,
            "cross_references": cross_refs,
            "barcode": barcode_val,
            "min_stock": min_stock,
            "max_stock": max_stock,
            "is_active": True if active_val is None else active_val,
        }

        stmt = select(Product).where(
            func.upper(func.trim(Product.oem)) == oem,
            func.upper(func.trim(Product.brand)) == brand,
        )
        # update_stock 是绝对目标库存写操作：必须先锁行再读，
        # 否则营业中的并发销售会被导入的陈旧快照静默冲掉（审计批次2 G2）。
        if update_stock and stock_provided:
            stmt = stmt.with_for_update()
        existing = session.exec(stmt).first()

        if barcode_val:
            if barcode_val in seen_barcodes:
                session.rollback()
                raise HTTPException(
                    status_code=409,
                    detail=t(
                        "EXPORT_DUPLICATE_BARCODE",
                        row=idx,
                        barcode=barcode_val,
                    ),
                )
            # 预查必须关闭 autoflush：否则上一行未提交的新商品会在这里提前插入，
            # 条码冲突会以 IntegrityError(500) 冒出，而不是可读的 409。
            with session.no_autoflush:
                barcode_owner = session.exec(
                    select(Product).where(Product.barcode == barcode_val)
                ).first()
            if barcode_owner is not None and (
                existing is None or barcode_owner.id != existing.id
            ):
                session.rollback()
                raise HTTPException(
                    status_code=409,
                    detail=t(
                        "EXPORT_DUPLICATE_BARCODE",
                        row=idx,
                        barcode=barcode_val,
                    ),
                )
            seen_barcodes[barcode_val] = idx

        if existing:
            # 名称与分类必填；编码/品牌统一大写，其余空字段保持原值，避免导入“清空”主数据
            existing.oem = oem
            existing.brand = brand
            existing.name = name
            existing.category = category
            provided = {
                "price": ("Precio Venta (USD)", "零售价 (USD)", "price"),
                "cost_price": ("Costo (USD)", "Precio Compra (USD)", "Costo", "成本价 (USD)", "cost_price"),
                "mayorista_price": ("Precio Mayor 1 (USD)", "Precio Mayorista (USD)", "批发价 (USD)", "mayorista_price"),
                "taller_price": ("Precio Mayor 2 (USD)", "Precio Especial (USD)", "特价 (USD)", "taller_price"),
                "mayor3_price": ("Precio Mayor 3 (USD)", "Mayor 3", "mayor3_price"),
                "tax_rate": ("IVA (%)", "IVA", "税率", "tax_rate"),
                "base_unit": ("Unidad Base", "Unidad de venta", "销售单位", "base_unit"),
                "packaging_unit": ("Unidad de Empaque", "Empaque", "包装", "packaging_unit"),
                "packaging_qty": ("Unidades por empaque", "每包装数量", "packaging_qty"),
                "bin_location": ("Ubicación", "货位", "bin_location"),
                "cross_references": ("Ref. Cruzada", "交叉参考", "cross_references"),
                "barcode": ("Código de barras", "条码", "barcode"),
                "min_stock": ("Punto de reposición", "补货线", "min_stock"),
                "max_stock": ("Stock máximo", "最大库存", "max_stock"),
            }
            for key, names in provided.items():
                if _pick(row, *names, default=None) is not None:
                    setattr(existing, key, data[key])
            if active_val is not None:
                # 审计批次4.12 #6：与编辑页同口径——库存未归零的商品不允许归档，
                # 否则库存价值合计/低库存统计静默缩水，台账与实物脱节。
                if existing.is_active and not active_val and (existing.stock or 0) > 0:
                    add_error(
                        f"Fila {idx}: No se puede desactivar {oem}/{brand} "
                        "con stock pendiente (stock>0)."
                    )
                else:
                    if existing.is_active and not active_val:
                        deactivate_count += 1
                    existing.is_active = active_val
            current_stock = existing.stock or 0
            target_stock = stock_val if (update_stock and stock_provided) else current_stock
            delta = target_stock - current_stock
            if update_stock and stock_provided and delta != 0:
                existing.stock = target_stock
                tx_type = "IN" if delta > 0 else "OUT"
                session.add(InventoryTransaction(
                    part_id=existing.id,
                    part_oem=existing.oem,
                    part_name=existing.name,
                    type=tx_type,
                    quantity=abs(delta),
                    balance_after=target_stock,
                    unit_price=existing.cost_price or 0,
                    total_amount=round(abs(delta) * (existing.cost_price or 0), 2),
                    customer_or_supplier="Importación",
                    operator=actor.username,
                    reason="Ajuste por importación",
                ))
                stock_adjusted_count += 1
            session.add(existing)
            updated_count += 1
            preview.append({"oem": oem, "brand": brand, "action": "update",
                            "current_stock": current_stock, "target_stock": target_stock,
                            "stock_delta": delta if (update_stock and stock_provided) else 0})
        else:
            product = Product(oem=oem, brand=brand, stock=stock_val, **data)
            session.add(product)
            if stock_val > 0:
                try:
                    session.flush()  # 拿到 part_id
                except IntegrityError:
                    session.rollback()
                    detail = (
                        t(
                            "EXPORT_DUPLICATE_BARCODE",
                            row=idx,
                            barcode=barcode_val,
                        )
                        if barcode_val
                        else t("EXPORT_DUPLICATE_PAIR")
                    )
                    raise HTTPException(status_code=409, detail=detail)
                session.add(InventoryTransaction(
                    part_id=product.id,
                    part_oem=oem,
                    part_name=name,
                    type="IN",
                    quantity=stock_val,
                    balance_after=stock_val,
                    unit_price=product.cost_price or 0,
                    total_amount=round(stock_val * (product.cost_price or 0), 2),
                    customer_or_supplier="Importación",
                    operator=actor.username,
                    reason="Carga inicial (importación)",
                ))
                stock_adjusted_count += 1
            created_count += 1
            preview.append({"oem": oem, "brand": brand, "action": "create",
                            "current_stock": 0, "target_stock": stock_val, "stock_delta": stock_val})

    if (
        deactivate_count >= 2
        and active_total_before > 0
        and deactivate_count > active_total_before * 0.5
    ):
        session.rollback()
        raise HTTPException(
            status_code=400,
            detail=t(
                "EXPORT_MASS_DEACTIVATION",
                count=deactivate_count,
                total=active_total_before,
            ),
        )

    if dry_run:
        session.rollback()
        return {
            "dry_run": True,
            "update_stock": update_stock,
            "created_count": created_count,
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "stock_adjusted_count": stock_adjusted_count,
            "has_errors": bool(errors),
            "errors": errors,
            "preview": preview[:20],
            "total": created_count + updated_count + skipped_count,
        }

    log_action(
        session=session, username=actor.username, role=actor.role,
        action="IMPORT_PARTS",
        details=(f"Importó {created_count} nuevos, {updated_count} actualizados, "
                 f"{stock_adjusted_count} ajustes de stock (update_stock={update_stock})"),
    )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail=t("EXPORT_DUPLICATE_PAIR"))

    return {
        "status": "success_with_errors" if errors else "success",
        "has_errors": bool(errors),
        "dry_run": False,
        "update_stock": update_stock,
        "imported_count": created_count + updated_count,
        "created_count": created_count,
        "updated_count": updated_count,
        "skipped_count": skipped_count,
        "stock_adjusted_count": stock_adjusted_count,
        "errors": errors,
        "preview": preview[:20],
    }


@router.get("/api/backup/download", dependencies=[Depends(require_admin)])
def download_database_backup():
    """按当前数据库方言生成最新备份并返回文件（PG 走 pg_dump）。"""
    import glob as _glob
    import os as _os
    from app.services.backup import BACKUP_DIR as _BKDIR, perform_backup

    if not perform_backup():
        raise HTTPException(status_code=500, detail=t("BACKUP_PGDUMP_FAILED"))
    files = sorted(
        _glob.glob(_os.path.join(_BKDIR, "backup_*.zip"))
        + _glob.glob(_os.path.join(_BKDIR, "backup_*.zip.enc"))
        + _glob.glob(_os.path.join(_BKDIR, "backup_*.sql")),
        key=_os.path.getmtime, reverse=True,
    )
    if not files:
        raise HTTPException(status_code=500, detail=t("BACKUP_FILE_NOT_CREATED"))
    latest = files[0]
    is_zip = latest.lower().endswith((".zip", ".enc"))
    return FileResponse(
        latest,
        media_type="application/octet-stream" if latest.lower().endswith(".enc") else ("application/zip" if is_zip else "application/sql"),
        filename=_os.path.basename(latest),
    )


@router.get("/api/export/template/parts", dependencies=[Depends(get_current_actor)])
def export_parts_template():
    """下载商品导入的 Excel 模板（西语表头，带下拉框）。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Plantilla de Importación"

    # 前 9 列顺序保持兼容旧模板，新字段统一追加在末尾
    headers = [
        "Código", "Nombre", "Marca", "Categoría", "Stock",
        "Precio Venta (USD)", "Costo (USD)", "Ubicación", "Ref. Cruzada",
        "Código de barras", "IVA (%)", "Unidad Base", "Unidad de Empaque",
        "Unidades por empaque", "Punto de reposición", "Stock máximo",
        "Precio Mayor 1 (USD)", "Precio Mayor 2 (USD)", "Precio Mayor 3 (USD)",
        "Activo",
    ]
    ws.append(headers)

    # 美化表头
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    center_alignment = Alignment(horizontal="center", vertical="center")

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_alignment

    # 设置列宽
    column_widths = [20, 30, 15, 15, 10, 16, 14, 15, 25, 18, 10, 14, 16, 14, 16, 12, 18, 18, 18, 10]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width

    # 示例数据
    ws.append([
        "17801-74060", "Filtro de aire", "Toyota", "Filtros", 10,
        15.50, 10.00, "A-1-2", "WIX: 51348",
        "7591234567890", 16, "Unidad", "Caja", 12, 5, 50,
        14.00, 13.00, 12.50, "Sí",
    ])

    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)

    return StreamingResponse(
        file_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Parts_Import_Template.xlsx"}
    )
