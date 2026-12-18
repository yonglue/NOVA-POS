"""报表中心统一筛选：筛选项元数据与行级过滤。

每个模块只暴露自己的主筛选维度，前端按返回的 filters 动态渲染；
导出与列表复用同一套过滤函数，避免两端口径漂移。
"""

from __future__ import annotations

from typing import Any, Optional

from sqlmodel import Session, select

from app.models import (
    AuditLog,
    Client,
    Expense,
    Product,
    PurchaseOrder,
    Supplier,
)

# 与 report_center.summary / dashboard 的低库存口径一致：有库存且 <= max(min_stock, 5)。
LOW_STOCK_THRESHOLD = 5


def _label(es: str, zh: str, en: str) -> dict[str, str]:
    return {"es": es, "zh": zh, "en": en}


def _lang(value: Optional[str]) -> str:
    value = (value or "es").strip().lower()[:2]
    return value if value in ("es", "zh", "en") else "es"


def _option(value: Any, label: Any) -> dict[str, str]:
    return {"value": str(value), "label": str(label)}


def _definition(
    key: str,
    label: dict[str, str],
    all_label: dict[str, str],
    options: list[dict[str, str]],
) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "all_label": all_label,
        "options": options,
    }


def _distinct_strings(session: Session, statement) -> list[str]:
    values = session.exec(statement).all()
    return sorted({str(value).strip() for value in values if value and str(value).strip()}, key=str.lower)


def _localized_options(
    values: list[str], labels: dict[str, dict[str, str]], lang: str
) -> list[dict[str, str]]:
    return [
        _option(value, labels.get(value, {}).get(lang) or value)
        for value in values
    ]


def _debt_status_options(lang: str) -> list[dict[str, str]]:
    labels = {
        "with_debt": _label("Con deuda", "有欠款", "With debt"),
        "over_limit": _label("Sobre límite", "超额", "Over limit"),
        "no_debt": _label("Sin deuda", "无欠款", "No debt"),
    }
    return [_option(key, value[lang]) for key, value in labels.items()]


def _stock_status_options(lang: str) -> list[dict[str, str]]:
    labels = {
        "low": _label("Stock bajo", "低库存", "Low stock"),
        "out": _label("Sin stock", "缺货", "Out of stock"),
        "inactive": _label("Inactivos", "已停用", "Inactive"),
    }
    return [_option(key, value[lang]) for key, value in labels.items()]


def build_filter_dict(**values) -> dict[str, str]:
    """把接口的可选筛选参数收成非空字典，供列表与导出复用。"""
    return {
        key: str(value).strip()
        for key, value in values.items()
        if value is not None and str(value).strip()
    }


