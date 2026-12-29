import logging
import math
logger = logging.getLogger(__name__)

import pymupdf as fitz
from datetime import date, datetime, timezone
from typing import Optional
from fastapi import Query
"""客户档案：列表 / 新增 / 还款 / 未结清订单查询。"""

from decimal import Decimal, ROUND_HALF_UP
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from app.utils.formatting import format_money_ve
from app.i18n import t
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import io
from app.services.integrity_check import compute_client_debt_drift
from app.services.client_statement_pdf import generate_client_statement
from app.services.idempotency import (
    commit_idempotent,
    operation_key,
    replay_or_conflict,
)
from sqlalchemy import and_, false, or_, func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update
import re

from app.database import get_session
from app.services.search import search_clauses
from app.services.client_movements import list_client_movements as list_client_movements_service
from app.deps import Actor, get_current_actor, RequirePermission, RequirePermissionOrRole, RequireAnyPermission, has_permission, require_admin
from app.models import (
    CashMovement,
    CashRegisterSession,
    Client,
    ClientPaymentRecord,
    ClientPaymentAllocation,
    InventoryTransaction,
    Order,
    OrderRefundRecord,
    _VENEZUELA_TZ,
)
from app.schemas import ClientPaymentPayload
from app.services.audit import audit_detail, diff_fields, log_action
from app.services.client_tax import (
    ClientTaxIdentityError,
    SPECIAL_TAX_AGENT_TYPES,
    effective_tax_agent_type,
    normalize_client_tax_identity,
)
import app.services.client_repayment as client_repay_service
import app.services.shifts as shifts
from app.services.aging import (
    get_ar_aging,
    get_client_aging as get_client_aging_as_of,
    parse_as_of,
)
import app.services.fx as fx
from app.services.config_service import is_simple_cash_mode
from app.services.receivables import business_today

router = APIRouter(tags=["客户"])

CLIENT_PII_FIELDS = ("phone", "address", "rif_or_cedula", "notes")


def _client_payload(client: Client, actor: Actor, *, mask_pii: bool = True) -> dict:
    """clients:view 只返回基础档案；clients:pii 才返回电话/地址/RIF/备注。"""
    data = client.model_dump()
    effective_type = effective_tax_agent_type(client)
    # 列表/详情也按生效身份返回，避免旧布尔 true + tax_agent_type=NONE 的
    # 历史客户在 UI 里被当成普通客户。税账本仍以 tax_agent_type 为准。
    data["tax_agent_type"] = effective_type
    data["is_special_taxpayer"] = effective_type in SPECIAL_TAX_AGENT_TYPES
    if effective_type != "SPE":
        data["spe_valid_until"] = None
    if mask_pii and not has_permission(actor, "clients:pii"):
        for field in CLIENT_PII_FIELDS:
            data[field] = ""
    # 搜索索引串里含电话/RIF，不应随档案一起下发。
    data["search_words"] = None
    return data


def _client_lookup_payload(client: Client, actor: Actor) -> dict:
    """搜索/选客用的最小身份资料。

    收银（pos:access）要区分同名客户，返回电话和 RIF；只有 clients:view
    的账号仍只拿到基础资料，避免把选客接口当成批量 PII 导出。
    """
    effective_type = effective_tax_agent_type(client)
    data = {
        "id": client.id,
        "client_code": client.client_code,
        "name": client.name,
        "store_name": client.store_name,
        "client_type": client.client_type,
        "discount_percent": client.discount_percent,
        "payment_terms": client.payment_terms,
        "debt": client.debt,
        "tax_agent_type": effective_type,
        "is_special_taxpayer": effective_type in SPECIAL_TAX_AGENT_TYPES,
    }
    if has_permission(actor, "pos:access") or has_permission(actor, "clients:pii"):
        data["phone"] = client.phone or ""
        data["rif_or_cedula"] = client.rif_or_cedula or ""
    return data


def _idempotent_repayment_response(session: Session, request_id: Optional[str]):
    if not request_id:
        return None
    existing = session.exec(
        select(ClientPaymentRecord).where(ClientPaymentRecord.request_id == request_id)
    ).first()
    if not existing:
        return None
    curr_client = session.get(Client, existing.client_id) if existing.client_id else None
    return {
        "status": "success",
        "amount_usd_equivalent": existing.amount_usd,
        "remaining_debt": curr_client.debt if curr_client else 0.0,
        "idempotent": True,
    }


@router.get("/api/clients", response_model=list[Client])
def get_clients(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    clients = session.exec(select(Client).order_by(Client.id.desc())).all()
    return [_client_payload(client, actor) for client in clients]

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

    try:
        normalize_client_tax_identity(
            client,
            legacy_boolean_fallback=(
                "tax_agent_type" not in getattr(client, "model_fields_set", set())
            ),
        )
    except ClientTaxIdentityError as exc:
        raise HTTPException(status_code=400, detail=t("CLIENT_TAX_AGENT_INVALID")) from exc

    # 服务端受控字段：新建客户不允许客户端指定 id / debt / search_words
    client.id = None
    client.debt = 0.0
    client.search_words = None

    session.add(client)
    session.flush()
    session.refresh(client)
    client_data = _client_payload(client, actor)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_CLIENT",
        details=audit_detail(
            'Nuevo cliente: {name} (RIF: {rif_or_cedula})',
            name=client.name,
            rif_or_cedula=client.rif_or_cedula,
        ),
    )
    session.commit()
    return client_data


