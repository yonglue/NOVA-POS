"""数据导入导出与数据库备份。"""

import csv
import io
import math
import re
from datetime import date, datetime

from typing import Optional
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Request, UploadFile
from app.i18n import t
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy import case, func
from sqlmodel import Session, select

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from app.database import get_session
from app.deps import Actor, RequirePermission, RequireAnyPermission, get_current_actor, require_admin, require_super_admin, can_view_cost, can_view_profit
from app.models import AuditLog, Product, Client, InventoryTransaction, QuotationRecord, SystemSettings, _VENEZUELA_TZ
from app.services.client_movements import collect_client_movements
from app.services.export_builder import build_export, summary_labels, normalize_lang
from app.services.client_tax import effective_tax_agent_type
from app.services.financial_export import build_financial_export
from app.services.audit import apply_audit_log_filters, audit_detail, log_action, request_client_ip
from app.services.code_normalize import normalize_brand, normalize_product_code
from app.services.parts_import import (
    PART_CODE_HEADERS,
    PART_NAME_HEADERS,
    norm_key as _norm_key,
    parse_parts_file,
)
from app.services.internal_codes import allocate_internal_code
from app.services.quantity import qty
from app.services.inventory_kind import KIND_GROUPS
from app.services.inventory_balance import (
    apply_balance_delta,
    create_initial_balance,
    get_default_warehouse_id,
    get_or_create_balance,
)
from app.services.inventory_time import (
    parse_ve_date,
    utc_to_ve_naive,
    ve_day_end_utc,
    ve_day_start_utc,
)
from app.services.search import search_clauses

router = APIRouter(tags=["导入导出"])


def _company_name(session: Session) -> str:
    """导出件上印客户自己的店铺名，没填就留空，不回退产品名。"""
    row = session.exec(select(SystemSettings)).first()
    return (getattr(row, "company_name", "") or "").strip()



_MAX_IMPORT_PARTS_BYTES = 10 * 1024 * 1024


def _sanitize_csv_cell(cell):
    if isinstance(cell, str) and (
        cell.lstrip().startswith(("=", "+", "-", "@"))
        or cell.startswith(("\t", "\r"))
    ):
        return "'" + cell
    return cell


def _csv_response(rows, header, filename: str) -> StreamingResponse:
    """把二维行数据渲染成带 UTF-8 BOM 的 CSV 下载响应。"""
    output = io.StringIO()
    output.write("\ufeff")  # UTF-8 BOM，Excel (Windows) 打开 CSV 才不乱码
    writer = csv.writer(output)
    writer.writerow(header)

    # 🌟 如果解析出来连一行数据都没有，直接抛错
    if not rows:
        raise HTTPException(status_code=400, detail=t("EXPORT_NO_DATA"))

    # 防御 CSV 注入攻击（拦截前导空白 / 制表符 / 回车绕过 =, +, -, @）
    safe_rows = [[_sanitize_csv_cell(cell) for cell in row] for row in rows]
        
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
        details=audit_detail(
            'Exportó informe de ganancias ({upper}, lang={lang_normalize_lang}, {start_date}~{end_date})',
            upper=format.upper(),
            lang_normalize_lang=normalize_lang(lang),
            start_date=start_date,
            end_date=end_date,
        ),
    )
    session.commit()
    return response


