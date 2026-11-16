"""数据导入导出与数据库备份。"""

import csv
import io
import re

from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from app.i18n import t
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func
from sqlmodel import Session, select

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment

from app.database import get_session
from app.deps import Actor, get_current_actor, require_admin
from app.models import AuditLog, Product, Client, InventoryTransaction, QuotationRecord
from app.services.audit import log_action

router = APIRouter(tags=["导入导出"])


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


@router.get("/api/export/transactions", dependencies=[Depends(get_current_actor)])
def export_transactions_excel(
    q: Optional[str] = None,
    tx_type: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    session: Session = Depends(get_session)
):
    base = select(InventoryTransaction)

    if tx_type == "IN":
        base = base.where(
            InventoryTransaction.type.in_(["IN", "PURCHASE_RECEIVE"])
        )
    elif tx_type == "OUT":
        base = base.where(
            InventoryTransaction.type.notin_(["IN", "PURCHASE_RECEIVE"])
        )
    
    if q:
        clean_q = re.sub(r'[^A-Z0-9]', '', q.upper())
        search = f"%{clean_q}%"
        clean_oem = func.upper(func.replace(func.replace(InventoryTransaction.part_oem, '-', ''), ' ', ''))
        clean_name = func.upper(func.replace(func.replace(InventoryTransaction.part_name, '-', ''), ' ', ''))
        clean_cust = func.upper(func.replace(func.replace(InventoryTransaction.customer_or_supplier, '-', ''), ' ', ''))
        base = base.where(
            clean_oem.like(search) |
            clean_name.like(search) |
            clean_cust.like(search)
        )

    if start_date:
        base = base.where(InventoryTransaction.timestamp >= start_date)
    if end_date:
        base = base.where(InventoryTransaction.timestamp <= f"{end_date} 23:59:59")
    if min_amount is not None:
        base = base.where(InventoryTransaction.total_amount >= min_amount)
    if max_amount is not None:
        base = base.where(InventoryTransaction.total_amount <= max_amount)

    txs = session.exec(base.order_by(InventoryTransaction.id.desc())).all()
    return _csv_response(
        ([t.id, t.timestamp, t.part_oem, t.part_name, t.type, t.quantity,
          t.unit_price, t.total_amount, t.customer_or_supplier, t.reason, t.operator] for t in txs),
        ["N° Documento", "Fecha", "N° OEM", "Nombre", "Tipo Operación", "Cantidad", "Precio Unit. (USD)", "Total (USD)", "Cliente/Proveedor", "Nota", "Operador"],
        "TOS_Transactions.csv",
    )


@router.get("/api/export/quotations", dependencies=[Depends(get_current_actor)])
def export_quotations_excel(session: Session = Depends(get_session)):
    quotes = session.exec(select(QuotationRecord)).all()
    return _csv_response(
        ([q.quotation_no, q.timestamp, q.client_name, q.total_usd, q.total_bs, q.bcv_rate] for q in quotes),
        ["N° Cotización", "Fecha Generación", "Cliente", "Total (USD)", "Total (Bs.)", "Tasa BCV"],
        "TOS_Quotations.csv",
    )


@router.get("/api/export/audit-logs")
def export_audit_logs(
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="EXPORT_AUDIT_LOGS",
        details="Se exportó el reporte de auditoría de seguridad (CSV)",
    )
    logs = session.exec(select(AuditLog).order_by(AuditLog.id.desc())).all()
    return _csv_response(
        ([l.id, l.username, l.role, l.action, l.details, l.created_at] for l in logs),
        ["ID", "Username", "Role", "Action", "Details", "Timestamp"],
        "tos_audit_logs.csv",
    )


@router.get("/api/export/parts", dependencies=[Depends(get_current_actor)])
def export_parts_csv(session: Session = Depends(get_session)):
    parts = session.exec(select(Product)).all()
    return _csv_response(
        ([p.oem, p.name, p.brand, p.category, p.stock, p.price, p.cost_price, p.bin_location, p.cross_references] for p in parts),
        ["oem", "name", "brand", "category", "stock", "price", "cost_price", "bin_location", "cross_references"],
        "TOS_Parts_Catalog.csv",
    )


@router.get("/api/export/clients", dependencies=[Depends(get_current_actor)])
def export_clients_csv(session: Session = Depends(get_session)):
    clients = session.exec(select(Client)).all()
    return _csv_response(
        ([c.name, c.phone, c.address, c.rif_or_cedula, c.client_type, c.debt, c.notes] for c in clients),
        ["Name", "Phone", "Address", "RIF/Cedula", "Type", "Debt(USD)", "Notes"],
        "TOS_Clients_Directory.csv",
    )


