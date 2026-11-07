from typing import Optional
import fitz
"""客户档案：列表 / 新增 / 还款 / 未结清订单查询。"""

from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, Depends, HTTPException
from app.i18n import t
from fastapi.responses import StreamingResponse
import io
from app.services.client_statement_pdf import generate_client_statement
from sqlalchemy import or_, func, func
from sqlmodel import Session, select, update
import re

from app.database import get_session
from app.deps import Actor, get_current_actor, RequirePermission 
from app.models import Client, ClientPaymentRecord, InventoryTransaction, Order
from app.schemas import ClientPaymentPayload
from app.services.audit import log_action

router = APIRouter(tags=["客户"])

from app.services.config_service import get_system_settings

def get_local_rate() -> float:
    """从数据库获取当前汇率（取代原来的 JSON 读取）"""
    try:
        settings = get_system_settings()
        return float(settings.bcv_rate)
    except Exception as e:
        print(f"⚠️ 从数据库读取汇率失败，使用兜底汇率 36.50: {e}")
        return 36.50

@router.get("/api/clients", response_model=list[Client])
def get_clients(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    return session.exec(select(Client).order_by(Client.id.desc())).all()

@router.post("/api/clients")
def create_client(
    client: Client,
    actor: Actor = Depends(RequirePermission("clients:manage")),
    session: Session = Depends(get_session),
):
    # 1. 放宽电话号码校验：允许 + 号、数字、横杠、空格，长度 8-15 位 (兼容本地号码 04xx 和 +58)
    if client.phone and client.phone != "":
        if not re.match(r"^[\d\+\-\s]{8,15}$", client.phone):
            raise HTTPException(status_code=400, detail=t("CLIENT_PHONE_FORMAT"))
    
    # 2. 放宽 RIF 校验：横杠 '-' 变为可选，且自动忽略大小写
    if client.rif_or_cedula and client.rif_or_cedula != "":
        # 将输入转成大写，去除前后空格
        rif_clean = client.rif_or_cedula.strip().upper()
        if not re.match(r"^[VEJG]-?\d{8,9}(-\d)?$", rif_clean, re.IGNORECASE):
            raise HTTPException(status_code=400, detail=t("CLIENT_RIF_FORMAT"))
        
        # 把整理好的干净 RIF 重新赋值给要存库的数据
        client.rif_or_cedula = rif_clean

    session.add(client)
    session.commit()
    session.refresh(client)
    log_action(session=session, username=actor.username, role=actor.role, action="CREATE_CLIENT",
               details=f"新增客户: {client.name} (RIF: {client.rif_or_cedula})")
    return client.model_dump()


@router.get("/api/clients/paginated")
def get_clients_paginated(
    page: int = 1,
    page_size: int = 20,
    q: Optional[str] = None,
    status: str = "ALL",
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    """移动端专用分页接口，自带全局欠款统计"""
    from sqlalchemy import or_, func
    from app.models import Client
    
    base_query = select(Client)
    
    # 1. 搜索过滤
    if q:
        from sqlalchemy import func
        # 1. 原始模式 (正常模糊匹配)
        pattern = f"%{q}%"
        
        # 2. 清洗模式 (去除用户输入中的 - 和 空格，全部转小写)
        clean_q = q.replace("-", "").replace(" ", "").lower()
        clean_pattern = f"%{clean_q}%"
        
        # 对数据库字段也进行同等清洗的 SQL 表达式
        clean_code = func.lower(func.replace(func.replace(Client.client_code, "-", ""), " ", ""))
        clean_phone = func.lower(func.replace(func.replace(Client.phone, "-", ""), " ", ""))
        clean_rif = func.lower(func.replace(func.replace(Client.rif_or_cedula, "-", ""), " ", ""))
        
        search_cond = or_(
            # 常规匹配
            Client.name.ilike(pattern),
            Client.client_code.ilike(pattern),
            Client.phone.ilike(pattern),
            Client.store_name.ilike(pattern),
            Client.rif_or_cedula.ilike(pattern),
            
            # 🌟 终极智能匹配：忽略横杠和空格
            clean_code.like(clean_pattern),
            clean_phone.like(clean_pattern),
            clean_rif.like(clean_pattern)
        )
        base_query = base_query.where(search_cond)

    # 2. 状态过滤
    if status == "DEBT":
        base_query = base_query.where(Client.debt >= 0.01)
    elif status == "CLEAN":
        base_query = base_query.where(Client.debt <= 0)

    # 3. 计算总数（用于判断是否还有下一页）
    # 为了性能，直接 count(1)
    count_query = select(func.count()).select_from(base_query.subquery())
    total_items = session.exec(count_query).one()

    # 4. 全局欠款统计（不受当前分页和搜索限制，算全量）
    total_debt_query = select(func.sum(Client.debt)).where(Client.debt > 0)
    total_debt = session.exec(total_debt_query).one() or 0.0

    debt_count_query = select(func.count(Client.id)).where(Client.debt > 0)
    debt_client_count = session.exec(debt_count_query).one()

    # 5. 分页查询
    query = base_query.order_by(Client.id.desc()).offset((page - 1) * page_size).limit(page_size)
    clients = session.exec(query).all()

    return {
        "items": clients,
        "total": total_items,
        "total_debt": float(total_debt),
        "debt_client_count": debt_client_count
    }

@router.get("/api/clients/{client_id}")
def get_client(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
    return client.model_dump()

@router.put("/api/clients/{client_id}")
def update_client(
    client_id: int,
    client_data: Client, # 直接使用 Client 模型接收前端传来的数据
    actor: Actor = Depends(RequirePermission("clients:manage")),
    session: Session = Depends(get_session),
):
    # 1. 去数据库里找这个客户
    db_client = session.get(Client, client_id)
    if not db_client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))

    # 2. 校验电话格式（和新建保持一样的宽松规则）
    if client_data.phone and client_data.phone != "":
        if not re.match(r"^[\d\+\-\s]{8,15}$", client_data.phone):
            raise HTTPException(status_code=400, detail=t("CLIENT_PHONE_FORMAT"))
    
    # 3. 校验 RIF 格式
    if client_data.rif_or_cedula and client_data.rif_or_cedula != "":
        rif_clean = client_data.rif_or_cedula.strip().upper()
        if not re.match(r"^[VEJG]-?\d{8,9}(-\d)?$", rif_clean, re.IGNORECASE):
            raise HTTPException(status_code=400, detail=t("CLIENT_RIF_FORMAT"))
        client_data.rif_or_cedula = rif_clean

    # 4. 更新数据
    db_client.name = client_data.name
    db_client.client_code = client_data.client_code  # 🌟 补上客户编号更新
    db_client.store_name = client_data.store_name 
    db_client.client_type = client_data.client_type
    db_client.phone = client_data.phone
    db_client.address = client_data.address
    db_client.rif_or_cedula = client_data.rif_or_cedula
    db_client.notes = client_data.notes
    db_client.credit_limit = client_data.credit_limit
    db_client.payment_terms = client_data.payment_terms  # 🌟 补上账期天数更新
    
    # 注意：debt（欠款）不能直接让前端随意修改，所以这里不要更新 debt 字段

    # 5. 保存并记录日志
    session.add(db_client)
    session.commit()
    session.refresh(db_client)
    
    log_action(
        session=session, 
        username=actor.username, 
        role=actor.role, 
        action="UPDATE_CLIENT",
        details=f"修改客户: {db_client.name} (ID: {db_client.id})"
    )
    
    return db_client


@router.post("/api/clients/repay")
def client_repayment(
    payload: ClientPaymentPayload,
    actor: Actor = Depends(RequirePermission("fiado:pay")),
    session: Session = Depends(get_session),
):

        
    # 🌟 优先使用 client_id，兼容旧版仅传 name 的请求
    if getattr(payload, 'client_id', None):
        client = session.get(Client, payload.client_id)
    else:
        client = session.exec(select(Client).where(Client.name == payload.client_name)).first()
        
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))

    bcv_rate = get_local_rate()
    d_bcv_rate = Decimal(str(bcv_rate))
    amount_usd_eq = Decimal("0.00")

    # 🌟 支持混合支付 (splits)
    if payload.splits and len(payload.splits) > 0:
        for split in payload.splits:
            if split.amount is None or split.amount <= 0:
                continue
            d_amt = Decimal(str(split.amount))
            if split.method.upper() in ["BS", "VES", "PAGO_MOVIL", "TRANSFER_BS", "CASH_BS"]:
                amount_usd_eq += (d_amt / d_bcv_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            else:
                amount_usd_eq += d_amt.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        # 兼容旧版单笔支付
        if payload.amount_paid is None or payload.amount_paid <= 0:
            raise HTTPException(status_code=400, detail="El monto a pagar debe ser mayor a 0")
        d_amount_paid = Decimal(str(payload.amount_paid))
        curr = (payload.currency or "USD").upper()
        if curr in ["BS", "VES", "PAGO_MOVIL", "TRANSFER_BS"]:
            amount_usd_eq = (d_amount_paid / d_bcv_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            amount_usd_eq = d_amount_paid.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    current_debt_dec = Decimal(str(client.debt))
    if amount_usd_eq > current_debt_dec:
        raise HTTPException(
            status_code=400,
            detail=t("CLIENT_REPAY_EXCEEDED", amount=f"{amount_usd_eq:.2f}", debt=f"{client.debt:.2f}")
        )

    # 2. 数据库层防并发脏写（原子扣减）
    updated = session.exec(
        update(Client)
        .where(Client.id == client.id, Client.debt >= float(amount_usd_eq))
        .values(debt=Client.debt - float(amount_usd_eq))
    )
    if updated.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=400, detail=t("CLIENT_REPAY_FAILED"))

    # 3. 核心逻辑：FIFO 与 定向核销的完美融合
    remaining_pay = amount_usd_eq
    
    # 如果前端指定了 target_order_id，优先把它排在队伍最前面
    if payload.target_order_id:
        target_order = session.get(Order, payload.target_order_id)
        # 取出除了目标订单外，其他未付清的订单
        other_orders = session.exec(
            select(Order)
            .where(Order.client_id == client.id)
            .where(Order.payment_status != "PAID")
            .where(Order.id != payload.target_order_id)
            .order_by(Order.due_date.asc(), Order.id.asc())
        ).all()
        
        if target_order and target_order.payment_status != "PAID":
            unpaid_orders = [target_order] + other_orders
        else:
            unpaid_orders = other_orders
    else:
        # 完全走 FIFO
        unpaid_orders = session.exec(
            select(Order)
            .where(Order.client_id == client.id)
            .where(Order.payment_status != "PAID")
            .order_by(Order.due_date.asc(), Order.id.asc())
        ).all()

    # 分配金额（高精度 Decimal 计算）
    for o in unpaid_orders:
        if remaining_pay <= Decimal("0.00"): 
            break
        
        o_total = Decimal(str(o.total_usd))
        o_paid = Decimal(str(o.paid_amount_usd))
        unpaid_amt = o_total - o_paid
        
        if unpaid_amt <= Decimal("0.00"): 
            continue
        
        pay_for_this = min(remaining_pay, unpaid_amt)
        o.paid_amount_usd = float(o_paid + pay_for_this)
        
        if Decimal(str(o.paid_amount_usd)) >= o_total - Decimal("0.01"):
            o.payment_status = "PAID"
            o.paid_amount_usd = o.total_usd
        else:
            o.payment_status = "PARTIAL"
            
        remaining_pay -= pay_for_this
        session.add(o)

    # 🌟 终极加固：兼容混合支付与单笔支付的流水记录与日志
    if payload.splits and len(payload.splits) > 0:
        detail_str = ", ".join([f"{s.method}: {s.amount}" for s in payload.splits])
        record_method = "Pago_Mixto"
        record_notes = f"[{detail_str} | 汇率: {bcv_rate}] {payload.notes or ''}"
        record_ref = ""
        log_details = f"客户 {client.name} 混合支付: {detail_str} (折合 ${amount_usd_eq:.2f} USD)"
    else:
        curr = (payload.currency or "USD").upper()
        record_method = payload.payment_method or "Cash_USD"
        record_notes = f"[{curr} 原币: {payload.amount_paid} | 汇率: {bcv_rate}] {payload.notes or ''}"
        record_ref = payload.reference_no or ""
        log_details = f"客户 {client.name} 还款: {payload.amount_paid} {curr} (折合 ${amount_usd_eq:.2f} USD)"

    # 写入付款记录
    payment_record = ClientPaymentRecord(
        client_id=client.id,
        client_name=client.name,
        amount_usd=float(amount_usd_eq),
        payment_method=record_method,
        reference_no=record_ref,
        notes=record_notes,
    )
    session.add(payment_record)
    session.commit()
    session.refresh(client)

    # 写入审计日志
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="CLIENT_REPAYMENT",
        details=log_details,
    )
    
    return {
        "status": "success",
        "amount_usd_equivalent": float(amount_usd_eq),
        "remaining_debt": client.debt,
        "bcv_rate": float(bcv_rate),
    }

