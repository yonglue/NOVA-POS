"""报价单：列表 / 删除 / 生成（含开单出库 + PDF）/ 下载最新 PDF。"""

from zoneinfo import ZoneInfo

import json
import fitz
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from app.i18n import normalize_lang as normalize_api_lang, t
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from app.config import PUBLIC_BASE_URL, UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, get_current_actor, RequirePermission, has_permission
from app.models import (
    Product, Client, InventoryTransaction, QuotationRecord, SystemSettings, Order,
)
from app.schemas import CreateQuotationRequest, MarkQuotationConvertedPayload
from app.services.audit import log_action
from app.services.config_service import read_system_settings
import app.services.fx as fx
from app.services.numbering import make_quotation_no
from app.services.quotation_pdf import build_quotation_pdf, normalize_lang
from app.services.doc_pdf import build_order_pdf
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
        oem,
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
    ):
        self.oem = oem or ""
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
    oems = {str(d.get("oem") or "") for d in items_data if d.get("oem")}
    parts_by_oem = {}
    if oems:
        for part in session.exec(select(Product).where(Product.oem.in_(oems))).all():
            parts_by_oem.setdefault(part.oem, part)
    items = []
    for d in items_data:
        part = parts_by_oem.get(str(d.get("oem") or ""))
        unit_label, base_label, is_pkg, per_pack = _resolve_unit_labels(
            session, part, d.get("unit_code")
        )
        qty = Decimal(str(d.get("quantity") or 0))
        base_qty = d.get("base_quantity") or 0
        if not base_qty:
            base_qty = qty * per_pack if is_pkg else qty
        items.append(
            _PdfItemAdapter(
                d.get("oem", ""),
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
                row.oem,
                row.name,
                row.quantity,
                row.price_usd,
                row.subtotal_usd,
                unit_code=row.unit_code,
                base_quantity=base_qty,
                unit_label=unit_label,
                base_unit_label=base_label,
                is_packaging=is_pkg,
            )
        )
    return items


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
    details = f"Quotation deleted (ID:{quotation_id}): {record.quotation_no} - {record.client_name}"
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
    actor: Actor = Depends(RequirePermission("pos:access")),
    session: Session = Depends(get_session),
):
    rate_snapshot = fx.get_effective_rate(session=session)
    if rate_snapshot.rate <= 0 or getattr(rate_snapshot, "stale", False):
        raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))
    bcv_rate = rate_snapshot.rate
    
    # 🌟 核心修复：把数量校验提到最前面，防止负数污染后续的金额计算
    for item in payload.items:
        if item.quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail=t("QUOTE_QTY_POSITIVE", oem=item.oem),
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
    quotation_no = make_quotation_no()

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
        details=f"Quotation created: {quotation_no} - {client_name} - USD {total_usd:.2f}",
    )
    session.commit()

    pdf_path = os.path.join(UPLOAD_DIR, f"quotation_{quotation_no}.pdf")

    # 公司抬头取最新系统设置（同一 session，保证与设置页保存的数据一致）。
    # 只读：并发报价时绝不能在这里插入 system_settings 行。
    settings = read_system_settings(session) or SystemSettings()

    build_quotation_pdf(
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
    )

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
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """PDF 下载路由：直接响应并生成 PDF。"""
    
    target_no = quotation_no or order_no
    
    if target_no:
        _assert_safe_document_no(target_no)

    if target_no:
        record = session.exec(select(QuotationRecord).where(QuotationRecord.quotation_no == target_no)).first()
        if record:
            _assert_quotation_access(record, actor)
            pdf_path = _safe_upload_path(f"quotation_{target_no}.pdf")
            items_data = json.loads(record.items_json)
            items = _quotation_pdf_items(session, items_data)
            client_obj = (
                session.get(Client, record.client_id)
                if getattr(record, "client_id", None)
                else session.exec(select(Client).where(Client.name == record.client_name)).first()
            )

            build_quotation_pdf(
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
            )
            if os.path.exists(pdf_path):
                return FileResponse(pdf_path, media_type="application/pdf", filename=f"Quotation_{target_no}.pdf")

        from app.models import Order
        order = session.exec(select(Order).where(Order.order_no == target_no)).first()
        if order:
            _assert_order_access(order, actor)
            pdf_path = _safe_upload_path(f"quotation_{target_no}.pdf")
            items = _order_pdf_items(session, order)
            client_obj = (
                session.get(Client, order.client_id)
                if getattr(order, "client_id", None)
                else session.exec(select(Client).where(Client.name == order.client_name)).first()
            )
            
            build_quotation_pdf(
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
            )
            if os.path.exists(pdf_path):
                return FileResponse(pdf_path, media_type="application/pdf", filename=f"Order_{target_no}.pdf")

    raise HTTPException(status_code=404, detail=t("QUOTE_PDF_NOT_FOUND"))