def get_filter_definitions(
    session: Session,
    section: str,
    *,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    lang: str = "es",
) -> list[dict[str, Any]]:
    """返回某模块的筛选定义；没有筛选的模块返回空列表。"""
    lang = _lang(lang)
    if section == "summary":
        return []

    if section in ("sales", "cash"):
        from app.services.report_analysis import list_report_operators

        operators = list_report_operators(
            session, section, start_date=start_date, end_date=end_date
        )
        label = (
            _label("Vendedor", "销售员", "Seller")
            if section == "sales"
            else _label("Cajero", "收银员", "Cashier")
        )
        all_label = (
            _label("Todos los vendedores", "全部销售员", "All sellers")
            if section == "sales"
            else _label("Todos los cajeros", "全部收银员", "All cashiers")
        )
        return [
            _definition(
                "operator",
                label,
                all_label,
                [_option(value, value) for value in operators],
            )
        ]

    from app.services.report_center import (
        CLIENT_TYPE,
        PAYMENT_METHOD,
        PAYMENT_STATUS,
        PO_STATUS,
        parse_range,
        purchase_utc_range,
    )

    start_dt, end_dt, start, end = parse_range(start_date, end_date)
    purchase_start, purchase_end = purchase_utc_range(start_dt, end_dt)

    if section == "purchases":
        supplier_ids = session.exec(
            select(PurchaseOrder.supplier_id)
            .where(
                PurchaseOrder.created_at >= purchase_start,
                PurchaseOrder.created_at < purchase_end,
                PurchaseOrder.status != "OPENING",
            )
            .distinct()
        ).all()
        suppliers = session.exec(
            select(Supplier).where(Supplier.id.in_([int(value) for value in supplier_ids if value]))
        ).all() if supplier_ids else []
        supplier_options = [
            _option(supplier.id, supplier.name)
            for supplier in sorted(suppliers, key=lambda item: item.name.lower())
        ]
        statuses = _distinct_strings(
            session,
            select(PurchaseOrder.status).where(
                PurchaseOrder.created_at >= purchase_start,
                PurchaseOrder.created_at < purchase_end,
                PurchaseOrder.status != "OPENING",
            ),
        )
        payment_statuses = _distinct_strings(
            session,
            select(PurchaseOrder.payment_status).where(
                PurchaseOrder.created_at >= purchase_start,
                PurchaseOrder.created_at < purchase_end,
                PurchaseOrder.status != "OPENING",
            ),
        )
        return [
            _definition(
                "supplier_id",
                _label("Proveedor", "供应商", "Supplier"),
                _label("Todos los proveedores", "全部供应商", "All suppliers"),
                supplier_options,
            ),
            _definition(
                "status",
                _label("Estado", "状态", "Status"),
                _label("Todos los estados", "全部状态", "All statuses"),
                _localized_options(statuses, PO_STATUS, lang),
            ),
            _definition(
                "payment_status",
                _label("Pago", "付款状态", "Payment"),
                _label("Todos los pagos", "全部付款状态", "All payment statuses"),
                _localized_options(payment_statuses, PAYMENT_STATUS, lang),
            ),
        ]

    if section == "inventory":
        categories = _distinct_strings(session, select(Product.category))
        brands = _distinct_strings(session, select(Product.brand))
        return [
            _definition(
                "category",
                _label("Categoría", "分类", "Category"),
                _label("Todas las categorías", "全部分类", "All categories"),
                [_option(value, value) for value in categories],
            ),
            _definition(
                "brand",
                _label("Marca", "品牌", "Brand"),
                _label("Todas las marcas", "全部品牌", "All brands"),
                [_option(value, value) for value in brands],
            ),
            _definition(
                "stock_status",
                _label("Stock", "库存状态", "Stock"),
                _label("Todo el stock", "全部库存", "All stock"),
                _stock_status_options(lang),
            ),
        ]

    if section == "clients":
        types = _distinct_strings(session, select(Client.client_type))
        return [
            _definition(
                "client_type",
                _label("Tipo", "客户类型", "Type"),
                _label("Todos los tipos", "全部类型", "All types"),
                _localized_options(types, CLIENT_TYPE, lang),
            ),
            _definition(
                "debt_status",
                _label("Deuda", "欠款状态", "Debt"),
                _label("Todas las deudas", "全部欠款", "All debts"),
                _debt_status_options(lang),
            ),
        ]

    if section == "suppliers":
        return [
            _definition(
                "debt_status",
                _label("Deuda", "欠款状态", "Debt"),
                _label("Todas las deudas", "全部欠款", "All debts"),
                _debt_status_options(lang),
            ),
        ]

    if section == "expenses":
        categories = _distinct_strings(
            session,
            select(Expense.category).where(
                Expense.expense_date >= start.isoformat(),
                Expense.expense_date <= end.isoformat(),
            ),
        )
        methods = _distinct_strings(
            session,
            select(Expense.payment_method).where(
                Expense.expense_date >= start.isoformat(),
                Expense.expense_date <= end.isoformat(),
            ),
        )
        return [
            _definition(
                "category",
                _label("Categoría", "类别", "Category"),
                _label("Todas las categorías", "全部类别", "All categories"),
                [_option(value, value) for value in categories],
            ),
            _definition(
                "payment_method",
                _label("Método de pago", "支付方式", "Payment method"),
                _label("Todos los métodos", "全部支付方式", "All methods"),
                _localized_options(methods, PAYMENT_METHOD, lang),
            ),
        ]

    if section == "audit":
        usernames = _distinct_strings(
            session,
            select(AuditLog.username).where(
                AuditLog.created_at >= start.isoformat(),
                AuditLog.created_at <= f"{end.isoformat()} 23:59:59",
            ),
        )
        actions = _distinct_strings(
            session,
            select(AuditLog.action).where(
                AuditLog.created_at >= start.isoformat(),
                AuditLog.created_at <= f"{end.isoformat()} 23:59:59",
            ),
        )
        return [
            _definition(
                "username",
                _label("Usuario", "用户", "User"),
                _label("Todos los usuarios", "全部用户", "All users"),
                [_option(value, value) for value in usernames],
            ),
            _definition(
                "action",
                _label("Acción", "操作", "Action"),
                _label("Todas las acciones", "全部操作", "All actions"),
                [_option(value, value) for value in actions],
            ),
        ]

    return []