@router.get("/api/clients/analytics/debt-summary")
def get_debt_summary(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    total_debt = session.exec(select(func.sum(Client.debt)).where(Client.debt > 0)).one() or 0.0
    
    # 获取最近还款记录流水
    recent_payments = session.exec(
        select(ClientPaymentRecord).order_by(ClientPaymentRecord.id.desc()).limit(50)
    ).all()
    
    total_repaid_usd = sum(p.amount_usd for p in recent_payments)

    return {
        "total_debt_usd": float(total_debt),
        "recent_repaid_usd": float(total_repaid_usd),
        "recent_payments": [
            {"id": p.id, "client_name": p.client_name, "amount_usd": p.amount_usd, "timestamp": p.timestamp}
            for p in recent_payments[:5]
        ]
    }

@router.get("/api/clients/{client_name}/unpaid-orders")
def get_client_unpaid_orders(
    client_name: str, 
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    transactions = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.customer_or_supplier == client_name)
        .where(InventoryTransaction.type == "OUT")
        .order_by(InventoryTransaction.id.desc())
    ).all()

    payments = session.exec(
        select(ClientPaymentRecord)
        .where(ClientPaymentRecord.client_name == client_name)
        .order_by(ClientPaymentRecord.id.desc())
    ).all()

    return {"transactions": transactions, "payments": payments}