@router.get("/api/clients/paginated")
def get_clients_paginated(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    q: Optional[str] = None,
    status: str = "ALL",
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermissionOrRole("clients:view", roles=("manager",)))
):
    """移动端专用分页接口，自带全局欠款统计；店长账户可用于手机回款选客户。"""
    from sqlalchemy import or_, func
    from app.models import Client
    
    base_query = select(Client)
    
    # 1. 搜索过滤
    if q:
        # 统一搜索：换行/横杠/重音都不影响（「J-12345678」可搜「j12345678」）
        clauses = search_clauses(Client, q)
        if clauses:
            base_query = base_query.where(and_(*clauses))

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

    debt_count_query = select(func.count(Client.id)).where(Client.debt >= 0.01)
    debt_client_count = session.exec(debt_count_query).one()

    clean_client_count = session.exec(
        select(func.count(Client.id)).where(Client.debt <= 0)
    ).one()

    client_count = session.exec(select(func.count(Client.id))).one()

    # 5. 分页查询：老板视图优先把欠款最多的客户排在最前
    query = (
        base_query.order_by(Client.debt.desc(), Client.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    clients = session.exec(query).all()

    # 6. 最近付款日期：按 client_id 聚合；老数据没有 client_id 时回退到姓名
    client_ids = [c.id for c in clients if c.id is not None]
    client_names = [c.name for c in clients if c.name]
    last_payment_by_id = {}
    last_payment_by_name = {}
    if client_ids:
        rows = session.exec(
            select(ClientPaymentRecord.client_id, func.max(ClientPaymentRecord.timestamp))
            .where(ClientPaymentRecord.client_id.in_(client_ids))
            .where(ClientPaymentRecord.voided_at.is_(None))
            .group_by(ClientPaymentRecord.client_id)
        ).all()
        last_payment_by_id = {int(cid): ts for cid, ts in rows if cid is not None}
    if client_names:
        rows = session.exec(
            select(ClientPaymentRecord.client_name, func.max(ClientPaymentRecord.timestamp))
            .where(ClientPaymentRecord.client_name.in_(client_names))
            .where(ClientPaymentRecord.voided_at.is_(None))
            .group_by(ClientPaymentRecord.client_name)
        ).all()
        last_payment_by_name = {name: ts for name, ts in rows if name}

    items = []
    for client in clients:
        item = _client_payload(client, actor)
        last_payment = last_payment_by_id.get(client.id) or last_payment_by_name.get(client.name)
        item["last_payment_date"] = (
            last_payment.strftime("%Y-%m-%d") if last_payment else None
        )
        items.append(item)

    return {
        "items": items,
        "total": total_items,
        "client_count": int(client_count),
        "total_debt": float(total_debt),
        "debt_client_count": int(debt_client_count),
        "clean_client_count": int(clean_client_count)
    }

@router.get("/api/clients/lookup")
def lookup_clients(
    q: str = "",
    limit: int = 30,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("clients:view", "pos:access")),
):
    """按名称/编号/电话/RIF 搜索客户，但只返回选客所需的最小字段。"""
    needle = (q or "").strip()
    if not needle:
        return {"items": []}
    clauses = search_clauses(Client, needle)
    if not clauses:
        return {"items": []}
    clients = session.exec(
        select(Client)
        .where(and_(*clauses))
        .order_by(Client.name.asc(), Client.id.asc())
        .limit(max(1, min(int(limit or 30), 100)))
    ).all()
    return {"items": [_client_lookup_payload(client, actor) for client in clients]}


@router.get("/api/clients/movements")
def list_client_movements(
    q: str = "",
    client_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    method: Optional[str] = None,
    operator: Optional[str] = None,
    movement_type: Optional[str] = Query(None, alias="type"),
    limit: int = 50,
    offset: int = 0,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("sales:history_all", "financial:view", "clients:manage")),
):
    """全局应收流水，供「翻账」查询。

    与单客户对账单同一口径（开票赊账 / 下单已付 / 客户还款 / 退货冲欠），
    但跨客户，可按客户、单号、日期、方式、经手人筛选；具体聚合逻辑由
    app.services.client_movements 统一提供，页面列表与导出共用。
    """
    return list_client_movements_service(
        session,
        q=q,
        client_id=client_id,
        date_from=date_from,
        date_to=date_to,
        method=method,
        operator=operator,
        movement_type=movement_type,
        limit=limit,
        offset=offset,
    )


