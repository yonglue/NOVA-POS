"""报表中心 API：按模块返回表格数据和汇总卡片。"""

from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, get_current_actor
from app.i18n import t
from app.services.report_center import (
    REPORT_SECTIONS,
    SECTION_PERMISSIONS,
    TITLES,
    actor_allowed,
    collect_section,
)
from app.services.data_visibility import can_read_cost, sanitize_report_payload
from app.services.order_money import order_collected_expr
from app.services.report_analysis import collect_analysis, get_catalog, list_report_operators
from app.services.report_drill import get_product_movements
from app.services.report_filters import build_filter_dict, get_filter_definitions
from app.models import Order, OrderItem

router = APIRouter(tags=["报表中心"])


def _actor_allowed(actor: Actor, section: str) -> bool:
    return actor_allowed(actor.role, actor.permissions, section)


def _build_filters(
    *,
    operator: str = "",
    supplier_id: Optional[int] = None,
    status: str = "",
    payment_status: str = "",
    category: str = "",
    brand: str = "",
    stock_status: str = "",
    client_type: str = "",
    debt_status: str = "",
    payment_method: str = "",
    username: str = "",
    action: str = "",
) -> dict[str, str]:
    return build_filter_dict(
        operator=operator,
        supplier_id=supplier_id,
        status=status,
        payment_status=payment_status,
        category=category,
        brand=brand,
        stock_status=stock_status,
        client_type=client_type,
        debt_status=debt_status,
        payment_method=payment_method,
        username=username,
        action=action,
    )


@router.get("/api/reports/center/financial-daily")
def get_financial_daily(
    start_date: str = Query(...),
    end_date: str = Query(...),
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """Finanzas 按日聚合：净销售、实收、成本、毛利和支付方式。

    订单量到几十万时，前端不能再拉全量订单自己算；这里直接由数据库按日聚合。
    """
    if not _actor_allowed(actor, "summary"):
        raise HTTPException(status_code=403, detail=t("AUTH_PERMISSION_MISSING", permission="financial:view"))
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    if end < start:
        raise HTTPException(status_code=400, detail="Rango de fechas inválido")
    end_exclusive = end + timedelta(days=1)

    revenue_rows = session.exec(
        select(
            func.date(Order.created_at),
            func.count(Order.id),
            func.coalesce(func.sum(Order.base_amount_usd), 0.0),
            func.coalesce(func.sum(order_collected_expr()), 0.0),
        )
        .where(Order.status == "COMPLETED")
        .where(Order.created_at >= start, Order.created_at < end_exclusive)
        .group_by(func.date(Order.created_at))
    ).all()
    revenue_by_day = {
        str(day)[:10]: {
            "orders": int(count or 0),
            "revenue_net": float(revenue or 0.0),
            "collected": float(collected or 0.0),
        }
        for day, count, revenue, collected in revenue_rows
    }

    cost_rows = session.exec(
        select(
            func.date(Order.created_at),
            func.coalesce(func.sum(OrderItem.cost_price_usd * OrderItem.quantity), 0.0),
        )
        .join(OrderItem, OrderItem.order_id == Order.id)
        .where(Order.status == "COMPLETED")
        .where(Order.created_at >= start, Order.created_at < end_exclusive)
        .group_by(func.date(Order.created_at))
    ).all()
    cost_by_day = {str(day)[:10]: float(cost or 0.0) for day, cost in cost_rows}

    payment_rows = session.exec(
        select(
            Order.payment_method,
            func.count(Order.id),
            func.coalesce(func.sum(order_collected_expr()), 0.0),
        )
        .where(Order.status == "COMPLETED")
        .where(Order.created_at >= start, Order.created_at < end_exclusive)
        .group_by(Order.payment_method)
    ).all()

    days = []
    cursor = start.date()
    while cursor <= end.date():
        key = cursor.isoformat()
        revenue = revenue_by_day.get(key, {})
        cost = cost_by_day.get(key, 0.0)
        net = float(revenue.get("revenue_net", 0.0))
        gross = net - cost
        days.append({
            "date": key,
            "orders": int(revenue.get("orders", 0)),
            "revenue_net": round(net, 2),
            "collected": round(float(revenue.get("collected", 0.0)), 2),
            "cost": round(cost, 2),
            "gross_profit": round(gross, 2),
            "margin": round(gross / net * 100, 2) if net > 0 else 0.0,
        })
        cursor += timedelta(days=1)

    return {
        "start_date": start.date().isoformat(),
        "end_date": end.date().isoformat(),
        "days": days,
        "payments": [
            {
                "method": method or "CASH_USD",
                "count": int(count or 0),
                "amount_usd": round(float(amount or 0.0), 2),
            }
            for method, count, amount in payment_rows
        ],
    }


@router.get("/api/reports/available")
def get_available_reports(actor: Actor = Depends(get_current_actor)):
    """返回当前用户有权限查看的报表模块，前端据此隐藏无权限 Tab。"""
    sections = [
        {
            "key": section,
            "title": TITLES[section]["es"],
        }
        for section in REPORT_SECTIONS
        if _actor_allowed(actor, section)
    ]
    return {"sections": sections}


@router.get("/api/reports/center/{section}/reports")
def get_section_reports(
    section: str,
    lang: str = Query("es"),
    actor: Actor = Depends(get_current_actor),
):
    """返回某个报表模块下的子报表目录（Ventas / Caja）。"""
    if section not in REPORT_SECTIONS:
        raise HTTPException(status_code=404, detail="Report section not found")
    if not _actor_allowed(actor, section):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )
    return {"section": section, "reports": get_catalog(section, lang)}


