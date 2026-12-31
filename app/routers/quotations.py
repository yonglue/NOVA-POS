"""报价单：列表 / 删除 / 生成（含开单出库 + PDF）/ 下载最新 PDF。"""

from zoneinfo import ZoneInfo

import base64
import json
import fitz
import os
import tempfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from app.utils.formatting import format_money_ve
from app.i18n import normalize_lang as normalize_api_lang, t
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlmodel import Session, select

from app.config import PUBLIC_BASE_URL, UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, get_current_actor, RequirePermission, has_permission
from app.models import (
    Product, Client, InventoryTransaction, QuotationRecord, SystemSettings, Order,
)
from app.schemas import CreateQuotationRequest, MarkQuotationConvertedPayload
from app.services.audit import audit_detail, log_action
from app.services.config_service import read_system_settings
import app.services.fx as fx
from app.services.numbering import make_quotation_no
from app.services.quotation_pdf import build_quotation_pdf, normalize_lang
from app.services.print_templates import template_layout
from app.services.doc_pdf import build_order_pdf
from app.services.control_interno_pdf import build_control_interno_pdf
from app.services.pos_checkout import normalize_discount_percent

router = APIRouter(tags=["报价单"])


def _can_view_all_orders(actor: Actor) -> bool:
    return has_permission(actor, "sales:history_all")


def _can_view_all_quotations(actor: Actor) -> bool:
    return has_permission(actor, "quotations:export") or has_permission(
        actor, "sales:history_all"
    )


def _assert_order_access(order: Order, actor: Actor) -> None:
    if _can_view_all_orders(actor):
        return
    if order.operator != actor.username:
        raise HTTPException(status_code=403, detail="No autorizado para este pedido")


def _assert_quotation_access(record: QuotationRecord, actor: Actor) -> None:
    if _can_view_all_quotations(actor):
        return
    if record.operator != actor.username:
        raise HTTPException(status_code=403, detail="No autorizado para esta cotización")


def _assert_safe_document_no(value: str) -> None:
    """单据号拼接文件名前拒绝路径分隔符、穿越片段与控制字符。"""
    if (
        not value
        or any(bad in value for bad in ("/", "\\", "..", ":"))
        or any(ord(ch) < 0x20 for ch in value)
    ):
        raise HTTPException(status_code=400, detail=t("QUOTE_INVALID_NO"))


def _safe_upload_path(filename: str) -> str:
    root = os.path.realpath(UPLOAD_DIR)
    candidate = os.path.realpath(os.path.join(root, filename))
    if os.path.dirname(candidate) != root:
        raise HTTPException(status_code=400, detail=t("QUOTE_INVALID_NO"))
    return candidate


class _PdfItemAdapter:
    """把 OrderItem / quotation JSON 适配成 build_quotation_pdf 需要的 item。"""

    def __init__(
        self,
        code,
        name,
        quantity,
        price,
        subtotal=None,
        *,
        unit_code=None,
        base_quantity=None,
        unit_label=None,
        base_unit_label=None,
        is_packaging=False,
        tax_rate=None,
    ):
        self.code = code or ""
        self.name = name or ""
        self.quantity = quantity
        self.price = price
        self.subtotal = (
            subtotal
            if subtotal is not None
            else float(price or 0) * float(quantity or 0)
        )
        self.brand = ""
        # A4 明细的 Cant. 只显示实际销售数量和销售单位，如「1 Caja」。
        self.unit_code = unit_code
        self.base_quantity = base_quantity
        self.unit_label = unit_label
        self.base_unit_label = base_unit_label
        self.is_packaging = bool(is_packaging)
        self.tax_rate = tax_rate


def _resolve_unit_labels(session: Session, part, unit_code):
    """返回 (销售单位名, 主单位名, 是否按箱卖, 每箱含主单位数)。

    优先读 FMCG 单位表（支持自定义名称），老数据回退 Product.packaging_*。
    """
    base_label = (getattr(part, "base_unit", "") or "Unidad").strip() or "Unidad"
    pack_label = (getattr(part, "packaging_unit", "") or "Unidad").strip() or "Unidad"
    try:
        pack_qty = Decimal(str(getattr(part, "packaging_qty", 1) or 1))
    except Exception:
        pack_qty = Decimal("1")
    code = (unit_code or "").strip()
    if not code or part is None:
        return base_label, base_label, False, Decimal("1")

    try:
        from app.plugins.fmcg.services import unit as unit_service

        if unit_service.has_any_units(session, part.id):
            unit = unit_service.get_unit_by_code(session, part.id, code)
            if unit is not None:
                name = (unit.name or "").strip()
                if unit.is_base:
                    base_label = name or base_label
                    return base_label, base_label, False, Decimal("1")
                return (
                    name or pack_label,
                    base_label,
                    True,
                    Decimal(str(unit.qty_per_base or 1)),
                )
    except Exception:
        pass

    folded = code.casefold()
    is_packaging = folded in {"box", "packaging"} or (
        folded == pack_label.casefold() and folded != base_label.casefold()
    )
    if is_packaging and pack_qty > 1:
        return pack_label, base_label, True, pack_qty
    return base_label, base_label, False, Decimal("1")