@router.get("/api/clients/debt-drift")
def list_client_debt_drift(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """档案欠款 vs 未付订单合计：只列出对不上的客户。

    欠款必须是「还欠多少钱」这一件事，不能既有一个手填的 debt、
    又有一堆没付完的单子各说各的。这里把差异摆到台面上，
    对不上的笔数被清掉之前，报表不可信。
    口径与全库账实核对共用 compute_client_debt_drift。
    """
    items, checked_clients = compute_client_debt_drift(session)
    return {
        "items": items,
        "total": len(items),
        "checked_clients": checked_clients,
    }


@router.get("/api/clients/collections")
def get_client_collections(
    as_of: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view")),
):
    """催收工作台：欠款客户按逾期严重程度排序的清单。

    金额取 `Client.debt`（客户档案余额，带催收以它为准）；
    逾期天数与到期日取应收账龄（按订单到期日 as-of 计算）。
    只有话机资料权限（clients:pii）才下发电话，否则 WhatsApp 入口自行禁用。
    """
    try:
        as_of_date = parse_as_of(as_of)
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))

    aging = get_ar_aging(session, as_of_date)
    aging_by_client = {
        entry["client_id"]: entry
        for entry in aging.get("entities", [])
        if entry.get("client_id") is not None
    }

    clients = session.exec(
        select(Client).where(Client.debt >= 0.01).order_by(Client.debt.desc(), Client.id.desc())
    ).all()

    last_payment_map: dict[int, datetime] = {}
    name_payment_map: dict[str, datetime] = {}
    client_ids = [c.id for c in clients if c.id is not None]
    if client_ids:
        rows = session.exec(
            select(ClientPaymentRecord.client_id, func.max(ClientPaymentRecord.timestamp))
            .where(ClientPaymentRecord.client_id.in_(client_ids))
            .where(ClientPaymentRecord.voided_at.is_(None))
            .group_by(ClientPaymentRecord.client_id)
        ).all()
        last_payment_map = {int(cid): ts for cid, ts in rows if cid is not None}
    names = [c.name for c in clients if c.name]
    if names:
        rows = session.exec(
            select(ClientPaymentRecord.client_name, func.max(ClientPaymentRecord.timestamp))
            .where(ClientPaymentRecord.client_name.in_(names))
            .where(ClientPaymentRecord.voided_at.is_(None))
            .group_by(ClientPaymentRecord.client_name)
        ).all()
        name_payment_map = {name: ts for name, ts in rows if name}

    can_view_phone = has_permission(actor, "clients:pii")
    today = as_of_date.isoformat()
    items = []
    for client in clients:
        entry = aging_by_client.get(client.id) or {}
        orders = entry.get("orders") or []

        upcoming = [o for o in orders if o.get("due_date") not in (None, "N/A") and o["due_date"] >= today]
        overdue_orders = [o for o in orders if o.get("due_date") not in (None, "N/A") and o["due_date"] < today]
        next_due_date = min((o["due_date"] for o in upcoming), default=None)
        next_due_amount = round(
            sum(float(o.get("unpaid") or 0.0) for o in upcoming if o["due_date"] == next_due_date), 2
        ) if next_due_date else 0.0
        overdue_amount = float(entry.get("total_overdue") or 0.0)
        max_overdue_days = int(entry.get("max_overdue_days") or 0)

        if overdue_amount >= 0.01 or overdue_orders:
            status = "overdue"
        elif next_due_date:
            status = "upcoming"
        else:
            status = "current"

        last_payment = last_payment_map.get(client.id) or name_payment_map.get(client.name)
        items.append(
            {
                "client_id": client.id,
                "client_name": client.name,
                "store_name": client.store_name or "",
                "phone": (client.phone or "") if can_view_phone else "",
                "debt": round(float(client.debt or 0.0), 2),
                "overdue_amount": round(overdue_amount, 2),
                "max_overdue_days": max_overdue_days,
                "next_due_date": next_due_date,
                "next_due_amount": next_due_amount,
                "unpaid_order_count": len(orders),
                "last_payment_date": last_payment.strftime("%Y-%m-%d") if last_payment else None,
                "status": status,
            }
        )

    items.sort(
        key=lambda row: (
            0 if row["status"] == "overdue" else 1 if row["status"] == "upcoming" else 2,
            -row["max_overdue_days"],
            -row["debt"],
        )
    )

    total_debt = round(sum(row["debt"] for row in items), 2)
    total_overdue = round(sum(row["overdue_amount"] for row in items), 2)
    return {
        "as_of": today,
        "currency": "USD",
        "total_debt": total_debt,
        "total_overdue": total_overdue,
        "client_count": len(items),
        "overdue_client_count": sum(1 for row in items if row["status"] == "overdue"),
        "upcoming_client_count": sum(1 for row in items if row["status"] == "upcoming"),
        "phone_visible": can_view_phone,
        "items": items,
    }


@router.get("/api/clients/{client_id}/invoice-profile")
def get_client_invoice_profile(
    client_id: int,
    response: Response,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("pos:access", "clients:pii")),
):
    """POS 开票用的单客户最小资料：只给名称和 RIF，不返回电话/地址。

    仅收银（pos:access）或有 PII 权限的账号可读；只有 clients:view 不能靠
    遍历 client_id 批量拿 RIF。响应不缓存，避免开票资料留在共享代理缓存里。
    """
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
    response.headers["Cache-Control"] = "no-store, private"
    return {
        "id": client.id,
        "name": client.name,
        "store_name": client.store_name,
        "rif_or_cedula": client.rif_or_cedula or "",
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
    return _client_payload(client, actor)

@router.get("/api/clients/{client_id}/edit-profile")
def get_client_edit_profile(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("clients:manage", "clients:edit")),
):
    """编辑弹窗专用完整档案。

    列表/选客接口会脱敏，编辑时若拿脱敏值回写会把电话/地址/备注清空；
    这里要求 clients:edit，返回可编辑字段，但不下发欠款之外的财务流水。
    """
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
    effective_type = effective_tax_agent_type(client)
    return {
        "id": client.id,
        "client_code": client.client_code,
        "name": client.name,
        "store_name": client.store_name,
        "client_type": client.client_type,
        "phone": client.phone or "",
        "address": client.address or "",
        "rif_or_cedula": client.rif_or_cedula or "",
        "notes": client.notes or "",
        "credit_limit": client.credit_limit,
        "discount_percent": client.discount_percent,
        "payment_terms": client.payment_terms,
        "tax_agent_type": effective_type,
        "spe_valid_until": (
            client.spe_valid_until.isoformat()
            if effective_type == "SPE" and client.spe_valid_until
            else None
        ),
        "is_special_taxpayer": effective_type in SPECIAL_TAX_AGENT_TYPES,
    }