# 4.12 #18 用户拍板：流水导出同样恢复 transactions:history。
@router.get(
    "/api/export/transactions",
    dependencies=[
        Depends(RequirePermission("transactions:history")),
        Depends(RequirePermission("data:cost_view")),
    ],
)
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
        clean_code = func.upper(func.replace(func.replace(InventoryTransaction.part_code, "-", ""), " ", ""))
        clean_name = func.upper(func.replace(func.replace(InventoryTransaction.part_name, "-", ""), " ", ""))
        clean_cust = func.upper(func.replace(func.replace(InventoryTransaction.customer_or_supplier, "-", ""), " ", ""))
        base = base.where(clean_code.like(search) | clean_name.like(search) | clean_cust.like(search))

    start_day = end_day = None
    if start_date:
        try:
            start_day = parse_ve_date(start_date, "start_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="start_date must be YYYY-MM-DD")
    if end_date:
        try:
            end_day = parse_ve_date(end_date, "end_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="end_date must be YYYY-MM-DD")
    if start_day and end_day and start_day > end_day:
        raise HTTPException(status_code=400, detail="start_date must be <= end_date")
    # 与库存历史一致：营业日按 America/Caracas 切日，落库是 UTC naive。
    if start_day:
        base = base.where(InventoryTransaction.timestamp >= ve_day_start_utc(start_day))
    if end_day:
        base = base.where(InventoryTransaction.timestamp < ve_day_end_utc(end_day))
    if min_amount is not None:
        base = base.where(InventoryTransaction.total_amount >= min_amount)
    if max_amount is not None:
        base = base.where(InventoryTransaction.total_amount <= max_amount)

    txs = session.exec(base.order_by(InventoryTransaction.id.desc())).all()
    rows = [
        {
            "id": t.id, "timestamp": utc_to_ve_naive(t.timestamp), "part_code": t.part_code,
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
        details=audit_detail(
            'Exportó {rows_len} movimientos ({upper}, lang={lang_n})',
            rows_len=len(rows),
            upper=fmt.upper(),
            lang_n=lang_n,
        ),
    )
    session.commit()
    if tx_type == "IN" or kind == "in":
        entity = "transactions_in"
    elif tx_type == "OUT" or kind == "out":
        entity = "transactions_out"
    else:
        entity = "transactions"
    labels = summary_labels(entity, lang_n)
    summary = [(labels["rows"], "0", len(rows))]
    return build_export(entity, lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.get("/api/export/quotations", dependencies=[Depends(RequirePermission("quotations:export"))])
def export_quotations_excel(
    lang: str = Query("es"),
    format: str = Query("csv"),
    actor: Actor = Depends(get_current_actor),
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
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_QUOTATIONS",
        details=audit_detail(
            'Exportó {rows_len} cotizaciones ({upper}, lang={lang_n})',
            rows_len=len(rows),
            upper=fmt.upper(),
            lang_n=lang_n,
        ),
    )
    session.commit()
    labels = summary_labels("quotations", lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["total"], "#,##0.00", round(sum((q.total_usd or 0) for q in quotes), 2)),
    ]
    return build_export("quotations", lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.get("/api/export/audit-logs", dependencies=[Depends(require_super_admin)])
def export_audit_logs(
    request: Request,
    lang: str = Query("es"),
    format: str = Query("csv"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """导出全部匹配筛选条件的审计日志（不受列表分页 500 条限制）。"""
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    query = apply_audit_log_filters(
        select(AuditLog),
        start_date=start_date,
        end_date=end_date,
        q=q,
        role=role,
        action=action,
    )
    logs = session.exec(query.order_by(AuditLog.id.desc())).all()
    rows = [
        {
            "id": l.id, "username": l.username, "role": l.role,
            "action": l.action, "ip_address": l.ip_address or "",
            "details": l.details, "created_at": l.created_at,
        }
        for l in logs
    ]
    filter_desc = []
    if start_date:
        filter_desc.append(f"start={start_date}")
    if end_date:
        filter_desc.append(f"end={end_date}")
    if q:
        filter_desc.append(f"q={q}")
    if role:
        filter_desc.append(f"role={role}")
    if action:
        filter_desc.append(f"action={action}")
    suffix = f", filtros: {', '.join(filter_desc)}" if filter_desc else ""
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_AUDIT_LOGS",
        details=audit_detail(
            'Exportó el registro de auditoría ({upper}, lang={lang_n}, {rows_len} filas){suffix}',
            upper=fmt.upper(),
            lang_n=lang_n,
            rows_len=len(rows),
            suffix=suffix,
        ),
        ip_address=request_client_ip(request),
    )
    session.commit()
    labels = summary_labels("audit_logs", lang_n)
    summary = [(labels["rows"], "0", len(rows))]
    return build_export("audit_logs", lang_n, fmt, rows, summary, company_name=_company_name(session))

@router.get(
    "/api/export/parts",
    dependencies=[
        Depends(RequirePermission("parts:view")),
        Depends(RequirePermission("data:cost_view")),
    ],
)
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
            "code": p.code, "internal_code": p.internal_code,
            "name": p.name, "brand": p.brand, "category": p.category,
            "stock": p.stock, "price": p.price, "cost_price": p.cost_price,
            "mayorista_price": p.mayorista_price, "mayor2_price": p.mayor2_price,
            "mayor3_price": p.mayor3_price,
            "tax_rate": p.tax_rate, "base_unit": p.base_unit,
            "packaging_unit": p.packaging_unit, "packaging_qty": p.packaging_qty,
            "bin_location": p.bin_location, "cross_references": p.cross_references,
            "min_stock": p.min_stock, "max_stock": p.max_stock,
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
        details=audit_detail(
            'Exportó {rows_len} productos ({upper}, lang={lang_n}, archived={include_archived})',
            rows_len=len(rows),
            upper=fmt.upper(),
            lang_n=lang_n,
            include_archived=include_archived,
        ),
    )
    session.commit()
    labels = summary_labels("parts", lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["units"], "0", sum(float(p.stock or 0) for p in parts)),
        (labels["cost"], "#,##0.00", round(sum(float(p.stock or 0) * float(p.cost_price or 0) for p in parts), 2)),
        (labels["retail"], "#,##0.00", round(sum(float(p.stock or 0) * float(p.price or 0) for p in parts), 2)),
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
    """低库存清单：有库存且 <= max(min_stock, 5)；售罄单独归类，与移动端库存页口径一致。

    成本字段只在具备 data:cost_view 时出现；仓管可导出不含成本的收货/订货清单。
    """
    safe_stock = case((Product.min_stock > 5, Product.min_stock), else_=5)
    stmt = select(Product).where(
        Product.is_active == True,  # noqa: E712
        Product.stock > 0,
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
        reorder_point = max(float(p.min_stock or 0), 5.0)
        stock = float(p.stock or 0)
        target_stock = max(reorder_point * 2, stock + 20)
        suggested_qty = max(target_stock - stock, 0)
        cost_price = float(p.cost_price or 0)
        row = {
            "code": p.code,
            "name": p.name,
            "brand": p.brand,
            "category": p.category,
            "stock": stock,
            "min_stock": reorder_point,
            "suggested_qty": suggested_qty,
            "bin_location": p.bin_location,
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
            audit_detail(
                'Exportó {rows_len} productos bajo stock ({upper}, lang={lang_n}, cost={show_cost})',
                rows_len=len(rows),
                upper=fmt.upper(),
                lang_n=lang_n,
                show_cost=show_cost,
            )
        ),
    )
    session.commit()
    labels = summary_labels(entity, lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["units"], "0", sum(float(p.stock or 0) for p in parts)),
        (labels["suggested"], "0", sum(float(r["suggested_qty"] or 0) for r in rows)),
    ]
    if show_cost:
        summary.append(
            (labels["cost"], "#,##0.00", round(sum(float(r.get("estimated_cost") or 0) for r in rows), 2))
        )
    return build_export(entity, lang_n, fmt, rows, summary, company_name=_company_name(session))


def _client_export_row(c: Client) -> dict:
    tax_agent_type = effective_tax_agent_type(c)
    return {
        "client_code": c.client_code, "name": c.name, "store_name": c.store_name,
        "phone": c.phone, "address": c.address, "rif_or_cedula": c.rif_or_cedula,
        "client_type": c.client_type, "discount_percent": c.discount_percent,
        "debt": c.debt, "credit_limit": c.credit_limit,
        "is_special_taxpayer": tax_agent_type != "NONE",
        "tax_agent_type": tax_agent_type,
        "spe_valid_until": c.spe_valid_until if tax_agent_type == "SPE" else None,
        "notes": c.notes,
    }


@router.get("/api/export/clients", dependencies=[Depends(RequirePermission("clients:pii"))])
def export_clients_csv(
    lang: str = Query("es"),
    format: str = Query("csv"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    clients = session.exec(select(Client)).all()
    rows = [_client_export_row(c) for c in clients]
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="EXPORT_CLIENTS",
        details=audit_detail(
            'Exportó {rows_len} clientes ({upper}, lang={lang_n})',
            rows_len=len(rows),
            upper=fmt.upper(),
            lang_n=lang_n,
        ),
    )
    session.commit()
    labels = summary_labels("clients", lang_n)
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["debt"], "#,##0.00", round(sum((c.debt or 0) for c in clients), 2)),
    ]
    return build_export("clients", lang_n, fmt, rows, summary, company_name=_company_name(session))


def _movement_export_amount(entry: dict) -> float:
    """与页面一致：作废回款保留原实收金额（负数），其余取对余额的净影响。"""
    if entry.get("type") == "CLIENT_REPAYMENT" and entry.get("voided"):
        return -round(
            float(entry.get("amount_usd") or 0)
            - float(entry.get("change_usd") or 0),
            2,
        )
    return round(float(entry.get("balance_change_usd") or 0), 2)


def _movement_export_received(entry: dict) -> str:
    if entry.get("type") != "CLIENT_REPAYMENT":
        return ""
    currency = str(entry.get("original_currency") or "").upper()
    amount = float(entry.get("original_amount") or 0)
    if not currency or not amount:
        return ""
    unit = "Bs" if currency in {"BS", "VES"} else "USD"
    return f"{unit} {amount:,.2f}"


def _movement_export_void_detail(entry: dict) -> str:
    if not entry.get("voided"):
        return ""
    bits = []
    if entry.get("voided_by"):
        bits.append(str(entry["voided_by"]))
    if entry.get("voided_at"):
        try:
            dt = datetime.fromisoformat(str(entry["voided_at"]))
            if dt.tzinfo is not None:
                dt = dt.astimezone(_VENEZUELA_TZ)
            bits.append(dt.strftime("%Y-%m-%d %H:%M"))
        except ValueError:
            bits.append(str(entry["voided_at"]))
    if entry.get("void_reason"):
        bits.append(str(entry["void_reason"]))
    return " · ".join(bits)


def _client_movement_export_row(entry: dict) -> dict:
    allocations = entry.get("allocations") or []
    applied = "; ".join(
        f"{a.get('order_no', '')}: {float(a.get('amount_usd') or 0):,.2f}"
        for a in allocations
    )
    rate = entry.get("bcv_rate")
    change = float(entry.get("change_usd") or 0)
    return {
        "date": entry.get("date") or "",
        "client_name": entry.get("client_name") or "",
        "type": entry.get("type") or "",
        "status": "VOIDED" if entry.get("voided") else "ACTIVE",
        "reference": entry.get("reference") or "",
        "amount_usd": _movement_export_amount(entry),
        "bcv_rate": round(float(rate), 4) if rate else "",
        "method": entry.get("method") or "",
        "operator": entry.get("operator") or "",
        "received": _movement_export_received(entry),
        "change_usd": round(change, 2) if change > 0 else "",
        "applied_invoices": applied,
        "void_detail": _movement_export_void_detail(entry),
        "notes": entry.get("notes") or "",
    }


@router.get("/api/export/client-movements")
def export_client_movements(
    q: str = "",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    method: Optional[str] = None,
    operator: Optional[str] = None,
    movement_type: Optional[str] = Query(None, alias="type"),
    lang: str = Query("es"),
    format: str = Query("xlsx"),
    actor: Actor = Depends(
        RequireAnyPermission("sales:history_all", "financial:view", "clients:manage")
    ),
    session: Session = Depends(get_session),
):
    """按当前筛选导出全部客户收款流水，支持三语与 Excel / CSV / PDF。"""
    data = collect_client_movements(
        session,
        q=q,
        date_from=date_from,
        date_to=date_to,
        method=method,
        operator=operator,
        movement_type=movement_type,
    )
    rows = [_client_movement_export_row(item) for item in data["items"]]
    lang_n = normalize_lang(lang)
    fmt = str(format).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "xlsx"

    filter_bits = []
    if (q or "").strip():
        filter_bits.append(f"q={(q or '').strip()}")
    if date_from:
        filter_bits.append(f"from={date_from}")
    if date_to:
        filter_bits.append(f"to={date_to}")
    if method:
        filter_bits.append(f"method={method}")
    if operator:
        filter_bits.append(f"operator={operator}")
    if movement_type:
        filter_bits.append(f"type={movement_type}")
    filter_note = f" [{', '.join(filter_bits)}]" if filter_bits else ""

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="EXPORT_CLIENT_MOVEMENTS",
        details=audit_detail(
            'Exportó {rows_len} movimientos de cuentas por cobrar ({upper}, lang={lang_n}){filter_note}',
            rows_len=len(rows),
            upper=fmt.upper(),
            lang_n=lang_n,
            filter_note=filter_note,
        ),
    )
    session.commit()

    labels = summary_labels("client_movements", lang_n)
    totals = data["totals"]
    summary = [
        (labels["rows"], "0", len(rows)),
        (labels["charges"], "#,##0.00", round(float(totals.get("charges_usd") or 0), 2)),
        (labels["payments"], "#,##0.00", round(float(totals.get("payments_usd") or 0), 2)),
        (labels["refunds"], "#,##0.00", round(float(totals.get("refunds_usd") or 0), 2)),
    ]
    return build_export(
        "client_movements",
        lang_n,
        fmt,
        rows,
        summary,
        company_name=_company_name(session),
    )


@router.post("/api/import/parts", dependencies=[Depends(RequirePermission("parts:import"))])
def import_parts_csv(
    file: UploadFile = File(...),
    update_stock: bool = Query(False, description="按差额同步库存并生成流水；默认只更新主数据"),
    dry_run: bool = Query(False, description="仅预览，不写库"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """商品导入。

    默认（update_stock=false）：只更新主数据，库存列被忽略，绝不静默覆盖库存。
    update_stock=true：按“目标库存 - 当前库存”的差额写 IN/OUT 流水，再改库存。
    新建商品允许带初始库存，并写一条 IN / Carga inicial (importación)。
    """
    contents = file.file.read(_MAX_IMPORT_PARTS_BYTES + 1)
    if len(contents) > _MAX_IMPORT_PARTS_BYTES:
        raise HTTPException(status_code=413, detail="El archivo supera el límite de 10 MB")
    rows = parse_parts_file(contents, file.filename or "")

    if not rows:
        raise HTTPException(status_code=400, detail=t("EXPORT_NO_ROWS"))
    from app.services.store_context import resolve_request_warehouse
    _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)

    def safe_float(val):
        return float(str(val).replace(",", ".").replace(" ", ""))

    def safe_int(val):
        return int(float(str(val).replace(",", ".").replace(" ", "")))

    def safe_qty(val):
        return qty(str(val).replace(",", ".").replace(" ", ""))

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
        if not math.isfinite(value):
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
    max_errors = 20

    def add_error(message: str) -> None:
        if len(errors) < max_errors:
            errors.append(message)

    for idx, row in enumerate(rows, start=2):
        code = normalize_product_code(_pick(row, *PART_CODE_HEADERS))
        name = str(_pick(row, *PART_NAME_HEADERS)).strip()
        if not code or not name:
            skipped_count += 1
            add_error(f"Fila {idx}: falta Código o Nombre")
            continue

        brand = normalize_brand(_pick(row, "Marca", "品牌", "brand", default="GENERAL"))
        row_key = (_norm_key(code), _norm_key(brand))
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
        stock_val, err = _number(row, ("Stock", "库存", "stock"), qty(0), safe_qty, "Stock", minimum=qty(0))
        if err:
            row_errors.append(err)

        category = str(_pick(row, "Categoría", "分类", "category", default="General")).strip() or "General"
        bin_loc = str(_pick(row, "Ubicación", "货位", "bin_location", default="")).strip()
        cross_refs = str(_pick(row, "Referencia cruzada", "Ref. Cruzada", "交叉参考", "cross_references", default="")).strip()

        allow_cost = can_view_cost(actor)
        price_raw = _pick(row, "Precio Venta (USD)", "零售价 (USD)", "price", default=None)
        price, err = _number(row, ("Precio Venta (USD)", "零售价 (USD)", "price"), 0.0, safe_float, "Precio Venta", minimum=0)
        if err:
            row_errors.append(err)
        elif price_raw is not None and price <= 0:
            row_errors.append(f"Precio Venta debe ser mayor a 0: {price_raw}")
        if allow_cost:
            cost_price, err = _number(row, ("Costo (USD)", "Precio Compra (USD)", "Costo", "成本价 (USD)", "cost_price"), 0.0, safe_float, "Costo", minimum=0)
            if err:
                row_errors.append(err)
        else:
            cost_price = 0.0
        mayorista_price, err = _number(row, ("Precio Mayor 1 (USD)", "Precio Mayorista (USD)", "批发价 (USD)", "mayorista_price"), 0.0, safe_float, "Precio Mayor 1", minimum=0)
        if err:
            row_errors.append(err)
        mayor2_price, err = _number(row, ("Precio Mayor 2 (USD)", "Precio Especial (USD)", "特价 (USD)", "mayor2_price"), 0.0, safe_float, "Precio Mayor 2", minimum=0)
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

        data = {
            "name": name,
            "category": category,
            "price": price,
            "cost_price": cost_price,
            "mayorista_price": mayorista_price,
            "mayor2_price": mayor2_price,
            "mayor3_price": mayor3_price,
            "tax_rate": tax_rate,
            "base_unit": str(_pick(row, "Unidad Base", "Unidad de venta", "销售单位", "base_unit", default="Unidad")).strip() or "Unidad",
            "packaging_unit": str(_pick(row, "Unidad de Empaque", "Empaque", "包装", "packaging_unit", default="Unidad")).strip() or "Unidad",
            "packaging_qty": packaging_qty,
            "bin_location": bin_loc,
            "cross_references": cross_refs,
            "min_stock": min_stock,
            "max_stock": max_stock,
            "is_active": True if active_val is None else active_val,
        }

        stmt = select(Product).where(
            func.upper(func.trim(Product.code)) == code,
            func.upper(func.trim(Product.brand)) == brand,
        )
        # update_stock 是绝对目标库存写操作：必须先锁行再读，
        # 否则营业中的并发销售会被导入的陈旧快照静默冲掉（审计批次2 G2）。
        if update_stock and stock_provided:
            stmt = stmt.with_for_update()
        existing = session.exec(stmt).first()

        if existing:
            # 名称与分类必填；编码/品牌统一大写，其余空字段保持原值，避免导入“清空”主数据
            existing.code = code
            existing.brand = brand
            existing.name = name
            existing.category = category
            provided = {
                "price": ("Precio Venta (USD)", "零售价 (USD)", "price"),
                "cost_price": ("Costo (USD)", "Precio Compra (USD)", "Costo", "成本价 (USD)", "cost_price"),
                "mayorista_price": ("Precio Mayor 1 (USD)", "Precio Mayorista (USD)", "批发价 (USD)", "mayorista_price"),
                "mayor2_price": ("Precio Mayor 2 (USD)", "Precio Especial (USD)", "特价 (USD)", "mayor2_price"),
                "mayor3_price": ("Precio Mayor 3 (USD)", "Mayor 3", "mayor3_price"),
                "tax_rate": ("IVA (%)", "IVA", "税率", "tax_rate"),
                "base_unit": ("Unidad Base", "Unidad de venta", "销售单位", "base_unit"),
                "packaging_unit": ("Unidad de Empaque", "Empaque", "包装", "packaging_unit"),
                "packaging_qty": ("Unidades por empaque", "每包装数量", "packaging_qty"),
                "bin_location": ("Ubicación", "货位", "bin_location"),
                "cross_references": ("Referencia cruzada", "Ref. Cruzada", "交叉参考", "cross_references"),
                "min_stock": ("Punto de reposición", "补货线", "min_stock"),
                "max_stock": ("Stock máximo", "最大库存", "max_stock"),
            }
            for key, names in provided.items():
                if key == "cost_price" and not allow_cost:
                    continue
                if _pick(row, *names, default=None) is not None:
                    setattr(existing, key, data[key])
            if active_val is not None:
                # 审计批次4.12 #6：与编辑页同口径——库存未归零的商品不允许归档，
                # 否则库存价值合计/低库存统计静默缩水，台账与实物脱节。
                if existing.is_active and not active_val and (existing.stock or 0) > 0:
                    add_error(
                        f"Fila {idx}: No se puede desactivar {code}/{brand} "
                        "con stock pendiente (stock>0)."
                    )
                else:
                    if existing.is_active and not active_val:
                        deactivate_count += 1
                    existing.is_active = active_val
            _bal = get_or_create_balance(session, existing, warehouse_id)
            current_stock = qty(_bal.qty or 0)
            target_stock = qty(stock_val) if (update_stock and stock_provided) else current_stock
            delta = target_stock - current_stock
            if update_stock and stock_provided and delta > 0 and not existing.is_active:
                add_error(
                    f"Fila {idx}: {code}/{brand} está archivado; "
                    "no se aumenta el stock. Restaure el producto primero."
                )
                target_stock = current_stock
                delta = 0
            if update_stock and stock_provided and delta != 0:
                apply_balance_delta(
                    session,
                    existing,
                    new_qty=target_stock,
                    warehouse_id=warehouse_id,
                    check_available=False,
                )
                tx_type = "IN" if delta > 0 else "OUT"
                session.add(InventoryTransaction(
                    part_id=existing.id,
                    part_code=existing.code,
                    part_name=existing.name,
                    type=tx_type,
                    quantity=abs(delta),
                    balance_after=target_stock,
                    unit_price=existing.cost_price or 0,
                    total_amount=round(float(abs(delta)) * float(existing.cost_price or 0), 2),
                    customer_or_supplier="Importación",
                    operator=actor.username,
                    warehouse_id=warehouse_id,
                    reason="Ajuste por importación",
                ))
                stock_adjusted_count += 1
            session.add(existing)
            updated_count += 1
            preview.append({"code": code, "brand": brand, "action": "update",
                            "current_stock": current_stock, "target_stock": target_stock,
                            "stock_delta": delta if (update_stock and stock_provided) else 0})
        else:
            product = Product(
                code=code,
                brand=brand,
                internal_code=allocate_internal_code(session),
                stock=stock_val,
                **data,
            )
            session.add(product)
            if stock_val > 0:
                try:
                    session.flush()  # 拿到 part_id
                except IntegrityError:
                    session.rollback()
                    raise HTTPException(
                        status_code=409, detail=t("EXPORT_DUPLICATE_PAIR")
                    )
                create_initial_balance(
                    session,
                    product,
                    qty(stock_val),
                    avg_cost=product.cost_price or 0,
                    warehouse_id=warehouse_id,
                )
                session.add(InventoryTransaction(
                    part_id=product.id,
                    part_code=code,
                    part_name=name,
                    type="IN",
                    quantity=stock_val,
                    balance_after=stock_val,
                    unit_price=product.cost_price or 0,
                    total_amount=round(float(stock_val) * float(product.cost_price or 0), 2),
                    customer_or_supplier="Importación",
                    operator=actor.username,
                    warehouse_id=warehouse_id,
                    reason="Carga inicial (importación)",
                ))
                stock_adjusted_count += 1
            created_count += 1
            preview.append({"code": code, "brand": brand, "action": "create",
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
        details=(audit_detail(
            'Importó {created_count} nuevos, {updated_count} actualizados, {stock_adjusted_count} ajustes de stock (update_stock={update_stock})',
            created_count=created_count,
            updated_count=updated_count,
            stock_adjusted_count=stock_adjusted_count,
            update_stock=update_stock,
        )),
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
def download_database_backup(
    request: Request = None,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """按当前数据库方言生成最新备份并返回文件（PG 走 pg_dump）。"""
    import glob as _glob
    import os as _os
    from app.services.backup import BACKUP_DIR as _BKDIR, perform_backup

    if not perform_backup():
        raise HTTPException(status_code=500, detail=t("BACKUP_PGDUMP_FAILED"))
    files = sorted(
        _glob.glob(_os.path.join(_BKDIR, "backup_*.zip"))
        + _glob.glob(_os.path.join(_BKDIR, "backup_*.zip.enc")),
        key=_os.path.getmtime, reverse=True,
    )
    if not files:
        raise HTTPException(status_code=500, detail=t("BACKUP_FILE_NOT_CREATED"))
    latest = files[0]
    filename = _os.path.basename(latest)
    if isinstance(actor, Actor) and isinstance(session, Session):
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="DOWNLOAD_BACKUP",
            details=audit_detail('Descargó respaldo de base de datos ({filename})', filename=filename),
            ip_address=request_client_ip(request) if request is not None else None,
        )
        session.commit()
    is_zip = latest.lower().endswith((".zip", ".enc"))
    return FileResponse(
        latest,
        media_type="application/octet-stream" if latest.lower().endswith(".enc") else ("application/zip" if is_zip else "application/octet-stream"),
        filename=filename,
    )


@router.get("/api/export/template/parts", dependencies=[Depends(get_current_actor)])
def export_parts_template():
    """下载商品导入的 Excel 模板（西语表头，带下拉框）。"""
    wb = Workbook()
    ws = wb.active
    ws.title = "Plantilla de Importación"

    # 前 8 列顺序保持兼容旧模板，新字段统一追加在末尾
    headers = [
        "Código", "Nombre", "Marca", "Categoría", "Stock",
        "Precio Venta (USD)", "Costo (USD)", "Ubicación", "Referencia cruzada",
        "IVA (%)", "Unidad Base", "Unidad de Empaque",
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
    column_widths = [20, 30, 15, 15, 10, 16, 14, 15, 25, 10, 14, 16, 14, 16, 12, 18, 18, 18, 10]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width

    # 示例数据（通用零售示例，不绑定特定行业）
    ws.append([
        "SKU-001", "Producto de ejemplo", "GENERAL", "General", 10,
        15.50, 10.00, "A-1-2", "ALT-001",
        16, "Unidad", "Caja", 12, 5, 50,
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

@router.get("/api/export/integrity-check")
def export_integrity_check(
    request: Request,
    category: str = Query("all"),
    lang: str = Query("es"),
    actor: Actor = Depends(RequirePermission("financial:view")),
    session: Session = Depends(get_session),
):
    """导出账实核对全部异常：category=all 合并导出（带分类列）或按分类导出。"""
    from app.services.integrity_check import (
        INTEGRITY_EXPORT_CATEGORIES,
        build_integrity_csv_data,
    )

    cat = (category or "all").strip()
    if cat not in INTEGRITY_EXPORT_CATEGORIES:
        raise HTTPException(status_code=400, detail="Categoría de verificación no válida")
    lang_n = normalize_lang(lang)
    headers, rows = build_integrity_csv_data(session, category=cat, lang=lang_n)

    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_sanitize_csv_cell(cell) for cell in row])

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="EXPORT_INTEGRITY_CHECK",
        details=(
            audit_detail(
                'Exportó verificación de integridad (CSV, categoría={cat}, lang={lang_n}, {rows_len} filas)',
                cat=cat,
                lang_n=lang_n,
                rows_len=len(rows),
            )
        ),
        ip_address=request_client_ip(request),
    )
    session.commit()
    filename = (
        f"TOS_IntegrityCheck_{'ALL' if cat == 'all' else cat}_"
        f"{datetime.now(_VENEZUELA_TZ).date().isoformat()}_{lang_n.upper()}.csv"
    )
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