def _value(filters: dict[str, Any], key: str) -> str:
    return str(filters.get(key) or "").strip()


def _int_value(filters: dict[str, Any], key: str) -> Optional[int]:
    raw = _value(filters, key)
    if not raw:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _debt_status_matches(row: dict[str, Any], status: str, debt_key: str, limit_key: str) -> bool:
    debt = float(row.get(debt_key) or 0)
    limit = float(row.get(limit_key) or 0)
    if status == "with_debt":
        return debt > 0
    if status == "over_limit":
        return limit > 0 and debt > limit
    if status == "no_debt":
        return debt <= 0
    return True


def _client_type_key(value) -> str:
    """报表筛选兼容历史客户类型：四档归一后再比较。"""
    key = str(value or "").strip().lower()
    return {
        "": "",
        "normal": "Normal",
        "regular": "Normal",
        "mayor 1": "Mayor 1",
        "mayorista": "Mayor 1",
        "mayorista 1": "Mayor 1",
        "mayor1": "Mayor 1",
        "mayor 2": "Mayor 2",
        "mayor2": "Mayor 2",
        "mayorista 2": "Mayor 2",
        "especial": "Mayor 2",
        "taller": "Mayor 2",
        "mayor 3": "Mayor 3",
        "mayor3": "Mayor 3",
        "mayorista 3": "Mayor 3",
    }.get(key, str(value or "").strip())


def apply_row_filters(
    section: str, rows: list[dict[str, Any]], filters: Optional[dict[str, Any]] = None
) -> list[dict[str, Any]]:
    """按模块筛选项过滤行；未知 key 自动忽略。"""
    filters = filters or {}
    result = rows

    operator = _value(filters, "operator")
    if operator and section in ("sales", "cash"):
        result = [row for row in result if str(row.get("operator") or "") == operator]

    if section == "purchases":
        supplier_id = _int_value(filters, "supplier_id")
        status = _value(filters, "status")
        payment_status = _value(filters, "payment_status")
        result = [
            row for row in result
            if (not supplier_id or int(row.get("supplier_id") or 0) == supplier_id)
            and (not status or str(row.get("status") or "") == status)
            and (not payment_status or str(row.get("payment_status") or "") == payment_status)
        ]
    elif section == "inventory":
        category = _value(filters, "category")
        brand = _value(filters, "brand")
        stock_status = _value(filters, "stock_status")

        def stock_matches(row: dict[str, Any]) -> bool:
            stock = float(row.get("stock") or 0)
            minimum = float(row.get("min_stock") or 0)
            if stock_status == "out":
                return stock <= 0
            if stock_status == "low":
                return stock > 0 and stock <= max(minimum, LOW_STOCK_THRESHOLD)
            if stock_status == "inactive":
                return not bool(row.get("is_active"))
            return True

        result = [
            row for row in result
            if (not category or str(row.get("category") or "") == category)
            and (not brand or str(row.get("brand") or "") == brand)
            and stock_matches(row)
        ]
    elif section == "clients":
        client_type = _value(filters, "client_type")
        debt_status = _value(filters, "debt_status")
        result = [
            row for row in result
            if (
                not client_type
                or _client_type_key(row.get("client_type")) == _client_type_key(client_type)
            )
            and _debt_status_matches(row, debt_status, "debt", "credit_limit")
        ]
    elif section == "suppliers":
        debt_status = _value(filters, "debt_status")
        result = [
            row for row in result
            if _debt_status_matches(row, debt_status, "debt_usd", "credit_limit")
        ]
    elif section == "expenses":
        category = _value(filters, "category")
        sales_channel = _value(filters, "payment_method")
        result = [
            row for row in result
            if (not category or str(row.get("category") or "") == category)
            and (not sales_channel or str(row.get("payment_method") or "") == sales_channel)
        ]
    elif section == "audit":
        username = _value(filters, "username")
        action = _value(filters, "action")
        result = [
            row for row in result
            if (not username or str(row.get("username") or "") == username)
            and (not action or str(row.get("action") or "") == action)
        ]

    return result