@router.put("/api/clients/{client_id}")
def update_client(
    client_id: int,
    client_data: Client, # 直接使用 Client 模型接收前端传来的数据
    actor: Actor = Depends(RequireAnyPermission("clients:manage", "clients:edit")),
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

    # 4. 税务身份：旧前端只传 is_special_taxpayer，不能因为没传新字段
    # 就把库里的细分身份清空；显式传了 tax_agent_type 时以新字段为准。
    provided = set(getattr(client_data, "model_fields_set", set()))
    if "tax_agent_type" not in provided:
        if "is_special_taxpayer" in provided:
            existing_type = effective_tax_agent_type(db_client)
            if client_data.is_special_taxpayer:
                client_data.tax_agent_type = (
                    existing_type if existing_type in SPECIAL_TAX_AGENT_TYPES else "SPE"
                )
            else:
                client_data.tax_agent_type = "NONE"
        else:
            client_data.tax_agent_type = db_client.tax_agent_type
    if "is_special_taxpayer" not in provided:
        client_data.is_special_taxpayer = db_client.is_special_taxpayer
    if "spe_valid_until" not in provided:
        client_data.spe_valid_until = db_client.spe_valid_until

    try:
        normalize_client_tax_identity(
            client_data,
            legacy_boolean_fallback=("tax_agent_type" not in provided),
        )
    except ClientTaxIdentityError as exc:
        raise HTTPException(status_code=400, detail=t("CLIENT_TAX_AGENT_INVALID")) from exc

    # 5. 更新数据
    # 审计要回答「改了什么」：先拍一份会变的字段，改完再 diff。
    tracked = ("name", "client_code", "store_name", "client_type", "discount_percent",
               "phone", "address", "rif_or_cedula", "notes", "credit_limit", "payment_terms",
               "is_special_taxpayer", "tax_agent_type", "spe_valid_until")
    before_snapshot = {k: getattr(db_client, k, None) for k in tracked}

    db_client.name = client_data.name
    db_client.client_code = client_data.client_code  # 🌟 补上客户编号更新
    db_client.store_name = client_data.store_name 
    db_client.client_type = client_data.client_type
    db_client.discount_percent = client_data.discount_percent
    db_client.phone = client_data.phone
    db_client.address = client_data.address
    db_client.rif_or_cedula = client_data.rif_or_cedula
    db_client.notes = client_data.notes
    db_client.credit_limit = client_data.credit_limit
    db_client.payment_terms = client_data.payment_terms  # 🌟 补上账期天数更新
    db_client.is_special_taxpayer = client_data.is_special_taxpayer
    db_client.tax_agent_type = client_data.tax_agent_type
    db_client.spe_valid_until = client_data.spe_valid_until
    
    # 注意：debt（欠款）不能直接让前端随意修改，所以这里不要更新 debt 字段

    # 6. 保存并记录日志（同事务：审计失败则整个更新回滚）
    session.add(db_client)
    session.flush()
    after_snapshot = {k: getattr(db_client, k, None) for k in tracked}
    changed_before, changed_after = diff_fields(before_snapshot, after_snapshot)
    log_action(
        session=session, 
        username=actor.username, 
        role=actor.role, 
        action="UPDATE_CLIENT",
        details=audit_detail('Cliente actualizado: {name} (ID: {id})', name=db_client.name, id=db_client.id),
        before=changed_before,
        after=changed_after,
    )
    session.commit()
    session.refresh(db_client)
    return _client_payload(db_client, actor, mask_pii=False)


@router.post("/api/clients/repay")
def client_repayment(
    payload: ClientPaymentPayload,
    request: Request,  # 🌟 注入 Request 对象
    actor: Actor = Depends(RequirePermission("fiado:pay")),
    session: Session = Depends(get_session),
):
    header_req_id = (request.headers.get("X-Request-Id") or "").strip() or None
    req_id = (payload.request_id or header_req_id or "").strip() or None
    idem_key = operation_key("client_repayment", req_id)
    try:
        replayed = replay_or_conflict(session, idem_key, "client_repayment", payload)
        if replayed is not None:
            return replayed
        # 兼容旧版本只传 header 的还款记录
        if header_req_id:
            cached = _idempotent_repayment_response(session, header_req_id)
            if cached is not None:
                return cached

        # 1. 获取客户
        client = client_repay_service.resolve_client(session, payload)
        
        # 2. 计算折合美元总额
        # 汇率优先取收银员手输的那一个：委内瑞拉实际收 Bs 的价可能是 BCV，
        # 也可能是黑市价，只有经手人知道这笔按哪个价成交。
        # 没填才回落当日 BCV，并沿用「不可用/已过期就拒绝」的门禁。
        if payload.bcv_rate is not None and not math.isfinite(float(payload.bcv_rate)):
            raise HTTPException(status_code=400, detail="La tasa indicada es inválida.")
        manual_rate = Decimal(str(payload.bcv_rate)) if payload.bcv_rate else Decimal("0")
        if manual_rate > 0:
            if manual_rate > Decimal("1000000000"):
                raise HTTPException(status_code=400, detail="La tasa indicada es inválida.")
            bcv_rate = manual_rate
        else:
            rate_snapshot = fx.get_effective_rate(session=session)
            if rate_snapshot.rate <= 0 or getattr(rate_snapshot, "stale", False):
                raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))
            bcv_rate = rate_snapshot.rate
        amount_usd_eq = client_repay_service.calculate_amount_usd_eq(payload, bcv_rate)
        # 低于 1 分的回款只会在流水里留噪音记录，直接拒绝。
        if amount_usd_eq < Decimal("0.01"):
            raise HTTPException(status_code=400, detail=t("REPAYMENT_AMOUNT_POSITIVE"))

        # 手改核销：前端把「这一笔钱冲哪几张单、各冲多少」整表传上来，
        # 后端只做校验，不再自作主张改顺序。
        manual_allocs = (
            [item.model_dump() for item in payload.allocations]
            if payload.allocations
            else None
        )

        # Claim the unique request ID before changing debt so concurrent retries
        # cannot both apply the same payment.
        # 收款必须落到已开启的钱箱：没开班就 409，让收银员先点钞开班，
        # 不再自动建班次（否则上一班实盘被当成本班期初，事后无从追溯）。
        # 极简模式（simple）：没有当日本人的 OPEN 班次时允许 shift=None 正常收款。
        if is_simple_cash_mode(session):
            shift = shifts.simple_mode_shift_for_sale(session, actor.username)
        else:
            shift = shifts.require_open_shift(session, actor.username)
            if shift is not None and (shift.opened_at or "")[:10] != business_today().strftime("%Y-%m-%d"):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Hay una caja abierta de un día anterior. "
                        "Realice el cierre de esa caja antes de registrar el pago."
                    ),
                )
        payment_record, log_details = client_repay_service.build_payment_record_and_log(
            payload, client, amount_usd_eq, bcv_rate,
            shift_id=shift.id if shift else None,
            operator=actor.username,
        )
        payment_record.request_id = req_id
        session.add(payment_record)
        session.flush()

        # 3. 核销订单：FIFO 自动，或按收银员手改的分配表
        applied_usd = client_repay_service.allocate_payment_to_orders(
            session, client, amount_usd_eq, payload.target_order_id,
            payment_record=payment_record,
            manual_allocations=manual_allocs,
        )

        # 期初欠款（建账时直接录的 debt，没有对应单据）没有可核销的订单，
        # 这类还款只能直接冲客户级欠款；只要不超额就不算多收。
        if (
            applied_usd <= Decimal("0.00")
            and manual_allocs is None
            and amount_usd_eq <= Decimal(str(client.debt))
        ):
            applied_usd = amount_usd_eq

        # 4. 没冲掉的部分当场退现：钱进了抽屉又出去，两边都得留痕。
        change_usd = amount_usd_eq - applied_usd
        if change_usd < Decimal("0.00"):
            change_usd = Decimal("0.00")
        change_method = ""
        if change_usd > Decimal("0.005"):
            change_method = (payload.change_method or "").strip().upper()
            if change_method not in ("CASH_USD", "CASH_BS"):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Sobran "
                        f"${change_usd.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)} "
                        "sin aplicar a ninguna factura: indique si el vuelto se entrega "
                        "en efectivo USD o en bolívares."
                    ),
                )
        else:
            change_usd = Decimal("0.00")

        payment_record.change_usd = float(change_usd)
        payment_record.change_method = change_method
        session.add(payment_record)

        if change_usd > Decimal("0.00") and shift is not None:
            if change_method == "CASH_BS":
                change_amount = (change_usd * Decimal(str(bcv_rate))).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                change_currency = "BS"
            else:
                change_amount = change_usd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                change_currency = "USD"
            session.add(CashMovement(
                shift_id=shift.id,
                movement_type="CASH_OUT",
                amount=float(change_amount),
                currency=change_currency,
                exchange_rate=float(bcv_rate),
                reference=f"VUELTO PAGO {payment_record.id}",
                notes=f"Vuelto a {client.name} por pago con excedente",
                created_by=actor.username,
            ))

        # 5. 原子扣减欠款：只扣真正冲掉的金额，找零不算还款
        if applied_usd > Decimal("0.00"):
            client_repay_service.deduct_debt_atomic(session, client, applied_usd)

        session.flush()
        session.refresh(client)
        result = {
            "status": "success",
            "amount_usd_equivalent": float(amount_usd_eq),
            "applied_usd": float(applied_usd),
            "change_usd": float(change_usd),
            "change_method": change_method,
            "remaining_debt": client.debt,
            "bcv_rate": float(bcv_rate),
        }
        log_action(
            session=session, username=actor.username, role=actor.role,
            action="CLIENT_REPAYMENT",
            details=log_details,
        )
        result, replayed = commit_idempotent(
            session, idem_key, "client_repayment", payload, result
        )
        if replayed:
            return result

    except IntegrityError:
        session.rollback()
        # Concurrent same-request_id retry: first commit may now be visible.
        replayed = replay_or_conflict(session, idem_key, "client_repayment", payload)
        if replayed is not None:
            return replayed
        if header_req_id:
            cached = _idempotent_repayment_response(session, header_req_id)
            if cached is not None:
                return cached
        raise HTTPException(status_code=409, detail=t("CLIENT_REPAY_FAILED"))
    except HTTPException:
        session.rollback()
        # Waiting on the order row locks can leave the second request seeing the
        # debt already paid (400 debt exceeded / 409). If it was the same
        # request_id, return the first response instead of an idempotency error.
        replayed = replay_or_conflict(session, idem_key, "client_repayment", payload)
        if replayed is not None:
            return replayed
        raise
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ 客户还款发生严重异常: {e}")
        raise HTTPException(status_code=500, detail=t("PAYMENT_INTERNAL_ERROR"))

    return result


