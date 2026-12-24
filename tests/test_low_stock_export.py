"""低库存导出：仓管可见且不带成本，有成本权限时自动带预估金额。"""

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import Product


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def test_low_stock_export_warehouse_without_cost(client: TestClient, session: Session):
    session.add(
        Product(
            code="LOW-1",
            name="Producto bajo stock",
            brand="GENERAL",
            category="Filtros",
            stock=3,
            min_stock=8,
            cost_price=5,
            price=10,
            is_active=True,
        )
    )
    session.add(
        Product(
            code="OK-1",
            name="Producto normal",
            stock=50,
            min_stock=5,
            cost_price=4,
            price=8,
            is_active=True,
        )
    )
    session.add(
        Product(
            code="OUT-1",
            name="Producto agotado",
            stock=0,
            min_stock=8,
            cost_price=4,
            price=8,
            is_active=True,
        )
    )
    session.commit()

    _act_as(Actor(username="warehouse", role="warehouse", permissions=["parts:view"]))
    response = client.get("/api/export/low-stock?format=csv&lang=zh")

    assert response.status_code == 200
    body = response.content.decode("utf-8-sig")
    assert "LOW-1" in body
    assert "OK-1" not in body
    assert "OUT-1" not in body
    assert "建议补货量" in body
    assert "预估采购成本" not in body


def test_low_stock_export_with_cost_permission(client: TestClient, session: Session):
    session.add(
        Product(
            code="LOW-2",
            name="Producto con costo",
            stock=2,
            min_stock=10,
            cost_price=6,
            price=12,
            is_active=True,
        )
    )
    session.commit()

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["parts:view", "data:cost_view"],
        )
    )
    response = client.get("/api/export/low-stock?format=xlsx&lang=zh")

    assert response.status_code == 200
    assert response.content.startswith(b"PK")
    # 成本版标题/文件名由 low_stock_cost 规格生成
    assert "LowStockCost" in response.headers.get("content-disposition", "")


def test_low_stock_export_pdf(client: TestClient, session: Session):
    session.add(
        Product(
            code="LOW-PDF",
            name="Producto PDF",
            stock=1,
            min_stock=6,
            cost_price=7,
            price=14,
            is_active=True,
        )
    )
    session.commit()

    _act_as(Actor(username="manager", role="manager", permissions=["parts:view", "data:cost_view"]))
    response = client.get("/api/export/low-stock?format=pdf&lang=es")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF-")
    assert ".pdf" in response.headers.get("content-disposition", "")