@router.get("/api/reports/center/{section}/operators")
def get_report_operators(
    section: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """报表筛选用：所选期间内实际有单据的收银员/操作员。"""
    if section not in REPORT_SECTIONS:
        raise HTTPException(status_code=404, detail="Report section not found")
    if not _actor_allowed(actor, section):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )
    try:
        operators = list_report_operators(
            session, section, start_date=start_date, end_date=end_date
        )
    except ValueError as exc:
        if str(exc) in ("invalid_start_date", "invalid_end_date"):
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        raise HTTPException(status_code=400, detail="Invalid report request")
    return {"section": section, "operators": operators}


@router.get("/api/reports/center/inventory/{product_id}/movements")
def get_inventory_movements(
    product_id: int,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """库存报表钻取：指定商品的库存流水。"""
    if not _actor_allowed(actor, "inventory"):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS["inventory"][0]),
        )
    data = get_product_movements(
        session, product_id, include_costs=can_read_cost(actor)
    )
    if not data:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return data


@router.get("/api/reports/center/{section}/filters")
def get_report_filters(
    section: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    lang: str = Query("es"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """报表筛选项：每个模块只返回自己的主筛选维度。"""
    if section not in REPORT_SECTIONS:
        raise HTTPException(status_code=404, detail="Report section not found")
    if not _actor_allowed(actor, section):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )
    try:
        filters = get_filter_definitions(
            session, section, start_date=start_date, end_date=end_date, lang=lang
        )
    except ValueError as exc:
        if str(exc) in ("invalid_start_date", "invalid_end_date"):
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        raise HTTPException(status_code=400, detail="Invalid report request")
    return {"section": section, "filters": filters}


@router.get("/api/reports/center/{section}")
def get_report_center_section(
    section: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    q: str = "",
    operator: str = "",
    supplier_id: Optional[int] = None,
    status: str = "",
    payment_status: str = "",
    category: str = "",
    brand: str = "",
    stock_status: str = "",
    client_type: str = "",
    debt_status: str = "",
    payment_method: str = "",
    username: str = "",
    action: str = "",
    report: str = "",
    mode: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    lang: str = Query("es"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    if section not in REPORT_SECTIONS:
        raise HTTPException(status_code=404, detail="Report section not found")
    if not _actor_allowed(actor, section):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )

    filters = _build_filters(
        operator=operator,
        supplier_id=supplier_id,
        status=status,
        payment_status=payment_status,
        category=category,
        brand=brand,
        stock_status=stock_status,
        client_type=client_type,
        debt_status=debt_status,
        payment_method=payment_method,
        username=username,
        action=action,
    )

    try:
        if report and report not in ("orders", "sessions"):
            data = collect_analysis(
                session,
                section,
                report,
                lang=lang,
                mode=mode,
                start_date=start_date,
                end_date=end_date,
                q=q,
                operator=operator,
                page=page,
                page_size=page_size,
            )
            return sanitize_report_payload(
                {
                    **data,
                    "page": page,
                    "page_size": page_size,
                },
                actor,
                section,
            )

        data = collect_section(
            session,
            section,
            lang=lang,
            start_date=start_date,
            end_date=end_date,
            q=q,
            operator=operator,
            filters=filters,
            actor_permissions=actor.permissions,
            actor_role=actor.role,
        )
    except PermissionError:
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )
    except ValueError as exc:
        if str(exc) in ("invalid_start_date", "invalid_end_date"):
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        if str(exc) == "range_too_large":
            raise HTTPException(status_code=400, detail="Date range too large (max 10 years)")
        if str(exc) == "unknown_report":
            raise HTTPException(status_code=404, detail="Report not found")
        raise HTTPException(status_code=400, detail="Invalid report request")

    total = data["total"]
    rows = data["rows"]
    if section != "summary":
        start = (page - 1) * page_size
        rows = rows[start : start + page_size]
    else:
        rows = []

    return sanitize_report_payload(
        {
            **data,
            "report": report,
            "mode": mode,
            "rows": rows,
            "page": page,
            "page_size": page_size,
            "total": total,
        },
        actor,
        section,
    )