class ClientPaymentVoidPayload(BaseModel):
    reason: str = Field(..., min_length=3, max_length=255)


@router.post("/api/clients/payments/{payment_id}/void")
def void_client_payment(
    payment_id: int,
    payload: ClientPaymentVoidPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(require_admin),
):
    """作废/红冲一笔客户回款（仅管理员；保留记录，不物理删除）。

    同一事务内：标记作废 + 恢复客户欠款 + 冲回订单核销与付款状态 +
    删除该笔回款派生的找零现金流水 + 写审计日志。已关班的历史快照不重写，
    但实时汇总、账龄、报表都会按 voided_at IS NULL 自动排除这笔回款。
    """
    reason = (payload.reason or "").strip()
    if len(reason) < 3:
        raise HTTPException(status_code=400, detail="Indique el motivo de anulación (mínimo 3 caracteres).")

    payment = session.exec(
        select(ClientPaymentRecord)
        .where(ClientPaymentRecord.id == payment_id)
        .with_for_update()
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Cobro no encontrado.")
    if payment.voided_at is not None:
        raise HTTPException(status_code=409, detail="Este cobro ya fue anulado.")

    allocations = session.exec(
        select(ClientPaymentAllocation)
        .where(ClientPaymentAllocation.payment_id == payment.id)
        .order_by(ClientPaymentAllocation.order_id.asc(), ClientPaymentAllocation.id.asc())
    ).all()

    order_map: dict[int, Order] = {}
    if allocations:
        order_ids = sorted({int(a.order_id) for a in allocations})
        orders = session.exec(
            select(Order)
            .where(Order.id.in_(order_ids))
            .order_by(Order.id.asc())
            .with_for_update()
        ).all()
        order_map = {int(o.id): o for o in orders}
        if any(oid not in order_map for oid in order_ids):
            raise HTTPException(
                status_code=409,
                detail="No se encontraron todas las facturas aplicadas; no se puede anular con seguridad.",
            )
        refund_count = int(
            session.exec(
                select(func.count())
                .select_from(OrderRefundRecord)
                .where(OrderRefundRecord.order_id.in_(order_ids))
            ).one()
            or 0
        )
        if refund_count or any(
            (order.status or "").upper() in ("REFUNDED", "CANCELLED")
            for order in order_map.values()
        ):
            raise HTTPException(
                status_code=409,
                detail="No se puede anular un cobro aplicado a una factura con devolución registrada.",
            )

    if payment.client_id is not None:
        client = session.exec(
            select(Client).where(Client.id == payment.client_id).with_for_update()
        ).first()
        if not client:
            raise HTTPException(status_code=409, detail="No se encontró el cliente de este cobro.")
    else:
        candidates = session.exec(
            select(Client).where(Client.name == payment.client_name).with_for_update()
        ).all()
        if len(candidates) != 1:
            raise HTTPException(
                status_code=409,
                detail="No se pudo identificar de forma única al cliente de este cobro.",
            )
        client = candidates[0]

    debt_before = round(float(client.debt or 0.0), 2)
    allocated_sum = Decimal("0.00")
    reverted_orders = []
    allocation_snapshot = []
    for allocation in allocations:
        amount = Decimal(str(allocation.amount_usd or 0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if amount <= Decimal("0.00"):
            continue
        order = order_map[int(allocation.order_id)]
        paid_before = round(float(order.paid_amount_usd or 0.0), 2)
        new_paid = Decimal(str(paid_before)) - amount
        if new_paid < Decimal("0.00"):
            new_paid = Decimal("0.00")
        new_paid = new_paid.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total = Decimal(str(order.total_usd or 0.0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if (order.status or "").upper() not in ("REFUNDED", "CANCELLED"):
            if new_paid + Decimal("0.005") >= total:
                order.payment_status = "PAID"
            elif new_paid > Decimal("0.005"):
                order.payment_status = "PARTIAL"
            else:
                order.payment_status = "UNPAID"
        order.paid_amount_usd = float(new_paid)
        session.add(order)
        allocated_sum += amount
        allocation_snapshot.append({
            "order_id": order.id,
            "order_no": order.order_no,
            "amount_usd": float(amount),
        })
        reverted_orders.append({
            "order_id": order.id,
            "order_no": order.order_no,
            "amount_reverted_usd": float(amount),
            "paid_before_usd": paid_before,
            "paid_after_usd": float(new_paid),
            "payment_status": order.payment_status,
        })

    if allocated_sum > Decimal("0.00"):
        restored_usd = allocated_sum
    else:
        # 没有核销明细（例如早期直接冲客户级欠款的回款）：按实际冲欠金额恢复。
        restored_usd = Decimal(str(payment.amount_usd or 0)) - Decimal(str(payment.change_usd or 0))
        if restored_usd < Decimal("0.00"):
            restored_usd = Decimal("0.00")
        restored_usd = restored_usd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    new_debt = (Decimal(str(client.debt or 0)) + restored_usd).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    client.debt = float(new_debt)
    session.add(client)

    voided_at = datetime.now(timezone.utc).replace(tzinfo=None)
    payment.voided_at = voided_at
    payment.voided_by = actor.username
    payment.void_reason = reason
    session.add(payment)

    # 回款多收找零会在班次里留一条 CASH_OUT（VUELTO PAGO <id>）；作废时同步撤销，
    # 否则实时班次汇总会出现「回款没了、找零还在出账」的单边残差。
    change_ref = f"VUELTO PAGO {payment.id}"
    change_stmt = select(CashMovement).where(
        CashMovement.movement_type == "CASH_OUT",
        CashMovement.reference == change_ref,
    )
    if payment.shift_id is not None:
        change_stmt = change_stmt.where(CashMovement.shift_id == payment.shift_id)
    change_movements = session.exec(change_stmt).all()
    removed_change_movements = [
        {
            "id": movement.id,
            "shift_id": movement.shift_id,
            "amount": float(movement.amount or 0),
            "currency": movement.currency,
            "reference": movement.reference,
        }
        for movement in change_movements
    ]
    for movement in change_movements:
        session.delete(movement)

    session.flush()

    shift = session.get(CashRegisterSession, payment.shift_id) if payment.shift_id else None
    shift_open = bool(shift and shift.status == "OPEN")
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="VOID_CLIENT_PAYMENT",
        details=(
            audit_detail(
                'Cobro anulado (ID:{id}) cliente {client_name}: ${v}; motivo: {reason}',
                id=payment.id,
                client_name=payment.client_name,
                v=format_money_ve(float(payment.amount_usd or 0)),
                reason=reason,
            )
        ),
        before={
            "voided": False,
            "amount_usd": float(payment.amount_usd or 0),
            "change_usd": float(payment.change_usd or 0),
            "client_id": client.id,
            "client_debt_usd": debt_before,
            "allocations": allocation_snapshot,
            "shift_id": payment.shift_id,
        },
        after={
            "voided": True,
            "voided_by": actor.username,
            "void_reason": reason,
            "voided_at": voided_at.isoformat(),
            "restored_debt_usd": float(restored_usd),
            "client_debt_usd": client.debt,
            "reverted_orders": reverted_orders,
            "removed_change_movements": removed_change_movements,
            "shift_id": payment.shift_id,
            "shift_open": shift_open,
        },
    )
    session.commit()

    return {
        "status": "success",
        "payment_id": payment.id,
        "restored_debt_usd": float(restored_usd),
        "remaining_debt": client.debt,
        "shift_id": payment.shift_id,
        "shift_open": shift_open,
        "voided_at": voided_at.isoformat(),
    }


@router.get("/api/clients/analytics/debt-summary")
def get_debt_summary(
    limit: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view"))
):
    total_debt = session.exec(select(func.sum(Client.debt)).where(Client.debt > 0)).one() or 0.0
    payments_total = int(
        session.exec(
            select(func.count())
            .select_from(ClientPaymentRecord)
            .where(ClientPaymentRecord.voided_at.is_(None))
        ).one()
        or 0
    )
    
    # 获取最近还款记录流水（最多 100 条，首页默认展示 20 条、查看更多每次 +20）
    recent_payments = session.exec(
        select(ClientPaymentRecord)
        .where(ClientPaymentRecord.voided_at.is_(None))
        .order_by(ClientPaymentRecord.id.desc())
        .limit(100)
    ).all()
    
    total_repaid_usd = sum(p.amount_usd for p in recent_payments[:50])

    return {
        "total_debt_usd": float(total_debt),
        "recent_repaid_usd": float(total_repaid_usd),
        "recent_payments_total": payments_total,
        "recent_payments": [
            {
                "id": p.id,
                "client_name": p.client_name,
                "amount_usd": p.amount_usd,
                "payment_method": p.payment_method,
                "reference_no": p.reference_no or "",
                "timestamp": p.timestamp,
            }
            for p in recent_payments[:limit]
        ]
    }

@router.get("/api/clients/{client_name}/unpaid-orders")
def get_client_unpaid_orders(
    client_name: str, 
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("sales:history_all", "financial:view", "clients:manage"))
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
        .where(ClientPaymentRecord.voided_at.is_(None))
        .order_by(ClientPaymentRecord.id.desc())
    ).all()

    return {"transactions": transactions, "payments": payments}


@router.get("/api/clients/{client_id}/open-orders")
def get_client_open_orders(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(
        RequireAnyPermission("fiado:pay", "sales:history_all", "financial:view", "clients:manage")
    ),
):
    """客户未付清单据。

    收款面板按单收款时，用它带出该单开票时的汇率（Order.bcv_rate），
    让经手人一眼看到「当时按多少开的票」，而不是自己回忆。
    """
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))

    orders = session.exec(
        select(Order)
        .where(Order.client_id == client_id)
        .where(Order.payment_status != "PAID")
        .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
        .order_by(Order.id.asc())
    ).all()

    refunded_debt = {}
    order_ids = [o.id for o in orders]
    if order_ids:
        for record in session.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id.in_(order_ids))
        ).all():
            refunded_debt[record.order_id] = refunded_debt.get(record.order_id, 0.0) + float(
                record.reversed_debt_usd or 0
            )

    items = []
    for order in orders:
        unpaid = (
            float(order.total_usd or 0)
            - float(order.paid_amount_usd or 0)
            - refunded_debt.get(order.id, 0.0)
        )
        if unpaid <= 0.005:
            continue
        # Order.created_at 入库时就是委内瑞拉本地时间，不能再当 UTC 减 4 小时，
        # 否则凌晨开出的单会显示成前一天。
        order_date = order.created_at.date() if order.created_at else None
        items.append(
            {
                "id": order.id,
                "order_no": order.order_no,
                "date": order_date.isoformat() if order_date else None,
                "due_date": order.due_date.isoformat() if order.due_date else None,
                "total_usd": round(float(order.total_usd or 0), 2),
                "unpaid_usd": round(unpaid, 2),
                "bcv_rate": round(float(order.bcv_rate or 0), 4),
            }
        )

    # 与 FIFO 核销同口径：到期日早的排前面，没到期日的放最后。
    items.sort(key=lambda item: (item["due_date"] is None, item["due_date"] or "", item["id"]))
    return {"client_id": client_id, "orders": items}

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
    if client.debt > 0:
        raise HTTPException(
            status_code=400,
            detail=t("CLIENT_HAS_DEBT", amount=format_money_ve(client.debt)),
        )
    client_orders = session.exec(select(Order).where(Order.client_id == client_id)).all()
    if any(o.status != "OPENING" for o in client_orders):
        raise HTTPException(status_code=400, detail=t("CLIENT_HAS_ORDERS"))

    payments = session.exec(select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == client_id)).all()
    payment_ids = [p.id for p in payments]
    if payment_ids:
        for allocation in session.exec(select(ClientPaymentAllocation).where(ClientPaymentAllocation.payment_id.in_(payment_ids))).all():
            session.delete(allocation)
        # 先落核销删除，避免 FK 在同一次 flush 里先删主档。
        session.flush()
    for order in client_orders:
        session.delete(order)
    for payment in payments:
        session.delete(payment)
    session.flush()
    session.delete(client)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="DELETE_CLIENT",
        details=audit_detail(
            'Perfil de cliente eliminado: {client_name} (ID: {client_id})',
            client_name=client_name,
            client_id=client_id,
        ),
    )
    session.commit()
    return {"status": "success", "message": f"客户 {client_name} 已成功删除"}