@router.post("/api/import/parts", dependencies=[Depends(require_admin)])
async def import_parts_csv(file: UploadFile = File(...), session: Session = Depends(get_session)):
    contents = await file.read()
    filename = file.filename.lower()
    
    imported_count = 0
    skipped_count = 0
    errors = []
    rows = []

    # 1. 智能解析文件
    try:
        if filename.endswith('.xlsx') or filename.endswith('.xls'):
            wb = load_workbook(io.BytesIO(contents), data_only=True)
            ws = wb.active
            
            headers = [str(cell.value).strip() if cell.value else "" for cell in ws[1]]
            
            if not any(h in headers for h in ["N° OEM", "OEM编号", "oem", "OEM"]):
                raise HTTPException(status_code=400, detail=t("EXPORT_EXCEL_HEADER"))

            for row in ws.iter_rows(min_row=2, values_only=True):
                if not any(row): continue
                rows.append(dict(zip(headers, row)))
        else:
            decoded = contents.decode("utf-8-sig", errors="ignore")
            reader = csv.DictReader(io.StringIO(decoded))
            fieldnames = [f.strip() for f in reader.fieldnames] if reader.fieldnames else []
            
            if not any(h in fieldnames for h in ["N° OEM", "OEM编号", "oem", "OEM"]):
                raise HTTPException(status_code=400, detail=t("EXPORT_CSV_HEADER"))
                
            for r in reader:
                if any(r.values()): rows.append(r)
    except Exception as e:
        if isinstance(e, HTTPException): raise e
        raise HTTPException(status_code=400, detail=t("EXPORT_PARSE_FAILED", error=str(e)))

    if len(rows) == 0:
        raise HTTPException(status_code=400, detail=t("EXPORT_NO_ROWS"))

    # 2. 逐行处理
    for idx, row in enumerate(rows, start=2):
        oem = str(row.get("N° OEM") or row.get("oem") or row.get("OEM") or row.get("OEM编号") or "").strip()
        name = str(row.get("name") or row.get("Nombre") or row.get("配件名称") or row.get("Name") or "").strip()

        if not oem or not name:
            skipped_count += 1
            if len(errors) < 5:
                errors.append(f"Fila {idx}: falta N° OEM o Nombre")
            continue

        def safe_float(val):
            try: return float(val or 0.0)
            except: return 0.0
        def safe_int(val):
            try: return int(val or 0)
            except: return 0

        # 表头别名（西语模板 / 英文 / 历史中文），大小写与首尾空格不敏感
        def _ci(key):
            target = str(key).strip().lower()
            for k, v in row.items():
                if k is not None and str(k).strip().lower() == target:
                    return v
            return None

        def _pick(*names, default=""):
            for n in names:
                v = _ci(n)
                if v is not None and str(v).strip() != "":
                    return v
            return default

        stock_val = safe_int(_pick("stock", "Stock", "库存数量", default=0))
        price_val = safe_float(_pick("price", "Precio Venta (USD)", "销售价(USD)", default=0))
        cost_price_val = safe_float(_pick("cost_price", "Precio Compra (USD)", "进货价(USD)", default=0))

        brand = str(_pick("brand", "Marca", "品牌", default="GENERAL")).strip() or "GENERAL"
        category = str(_pick("category", "Categoría", "分类", default="Sin categoría")).strip() or "Sin categoría"
        bin_loc = str(_pick("bin_location", "Ubicación", "货架位", default="Estante A-1")).strip() or "Estante A-1"
        cross_refs = str(_pick("cross_references", "Ref. Cruzada", "交叉参考号", default="")).strip()

        existing = session.exec(select(Product).where(Product.oem == oem, Product.brand == brand)).first()
        if existing:
            existing.name = name
            existing.category = category
            existing.stock = stock_val
            existing.price = price_val
            existing.cost_price = cost_price_val
            existing.bin_location = bin_loc
            existing.cross_references = cross_refs
            session.add(existing)
        else:
            session.add(Product(
                oem=oem, name=name, brand=brand, category=category, 
                stock=stock_val, price=price_val, cost_price=cost_price_val,
                bin_location=bin_loc, cross_references=cross_refs
            ))
        imported_count += 1

    # 3. 提交数据库
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail=t("EXPORT_DUPLICATE_PAIR"))

    return {
        "status": "success",
        "imported_count": imported_count,
        "skipped_count": skipped_count,
        "errors": errors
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
        _glob.glob(_os.path.join(_BKDIR, "backup_*.sql")),
        key=_os.path.getmtime, reverse=True,
    )
    if not files:
        raise HTTPException(status_code=500, detail=t("BACKUP_FILE_NOT_CREATED"))
    latest = files[0]
    return FileResponse(
        latest, media_type="application/sql",
        filename=_os.path.basename(latest),
    )


@router.get("/api/export/template/parts", dependencies=[Depends(get_current_actor)])
def export_parts_template():
    """下载商品导入的 Excel 模板（西语表头，带下拉框）。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Plantilla de Importación"

    # 补齐了进货价和交叉参考号
    headers = ["N° OEM", "Nombre", "Marca", "Categoría", "Stock", "Precio Venta (USD)", "Precio Compra (USD)", "Ubicación", "Ref. Cruzada"]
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
    column_widths = [20, 30, 15, 15, 10, 15, 15, 15, 25]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width

    # 示例数据
    ws.append(["17801-74060", "Filtro de aire", "Toyota", "Filtros", 10, 15.50, 10.00, "A-1-2", "WIX: 51348"])

    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)

    return StreamingResponse(
        file_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=Parts_Import_Template.xlsx"}
    )