def _quotation_pdf_items(session: Session, items_data) -> list[_PdfItemAdapter]:
    """报价单 JSON 行 → PDF 行，补齐单位名（和订单共用一套规则）。"""
    codes = {str(d.get("code") or "") for d in items_data if d.get("code")}
    parts_by_code = {}
    if codes:
        for part in session.exec(select(Product).where(Product.code.in_(codes))).all():
            parts_by_code.setdefault(part.code, part)
    items = []
    for d in items_data:
        part = parts_by_code.get(str(d.get("code") or ""))
        unit_label, base_label, is_pkg, per_pack = _resolve_unit_labels(
            session, part, d.get("unit_code")
        )
        qty = Decimal(str(d.get("quantity") or 0))
        base_qty = d.get("base_quantity") or 0
        if not base_qty:
            base_qty = qty * per_pack if is_pkg else qty
        items.append(
            _PdfItemAdapter(
                d.get("code", ""),
                d.get("name", ""),
                d.get("quantity", 1),
                d.get("price", 0.0),
                unit_code=d.get("unit_code"),
                base_quantity=base_qty,
                unit_label=unit_label,
                base_unit_label=base_label,
                is_packaging=is_pkg,
            )
        )
    return items


def _order_store(session: Session, order: Order):
    store_id = getattr(order, "store_id", None)
    if not store_id:
        return None
    from app.models import Store

    return session.get(Store, store_id)


def _order_pdf_items(session: Session, order: Order) -> list[_PdfItemAdapter]:
    """订单行 → PDF 行，补齐单位名与折算后的主单位数量。"""
    part_ids = {i.part_id for i in order.items if i.part_id}
    parts = {}
    if part_ids:
        parts = {
            p.id: p
            for p in session.exec(select(Product).where(Product.id.in_(part_ids))).all()
        }
    items = []
    for row in order.items:
        part = parts.get(row.part_id)
        unit_label, base_label, is_pkg, per_pack = _resolve_unit_labels(
            session, part, row.unit_code
        )
        qty = Decimal(str(row.quantity or 0))
        base_qty = row.base_quantity or Decimal("0")
        if base_qty <= 0:
            base_qty = qty * per_pack if is_pkg else qty
        items.append(
            _PdfItemAdapter(
                row.code,
                row.name,
                row.quantity,
                row.price_usd,
                row.subtotal_usd,
                unit_code=row.unit_code,
                base_quantity=base_qty,
                unit_label=unit_label,
                base_unit_label=base_label,
                is_packaging=is_pkg,
                tax_rate=row.tax_rate,
            )
        )
    return items


def _print_paper(value: Optional[str]) -> str:
    """A4 PDF 的纸张选择：a4（默认）/ a5 / letter。"""
    paper = (value or "a4").strip().lower()
    if paper not in ("a4", "a5", "letter"):
        raise HTTPException(status_code=400, detail="Invalid paper")
    return paper


@router.get("/api/quotations")
def get_quotations(
    start_date: Optional[str] = Query(None, description="起始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD（含当天）"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("quotations:export"))
):
    """历史报价单列表（后台报价页与管理员的 POS 历史共用同一接口）。"""
    query = select(QuotationRecord).order_by(QuotationRecord.id.desc())
    if start_date:
        try:
            sd = datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        query = query.where(QuotationRecord.timestamp >= sd)
    if end_date:
        try:
            ed = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        query = query.where(QuotationRecord.timestamp < ed)
    records = session.exec(query.limit(500)).all()
    result = []
    for record in records:
        data = record.model_dump()
        # 统一字段：老数据没有 operator / created_at 时给前端稳定的结构
        data["operator"] = record.operator or "Admin"
        data["created_at"] = (
            record.timestamp.isoformat() if record.timestamp else None
        )
        data["status"] = (
            "CONVERTED" if record.converted_order_id else "QUOTED"
        )
        result.append(data)
    return result