@router.delete("/api/clients/{client_id}")
def delete_client(
    client_id: int,
    actor: Actor = Depends(RequirePermission("clients:manage")),
    session: Session = Depends(get_session),
):
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
    
    client_name = client.name
    session.delete(client)
    session.commit()
    log_action(session=session, username=actor.username, role=actor.role, action="DELETE_CLIENT",
               details=f"删除了客户档案: {client_name} (ID: {client_id})")
    return {"status": "success", "message": f"客户 {client_name} 已成功删除"}

@router.get("/api/clients/{client_id}/statement")
def get_client_statement(
    client_id: int,
    lang: str = "zh",
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    """下载客户对账单 PDF"""
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
        
    orders = session.exec(
        select(Order).where((Order.client_id == client_id) | (Order.client_name == client.name))
    ).all()
    from sqlalchemy import or_
    payments = session.exec(
        select(ClientPaymentRecord).where(
            or_(
                ClientPaymentRecord.client_id == client_id,
                ClientPaymentRecord.client_name == client.name
            )
        )
    ).all()
    
    pdf_bytes = generate_client_statement(client, orders, payments, lang=lang)
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=client_statement_{client_id}.pdf"}
    )

# 🌟 新增：获取客户账龄统计（未到期 / 逾期1-30天 / 逾期31-60天 / 逾期60天以上）
@router.get("/api/clients/{client_id}/aging")
def get_client_aging(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    from datetime import datetime
    from app.models import Order
    
    now = datetime.now()
    unpaid_orders = session.exec(
        select(Order)
        .where(Order.client_id == client_id)
        .where(Order.payment_status != "PAID")
    ).all()
    
    current = 0.0
    overdue_1_30 = 0.0
    overdue_31_60 = 0.0
    overdue_60_plus = 0.0
    
    for o in unpaid_orders:
        unpaid_amt = o.total_usd - o.paid_amount_usd
        if unpaid_amt <= 0: continue
        
        if not o.due_date or o.due_date >= now:
            current += unpaid_amt
        else:
            days = (now - o.due_date).days
            if days <= 30:
                overdue_1_30 += unpaid_amt
            elif days <= 60:
                overdue_31_60 += unpaid_amt
            else:
                overdue_60_plus += unpaid_amt
                
    return {
        "current": round(current, 2),
        "overdue_1_30": round(overdue_1_30, 2),
        "overdue_31_60": round(overdue_31_60, 2),
        "overdue_60_plus": round(overdue_60_plus, 2),
        "total_overdue": round(overdue_1_30 + overdue_31_60 + overdue_60_plus, 2),
        "total_unpaid": round(current + overdue_1_30 + overdue_31_60 + overdue_60_plus, 2)
    }


# 🌟 新增：获取客户对账单图片格式（用于无预览困扰的下载和发送）
@router.get("/api/clients/{client_id}/statement-image")
def get_client_statement_image(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    from fastapi.responses import StreamingResponse
    from app.services.client_statement_pdf import generate_client_statement
    
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
        
    orders = session.exec(select(Order).where(Order.client_id == client.id)).all()
    payments = session.exec(select(ClientPaymentRecord).where(ClientPaymentRecord.client_name == client.name)).all()
    
    # 1. 生成 PDF 流
    pdf_bytes = generate_client_statement(client, orders, payments, lang="es")
    
    # 2. 用 PyMuPDF 将 PDF 转为 PNG
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc.load_page(0)  # 默认取第一页（因为对账单核心都在首页）
    pix = page.get_pixmap(dpi=150) # 150 DPI 保证高清
    img_bytes = pix.tobytes("png")
    doc.close()
    
    return StreamingResponse(io.BytesIO(img_bytes), media_type="image/png")



