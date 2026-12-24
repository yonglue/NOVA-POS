"""库存流水（Kardex）：库存历史页的数据源。

这页原来读 /api/audit-logs，看到的是"谁点了什么"（改价格、改分类、删商品），
不是"数量怎么变的"。这里验证换成库存变动表后的口径：
业务类型归一、出入方向、结余、日期与关键词筛选、分页、成本字段裁剪。
"""

from fastapi.testclient import TestClient
from sqlmodel import Session

from datetime import datetime

from app.models import InventoryTransaction, Product


def _make_part(session: Session, code: str, stock: int, cost: float = 6.0) -> Product:
    part = Product(
        code=code,
        name=f"Producto {code}",
        brand="GENERAL",
        stock=stock,
        price=10.0,
        cost_price=cost,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _tx(session: Session, part: Product, **kwargs) -> InventoryTransaction:
    tx = InventoryTransaction(
        part_id=part.id,
        part_code=part.code,
        part_name=part.name,
        quantity=kwargs.get("quantity", 1),
        balance_after=kwargs.get("balance_after", part.stock),
        unit_price=kwargs.get("unit_price", 6.0),
        total_amount=kwargs.get("total_amount", 6.0),
        type=kwargs["type"],
        customer_or_supplier=kwargs.get("counterparty", ""),
        operator=kwargs.get("operator", "admin"),
        batch_no=kwargs.get("batch_no"),
        reason=kwargs.get("reason"),
        **({"timestamp": kwargs["timestamp"]} if kwargs.get("timestamp") else {}),
    )
    session.add(tx)
    session.commit()
    session.refresh(tx)
    return tx


def test_kind_is_normalized_from_type_and_markers(client: TestClient, session: Session):
    part = _make_part(session, "KDX-001", 20)
    _tx(session, part, type="PURCHASE_RECEIVE", counterparty="Proveedor ACME", quantity=10)
    _tx(session, part, type="PURCHASE_RECEIVE", counterparty="Ingreso rápido móvil|MOBILE-IN-1|admin", quantity=5)
    _tx(session, part, type="OUT", counterparty="Cliente Pérez", reason="POS: 2 unidad", quantity=2)
    _tx(session, part, type="OUT", counterparty="Ajuste de inventario|AUDIT-1|admin", quantity=1, batch_no="AUDIT-1")
    _tx(session, part, type="IN", counterparty="Ajuste de inventario|AUDIT-2|admin", quantity=3, batch_no="AUDIT-2")
    _tx(session, part, type="REFUND", counterparty="退货回滚-Cliente Pérez", quantity=1)

    res = client.get("/api/inventory/transactions")
    assert res.status_code == 200, res.text
    payload = res.json()
    kinds = [item["kind"] for item in payload["items"]]
    assert kinds == ["refund", "adjust", "adjust", "sale", "mobile_in", "purchase"], kinds

    # 批次与操作员不该出现在"对方单位"里
    adjust = next(item for item in payload["items"] if item["kind"] == "adjust")
    assert adjust["counterparty"] == "Ajuste de inventario"


def test_kind_filter_groups_entries_and_exits(client: TestClient, session: Session):
    part = _make_part(session, "KDX-002", 30)
    _tx(session, part, type="PURCHASE_RECEIVE", counterparty="Proveedor ACME")
    _tx(session, part, type="IN", counterparty="Compra manual")
    _tx(session, part, type="OUT", counterparty="Cliente", reason="POS: 1 unidad")
    _tx(session, part, type="OUT", counterparty="Salida manual")

    entradas = client.get("/api/inventory/transactions", params={"kind": "in"}).json()
    salidas = client.get("/api/inventory/transactions", params={"kind": "out"}).json()
    assert entradas["total"] == 2
    assert salidas["total"] == 2

    bad = client.get("/api/inventory/transactions", params={"kind": "nope"})
    assert bad.status_code == 400


def test_search_matches_code_name_and_counterparty(client: TestClient, session: Session):
    a = _make_part(session, "KDX-AAA", 5)
    b = _make_part(session, "KDX-BBB", 5)
    _tx(session, a, type="OUT", counterparty="Farmacia Central", reason="POS: 1 unidad")
    _tx(session, b, type="OUT", counterparty="Bodegón Sur", reason="POS: 1 unidad")

    by_code = client.get("/api/inventory/transactions", params={"q": "KDX-AAA"}).json()
    assert by_code["total"] == 1
    assert by_code["items"][0]["code"] == "KDX-AAA"

    by_party = client.get("/api/inventory/transactions", params={"q": "bodeg"}).json()
    assert by_party["total"] == 1
    assert by_party["items"][0]["counterparty"] == "Bodegón Sur"


def test_date_range_and_pagination(client: TestClient, session: Session):
    part = _make_part(session, "KDX-003", 50)
    _tx(session, part, type="IN", counterparty="A", timestamp=datetime(2026, 11, 1, 10, 0, 0))
    _tx(session, part, type="IN", counterparty="B", timestamp=datetime(2026, 11, 15, 10, 0, 0))
    _tx(session, part, type="IN", counterparty="C", timestamp=datetime(2026, 12, 2, 10, 0, 0))

    november = client.get(
        "/api/inventory/transactions",
        params={"start_date": "2026-11-01", "end_date": "2026-11-30"},
    ).json()
    assert november["total"] == 2

    first_page = client.get("/api/inventory/transactions", params={"limit": 1, "offset": 0}).json()
    second_page = client.get("/api/inventory/transactions", params={"limit": 1, "offset": 1}).json()
    assert first_page["total"] == 3
    assert len(first_page["items"]) == 1
    assert first_page["items"][0]["id"] != second_page["items"][0]["id"]


def test_cost_fields_follow_cost_permission(client: TestClient, session: Session):
    part = _make_part(session, "KDX-004", 5)
    _tx(session, part, type="IN", counterparty="A", unit_price=6.5, total_amount=6.5)

    payload = client.get("/api/inventory/transactions").json()
    assert payload["can_view_cost"] is True
    assert payload["items"][0]["unit_price"] == 6.5


def test_anular_rejects_batch_or_audit_movements(client: TestClient, session: Session):
    part = _make_part(session, "KDX-005", 10)
    audit = _tx(
        session,
        part,
        type="OUT",
        counterparty="Ajuste de inventario|AUDIT-1|admin",
        batch_no="AUDIT-1",
        quantity=1,
    )

    response = client.delete(f"/api/transactions/{audit.id}")
    assert response.status_code == 400, response.text


def test_date_range_uses_venezuela_business_day(client: TestClient, session: Session):
    """UTC 落库，筛选按 Caracas 营业日：本地 11-01 22:00 不能被算到 11-02。"""
    part = _make_part(session, "KDX-TZ", 10)
    late_nov1 = _tx(
        session,
        part,
        type="IN",
        counterparty="本地11月1日晚上",
        timestamp=datetime(2026, 11, 2, 2, 0, 0),  # 2026-11-01 22:00 Caracas
    )
    early_nov2 = _tx(
        session,
        part,
        type="IN",
        counterparty="本地11月2日零点",
        timestamp=datetime(2026, 11, 2, 4, 0, 0),  # 2026-11-02 00:00 Caracas
    )

    november_1 = client.get(
        "/api/inventory/transactions",
        params={"start_date": "2026-11-01", "end_date": "2026-11-01"},
    ).json()
    assert november_1["total"] == 1
    assert november_1["items"][0]["id"] == late_nov1.id

    november_2 = client.get(
        "/api/inventory/transactions",
        params={"start_date": "2026-11-02", "end_date": "2026-11-02"},
    ).json()
    assert november_2["total"] == 1
    assert november_2["items"][0]["id"] == early_nov2.id