@router.delete("/api/quotations/{quotation_id}")
def delete_quotation(
    quotation_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("quotations:export"))
):
    record = session.get(QuotationRecord, quotation_id)
    if not record:
        raise HTTPException(status_code=404, detail=t("QUOTE_NOT_FOUND"))
    if record.converted_order_id:
        raise HTTPException(
            status_code=409,
            detail="No se puede eliminar una cotización ya convertida en pedido.",
        )
    details = audit_detail(
        "Quotation deleted (ID:{quotation_id}): {quotation_no} - {client_name}",
        quotation_id=quotation_id,
        quotation_no=record.quotation_no,
        client_name=record.client_name,
    )
    session.delete(record)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="DELETE_QUOTATION",
        details=details,
    )
    session.commit()
    return {"status": "success"}


@router.post("/api/quotations/generate")
def generate_and_save_quotation(
    request: Request,
    payload: CreateQuotationRequest,
    paper: Optional[str] = Query(None, description="Papel: a4 / a5 / letter"),
    actor: Actor = Depends(RequirePermission("pos:access")),
    session: Session = Depends(get_session),
):
    paper = _print_paper(paper)
    rate_snapshot = fx.get_effective_rate(session=session)
    if rate_snapshot.rate <= 0 or getattr(rate_snapshot, "stale", False):
        raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))
    bcv_rate = rate_snapshot.rate
    
    # 🌟 核心修复：把数量校验提到最前面，防止负数污染后续的金额计算
    for item in payload.items:
        if item.quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail=t("QUOTE_QTY_POSITIVE", code=item.code),
            )

    client_name = payload.client_name.strip() if payload.client_name else "Cliente General"
    client_obj = None
    if payload.client_id:
        client_obj = session.get(Client, payload.client_id)
    if client_obj is None:
        client_obj = session.exec(select(Client).where(Client.name == client_name)).first()

    if (
        not client_obj
        and client_name != "Cliente General"
        and has_permission(actor, "clients:manage")
    ):
        # 报价阶段不替无客户管理权限的账号静默建正式客户；有权限的账号保留原
        # 自动建档行为，避免未成交报价污染客户档案/绕过 clients:manage。
        client_obj = Client(name=client_name, client_type="Normal", debt=0.0)
        session.add(client_obj)
        session.flush()

    # 报价同样按客户档案折扣收口；报价快照保留折扣前/后两套金额。
    discount_percent = normalize_discount_percent(
        getattr(client_obj, "discount_percent", 0) if client_obj else 0
    )
    total_usd_dec = Decimal("0.00")
    gross_total_dec = Decimal("0.00")
    discount_total_dec = Decimal("0.00")
    items_snapshot = []
    pdf_items = []
    for item in payload.items:
        list_price = Decimal(str(item.price))
        gross_line = (list_price * item.quantity).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        discount_amount = (gross_line * discount_percent / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        net_line = gross_line - discount_amount
        net_unit = (net_line / item.quantity).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        total_usd_dec += net_line
        gross_total_dec += gross_line
        discount_total_dec += discount_amount
        snapshot = item.model_dump()
        snapshot.update({
            "list_price": float(list_price),
            "price": float(net_unit),
            "gross_subtotal": float(gross_line),
            "discount_percent": float(discount_percent),
            "discount_amount": float(discount_amount),
            "subtotal": float(net_line),
        })
        items_snapshot.append(snapshot)

    # 首次生成与后补下载走同一套解析，避免首打 PDF 丢掉销售单位（如「1 Caja」）。
    pdf_items = _quotation_pdf_items(session, items_snapshot)

    total_usd = float(total_usd_dec)
    total_bs = float(
        (total_usd_dec * Decimal(str(bcv_rate))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    )
    quotation_no = make_quotation_no(session)

    lang = normalize_lang(getattr(payload, "lang", "es"))

    record = QuotationRecord(
        quotation_no=quotation_no,
        client_id=client_obj.id if client_obj else None,
        client_name=client_name,
        operator=actor.username,
        total_usd=total_usd,
        total_bs=total_bs,
        bcv_rate=float(bcv_rate),
        gross_total_usd=float(gross_total_dec),
        discount_amount_usd=float(discount_total_dec),
        client_discount_percent=float(discount_percent),
        lang=lang,
        items_json=json.dumps(items_snapshot, ensure_ascii=False, default=float),
    )
    session.add(record)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_QUOTATION",
        details=audit_detail(
            'Quotation created: {quotation_no} - {client_name} - USD {total_usd}',
            quotation_no=quotation_no,
            client_name=client_name,
            total_usd=format_money_ve(total_usd),
        ),
    )
    session.commit()

    # 公司抬头取最新系统设置（同一 session，保证与设置页保存的数据一致）。
    # 只读：并发报价时绝不能在这里插入 system_settings 行。
    settings = read_system_settings(session) or SystemSettings()
    can_view_pii = has_permission(actor, "clients:pii")

    # 使用临时文件并立即清理：既兼容单测 monkeypatch build_quotation_pdf，
    # 又避免把含完整客户 PII 的固定文件留在磁盘或并发覆盖。
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    fd, pdf_path = tempfile.mkstemp(
        prefix="quotation_gen_", suffix=".pdf", dir=UPLOAD_DIR
    )
    os.close(fd)
    try:
        build_quotation_pdf(
            layout=template_layout(session, "quotation", paper),
            paper=paper,
            pdf_path=pdf_path,
            quotation_no=quotation_no,
            client_name=client_name,
            client_obj=client_obj,
            items=pdf_items,
            total_usd=total_usd,
            total_bs=total_bs,
            lang=lang,
            gross_total_usd=float(gross_total_dec),
            discount_amount_usd=float(discount_total_dec),
            client_discount_percent=float(discount_percent),
            settings=settings,
            vendor_name=actor.username,
            include_client_pii=can_view_pii,
        )
    finally:
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)

    base_url = PUBLIC_BASE_URL.rstrip("/") if PUBLIC_BASE_URL else str(request.base_url).rstrip("/")
    return {
        "status": "success",
        "quotation_id": record.id,
        "quotation_no": quotation_no,
        "pdf_url": f"{base_url}/api/quotations/download/{record.id}?source=quotation",
    }