@router.get("/api/quotations/download/{record_id}")
def download_a4_pdf(
    record_id: int,
    source: Optional[str] = Query(
        None, description="order / quotation；不传则先按订单再按报价单查找"
    ),
    lang: Optional[str] = Query(
        None, description="单据语言：es / zh / en；不传默认 es"
    ),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """按数据库 ID 生成/返回 A4 PDF（历史订单与历史报价单共用）。"""
    source = (source or "").strip().lower()
    doc_lang = normalize_api_lang(lang or "")
    if source not in {"", "order", "quotation"}:
        raise HTTPException(status_code=400, detail="Invalid source")

    if source != "quotation":
        order = session.get(Order, record_id)
        if order:
            _assert_order_access(order, actor)
            items = _order_pdf_items(session, order)
            client_obj = (
                session.get(Client, order.client_id)
                if getattr(order, "client_id", None)
                else session.exec(
                    select(Client).where(Client.name == order.client_name)
                ).first()
            )
            pdf_path = os.path.join(UPLOAD_DIR, f"order_{order.order_no}.pdf")
            build_order_pdf(
                pdf_path=pdf_path,
                order=order,
                items=items,
                client_obj=client_obj,
                settings=read_system_settings(session) or SystemSettings(),
                vendor_name=order.operator or actor.username,
                lang=doc_lang,
            )
            if os.path.exists(pdf_path):
                # 不设置 filename，避免浏览器直接下载；新标签页内联预览后可直接打印
                return FileResponse(pdf_path, media_type="application/pdf")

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
            pdf_path = os.path.join(
                UPLOAD_DIR, f"quotation_{record.quotation_no}.pdf"
            )
            build_quotation_pdf(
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
            )
            if os.path.exists(pdf_path):
                # 不设置 filename，避免浏览器直接下载；新标签页内联预览后可直接打印
                return FileResponse(pdf_path, media_type="application/pdf")

    raise HTTPException(status_code=404, detail=t("QUOTE_PDF_NOT_FOUND"))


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
        details=f"Quotation converted to order (ID:{quotation_id}, order ID:{order.id})",
    )
    session.commit()
    return {"status": "success", "quotation_id": quotation_id, "order_id": order.id}

@router.get("/api/quotation/image/download")
def download_quotation_image(
    quotation_no: str,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """移动端专用：将报价单 PDF 转换为 PNG 图片直接返回"""
    _assert_safe_document_no(quotation_no)
    # 1. 查记录
    record = session.exec(select(QuotationRecord).where(QuotationRecord.quotation_no == quotation_no)).first()
    if not record:
        raise HTTPException(status_code=404, detail=t("QUOTATION_NOT_FOUND"))
    _assert_quotation_access(record, actor)
        
    # 2. 生成或获取 PDF 字节流 (复用你原本的 PDF 生成逻辑)
    pdf_path = _safe_upload_path(f"quotation_{quotation_no}.pdf")
    
    # 如果文件不存在，这里需要调用你生成 PDF 的内部函数。
    # 假设你有类似 generate_quotation_pdf(record, lang) 的函数，如果没有，这里可能需要调整。
    if not os.path.exists(pdf_path):
        # 兜底：如果找不到现成 PDF，先返回 404，以防报错
        raise HTTPException(status_code=404, detail=t("PDF_NOT_READY"))
        
    with open(pdf_path, "rb") as f:
        pdf_bytes = f.read()

    # 3. 用 PyMuPDF 将 PDF 首页转为 PNG
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc.load_page(0)
    pix = page.get_pixmap(dpi=150)
    img_bytes = pix.tobytes("png")
    doc.close()
    
    from fastapi.responses import StreamingResponse
    import io
    return StreamingResponse(io.BytesIO(img_bytes), media_type="image/png")
