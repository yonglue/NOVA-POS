"""
采购收货核心业务服务。
负责解析明细、计算加权平均成本、更新库存与应付。
⚠️ 注意：此模块内部绝对不能调用 session.commit()。
"""
import json
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Tuple, Optional
from sqlmodel import Session, select, update, func, cast, Numeric, Float

from app.models import Product, Supplier, PurchaseOrder, InventoryTransaction, AdminUser
from app.deps import has_permission
from app.i18n import t
from app.services.code_normalize import normalize_brand, normalize_product_code
from app.services.internal_codes import allocate_internal_code
from app.services.quantity import assert_qty_for_unit, qty_is_integral
from app.security import verify_password
from fastapi import HTTPException


def parse_po_items(items_json: str) -> Tuple[List[Dict], Decimal]:
    """解析并校验采购单明细，返回明细列表和总金额"""
    try:
        items_data = json.loads(items_json) if items_json else []
    except Exception as e:
        raise HTTPException(status_code=500, detail=t("PO_PARSE_FAILED", error=str(e)))

    parsed_items = []
    total_order_amount_cents = 0

    for item_dict in items_data:
        oem = normalize_product_code(item_dict.get("oem"))
        name = (item_dict.get("name") or "").strip() or oem
        if not oem:
            raise HTTPException(status_code=400, detail=t("PO_MISSING_OEM"))

        try:
            d_qty = Decimal(str(item_dict.get("quantity")))
            d_price = Decimal(str(item_dict.get("unit_price")))
        except (ArithmeticError, TypeError, ValueError):
            raise HTTPException(status_code=400, detail=t("PO_INVALID_NUMBER", oem=oem))

        if d_qty <= 0:
            raise HTTPException(status_code=400, detail=t("PO_QTY_POSITIVE_INT", oem=oem))
        if d_price <= 0:
            raise HTTPException(status_code=400, detail=t("PO_PRICE_POSITIVE", oem=oem))

        quantity = d_qty.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        unit_price = float(d_price)
        line_total = (d_price * d_qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_order_amount_cents += int(line_total * 100)

        parsed_items.append({
            "oem": oem,
            "name": name,
            "brand": normalize_brand(item_dict.get("brand")),
            "quantity": quantity,
            "unit_price": unit_price,
            "line_total": float(line_total)
        })

    total_order_amount = Decimal(total_order_amount_cents) / Decimal("100")
    return parsed_items, total_order_amount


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
                func.upper(func.trim(Product.oem)) == item["oem"],
                func.upper(func.trim(Product.brand)) == normalize_brand(item.get("brand")),
            )
        ).first()
        if not part:
            continue
        baseline = Decimal(str(part.cost_price or 0.0))
        if baseline <= 0:
            continue
        unit_price = Decimal(str(item["unit_price"]))
        deviation_pct = ((unit_price - baseline) / baseline) * Decimal("100")
        sale_price = Decimal(str(part.price or 0.0))
        tier_prices = [
            ("Lista", sale_price),
            ("Mayor 1", Decimal(str(part.mayorista_price or 0.0))),
            ("Mayor 2", Decimal(str(part.taller_price or 0.0))),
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
            "oem": item["oem"],
            "brand": item.get("brand") or "GENERAL",
            "name": item.get("name") or item["oem"],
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
) -> None:
    """
    处理单个商品的收货逻辑：
    1. 如果商品已存在：原子更新库存，并重新计算加权平均成本。
    2. 如果商品不存在：新建商品档案（售价置0待定），初始成本为进货价。
    3. 添加库存流水。
    """
    oem = item["oem"]
    name = item["name"]
    brand = item["brand"]
    quantity = Decimal(str(item["quantity"]))
    # 采购 IVA 不可抵扣时，router 会传入含税成本；旧调用保持原价。
    unit_price = Decimal(str(item.get("cost_unit_price", item["unit_price"])))
    line_total = Decimal(str(item.get("cost_line_total", item["line_total"])))

    part = session.exec(
        select(Product).where(func.upper(func.trim(Product.oem)) == oem, func.upper(func.trim(Product.brand)) == brand)
    ).first()

    if part:
        quantity = assert_qty_for_unit(
            session, quantity, part.base_unit, field="quantity"
        )
        if not part.is_active:
            raise HTTPException(
                status_code=409,
                detail={"code": "PART_ARCHIVED", "message": t("PART_ARCHIVED", oem=part.oem)},
            )
        # 🌟 加权平均成本（原子更新，防止并发丢失）
        stock_expr = func.coalesce(Product.stock, 0)
        new_cost_expr = cast(func.round(cast(
            (
                stock_expr * func.coalesce(Product.cost_price, 0.0)
                + float(quantity * unit_price)
            ) * 1.0 / (stock_expr + float(quantity)), Numeric), 4), Float)
            
        changed = session.exec(
            update(Product)
            .where(
                Product.id == part.id,
                func.coalesce(Product.stock, 0) + float(quantity) > 0,
            )
            .values(
                stock=Product.stock + quantity,
                cost_price=new_cost_expr,
            )
            .execution_options(synchronize_session=False)
        )
        if changed.rowcount != 1:
            raise HTTPException(status_code=409, detail=t("PO_PART_STOCK_ABNORMAL", oem=oem))
    else:
        # 修复 bug：同一 OEM 已存在其他品牌时，禁止静默新建商品。
        # (oem, brand) 是库存唯一键（见 parts._ensure_unique_oem_brand、pos.resolve_part），
        # 静默新建会让同一 OEM 的库存分散到多条记录，导致批量操作/盘点/POS 扣减出现歧义。
        same_oem = session.exec(select(Product).where(func.upper(func.trim(Product.oem)) == oem)).all()
        if same_oem:
            existing_brands = sorted({p.brand for p in same_oem})
            raise HTTPException(
                status_code=400,
                detail=t("PO_OEM_BRAND_CONFLICT", oem=oem, brand=brand,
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
        session.add(Product(
            name=name,
            oem=oem,
            internal_code=allocate_internal_code(session),
            brand=brand,
            stock=quantity,
            price=0.0,
            cost_price=float(unit_price),
            category="未分类（待定价）",
        ))

    # 记录流水
    current_part = session.exec(select(Product).where(func.upper(func.trim(Product.oem)) == oem, func.upper(func.trim(Product.brand)) == brand)).first()
    if current_part:
        # 修复 bug：上方 if 分支的原子 update 用了 synchronize_session=False，
        # 只改数据库不改 identity map 中对象的属性，current_part.stock 仍是更新前的旧值。
        # 直接读会让首条流水 balance_after 错误（实测为 0，与 autopart.stock 不一致）。
        # 强制从 DB 刷新，拿到真实库存余额。
        session.refresh(current_part)
        balance = current_part.stock
    else:
        balance = quantity
    p_id = current_part.id if current_part else None
    
    session.add(InventoryTransaction(
        part_id=p_id,
        part_oem=oem,
        part_name=name,
        type="PURCHASE_RECEIVE",
        quantity=quantity,
        balance_after=balance,
        unit_price=float(unit_price),
        total_amount=float(line_total),
        customer_or_supplier=supplier_name,
        operator=operator,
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