@router.get("/api/quotation/pdf/download")
def download_existing_pdf(
    request: Request,
    quotation_no: Optional[str] = None, 
    order_no: Optional[str] = None,
    lang: Optional[str] = None, 
    paper: Optional[str] = Query(None, description="Papel: a4 / a5 / letter"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """PDF 下载路由：直接响应并生成 PDF。"""
    paper = _print_paper(paper)
    
    target_no = quotation_no or order_no
    
    if target_no:
        _assert_safe_document_no(target_no)

    if target_no:
        record = session.exec(select(QuotationRecord).where(QuotationRecord.quotation_no == target_no)).first()
        if record:
            _assert_quotation_access(record, actor)
            items_data = json.loads(record.items_json)
            items = _quotation_pdf_items(session, items_data)
            client_obj = (
                session.get(Client, record.client_id)
                if getattr(record, "client_id", None)
                else session.exec(select(Client).where(Client.name == record.client_name)).first()
            )
            can_view_pii = has_permission(actor, "clients:pii")
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            fd, pdf_path = tempfile.mkstemp(
                prefix="quotation_", suffix=".pdf", dir=UPLOAD_DIR
            )
            os.close(fd)
            quote_layout = template_layout(session, "quotation", paper)
            try:
                build_quotation_pdf(
                    layout=quote_layout,
                    paper=paper,
                    pdf_path=pdf_path,
                    quotation_no=record.quotation_no,
                    client_name=record.client_name,
                    client_obj=client_obj,
                    items=items,
                    total_usd=record.total_usd,
                    total_bs=record.total_bs,
                    lang=normalize_lang(lang or record.lang),
                    gross_total_usd=record.gross_total_usd,
                    discount_amount_usd=record.discount_amount_usd,
                    client_discount_percent=record.client_discount_percent,
                    settings=read_system_settings(session) or SystemSettings(),
                    vendor_name=record.operator or actor.username,
                    include_client_pii=can_view_pii,
                )
            except Exception:
                if os.path.exists(pdf_path):
                    os.unlink(pdf_path)
                raise
            if os.path.exists(pdf_path):
                return FileResponse(
                    pdf_path,
                    media_type="application/pdf",
                    filename=f"Quotation_{target_no}.pdf",
                    background=BackgroundTask(
                        lambda p=pdf_path: os.path.exists(p) and os.unlink(p)
                    ),
                )

        from app.models import Order
        order = session.exec(select(Order).where(Order.order_no == target_no)).first()
        if order:
            _assert_order_access(order, actor)
            if (
                str(getattr(order, "document_kind", "") or "").upper() in ("FISCAL_INVOICE", "FISCAL")
                or str(getattr(order, "billing_status", "") or "").upper() in ("INVOICED", "INVOICED_LATER")
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Factura fiscal: reimprima desde Facturas emitidas",
                )
            is_mayor = (
                str(getattr(order, "sale_mode", "") or "").strip().lower() == "mayor"
                or str(getattr(order, "sales_channel", "") or "").strip().lower() == "mayor"
            )
            items = _order_pdf_items(session, order)
            client_obj = (
                session.get(Client, order.client_id)
                if getattr(order, "client_id", None)
                else session.exec(select(Client).where(Client.name == order.client_name)).first()
            )
            can_view_pii = has_permission(actor, "clients:pii")
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            fd, pdf_path = tempfile.mkstemp(
                prefix=(
                    "control_interno_"
                    if is_mayor
                    else "quotation_order_"
                ),
                suffix=".pdf",
                dir=UPLOAD_DIR,
            )
            os.close(fd)
            try:
                if is_mayor:
                    build_control_interno_pdf(
                        layout=template_layout(session, "control_interno", "preprint"),
                        pdf_path=pdf_path,
                        order=order,
                        items=items,
                        client_obj=client_obj,
                        vendor_name=order.operator or actor.username,
                        include_client_pii=can_view_pii,
                        store=_order_store(session, order),
                    )
                else:
                    build_quotation_pdf(
                        layout=template_layout(session, "quotation", paper),
                        paper=paper,
                        pdf_path=pdf_path,
                        quotation_no=order.order_no,
                        client_name=order.client_name,
                        client_obj=client_obj,
                        items=items,
                        total_usd=order.total_usd,
                        total_bs=order.total_bs,
                        lang="es",
                        gross_total_usd=order.gross_amount_usd,
                        discount_amount_usd=order.discount_amount_usd,
                        client_discount_percent=order.client_discount_percent,
                        settings=read_system_settings(session) or SystemSettings(),
                        vendor_name=order.operator or actor.username,
                        include_client_pii=can_view_pii,
                    )
            except Exception:
                if os.path.exists(pdf_path):
                    os.unlink(pdf_path)
                raise
            if os.path.exists(pdf_path):
                return FileResponse(
                    pdf_path,
                    media_type="application/pdf",
                    filename=f"Order_{target_no}.pdf",
                    background=BackgroundTask(
                        lambda p=pdf_path: os.path.exists(p) and os.unlink(p)
                    ),
                )

    raise HTTPException(status_code=404, detail=t("QUOTE_PDF_NOT_FOUND"))


def _layout_without_copies(layout):
    """查询参数显式指定份数时，先关掉模板自带份数，避免被构建器重复合并。"""
    if not isinstance(layout, dict) or not isinstance(layout.get("settings"), dict):
        return layout
    try:
        if int(layout["settings"].get("copies", 1) or 1) <= 1:
            return layout
    except (TypeError, ValueError):
        return layout
    out = dict(layout)
    out["settings"] = {**layout["settings"], "copies": 1}
    return out


@router.get("/api/quotations/download/{record_id}")
def download_a4_pdf(
    record_id: int,
    source: Optional[str] = Query(
        None, description="order / quotation；不传则先按订单再按报价单查找"
    ),
    lang: Optional[str] = Query(
        None, description="单据语言：es / zh / en；不传默认 es"
    ),
    copies: int = Query(
        1, ge=1, le=5, description="合并份数（1~5），默认 1"
    ),
    paper: Optional[str] = Query(None, description="Papel: a4 / a5 / letter"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """按数据库 ID 生成/返回 A4 PDF（历史订单与历史报价单共用）。"""
    paper = _print_paper(paper)
    source = (source or "").strip().lower()
    doc_lang = normalize_api_lang(lang or "")
    if source not in {"", "order", "quotation"}:
        raise HTTPException(status_code=400, detail="Invalid source")

    if source != "quotation":
        order = session.get(Order, record_id)
        if order:
            _assert_order_access(order, actor)
            if (
                str(getattr(order, "document_kind", "") or "").upper() in ("FISCAL_INVOICE", "FISCAL")
                or str(getattr(order, "billing_status", "") or "").upper() in ("INVOICED", "INVOICED_LATER")
            ):
                raise HTTPException(
                    status_code=409,
                    detail="Factura fiscal: reimprima desde Facturas emitidas",
                )
            is_mayor = (
                str(getattr(order, "sale_mode", "") or "").strip().lower() == "mayor"
                or str(getattr(order, "sales_channel", "") or "").strip().lower() == "mayor"
            )
            items = _order_pdf_items(session, order)
            client_obj = (
                session.get(Client, order.client_id)
                if getattr(order, "client_id", None)
                else session.exec(
                    select(Client).where(Client.name == order.client_name)
                ).first()
            )
            can_view_pii = has_permission(actor, "clients:pii")
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            fd, pdf_path = tempfile.mkstemp(
                prefix=(
                    "control_interno_"
                    if is_mayor
                    else f"order_{doc_lang}_"
                ),
                suffix=".pdf",
                dir=UPLOAD_DIR,
            )
            os.close(fd)
            order_layout = template_layout(session, "sales_order", paper)
            ci_layout = template_layout(session, "control_interno", "preprint")
            if copies > 1:
                order_layout = _layout_without_copies(order_layout)
            try:
                if is_mayor:
                    # Mayor 订单套打 COMERCIAL 88BQTO 预印 Control Interno 单页纸：
                    # 仅打印可变数据；单张纸无复写联，不复制多份。
                    build_control_interno_pdf(
                        layout=ci_layout,
                        pdf_path=pdf_path,
                        order=order,
                        items=items,
                        client_obj=client_obj,
                        vendor_name=order.operator or actor.username,
                        include_client_pii=can_view_pii,
                        store=_order_store(session, order),
                    )
                else:
                    build_order_pdf(
                        layout=order_layout,
                        paper=paper,
                        pdf_path=pdf_path,
                        order=order,
                        items=items,
                        client_obj=client_obj,
                        settings=read_system_settings(session) or SystemSettings(),
                        vendor_name=order.operator or actor.username,
                        lang=doc_lang,
                        include_client_pii=can_view_pii,
                        store=_order_store(session, order),
                    )
            except Exception:
                if os.path.exists(pdf_path):
                    os.unlink(pdf_path)
                raise
            if os.path.exists(pdf_path):
                copy_count = (
                    1
                    if is_mayor
                    else (copies if isinstance(copies, int) and copies > 1 else 1)
                )
                if copy_count > 1:
                    mfd, merged_path = tempfile.mkstemp(
                        prefix=f"order_{doc_lang}_x{copy_count}_",
                        suffix=".pdf",
                        dir=UPLOAD_DIR,
                    )
                    os.close(mfd)
                    try:
                        src_doc = fitz.open(pdf_path)
                        merged_doc = fitz.open()
                        try:
                            for _ in range(copy_count):
                                merged_doc.insert_pdf(src_doc)
                            merged_doc.save(merged_path)
                        finally:
                            merged_doc.close()
                            src_doc.close()
                    except Exception:
                        if os.path.exists(merged_path):
                            os.unlink(merged_path)
                        raise
                    finally:
                        if os.path.exists(pdf_path):
                            os.unlink(pdf_path)
                    pdf_path = merged_path
                # 不设置 filename，避免浏览器直接下载；请求结束后清理临时文件防并发覆盖
                return FileResponse(
                    pdf_path,
                    media_type="application/pdf",
                    background=BackgroundTask(
                        lambda p=pdf_path: os.path.exists(p) and os.unlink(p)
                    ),
                )

    if source != "order":
        record = session.get(QuotationRecord, record_id)
        if record:
            _assert_quotation_access(record, actor)
            items_data = json.loads(record.items_json or "[]")
            items = _quotation_pdf_items(session, items_data)
            client_obj = (
                session.get(Client, record.client_id)
                if getattr(record, "client_id", None)
                else session.exec(
                    select(Client).where(Client.name == record.client_name)
                ).first()
            )
            can_view_pii = has_permission(actor, "clients:pii")
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            fd, pdf_path = tempfile.mkstemp(
                prefix="quotation_", suffix=".pdf", dir=UPLOAD_DIR
            )
            os.close(fd)
            quote_layout = template_layout(session, "quotation", paper)
            if copies > 1:
                quote_layout = _layout_without_copies(quote_layout)
            try:
                build_quotation_pdf(
                    layout=quote_layout,
                    paper=paper,
                    pdf_path=pdf_path,
                    quotation_no=record.quotation_no,
                    client_name=record.client_name,
                    client_obj=client_obj,
                    items=items,
                    total_usd=record.total_usd,
                    total_bs=record.total_bs,
                    lang=normalize_lang(record.lang),
                    gross_total_usd=record.gross_total_usd,
                    discount_amount_usd=record.discount_amount_usd,
                    client_discount_percent=record.client_discount_percent,
                    settings=read_system_settings(session) or SystemSettings(),
                    vendor_name=record.operator or actor.username,
                    include_client_pii=can_view_pii,
                )
            except Exception:
                if os.path.exists(pdf_path):
                    os.unlink(pdf_path)
                raise
            if os.path.exists(pdf_path):
                if copies > 1:
                    mfd, merged_path = tempfile.mkstemp(
                        prefix=f"quotation_x{copies}_",
                        suffix=".pdf",
                        dir=UPLOAD_DIR,
                    )
                    os.close(mfd)
                    try:
                        src_doc = fitz.open(pdf_path)
                        merged_doc = fitz.open()
                        try:
                            for _ in range(copies):
                                merged_doc.insert_pdf(src_doc)
                            merged_doc.save(merged_path)
                        finally:
                            merged_doc.close()
                            src_doc.close()
                    except Exception:
                        if os.path.exists(merged_path):
                            os.unlink(merged_path)
                        raise
                    finally:
                        if os.path.exists(pdf_path):
                            os.unlink(pdf_path)
                    pdf_path = merged_path
                # 不设置 filename，避免浏览器直接下载；请求结束后清理临时文件防并发覆盖
                return FileResponse(
                    pdf_path,
                    media_type="application/pdf",
                    background=BackgroundTask(
                        lambda p=pdf_path: os.path.exists(p) and os.unlink(p)
                    ),
                )

    raise HTTPException(status_code=404, detail=t("QUOTE_PDF_NOT_FOUND"))


@router.get("/api/quotations/control-interno/preview/{order_id}")
def preview_control_interno(
    order_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """Mayor 订单 Control Interno 屏幕预览（复刻预印底图 + 可变数据，图片返回）。

    仅供屏幕查看，不能直接拿去打印；实际打印仍走 download_a4_pdf（只输出可变层）。
    """
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail=t("QUOTE_PDF_NOT_FOUND"))
    _assert_order_access(order, actor)
    if (
        str(getattr(order, "document_kind", "") or "").upper() in ("FISCAL_INVOICE", "FISCAL")
        or str(getattr(order, "billing_status", "") or "").upper() in ("INVOICED", "INVOICED_LATER")
    ):
        raise HTTPException(
            status_code=409,
            detail="Factura fiscal: reimprima desde Facturas emitidas",
        )
    is_mayor = (
        str(getattr(order, "sale_mode", "") or "").strip().lower() == "mayor"
        or str(getattr(order, "sales_channel", "") or "").strip().lower() == "mayor"
    )
    if not is_mayor:
        raise HTTPException(
            status_code=400,
            detail="Vista previa Control Interno disponible solo para pedidos al mayor",
        )

    items = _order_pdf_items(session, order)
    client_obj = (
        session.get(Client, order.client_id)
        if getattr(order, "client_id", None)
        else session.exec(
            select(Client).where(Client.name == order.client_name)
        ).first()
    )
    can_view_pii = has_permission(actor, "clients:pii")
    settings = read_system_settings(session) or SystemSettings()
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    fd, pdf_path = tempfile.mkstemp(
        prefix="control_interno_preview_", suffix=".pdf", dir=UPLOAD_DIR
    )
    os.close(fd)
    try:
        build_control_interno_pdf(
            layout=template_layout(session, "control_interno", "preprint"),
            pdf_path=pdf_path,
            order=order,
            items=items,
            client_obj=client_obj,
            vendor_name=order.operator or actor.username,
            include_client_pii=can_view_pii,
            include_preprint=True,
            preprint_settings=settings,
            store=_order_store(session, order),
        )
        doc = fitz.open(pdf_path)
        try:
            pages = []
            for page in doc:
                pix = page.get_pixmap(dpi=150)
                encoded = base64.b64encode(pix.tobytes("png")).decode("ascii")
                pages.append(
                    {
                        "data_url": f"data:image/png;base64,{encoded}",
                        "width": pix.width,
                        "height": pix.height,
                    }
                )
        finally:
            doc.close()
    finally:
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)

    return {
        "status": "success",
        "order_id": order.id,
        "order_no": order.order_no,
        "pages": pages,
    }


@router.post("/api/quotations/{quotation_id}/mark-converted")
def mark_quotation_converted(
    quotation_id: int,
    payload: MarkQuotationConvertedPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """POS 下单成功后，把对应报价单标记为已转订单。幂等：已转过就原样返回。"""
    quote = session.exec(
        select(QuotationRecord)
        .where(QuotationRecord.id == quotation_id)
        .with_for_update()
    ).first()
    if not quote:
        raise HTTPException(status_code=404, detail=t("QUOTE_NOT_FOUND"))
    _assert_quotation_access(quote, actor)
    if quote.converted_order_id:
        return {"status": "already_converted", "order_id": quote.converted_order_id}
    order = session.get(Order, payload.order_id)
    if not order:
        raise HTTPException(status_code=404, detail=t("ORDER_NOT_FOUND"))
    _assert_order_access(order, actor)
    if (order.status or "").strip().upper() in ("CANCELLED", "REFUNDED"):
        raise HTTPException(
            status_code=409,
            detail="No se puede convertir una cotización con un pedido anulado o devuelto.",
        )
    # 报价单只能回 Mayor。Detal 的零售价/折扣口径不同，不能让 180 的
    # 报价被 200 的 Detal 订单悄悄核销掉。
    if (order.sale_mode or "").strip().lower() != "mayor":
        raise HTTPException(status_code=400, detail=t("QUOTE_ONLY_MAYOR"))
    if (
        quote.client_id is not None
        and order.client_id is not None
        and int(quote.client_id) != int(order.client_id)
    ):
        raise HTTPException(status_code=400, detail=t("QUOTE_CLIENT_MISMATCH"))
    if abs(float(order.total_usd) - float(quote.total_usd)) > 0.01:
        raise HTTPException(
            status_code=409,
            detail=t(
                "QUOTE_TOTAL_MISMATCH",
                quote=float(quote.total_usd),
                order=float(order.total_usd),
            ),
        )
    quote.converted_order_id = order.id
    quote.converted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    session.add(quote)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_QUOTATION",
        details=audit_detail(
            'Quotation converted to order (ID:{quotation_id}, order ID:{id})',
            quotation_id=quotation_id,
            id=order.id,
        ),
    )
    session.commit()
    return {"status": "success", "quotation_id": quotation_id, "order_id": order.id}

@router.get("/api/quotation/image/download")
def download_quotation_image(
    quotation_no: str,
    paper: Optional[str] = Query(None, description="Papel: a4 / a5 / letter"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """移动端专用：将报价单 PDF 转换为 PNG 图片直接返回"""
    paper = _print_paper(paper)
    _assert_safe_document_no(quotation_no)
    # 1. 查记录
    record = session.exec(select(QuotationRecord).where(QuotationRecord.quotation_no == quotation_no)).first()
    if not record:
        raise HTTPException(status_code=404, detail=t("QUOTATION_NOT_FOUND"))
    _assert_quotation_access(record, actor)
        
    # 2. 按当前操作员的 clients:pii 权限实时生成临时 PDF，避免读取磁盘上的全量 PII 缓存或并发覆盖。
    items_data = json.loads(record.items_json or "[]")
    items = _quotation_pdf_items(session, items_data)
    client_obj = (
        session.get(Client, record.client_id)
        if getattr(record, "client_id", None)
        else session.exec(select(Client).where(Client.name == record.client_name)).first()
    )
    can_view_pii = has_permission(actor, "clients:pii")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    fd, pdf_path = tempfile.mkstemp(
        prefix="quotation_img_", suffix=".pdf", dir=UPLOAD_DIR
    )
    os.close(fd)
    try:
        build_quotation_pdf(
            layout=template_layout(session, "quotation", paper),
            paper=paper,
            pdf_path=pdf_path,
            quotation_no=record.quotation_no,
            client_name=record.client_name,
            client_obj=client_obj,
            items=items,
            total_usd=record.total_usd,
            total_bs=record.total_bs,
            lang=normalize_lang(record.lang),
            gross_total_usd=record.gross_total_usd,
            discount_amount_usd=record.discount_amount_usd,
            client_discount_percent=record.client_discount_percent,
            settings=read_system_settings(session) or SystemSettings(),
            vendor_name=record.operator or actor.username,
            include_client_pii=can_view_pii,
        )
        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()
    finally:
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)

    # 3. 用 PyMuPDF 将 PDF 首页转为 PNG
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc.load_page(0)
    pix = page.get_pixmap(dpi=150)
    img_bytes = pix.tobytes("png")
    doc.close()
    
    from fastapi.responses import StreamingResponse
    import io
    return StreamingResponse(io.BytesIO(img_bytes), media_type="image/png")