@router.get("/api/clients/{client_id}/statement")
def get_client_statement(
    client_id: int,
    lang: str = "es",
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:pii"))
):
    """下载客户对账单 PDF"""
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
        
    orders = session.exec(
        select(Order).where(
            (Order.client_id == client_id)
            | ((Order.client_id.is_(None)) & (Order.client_name == client.name))
        )
    ).all()
    payments = session.exec(
        select(ClientPaymentRecord).where(
            (ClientPaymentRecord.client_id == client_id)
            | (
                (ClientPaymentRecord.client_id.is_(None))
                & (ClientPaymentRecord.client_name == client.name)
            )
        )
    ).all()
    
    from app.services.print_templates import template_layout
    pdf_bytes = generate_client_statement(client, orders, payments, lang=lang, db_session=session, layout=template_layout(session, "client_statement", "a4"))
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=client_statement_{client_id}.pdf"}
    )


@router.get("/api/clients/{client_id}/statement-data")
def get_client_statement_data(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("sales:history_all", "financial:view", "clients:manage")),
):
    """Return a chronological customer debt ledger as JSON."""
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))

    orders = session.exec(
        select(Order).where(
            (Order.client_id == client_id)
            | ((Order.client_id.is_(None)) & (Order.client_name == client.name))
        )
    ).all()
    payments = session.exec(
        select(ClientPaymentRecord).where(
            (ClientPaymentRecord.client_id == client_id)
            | (
                (ClientPaymentRecord.client_id.is_(None))
                & (ClientPaymentRecord.client_name == client.name)
            )
        )
    ).all()
    order_ids = [item.id for item in orders if item.id is not None]
    refund_filter = OrderRefundRecord.client_id == client_id
    if order_ids:
        refund_filter = or_(refund_filter, OrderRefundRecord.order_id.in_(order_ids))
    refunds = session.exec(
        select(OrderRefundRecord).where(refund_filter)
    ).all()

    transactions = []

    def utc_timestamp(value, source_timezone):
        if value.tzinfo is None:
            value = value.replace(tzinfo=source_timezone)
        return value.astimezone(timezone.utc)

    for order in orders:
        timestamp = utc_timestamp(order.created_at, _VENEZUELA_TZ)
        transactions.append({
            "timestamp": timestamp.isoformat(),
            "type": "ORDER_CHARGE",
            "reference": order.order_no,
            "amount_usd": round(order.total_usd, 2),
            "balance_change_usd": round(order.total_usd, 2),
            "_sort_timestamp": timestamp,
            "_sort_order": 0,
        })
        paid_at_sale = round(order.paid_at_sale_usd or 0.0, 2)
        if paid_at_sale > 0:
            transactions.append({
                "timestamp": timestamp.isoformat(),
                "type": "POS_PAYMENT",
                "reference": order.order_no,
                "amount_usd": paid_at_sale,
                "balance_change_usd": -paid_at_sale,
                "_sort_timestamp": timestamp,
                "_sort_order": 1,
            })

    for payment in payments:
        timestamp = utc_timestamp(payment.timestamp, timezone.utc)
        is_voided = payment.voided_at is not None
        transactions.append({
            "timestamp": timestamp.isoformat(),
            "type": "CLIENT_REPAYMENT",
            "reference": payment.reference_no or f"PAY-{payment.id}",
            "payment_id": payment.id,
            "amount_usd": round(payment.amount_usd, 2),
            "change_usd": round(float(payment.change_usd or 0), 2),
            "change_method": payment.change_method or "",
            "payment_method": payment.payment_method,
            "notes": payment.notes,
            # 这笔还款实际使用的汇率（手输 BCV 或黑市价），供对账单核对。
            "bcv_rate": payment.bcv_rate,
            "original_currency": payment.original_currency,
            "original_amount": payment.original_amount,
            # 找零没有冲欠款：余额只减实收净额；作废回款不再影响余额。
            "balance_change_usd": 0.0 if is_voided else -round(payment.amount_usd - float(payment.change_usd or 0), 2),
            "voided": is_voided,
            "status": "VOIDED" if is_voided else "ACTIVE",
            "voided_at": payment.voided_at.isoformat() if payment.voided_at else None,
            "voided_by": payment.voided_by,
            "void_reason": payment.void_reason,
            "_sort_timestamp": timestamp,
            "_sort_order": 2,
        })

    for refund in refunds:
        order = next((item for item in orders if item.id == refund.order_id), None)
        timestamp = utc_timestamp(refund.created_at, _VENEZUELA_TZ)
        transactions.append({
            "timestamp": timestamp.isoformat(),
            "type": "ORDER_REFUND",
            "reference": order.order_no if order else f"ORDER-{refund.order_id}",
            "amount_usd": round(refund.refund_amount_usd, 2),
            "returned_paid_usd": round(refund.returned_paid_usd, 2),
            "reversed_debt_usd": round(refund.reversed_debt_usd, 2),
            "balance_change_usd": -round(refund.reversed_debt_usd, 2),
            "_sort_timestamp": timestamp,
            "_sort_order": 3,
        })

    transactions.sort(
        key=lambda item: (
            item["_sort_timestamp"],
            item["_sort_order"],
            item["reference"],
        )
    )
    balance = 0.0
    for transaction in transactions:
        balance = round(balance + transaction["balance_change_usd"], 2)
        transaction["balance_after_usd"] = balance
        transaction.pop("_sort_timestamp")
        transaction.pop("_sort_order")

    stored_debt = round(client.debt, 2)
    return {
        "client_id": client.id,
        "currency": "USD",
        "opening_balance_usd": 0.0,
        "transactions": transactions,
        "closing_balance_usd": balance,
        "stored_debt_usd": stored_debt,
        "balance_difference_usd": round(balance - stored_debt, 2),
    }

