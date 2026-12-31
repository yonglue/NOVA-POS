"""
POS 结账核心业务逻辑。
注意：此模块内部绝对不能调用 session.commit()，事务控制完全交由路由层负责。
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import datetime, timedelta
import json
from typing import List, Optional, Tuple
from dataclasses import dataclass
from sqlalchemy.exc import IntegrityError
from sqlalchemy import case, func, cast, Numeric, Float
from sqlmodel import Session, select, update

from app.models import (
    AdminUser,
    Product,
    Client,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderRefundRecord,
    OrderRefundLine,
    StaffUser,
)
from app.security import verify_password
from app.schemas import POSOrderCreatePayload
from app.services.numbering import make_order_no
from app.plugins.fmcg.services import unit as unit_service
from app.plugins.fmcg.services.exceptions import FmcgError
from app.services.inventory_kind import classify_inventory_kind
from app.services.payment_channels import custom_split_keys
from app.services.inventory_balance import (
    apply_balance_delta,
    get_default_warehouse_id,
    get_or_create_balance,
)
from app.services.quantity import assert_qty_for_unit, format_qty, qty, qty_is_integral
from app.services.refund_math import item_base_usd as _refund_item_base_usd
from app.services.pos_pricing import (
    normalize_discount_percent,
    normalize_price_tier,
    pick_catalog_price,
)
from app.i18n import t
from fastapi import HTTPException

_DEBT_KEYWORDS = ("Fiado", "Debt", "挂账")


def is_debt_payment(payment_method: str) -> bool:
    return any(k in payment_method for k in _DEBT_KEYWORDS)


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class PreparedOrderItems:
    """已校验、已定价但尚未扣库存的订单明细。"""

    total_base: Decimal
    total_tax: Decimal
    total_gross: Decimal
    total_discount: Decimal
    items: list[dict]
    stock_lines: list[dict]


def resolve_discount_percent(actor, client, override=None, sale_mode=None) -> Decimal:
    """Detal/Facturación 默认 0 折扣；Mayor 沿用客户档案折扣。

    临时覆盖必须拥有 pos:discount 权限。Detal/Facturación 的客户档案折扣
    不再自动带入，避免零售单被历史客户折扣悄悄改价。
    """
    if override is not None:
        from app.deps import has_permission
        if not has_permission(actor, "pos:discount"):
            raise HTTPException(
                status_code=403,
                detail="Solo un usuario autorizado puede modificar el descuento del cliente.",
            )
        return normalize_discount_percent(override)
    mode = (sale_mode or "").strip().lower()
    if mode != "mayor":
        return Decimal("0.00")
    return normalize_discount_percent(getattr(client, "discount_percent", 0) if client else 0)


def resolve_catalog_unit_price(
    session: Session,
    part: Product,
    item,
    client_type: Optional[str],
    sale_mode: Optional[str] = None,
    base_qty: Optional[Decimal] = None,
    store_id: Optional[int] = None,
) -> Decimal:
    """返回当前销售单位的目录价（包装价 = 基础单价 × 换算数量）。"""
    price_source = part
    if store_id:
        from app.services.store_prices import price_source as _store_price_source

        price_source = _store_price_source(session, store_id, part)
    base_price = pick_catalog_price(
        price_source,
        client_type,
        sale_mode,
        price_tier=getattr(item, "price_tier", None),
    )
    quantity = Decimal(str(item.quantity))
    if quantity <= 0:
        raise HTTPException(status_code=400, detail=t("ITEM_QTY_POSITIVE", code=item.code))
    if base_qty is None:
        base_qty = resolve_base_qty(session, part, item)
    return (base_price * base_qty / quantity).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


def line_price_gap(submitted_price: Decimal, catalog_price: Decimal, quantity) -> Decimal:
    """整行与目录价的绝对差（USD）。

    0.01 的容差必须按「整行总额」比较，不能按单位价相减后就放过：
    每件少 0.01 × 100000 件 = 1,000 USD，却不需要 pos:price_override 密码。
    """
    return abs(submitted_price - catalog_price) * Decimal(str(quantity))


def collect_manual_price_overrides(
    session: Session,
    items: List,
    client_type: Optional[str],
    tolerance: Decimal = Decimal("0.01"),
    sale_mode: Optional[str] = None,
    resolved_parts: Optional[dict] = None,
    resolved_base_qtys: Optional[dict] = None,
    store_id: Optional[int] = None,
) -> List[dict]:
    """列出需要手工改价授权的行，供服务端拦截和前端审批弹窗展示。

    按整行总额差判断，并累加整单差：既防止「单位差 0.01 × 大数量」绕过，
    也防止把同一笔价差拆成多条低于阈值的小行再合并。容差是整单的
    0.01 USD 舍入容差，不是每一行各送一次。
    """
    overrides: List[dict] = []
    total_gap = Decimal("0.00")
    for item in items:
        part = (
            resolved_parts[id(item)]
            if resolved_parts is not None and id(item) in resolved_parts
            else resolve_part(session, item.code, item.brand)
        )
        cached_base_qty = (
            resolved_base_qtys.get(id(item))
            if resolved_base_qtys is not None
            else None
        )
        catalog_price = resolve_catalog_unit_price(
            session, part, item, client_type, sale_mode,
            base_qty=cached_base_qty, store_id=store_id,
        )
        submitted_price = Decimal(str(item.price))
        gap = line_price_gap(submitted_price, catalog_price, item.quantity)
        if gap == Decimal("0.00"):
            continue
        total_gap += gap
        overrides.append(
            {
                "code": item.code,
                "name": item.name or part.name,
                "brand": item.brand or part.brand,
                "unit_code": item.unit_code or "base",
                "catalog_price": float(catalog_price),
                "submitted_price": float(submitted_price),
                "difference": float(submitted_price - catalog_price),
            }
        )
    if total_gap <= tolerance:
        return []
    return overrides


def assert_manual_price_approval(
    session: Session,
    items: List,
    client_type: Optional[str],
    approval_pin: Optional[str],
    reason: Optional[str] = None,
    sale_mode: Optional[str] = None,
    store_id: Optional[int] = None,
) -> Tuple[Optional[str], Optional[str], List[dict]]:
    """任何手工改价都必须由拥有 pos:price_override 的管理员密码确认。"""
    overrides = collect_manual_price_overrides(
        session, items, client_type, sale_mode=sale_mode, store_id=store_id
    )
    if not overrides:
        return None, None, []

    approved_by = _find_price_approver(
        session, approval_pin, permission="pos:price_override"
    )
    if not approved_by:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PRICE_APPROVAL_REQUIRED",
                "message": (
                    "Cambio de precio manual: se requiere la contraseña de un "
                    "administrador autorizado."
                ),
                "overrides": overrides,
            },
        )
    return approved_by, (reason or "").strip() or None, overrides


def merge_cart_items(items: List) -> List:
    """合并购物车中重复的商品项（根据商品编码、品牌、价格、单位）"""
    merged = {}
    for item in items:
        unit_key = (item.unit_code or "").strip().lower() or None
        tier_key = getattr(item, "price_tier", None)
        merge_key = (
            item.code,
            (item.brand or "GENERAL").strip(),
            str(money(item.price)),
            unit_key,
            normalize_price_tier(tier_key) if tier_key else None,
        )
        if merge_key in merged:
            merged[merge_key].quantity += item.quantity
            if (
                merged[merge_key].base_quantity is not None
                and item.base_quantity is not None
            ):
                merged[merge_key].base_quantity += item.base_quantity
            else:
                merged[merge_key].base_quantity = None
        else:
            merged[merge_key] = type(item)(
                code=item.code,
                name=item.name,
                brand=merge_key[1],
                price=item.price,
                quantity=item.quantity,
                unit_code=item.unit_code,
                base_quantity=item.base_quantity,
                price_tier=getattr(item, "price_tier", None),
            )
    return list(merged.values())


def resolve_client(session: Session, payload: POSOrderCreatePayload) -> Tuple[Optional[Client], str]:
    """根据 ID 或 名字 查找客户"""
    client_name = payload.client_name.strip() if payload.client_name else "Cliente General"
    client = None

    if payload.client_id is not None:
        client = session.get(Client, payload.client_id)
        if not client:
            raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
        client_name = client.name
    else:
        matches = session.exec(select(Client).where(Client.name == client_name)).all()
        if len(matches) == 1:
            client = matches[0]
        elif len(matches) > 1 and is_debt_payment(payload.payment_method):
            raise HTTPException(
                status_code=400,
                detail=t("DUPLICATE_CLIENT_NAME", client_name=client_name),
            )
    return client, client_name


def resolve_part(session: Session, code: str, brand: Optional[str]) -> Product:
    """根据商品编码和品牌 查找唯一商品"""
    matches = session.exec(select(Product).where(Product.code == code)).all()
    if not matches:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND", code=code))
    if len(matches) > 1:
        wanted = (brand or "").strip()
        matches = [p for p in matches if p.brand == wanted]
        if len(matches) != 1:
            raise HTTPException(status_code=400, detail=t("CODE_AMBIGUOUS_BRAND", code=code))
    return matches[0]


def resolve_base_qty(session: Session, part: Product, item) -> Decimal:
    """单位换算：销售单位 -> base 单位，全程 Decimal。"""
    code = (item.unit_code or "").strip()
    quantity = qty(item.quantity)
    if quantity <= 0:
        raise HTTPException(status_code=400, detail=t("ITEM_QTY_POSITIVE", code=item.code))

    if not code:
        assert_qty_for_unit(session, quantity, part.base_unit, field="quantity")
        base_qty = quantity
    elif code.casefold() == "base" or code.casefold() == (part.base_unit or "").strip().casefold():
        assert_qty_for_unit(session, quantity, part.base_unit, field="quantity")
        base_qty = quantity
    elif code.casefold() in {"box", "packaging"} or code.casefold() == (
        (part.packaging_unit or "").strip().casefold()
    ):
        # 包装单位必须整件卖；基础单位才允许小数。
        if not qty_is_integral(quantity):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "PACKAGING_QTY_INTEGER_REQUIRED",
                    "message": "El empaque solo admite cantidades enteras.",
                    "quantity": format_qty(quantity),
                },
            )
        # 若该商品在 FMCG 单位表里定义了当前 code，以 qty_per_base 为权威；
        # 否则回退到 Product.packaging_qty（旧版单单位数据）。
        unit = (
            unit_service.get_unit_by_code(session, part.id, code)
            if unit_service.has_any_units(session, part.id)
            else None
        )
        if unit is not None:
            try:
                base_qty = unit_service.resolve_to_base(
                    session, part.id, code, quantity
                )
            except FmcgError as e:
                raise HTTPException(
                    status_code=400,
                    detail=t("UNIT_CONVERSION_FAILED", error=str(e)),
                )
        else:
            if part.packaging_qty <= 0:
                raise HTTPException(
                    status_code=400,
                    detail=t("UNIT_CONVERSION_FAILED", error="invalid packaging quantity"),
                )
            base_qty = quantity * Decimal(part.packaging_qty)
    elif not unit_service.has_any_units(session, part.id):
        assert_qty_for_unit(session, quantity, part.base_unit, field="quantity")
        base_qty = quantity
    else:
        try:
            base_qty = unit_service.resolve_to_base(
                session, part.id, code, quantity
            )
        except FmcgError as e:
            raise HTTPException(
                status_code=400,
                detail=t("UNIT_CONVERSION_FAILED", error=str(e)),
            )

    if (
        item.base_quantity is not None
        and qty(item.base_quantity) > 0
        and qty(item.base_quantity) != base_qty
    ):
        raise HTTPException(
            status_code=400,
            detail=t("UNIT_CONVERSION_FAILED", error="base quantity does not match unit"),
        )
    return base_qty

def _find_price_approver(
    session: Session,
    password: Optional[str],
    permission: str = "pos:discount",
) -> Optional[str]:
    """用管理员/店长密码确认价格授权；返回授权人用户名。"""
    if not password or not password.strip():
        return None
    clean_password = password.strip()

    # 管理员账号天然拥有全权限；员工只允许 manager 且实际拥有对应价格权限。
    for admin in session.exec(select(AdminUser)).all():
        if verify_password(clean_password, admin.password_hash):
            return admin.username

    for staff in session.exec(select(StaffUser).where(StaffUser.role == "manager")).all():
        try:
            permissions = json.loads(staff.permissions_json or "[]")
        except Exception:
            permissions = []
        from app.deps import Actor, has_permission
        approver = Actor(
            username=staff.username,
            role=staff.role,
            permissions=permissions,
        )
        if not has_permission(approver, permission):
            continue
        if verify_password(clean_password, staff.password_hash):
            return staff.username
    return None


def _find_admin_approver(session: Session, password: Optional[str]) -> Optional[str]:
    """只接受 AdminUser 密码；店长不能给自己授权。"""
    if not password or not password.strip():
        return None
    for admin in session.exec(select(AdminUser)).all():
        if verify_password(password.strip(), admin.password_hash):
            return admin.username
    return None


def _find_refund_approver(session: Session, password: Optional[str]) -> Optional[str]:
    """退款授权：管理员或拥有 pos:refund 权限的店长密码可以放行，返回授权人用户名。"""
    if not password or not password.strip():
        return None
    clean_password = password.strip()
    for admin in session.exec(select(AdminUser)).all():
        if verify_password(clean_password, admin.password_hash):
            return admin.username
    for staff in session.exec(select(StaffUser).where(StaffUser.role == "manager")).all():
        try:
            permissions = json.loads(staff.permissions_json or "[]")
        except Exception:
            permissions = []
        from app.deps import Actor, has_permission
        approver = Actor(
            username=staff.username,
            role=staff.role,
            permissions=permissions,
        )
        if not has_permission(approver, "pos:refund"):
            continue
        if verify_password(clean_password, staff.password_hash):
            return staff.username
    return None


def assert_refund_redline(
    session: Session,
    order: Order,
    actor,
    approval_pin: Optional[str],
) -> Optional[str]:
    """退款授权红线。

    管理员本人可直接操作；收银员和其他岗位必须输入管理员或店长密码。
    """
    if getattr(actor, "role", "") in {"admin", "super_admin"}:
        return None

    approver = _find_refund_approver(session, approval_pin)
    if not approver:
        raise HTTPException(
            status_code=403,
            detail=t("POS_REFUND_REQUIRES_ADMIN"),
        )
    return approver


def assert_price_redlines(
    session: Session,
    items: List,
    approval_pin: Optional[str],
    actor,
    discount_percent=None,
) -> Optional[str]:
    """拦截低于成本价的销售。

    授权岗位（拥有 pos:discount 的店长/管理员）确认即可放行；
    收银员等非授权岗位必须提供店长/管理员密码。返回授权人用户名。
    """
    from app.deps import has_permission

    disc = normalize_discount_percent(discount_percent)
    below_cost = []
    for item in items:
        part = resolve_part(session, item.code, item.brand)
        base_qty = resolve_base_qty(session, part, item)
        unit_cost = (
            Decimal(str(getattr(part, "cost_price", 0.0) or 0.0))
            * Decimal(base_qty)
            / Decimal(item.quantity)
        )
        effective_price = Decimal(str(item.price)) * (Decimal("1") - disc / Decimal("100"))
        if effective_price < unit_cost:
            below_cost.append((item.code, unit_cost, effective_price))

    if not below_cost:
        return None

    if has_permission(actor, "pos:discount"):
        return actor.username

    approver = _find_price_approver(session, approval_pin)
    if not approver:
        raise HTTPException(
            status_code=403,
            detail=t("POS_BELOW_COST_REQUIRES_APPROVAL"),
        )
    return approver


def quote_order_items(
    session: Session,
    deduped_items: List,
    client_name: str,
    operator: Optional[str] = None,
    discount_percent=None,
    client_type: Optional[str] = None,
    sale_mode: Optional[str] = None,
    price_approver: Optional[str] = None,
    price_override_reason: Optional[str] = None,
    store_id: Optional[int] = None,
) -> PreparedOrderItems:
    """
    解析商品、校验并定价，但不写库存。调用方完成汇率/总额/班次校验后
    再调用 apply_order_stock() 扣减库存。

    ⚠️ 注意：这里只读数据库，绝不 commit，也不改库存。
    """
    total_base_amount = Decimal("0.00")
    total_tax_amount = Decimal("0.00")
    total_gross_amount = Decimal("0.00")
    total_discount_amount = Decimal("0.00")
    disc = normalize_discount_percent(discount_percent)
    order_items_to_create = []
    stock_lines = []

    # 先一次性解析全部商品与换算数量（避免改价校验与扣库存重复查库），
    # 并按 part_id 统一锁序（审计批次2 G8）：防止两笔并发订单死锁。
    resolved_items: List[tuple[Product, object, Decimal]] = []
    resolved_parts: dict[int, Product] = {}
    resolved_base_qtys: dict[int, Decimal] = {}
    for item in deduped_items:
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail=t("ITEM_QTY_POSITIVE", code=item.code))
        part = resolve_part(session, item.code, item.brand)
        base_qty = resolve_base_qty(session, part, item)
        resolved_parts[id(item)] = part
        resolved_base_qtys[id(item)] = base_qty
        resolved_items.append((part, item, base_qty))

    # 手工改价授权在扣库存之前判：与路由 collect 用同一套「整行/整单总额差」
    # 口径。即使调用方绕过路由直接调本函数，也不能用 0.01/单位的容差逃过。
    manual_price_overrides = collect_manual_price_overrides(
        session,
        deduped_items,
        client_type,
        sale_mode=sale_mode,
        resolved_parts=resolved_parts,
        resolved_base_qtys=resolved_base_qtys,
        store_id=store_id,
    )
    if manual_price_overrides and not price_approver:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "PRICE_APPROVAL_REQUIRED",
                "message": "Cambio de precio manual sin autorización.",
                "overrides": manual_price_overrides,
            },
        )

    resolved_items.sort(key=lambda trio: trio[0].id)

    for part, item, base_qty in resolved_items:
        part_id = part.id
        part_name = part.name
        part_cost_price = (
            Decimal(str(getattr(part, "cost_price", 0.0)))
            * Decimal(base_qty)
            / Decimal(item.quantity)
        )

        d_price = Decimal(str(item.price))
        if d_price <= 0:
            raise HTTPException(status_code=400, detail=t("ITEM_PRICE_POSITIVE", code=item.code))
        catalog_price = resolve_catalog_unit_price(
            session, part, item, client_type, sale_mode,
            base_qty=base_qty, store_id=store_id,
        )
        is_price_override = bool(manual_price_overrides) and (
            d_price != catalog_price
        )
        d_quantity = Decimal(str(item.quantity))
        gross_line_total = money(d_price * d_quantity)
        discount_amount = money(gross_line_total * disc / Decimal("100"))
        line_total = gross_line_total - discount_amount
        net_unit_price = (line_total / d_quantity).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        base_unit_price = line_total / Decimal(base_qty)

        unit_label = (
            part.packaging_unit
            if item.unit_code
            and (
                item.unit_code.casefold() in {"box", "packaging"}
                or item.unit_code.casefold()
                == (part.packaging_unit or "").strip().casefold()
            )
            else part.base_unit
        )
        
        tx_reason = f"POS: {item.quantity} {unit_label}"
        stock_lines.append({
            "part_id": part_id,
            "part_name": part_name,
            "part_code": item.code,
            "part_name_for_tx": item.name,
            "base_qty": base_qty,
            "unit_price": float(base_unit_price),
            "total_amount": float(line_total),
            "tx_reason": tx_reason,
        })

        # 算税。入口（parts 创建/更新/导入）已把税率统一成 0–1 小数；
        # 4.12 #17 用户拍板：严格只收 0–1 —— 历史脏值（16 表示 16%）不再
        # 静默换算，直接 400 拒结，逼数据修复而不是把税额悄悄算错。
        item_tax_rate = Decimal(str(getattr(part, "tax_rate", 0.16)))
        if not item_tax_rate.is_finite() or item_tax_rate < 0 or item_tax_rate > 1:
            raise HTTPException(
                status_code=400,
                detail=t(
                    "ITEM_TAX_RATE_INVALID",
                    code=item.code,
                    rate=str(item_tax_rate),
                ),
            )
        if item_tax_rate > 0:
            base_sub = money(line_total / (Decimal("1.0") + item_tax_rate))
            tax_sub = money(line_total - base_sub)
        else:
            base_sub = line_total
            tax_sub = Decimal("0.00")

        total_base_amount += base_sub
        total_tax_amount += tax_sub
        total_gross_amount += gross_line_total
        total_discount_amount += discount_amount

        order_items_to_create.append({
            "part_id": part_id,
            "code": item.code,
            "name": item.name,
            "quantity": item.quantity,
            "base_quantity": base_qty,
            "unit_code": (item.unit_code or None),
            "price_usd": float(net_unit_price),
            "subtotal_usd": float(line_total),
            "catalog_price_usd": float(catalog_price),
            "is_price_override": is_price_override,
            "list_price_usd": float(d_price),
            "gross_subtotal_usd": float(gross_line_total),
            "discount_percent": float(disc),
            "discount_amount_usd": float(discount_amount),
            "cost_price_usd": float(part_cost_price),
            "tax_rate": float(item_tax_rate),
            "base_subtotal_usd": float(base_sub),
            "tax_subtotal_usd": float(tax_sub),
            "price_tier": (
                "Normal"
                if (sale_mode or "").strip().lower() in ("detal", "fiscal")
                else normalize_price_tier(
                    getattr(item, "price_tier", None) or client_type
                )
            ),
        })

    return PreparedOrderItems(
        total_base=total_base_amount,
        total_tax=total_tax_amount,
        total_gross=total_gross_amount,
        total_discount=total_discount_amount,
        items=order_items_to_create,
        stock_lines=stock_lines,
    )


def apply_order_stock(
    session: Session,
    prepared: PreparedOrderItems,
    client_name: str,
    operator: Optional[str] = None,
    store_id: Optional[int] = None,
) -> None:
    """汇率/总额/班次校验通过后，按门店默认销售仓扣减库存（校验可用量）并写流水。"""
    warehouse_id = get_default_warehouse_id(session)
    if store_id is not None:
        from app.models import Store
        from app.services.store_context import store_warehouse_id

        store = session.get(Store, store_id)
        if store is not None:
            warehouse_id = store_warehouse_id(session, store)
    for line in prepared.stock_lines:
        part_id = line["part_id"]
        base_qty = qty(line["base_qty"])
        current_part = session.get(Product, part_id)
        if current_part is None:
            raise HTTPException(
                status_code=400,
                detail=t("INSUFFICIENT_STOCK", part_name=line["part_name"], available=0),
            )
        current_balance = get_or_create_balance(session, current_part, warehouse_id)
        available = qty(current_balance.qty or 0) - qty(current_balance.reserved_qty or 0)
        if available < base_qty:
            raise HTTPException(
                status_code=400,
                detail=t(
                    "INSUFFICIENT_STOCK",
                    part_name=line["part_name"],
                    available=qty(available),
                ),
            )
        balance_row = apply_balance_delta(
            session,
            current_part,
            delta=-base_qty,
            warehouse_id=warehouse_id,
        )
        balance = balance_row.qty if balance_row else 0
        session.add(InventoryTransaction(
            part_id=part_id,
            part_code=line["part_code"],
            part_name=line["part_name_for_tx"],
            type="OUT",
            kind=classify_inventory_kind("OUT", client_name, None, line["tx_reason"]),
            quantity=base_qty,
            balance_after=balance,
            unit_price=line["unit_price"],
            total_amount=line["total_amount"],
            customer_or_supplier=client_name,
            operator=operator,
            warehouse_id=warehouse_id,
            reason=line["tx_reason"],
        ))


def prepare_order_items(
    session: Session,
    deduped_items: List,
    client_name: str,
    operator: Optional[str] = None,
    discount_percent=None,
    client_type: Optional[str] = None,
    sale_mode: Optional[str] = None,
    price_approver: Optional[str] = None,
    price_override_reason: Optional[str] = None,
) -> Tuple[Decimal, Decimal, Decimal, Decimal, List[dict]]:
    """兼容入口：报价 + 扣库存一次完成。路由结账走 quote_order_items/apply_order_stock。"""
    prepared = quote_order_items(
        session, deduped_items, client_name, operator,
        discount_percent=discount_percent, client_type=client_type,
        sale_mode=sale_mode, price_approver=price_approver,
        price_override_reason=price_override_reason,
    )
    apply_order_stock(session, prepared, client_name, operator)
    return (
        prepared.total_base,
        prepared.total_tax,
        prepared.total_gross,
        prepared.total_discount,
        prepared.items,
    )


def calculate_igtf(
    goods_total: Decimal,
    payment_method: str,
    payment_splits: Optional[dict],
    rate: Optional[Decimal] = None,
    cash_usd_igtf_enabled: bool = True,
) -> Decimal:
    """按“实际以 divisa 现金支付的部分”计算 IGTF；这是服务端唯一权威口径。

    规则：
    - 只对 Cash_USD（外币现金）计税；Bs 现金/卡/移动支付不计。
    - 税基不超过商品净额+IVA；找零不重复计税。
    - 无支付拆分时，Cash_USD 视为全额现金支付；其他方式视为 0。
    """
    from app.config import IGTF_RATE as configured_rate

    effective = Decimal(str(configured_rate if rate is None else rate))
    if effective <= 0 or not cash_usd_igtf_enabled:
        return Decimal("0.00")
    goods = money(goods_total)
    if payment_splits is None:
        cash_usd = goods if "cash_usd" in (payment_method or "").lower().replace("-", "_") else Decimal("0.00")
    else:
        try:
            cash_usd = Decimal(str(payment_splits.get("cashUsd", 0)))
        except (InvalidOperation, TypeError, ValueError):
            cash_usd = Decimal("0.00")
    if not cash_usd.is_finite() or cash_usd <= 0:
        return Decimal("0.00")
    taxable = min(cash_usd, goods)
    return money(taxable * effective)


def validate_igtf(declared: Decimal, expected: Decimal) -> Decimal:
    """客户端可传值用于展示，但必须与服务端重算一致，避免任意改税。"""
    declared_money = money(declared)
    expected_money = money(expected)
    if abs(declared_money - expected_money) > Decimal("0.01"):
        raise HTTPException(status_code=400, detail=t("IGTF_MISMATCH", expected=expected_money))
    return expected_money


def validate_totals(total_base: Decimal, total_tax: Decimal, igtf_amount: Decimal):
    """校验总价与 IGTF"""
    goods_total = money(total_base + total_tax)
    igtf = money(igtf_amount)
    if igtf < 0:
        raise HTTPException(status_code=400, detail=t("IGTF_NEGATIVE"))
    
    max_igtf = money(goods_total * Decimal("0.03")) + Decimal("0.01")
    if igtf > max_igtf:
        raise HTTPException(status_code=400, detail=t("IGTF_EXCEEDED", max_igtf=max_igtf))
        
    return goods_total, igtf


def _normalize_splits_after_change(
    amounts: dict, change_usd: Decimal, bcv_rate: Decimal
) -> tuple[dict, Decimal]:
    """把找零从现金渠道扣掉，返回 (净渠道金额, 未覆盖的找零)。

    payment_splits 落库必须是“净入账”，否则财务报表按渠道汇总现金时
    会把客户实付（含找零）当成收入，钱箱虚增。
    """
    net = {key: float(money(value)) for key, value in amounts.items()}
    # change_usd 可能保留 6 位小数以保住 Bs 找零原币精度（如 3.036603 USD
    # 对应正好 2.853,06 Bs），这里不能再把它舍回分，否则会凭空多找几 Bs。
    remaining = Decimal(str(change_usd))
    if remaining <= Decimal("0.0000005"):
        return net, Decimal("0.00")

    # 先扣现金 Bs：店里用 Bs 给美元单找零是常态，美元现金要留着。
    # 顺序反过来（先扣 USD）会让钱箱 USD 虚少、Bs 虚多，日结零钱对不上。
    cash_bs = Decimal(str(net["cashBs"]))
    if remaining > 0 and cash_bs > 0:
        deduct_bs = min(cash_bs, money(remaining * bcv_rate))
        net["cashBs"] = float(money(cash_bs - deduct_bs))
        remaining = remaining - (deduct_bs / bcv_rate)
        # 原币除汇率产生的亚分噪声不能留成未覆盖找零。
        if remaining <= Decimal("0.005"):
            remaining = Decimal("0.00")

    # 再用美元现金补足剩余找零
    if remaining > 0:
        cash_usd = Decimal(str(net["cashUsd"]))
        deduct_usd = min(cash_usd, money(remaining))
        net["cashUsd"] = float(money(cash_usd - deduct_usd))
        remaining = money(remaining - deduct_usd)

    return net, remaining


def derive_payment_method(
    payment_splits: Optional[dict],
    bcv_rate,
    fallback: str = "Cash_USD",
    custom_names: Optional[dict[str, str]] = None,
) -> str:
    """按实际拆分推导付款方式，不信客户端标签。

    客户端把 payment_method 固定写成 Pago_Mixto（Mayor）或只写主渠道，
    会让按付款方式的统计、发票付款分录与实际收的钱对不上。这里以净拆分为准：
    只有一种渠道有钱就是那种，多渠道才是 Pago_Mixto。
    """
    if not payment_splits:
        return fallback or "Cash_USD"
    try:
        rate = Decimal(str(bcv_rate or 0))
        cash_usd = Decimal(str(payment_splits.get("cashUsd", 0) or 0))
        cash_bs = Decimal(str(payment_splits.get("cashBs", 0) or 0))
        card = Decimal(str(payment_splits.get("cardPos", 0) or 0))
        biopago = Decimal(str(payment_splits.get("biopago", 0) or 0))
        movil = Decimal(str(payment_splits.get("pagoMovil", 0) or 0))
    except (InvalidOperation, TypeError, ValueError):
        return fallback or "Cash_USD"
    if not all(v.is_finite() and v >= 0 for v in (cash_usd, cash_bs, card, biopago, movil)):
        return fallback or "Cash_USD"

    equivalents = {
        "Cash_USD": money(cash_usd),
        "Cash_BS": money(cash_bs / rate) if rate > 0 else Decimal("0.00"),
        "Card_POS": money(card),
        "Biopago": money(biopago),
        "Pago_Movil": money(movil),
    }
    active: list[str] = [name for name, value in equivalents.items() if value > 0]
    # 自定义渠道（Cashea 等）：全部按 Bs 渠道处理；单一自定义渠道直接用成交时名称，
    # 与其他渠道混付则统一记 Pago_Mixto。
    names = custom_names or {}
    for key in custom_split_keys(payment_splits):
        try:
            value = Decimal(str(payment_splits.get(key, 0) or 0))
        except (InvalidOperation, TypeError, ValueError):
            return fallback or "Cash_USD"
        if not value.is_finite() or value < 0:
            return fallback or "Cash_USD"
        if value > 0:
            active.append(str(names.get(key) or "Otro"))
    if not active:
        return fallback or "Cash_USD"
    if len(active) == 1:
        return active[0]
    return "Pago_Mixto"


def validate_and_sum_payment_splits(
    splits: Optional[dict], total_usd: Decimal, bcv_rate: Decimal
) -> tuple[Decimal, Decimal, Optional[dict]]:
    """校验 POS 实收拆分，返回 (净入账USD, 找零USD, 净拆分)。

    允许客户实付 > 应收（现金找零）：入账按应收封顶，找零单独返回；
    找零只能从现金渠道出，卡/移动支付超收仍拒绝，防止套现。
    未提供拆分时兼容旧客户端全额实收（无找零）。
    """
    if splits is None:
        return total_usd, Decimal("0.00"), None
    if bcv_rate <= 0:
        raise HTTPException(status_code=400, detail=t("RATE_POSITIVE"))

    extra_keys = custom_split_keys(splits)
    try:
        amounts = {
            key: Decimal(str(splits.get(key, 0)))
            for key in ("cashUsd", "cardPos", "biopago", "pagoMovil", "cashBs", *extra_keys)
        }
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail=t("PAYMENT_MISMATCH", paid="invalid", total=total_usd),
        )

    if any(not amount.is_finite() or amount < 0 for amount in amounts.values()):
        raise HTTPException(
            status_code=400,
            detail=t("PAYMENT_MISMATCH", paid="invalid", total=total_usd),
        )

    bs_tendered = (
        amounts["cardPos"]
        + amounts["biopago"]
        + amounts["pagoMovil"]
        + amounts["cashBs"]
        + sum((amounts[key] for key in extra_keys), Decimal("0"))
    )
    tendered_exact = amounts["cashUsd"] + bs_tendered / bcv_rate
    tendered_usd = money(tendered_exact)
    collected_usd = money(min(tendered_exact, total_usd))
    raw_change = max(Decimal("0.00"), tendered_exact - total_usd)
    # 亚分残差不算找零；有实际找零时保留 6 位小数，
    # 这样 Bs 渠道的找零乘回原汇率正好是整分玻利瓦尔（不再差几 Bs）。
    if raw_change <= Decimal("0.005"):
        change_usd = Decimal("0.00")
    else:
        change_usd = raw_change.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    net_splits, uncovered_change = _normalize_splits_after_change(
        amounts, change_usd, bcv_rate
    )
    if uncovered_change > 0:
        raise HTTPException(
            status_code=400,
            detail=t("PAYMENT_MISMATCH", paid=tendered_usd, total=total_usd),
        )
    return collected_usd, change_usd, net_splits



def process_refund_transactions(
    session: Session,
    order: Order,
    created_by: str,
    shift_id: int | None = None,
    refund_method: str | None = None,
    refund_reference: str | None = None,
    refund_bcv_rate: float | None = None,
    refund_items: Optional[List[tuple[int, Decimal]]] = None,
) -> OrderRefundRecord:
    """按行/数量回滚库存与账款；不传 refund_items 时退回整单剩余。

    调用方负责提交事务。一张订单可以多次部分退款，累计金额与数量都落在
    OrderItem 快照和 order_refund_lines 中，重复提交会被剩余数量拦住。
    """
    locked = session.exec(
        select(Order).where(Order.id == order.id).with_for_update()
    ).first()
    if locked is None:
        raise HTTPException(status_code=404, detail=t("ORDER_NOT_FOUND"))
    order = locked
    if order.status == "REFUNDED":
        raise HTTPException(status_code=400, detail=t("ORDER_ALREADY_REFUNDED"))

    prior_refunds = session.exec(
        select(OrderRefundRecord).where(OrderRefundRecord.order_id == order.id)
    ).all()
    prior_refunded = money(
        sum((Decimal(str(r.refund_amount_usd or 0)) for r in prior_refunds), Decimal("0.00"))
    )
    prior_paid_returned = money(
        sum((Decimal(str(r.returned_paid_usd or 0)) for r in prior_refunds), Decimal("0.00"))
    )

    total = money(order.total_usd)
    remaining_total = max(Decimal("0.00"), money(total - prior_refunded))
    if remaining_total <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail=t("ORDER_ALREADY_REFUNDED"))

    items = list(order.items)
    selected: dict[int, tuple[OrderItem, Decimal]] = {}
    if refund_items is None:
        for item in items:
            remaining_qty = qty(item.quantity or 0) - qty(item.refunded_quantity or 0)
            if remaining_qty > 0:
                selected[item.id] = (item, remaining_qty)
    else:
        seen = set()
        for item_id, refund_qty in refund_items:
            if item_id in seen:
                raise HTTPException(status_code=400, detail=t("REFUND_ITEM_DUPLICATED"))
            seen.add(item_id)
            item = next((row for row in items if row.id == item_id), None)
            if item is None:
                raise HTTPException(status_code=400, detail=t("REFUND_ITEM_INVALID"))
            remaining_qty = qty(item.quantity or 0) - qty(item.refunded_quantity or 0)
            if refund_qty <= 0:
                raise HTTPException(status_code=400, detail=t("REFUND_QTY_INVALID"))
            if refund_qty > remaining_qty:
                raise HTTPException(
                    status_code=409,
                    detail=t("REFUND_QTY_EXCEEDED", name=item.name, remaining=remaining_qty),
                )
            selected[item_id] = (item, refund_qty)

    if not selected:
        raise HTTPException(status_code=400, detail=t("REFUND_NOTHING_SELECTED"))

    all_remaining = all(
        refund_qty == (qty(item.quantity or 0) - qty(item.refunded_quantity or 0))
        for item, refund_qty in selected.values()
    ) and all(
        (qty(item.quantity or 0) - qty(item.refunded_quantity or 0)) <= 0
        or item.id in selected
        for item in items
    )

    def _item_base_usd(row: OrderItem) -> Decimal:
        return _refund_item_base_usd(row)

    # 行金额按“折后净额 + 税 + 按占比分摊的 IGTF”计算，避免部分退货漏退税/IGTF。
    # IGTF 是按整单外币现金部分征的，分摊按「行商品金额（base+tax）」占比，
    # 不再按 base 占比：多税率/折扣混合单里两者不成比例，按 base 分会把税退错。
    total_goods = sum(
        (
            _item_base_usd(item) + max(Decimal("0.00"), Decimal(str(item.tax_subtotal_usd or 0)))
            for item in items
        ),
        Decimal("0.00"),
    )
    if total_goods <= Decimal("0.00"):
        total_goods = sum(
            (max(Decimal("0.00"), Decimal(str(item.subtotal_usd or 0))) for item in items),
            Decimal("0.00"),
        )
    igtf_total = max(Decimal("0.00"), Decimal(str(order.igtf_amount_usd or 0)))

    line_plan: list[tuple[OrderItem, Decimal, Decimal, Decimal, Decimal]] = []
    for item, refund_qty in selected.values():
        line_base = _item_base_usd(item)
        line_tax = max(Decimal("0.00"), Decimal(str(item.tax_subtotal_usd or 0)))
        line_goods = line_base + line_tax
        igtf_share = (
            igtf_total * line_goods / total_goods
            if total_goods > Decimal("0.00") else Decimal("0.00")
        )
        line_refundable = line_goods + igtf_share
        line_remaining = max(
            Decimal("0.00"),
            line_refundable - Decimal(str(item.refunded_amount_usd or 0)),
        )
        remaining_qty = qty(item.quantity or 0) - qty(item.refunded_quantity or 0)
        if all_remaining or refund_qty == remaining_qty:
            amount = money(line_remaining)
        else:
            amount = (
                money(line_remaining * refund_qty / remaining_qty)
                if remaining_qty > 0
                else Decimal("0.00")
            )
        line_plan.append((item, refund_qty, line_remaining, amount, Decimal("0")))

    refund_amount = remaining_total if all_remaining else money(
        sum((plan[3] for plan in line_plan), Decimal("0.00"))
    )
    if refund_amount <= Decimal("0.00"):
        raise HTTPException(status_code=400, detail=t("REFUND_NOTHING_SELECTED"))
    if refund_amount > remaining_total:
        refund_amount = remaining_total

    # 行金额若因分摊/历史舍入超过头金额，按比例压回；再补分币差。
    plan_amounts = [plan[3] for plan in line_plan]
    plan_sum = sum(plan_amounts, Decimal("0.00"))
    if plan_sum > refund_amount and plan_sum > Decimal("0.00"):
        ratio = refund_amount / plan_sum
        scaled = []
        for plan in line_plan:
            scaled.append((plan[0], plan[1], plan[2], money(plan[3] * ratio), plan[4]))
        line_plan = scaled
        plan_amounts = [plan[3] for plan in line_plan]
    diff = money(refund_amount - sum(plan_amounts))
    if diff and line_plan:
        last = line_plan[-1]
        line_plan[-1] = (last[0], last[1], last[2], money(last[3] + diff), last[4])

    paid_to_date = min(total, max(Decimal("0.00"), money(order.paid_amount_usd)))
    remaining_paid = max(Decimal("0.00"), money(paid_to_date - prior_paid_returned))
    remaining_debt = max(Decimal("0.00"), money(remaining_total - remaining_paid))
    reversed_debt = min(refund_amount, remaining_debt)
    returned_paid = money(refund_amount - reversed_debt)

    client = None
    if order.client_id is not None:
        client = session.get(Client, order.client_id)
    else:
        candidates = session.exec(
            select(Client).where(Client.name == order.client_name)
        ).all()
        if len(candidates) == 1:
            client = candidates[0]

    if reversed_debt > 0 and client is None:
        raise HTTPException(status_code=409, detail=t("REFUND_CLIENT_GONE"))

    if reversed_debt > 0:
        reversed_debt_float = float(reversed_debt)
        debt_reversal = session.exec(
            update(Client)
            .where(
                Client.id == client.id,
                Client.debt >= reversed_debt_float - 0.005,
            )
            .values(
                debt=case(
                    (Client.debt - reversed_debt_float < 0, 0.0),
                    else_=cast(
                        func.round(cast(Client.debt - reversed_debt_float, Numeric), 2),
                        Float,
                    ),
                )
            )
        )
        if debt_reversal.rowcount != 1:
            raise HTTPException(status_code=409, detail=t("REFUND_CLIENT_MISSING"))

    refund_part_ids = list({item.part_id for item, *_ in line_plan if item.part_id})
    refund_parts_by_id = (
        {
            p.id: p
            for p in session.exec(
                select(Product).where(Product.id.in_(refund_part_ids))
            ).all()
        }
        if refund_part_ids
        else {}
    )
    for plan_index, (item, refund_qty, _line_remaining, amount, _base) in enumerate(line_plan):
        part = refund_parts_by_id.get(item.part_id) if item.part_id else None
        if part is not None and part.code != item.code:
            part = None
        if part is None:
            candidates = session.exec(select(Product).where(Product.code == item.code)).all()
            if len(candidates) != 1:
                raise HTTPException(status_code=409, detail=t("REFUND_ITEM_AMBIGUOUS", code=item.code))
            part = candidates[0]

        ordered_base = qty(
            item.base_quantity
            if item.base_quantity is not None and qty(item.base_quantity) > 0
            else item.quantity
        )
        already_base = qty(item.refunded_base_quantity or 0)
        remaining_base = max(Decimal("0.0000"), ordered_base - already_base)
        remaining_qty = qty(item.quantity or 0) - qty(item.refunded_quantity or 0)
        if refund_qty == remaining_qty:
            refund_base_qty = remaining_base
        else:
            ordered_qty = qty(item.quantity or 0)
            refund_base_qty = (
                min(remaining_base, ordered_base * refund_qty / ordered_qty)
                if ordered_qty > 0
                else Decimal("0.0000")
            )
        if refund_base_qty <= 0:
            raise HTTPException(status_code=409, detail=t("REFUND_PART_GONE", code=item.code))

        warehouse_id = order.warehouse_id or get_default_warehouse_id(session)
        current_part = session.get(Product, part.id)
        if current_part is None:
            raise HTTPException(status_code=409, detail=t("REFUND_PART_GONE", code=item.code))
        # 退货回原开单店默认仓，按原出库成本冲回不影响仓均价
        restored_balance = apply_balance_delta(
            session,
            current_part,
            delta=qty(refund_base_qty),
            warehouse_id=warehouse_id,
        )
        balance = restored_balance.qty if restored_balance else 0
        unit_label = part.base_unit
        if item.unit_code:
            fmcg_unit = (
                unit_service.get_unit_by_code(session, part.id, item.unit_code)
                if unit_service.has_any_units(session, part.id)
                else None
            )
            if fmcg_unit is not None:
                unit_label = fmcg_unit.name or fmcg_unit.code or part.base_unit
            elif (item.unit_code or "").strip().casefold() in {
                "box",
                "packaging",
                (part.packaging_unit or "").strip().casefold(),
            }:
                unit_label = part.packaging_unit
        ordered_qty = qty(item.quantity or 0)
        line_net_dec = (
            money(Decimal(str(item.subtotal_usd or 0)) * refund_qty / ordered_qty)
            if ordered_qty > 0
            else Decimal("0.00")
        )
        line_net = float(line_net_dec)
        unit_price = float(line_net_dec / refund_base_qty) if refund_base_qty else 0.0
        tx_counterparty = f"退货回滚-{order.client_name}"
        tx_reason = f"POS refund: {format_qty(refund_qty)} {unit_label}"

        session.add(InventoryTransaction(
            part_id=part.id,
            part_code=part.code,
            part_name=item.name,
            type="REFUND",
            kind=classify_inventory_kind("REFUND", tx_counterparty, None, tx_reason),
            quantity=refund_base_qty,
            balance_after=balance,
            unit_price=unit_price,
            total_amount=line_net,
            customer_or_supplier=tx_counterparty,
            operator=created_by,
            warehouse_id=warehouse_id,
            reason=tx_reason,
        ))

        item.refunded_quantity = qty(item.refunded_quantity or 0) + refund_qty
        item.refunded_base_quantity = already_base + refund_base_qty
        item.refunded_amount_usd = float(money(float(item.refunded_amount_usd or 0) + float(amount)))
        session.add(item)
        last_plan = line_plan[plan_index]
        line_plan[plan_index] = (last_plan[0], last_plan[1], last_plan[2], last_plan[3], refund_base_qty)

    refund_record = OrderRefundRecord(
        order_id=order.id,
        client_id=client.id if client else None,
        refund_amount_usd=float(refund_amount),
        returned_paid_usd=float(returned_paid),
        reversed_debt_usd=float(reversed_debt),
        refund_method=refund_method,
        refund_reference=refund_reference,
        refund_bcv_rate=refund_bcv_rate,
        created_by=created_by,
        shift_id=shift_id,
    )
    session.add(refund_record)
    session.flush()

    for item, refund_qty, _line_remaining, amount, base_qty in line_plan:
        session.add(OrderRefundLine(
            refund_id=refund_record.id,
            order_item_id=item.id,
            code=item.code,
            name=item.name,
            quantity=refund_qty,
            base_quantity=base_qty,
            amount_usd=float(amount),
        ))

    remaining_after = money(remaining_total - refund_amount)
    # 部分退款仍保留 COMPLETED，避免现有报表/应收把整单当成已关闭；
    # 剩余为零才置 REFUNDED，历史消费者不需要认识新状态。
    new_status = "REFUNDED" if remaining_after <= Decimal("0.00") else "COMPLETED"
    update_values = {"status": new_status}
    if (
        new_status == "COMPLETED"
        and reversed_debt > Decimal("0.00")
        and (remaining_debt - reversed_debt) <= Decimal("0.005")
        and order.payment_status != "PAID"
    ):
        update_values["payment_status"] = "PAID"
    claimed = session.exec(
        update(Order)
        .where(Order.id == order.id, Order.status != "REFUNDED")
        .values(**update_values)
    )
    if claimed.rowcount == 0:
        raise HTTPException(status_code=400, detail=t("ORDER_ALREADY_REFUNDED"))
    order.status = new_status
    if "payment_status" in update_values:
        order.payment_status = update_values["payment_status"]
    return refund_record
