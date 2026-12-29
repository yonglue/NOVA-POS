"""
采购收货核心业务服务。
负责解析明细、计算加权平均成本、更新库存与应付。
⚠️ 注意：此模块内部绝对不能调用 session.commit()。
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Tuple, Optional
from sqlalchemy import case
from sqlmodel import Session, select, update, func, cast, Numeric, Float

from app.models import Product, Supplier, PurchaseOrder, InventoryTransaction, AdminUser
from app.deps import has_permission
from app.i18n import t
from app.services.code_normalize import normalize_brand
from app.services.internal_codes import allocate_internal_code
from app.services.inventory_kind import classify_inventory_kind
from app.services.inventory_balance import (
    apply_balance_delta,
    create_initial_balance,
    get_default_warehouse_id,
)
from app.services.quantity import assert_qty_for_unit, qty_is_integral
from app.security import verify_password
from fastapi import HTTPException
from app.services.purchase_receiving_math import parse_po_items


def _find_admin_approver(session: Session, password: Optional[str]) -> Optional[str]:
    if not password or not password.strip():
        return None
    for admin in session.exec(select(AdminUser)).all():
        if verify_password(password.strip(), admin.password_hash):
            return admin.username
    return None


def detect_price_anomalies(session: Session, receive_rows: List[Dict]) -> List[Dict]:
    """对比本次收货价与商品当前成本/售价，返回异常行。

    当前成本是上一次收货后的加权平均成本，作为“最近采购价”的稳定基线。
    """
    from app.services.config_service import get_system_settings

    settings = get_system_settings(session)
    alert_pct = Decimal(str(getattr(settings, "purchase_price_alert_pct", 30.0) or 0.0))
    admin_pct = Decimal(str(getattr(settings, "purchase_price_admin_pct", 50.0) or 0.0))

    anomalies = []
    for row in receive_rows:
        item = row["item"]
        part = session.exec(
            select(Product).where(
                func.upper(func.trim(Product.code)) == item["code"],
                func.upper(func.trim(Product.brand)) == normalize_brand(item.get("brand")),
            )
        ).first()
        if not part:
            continue
        baseline = Decimal(str(part.cost_price or 0.0))
        if baseline <= 0:
            continue
        # Product.cost_price 是含税成本（IVA/IGTF 不可抵扣时已摊入），
        # 异常检测必须用同一口径比较；优先取本次收货分摊后的含税单位成本。
        comparable_price = row.get("unit_cost")
        if comparable_price is None:
            comparable_price = row.get("item", {}).get(
                "cost_unit_price", item["unit_price"]
            )
        unit_price = Decimal(str(comparable_price))
        deviation_pct = ((unit_price - baseline) / baseline) * Decimal("100")
        sale_price = Decimal(str(part.price or 0.0))
        tier_prices = [
            ("Lista", sale_price),
            ("Mayor 1", Decimal(str(part.mayorista_price or 0.0))),
            ("Mayor 2", Decimal(str(part.mayor2_price or 0.0))),
            ("Mayor 3", Decimal(str(getattr(part, "mayor3_price", 0) or 0.0))),
        ]
        above_tiers = [
            label for label, price in tier_prices if price > 0 and unit_price > price
        ]
        above_sale = bool(above_tiers)
        if abs(deviation_pct) < alert_pct and not above_sale:
            continue

        requires_admin = abs(deviation_pct) >= admin_pct or above_sale
        anomalies.append({
            "code": item["code"],
            "brand": item.get("brand") or "GENERAL",
            "name": item.get("name") or item["code"],
            "unit_price": float(unit_price),
            "baseline_cost": float(baseline),
            "sale_price": float(sale_price),
            "deviation_pct": float(deviation_pct.quantize(Decimal("0.01"))),
            "above_sale": above_sale,
            "above_tiers": above_tiers,
            "requires_admin": requires_admin,
        })
    return anomalies


def assert_price_anomalies(
    session: Session,
    receive_rows: List[Dict],
    actor,
    confirm: bool,
    approval_pin: Optional[str],
) -> Optional[str]:
    anomalies = detect_price_anomalies(session, receive_rows)
    if not anomalies:
        return None

    # 价格红线仍要拦，但无成本权限的收货人不应看到进货价/成本/售价。
    visible_anomalies = anomalies
    if not has_permission(actor, "data:cost_view"):
        visible_anomalies = [
            {
                key: value
                for key, value in anomaly.items()
                if key not in {"unit_price", "baseline_cost", "sale_price", "deviation_pct", "above_sale", "above_tiers"}
            }
            for anomaly in anomalies
        ]

    actor_is_admin = getattr(actor, "role", "") in {"admin", "super_admin"}
    requires_admin = any(a["requires_admin"] for a in anomalies) and not actor_is_admin

    if not confirm:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "PURCHASE_PRICE_ANOMALY",
                "message": t("PURCHASE_PRICE_ANOMALY", count=len(anomalies)),
                "items": visible_anomalies,
                "requires_admin": requires_admin,
            },
        )

    if requires_admin:
        approver = _find_admin_approver(session, approval_pin)
        if not approver:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "PURCHASE_PRICE_REQUIRES_ADMIN",
                    "message": t("PURCHASE_PRICE_REQUIRES_ADMIN"),
                    "items": visible_anomalies,
                    "requires_admin": True,
                },
            )
        return approver
    return None


def process_part_receive(
    session: Session,
    item: Dict,
    supplier_name: str,
    operator: Optional[str] = None,
    warehouse_id: Optional[int] = None,
) -> None:
    """
    处理单个商品的收货逻辑：
    1. 如果商品已存在：原子更新库存，并重新计算加权平均成本。
    2. 如果商品不存在：新建商品档案（售价置0待定），初始成本为进货价。
    3. 添加库存流水。
    """
    code = item["code"]
    name = item["name"]
    brand = item["brand"]
    quantity = Decimal(str(item["quantity"]))
    # 采购 IVA 不可抵扣时，router 会传入含税成本；旧调用保持原价。
    unit_price = Decimal(str(item.get("cost_unit_price", item["unit_price"])))
    line_total = Decimal(str(item.get("cost_line_total", item["line_total"])))

    warehouse_id = int(warehouse_id) if warehouse_id else get_default_warehouse_id(session)
    part = session.exec(
        select(Product).where(func.upper(func.trim(Product.code)) == code, func.upper(func.trim(Product.brand)) == brand)
    ).first()

    if part:
        quantity = assert_qty_for_unit(
            session, quantity, part.base_unit, field="quantity"
        )
        if not part.is_active:
            raise HTTPException(
                status_code=409,
                detail={"code": "PART_ARCHIVED", "message": t("PART_ARCHIVED", code=part.code)},
            )
        # 🌟 加权平均成本（原子更新，防止并发丢失）
        # 负库存属于异常脏数据：计算加权平均时原库存基数按 max(stock, 0) 截断，
        # 否则 (-2 * old_cost + 5 * new_cost) / 3 会把新成本算歪甚至算成负数。
        stock_expr = func.coalesce(Product.stock, 0)
        available_stock_expr = case(
            (stock_expr > 0, cast(stock_expr, Float)),
            else_=0.0,
        )
        old_qty = Decimal(str(part.stock or 0))
        if old_qty + quantity <= 0:
            raise HTTPException(status_code=409, detail=t("PO_PART_STOCK_ABNORMAL", code=code))
        base_qty = max(old_qty, Decimal("0"))
        old_cost = Decimal(str(part.cost_price or 0))
        new_cost = (
            (base_qty * old_cost + quantity * unit_price) / (base_qty + quantity)
        ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        apply_balance_delta(
            session,
            part,
            delta=quantity,
            warehouse_id=warehouse_id,
            inbound_unit_cost=unit_price,
            avg_cost=new_cost,
        )
        part.cost_price = float(new_cost)
        session.add(part)
    else:
        # 修复 bug：同一编码已存在其他品牌时，禁止静默新建商品。
        # (code, brand) 是库存唯一键（见 parts._ensure_unique_code_brand、pos.resolve_part），
        # 静默新建会让同一编码的库存分散到多条记录，导致批量操作/盘点/POS 扣减出现歧义。
        same_code = session.exec(select(Product).where(func.upper(func.trim(Product.code)) == code)).all()
        if same_code:
            existing_brands = sorted({p.brand for p in same_code})
            raise HTTPException(
                status_code=400,
                detail=t("PO_CODE_BRAND_CONFLICT", code=code, brand=brand,
                         existing=", ".join(existing_brands)),
            )
        # 新商品没有可继承的 base_unit，先要求整数；否则 2.5 会被
        # 静默记成 2.5 Unidad，后续无法解释。先建 Litro 商品再采购。
        if not qty_is_integral(quantity):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "QTY_DECIMAL_REQUIRES_UNIT",
                    "message": (
                        "Para recibir una cantidad decimal, cree primero el "
                        "producto con la unidad de venta Litro/Metro."
                    ),
                    "quantity": str(quantity),
                },
            )
        # 🚫 新商品不直接用进价当售价，置 0 强制后台定价，避免毛利为 0
        new_part = Product(
            name=name,
            code=code,
            internal_code=allocate_internal_code(session),
            brand=brand,
            stock=quantity,
            price=0.0,
            cost_price=float(unit_price),
            category="未分类（待定价）",
        )
        session.add(new_part)
        session.flush()
        create_initial_balance(
            session,
            new_part,
            quantity,
            avg_cost=unit_price,
            warehouse_id=warehouse_id,
        )

    # 记录流水
    current_part = session.exec(select(Product).where(func.upper(func.trim(Product.code)) == code, func.upper(func.trim(Product.brand)) == brand)).first()
    if current_part:
        # 修复 bug：上方 if 分支的原子 update 用了 synchronize_session=False，
        # 只改数据库不改 identity map 中对象的属性，current_part.stock 仍是更新前的旧值。
        # 直接读会让首条流水 balance_after 错误（实测为 0，与 products.stock 不一致）。
        # 强制从 DB 刷新，拿到真实库存余额。
        session.refresh(current_part)
        balance = current_part.stock
    else:
        balance = quantity
    p_id = current_part.id if current_part else None
    
    session.add(InventoryTransaction(
        part_id=p_id,
        part_code=code,
        part_name=name,
        type="PURCHASE_RECEIVE",
        kind=classify_inventory_kind("PURCHASE_RECEIVE", supplier_name, None, None),
        quantity=quantity,
        balance_after=balance,
        unit_price=float(unit_price),
        total_amount=float(line_total),
        customer_or_supplier=supplier_name,
        operator=operator,
        warehouse_id=warehouse_id,
    ))


def update_supplier_debt(session: Session, supplier: Optional[Supplier], total_amount: Decimal) -> None:
    """更新供应商应付账款"""
    if not supplier:
        return
        
    session.exec(
        update(Supplier)
        .where(Supplier.id == supplier.id)
        .values(debt_usd=cast(func.round(cast(
            func.coalesce(Supplier.debt_usd, 0.0) + float(total_amount), Numeric), 2), Float))
    )