@router.get("/api/clients/{client_id}/payments")
def get_client_payments(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:view")),
):
    """客户历史收款记录（移动端客户详情使用）。"""
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
    payments = session.exec(
        select(ClientPaymentRecord)
        .where(
            (ClientPaymentRecord.client_id == client_id)
            | (
                (ClientPaymentRecord.client_id.is_(None))
                & (ClientPaymentRecord.client_name == client.name)
            )
        )
        .order_by(ClientPaymentRecord.id.desc())
    ).all()
    return payments


# 🌟 新增：获取客户账龄统计（未到期 / 逾期1-30天 / 逾期31-60天 / 逾期60天以上）
@router.get("/api/clients/{client_id}/aging")
def get_client_aging(
    client_id: int,
    as_of: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("sales:history_all", "financial:view", "clients:manage")),
):
    """客户应收账龄；as_of 为委内瑞拉业务截止日，缺省今天。"""
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
    try:
        as_of_date = parse_as_of(as_of)
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return get_client_aging_as_of(session, client_id, as_of_date)


# 🌟 新增：获取客户对账单图片格式（用于无预览困扰的下载和发送）
@router.get("/api/clients/{client_id}/statement-image")
def get_client_statement_image(
    client_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("clients:pii"))
):
    from fastapi.responses import StreamingResponse
    from app.services.client_statement_pdf import generate_client_statement
    
    client = session.get(Client, client_id)
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
        
    orders = session.exec(
        select(Order).where(
            (Order.client_id == client.id)
            | ((Order.client_id.is_(None)) & (Order.client_name == client.name))
        )
    ).all()
    payments = session.exec(
        select(ClientPaymentRecord).where(
            (ClientPaymentRecord.client_id == client.id)
            | (
                (ClientPaymentRecord.client_id.is_(None))
                & (ClientPaymentRecord.client_name == client.name)
            )
        )
    ).all()
    
    # 1. 生成 PDF 流
    from app.services.print_templates import template_layout
    pdf_bytes = generate_client_statement(client, orders, payments, lang="es", db_session=session, layout=template_layout(session, "client_statement", "a4"))
    
    # 2. 用 PyMuPDF 将 PDF 转为 PNG
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc.load_page(0)  # 默认取第一页（因为对账单核心都在首页）
    pix = page.get_pixmap(dpi=150) # 150 DPI 保证高清
    img_bytes = pix.tobytes("png")
    doc.close()
    
    return StreamingResponse(io.BytesIO(img_bytes), media_type="image/png")
