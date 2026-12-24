"""审计修复组2的可证伪测试：F8 汇率锁定 / G1 编辑CAS / G2 导入锁 / G3 手工流水幂等 / G5 取消竞态 / G8 锁序。"""
import pytest
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from sqlmodel import Session, select

from app.models import DailyExchangeRate, InventoryTransaction, Product, PurchaseOrder, Supplier
import app.services.fx as fx


def _mk_part(session, code, stock=10, price=10.0, cost=5.0, tax=0.0):
    p = Product(code=code, name=code, brand="GENERAL", stock=stock,
                price=price, cost_price=cost, tax_rate=tax)
    session.add(p)
    session.commit()
    session.refresh(p)
    return p


# ─────────── F8：汇率锁定不被并发赢家覆盖 / 未锁定缓存不绕过锁定 ───────────
def test_f8_concurrent_insert_keeps_winner(session):
    day = "2026-12-05"
    session.add(DailyExchangeRate(kind="bcv", rate_date=day, rate=10.0, source="winner"))
    session.commit()
    fx._persist_daily_row(session, day, Decimal("20.0"), "loser", "test")
    row = session.exec(
        select(DailyExchangeRate).where(DailyExchangeRate.kind == "bcv", DailyExchangeRate.rate_date == day)
    ).one()
    assert float(row.rate) == 10.0  # 赢家值保留


def test_f8_unlocked_cache_does_not_bypass_daily_lock(session, monkeypatch):
    day = fx._today_key()
    session.exec(select(DailyExchangeRate).where(
        DailyExchangeRate.kind == "bcv", DailyExchangeRate.rate_date == day
    ).delete()) if session.exec(select(DailyExchangeRate).where(
        DailyExchangeRate.kind == "bcv", DailyExchangeRate.rate_date == day
    )).all() else None
    # 放一个未锁定的进程内缓存
    fx._cached = fx.RateSnapshot(rate=Decimal("5.0000"), source="cache", locked=False)
    fx._cached_at = fx.time.monotonic()
    fx._daily_locked = None
    fx._daily_locked_key = None
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 7.0)
    snap = fx.get_effective_rate(session=session)
    assert snap.locked is True and snap.rate == Decimal("7.0000")
    row = session.exec(select(DailyExchangeRate).where(
        DailyExchangeRate.kind == "bcv", DailyExchangeRate.rate_date == day
    )).first()
    assert row is not None  # 当日锁定行已落库
    assert float(row.rate) == 7.0
    fx.invalidate_rate_cache()


# ─────────── G1：编辑商品 CAS + 强制流水 ───────────
def test_g1_stale_edit_rejected_409(client, session):
    p = _mk_part(session, "G1-CAS", stock=10)
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"code": "G1-CAS", "name": "x", "brand": "GENERAL",
                   "quantity": 2, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    session.expire_all()
    assert session.get(Product, p.id).stock == 8
    r = client.put(f"/api/parts/{p.id}/json", json={
        "code": "G1-CAS", "name": "x", "brand": "GENERAL", "category": "T",
        "stock": 10, "expected_stock": 10, "price": "10", "tax_rate": "0",
    })
    assert r.status_code == 409
    session.expire_all()
    assert session.get(Product, p.id).stock == 8  # 销售不被冲掉


def test_g1_fresh_edit_writes_ledger_row(client, session):
    p = _mk_part(session, "G1-LEDGER", stock=8)
    r = client.put(f"/api/parts/{p.id}/json", json={
        "code": "G1-LEDGER", "name": "x", "brand": "GENERAL", "category": "T",
        "stock": 12, "expected_stock": 8, "price": "10", "tax_rate": "0",
    })
    assert r.status_code == 200, r.text
    session.expire_all()
    assert session.get(Product, p.id).stock == 12
    tx = session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id, InventoryTransaction.type == "IN"
    )).first()
    assert tx is not None and tx.quantity == 4  # 库存变化必须有流水


# ─────────── G2：导入 update_stock 锁行且写流水 ───────────
def test_g2_import_update_stock_sets_target_and_writes_ledger(client, session):
    p = _mk_part(session, "G2-IMP", stock=0)
    csv_data = "Código,Nombre,Marca,Categoría,Stock,Precio Venta (USD),Precio Compra (USD)\nG2-IMP,Parte,GENERAL,T,25,10,5\n"
    r = client.post(
        "/api/import/parts?update_stock=true",
        files={"file": ("parts.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert r.status_code == 200, r.text
    session.expire_all()
    part = session.get(Product, p.id)
    assert part.stock == 25
    tx = session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id, InventoryTransaction.type == "IN"
    )).first()
    assert tx is not None and tx.quantity == 25


def test_g2_import_without_update_stock_ignores_stock_column(client, session):
    p = _mk_part(session, "G2-IMP2", stock=3)
    csv_data = "Código,Nombre,Marca,Categoría,Stock,Precio Venta (USD)\nG2-IMP2,Parte,GENERAL,T,99,10\n"
    r = client.post(
        "/api/import/parts",
        files={"file": ("parts.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert r.status_code == 200, r.text
    session.expire_all()
    assert session.get(Product, p.id).stock == 3


# ─────────── G3：手工流水幂等 ───────────
def test_g3_manual_tx_idempotent_replay(client, session):
    p = _mk_part(session, "G3-IDEM", stock=0)
    body = {"type": "IN", "part_code": "G3-IDEM", "part_name": "x",
            "quantity": 5, "unit_price": 10.0, "request_id": "g3-req-001"}
    r1 = client.post("/api/transactions", json=body)
    r2 = client.post("/api/transactions", json=body)
    assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
    session.expire_all()
    assert session.get(Product, p.id).stock == 5
    rows = session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id)).all()
    assert len(rows) == 1


# ─────────── G5：已收货采购单不能被取消覆盖 ───────────
def test_g5_cancel_after_receive_rejected(client, session):
    p = _mk_part(session, "G5-PO", stock=0)
    r = client.post("/api/purchase-orders", json={
        "supplier_name": "G5 PROVEEDOR",
        "items": [{"code": "G5-PO", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "unit_price": "5"}],
    })
    assert r.status_code == 200, r.text
    po_id = r.json()["po_id"]
    r = client.post(f"/api/purchase-orders/{po_id}/receive", json={})
    assert r.status_code == 200, r.text
    r = client.put(f"/api/purchase-orders/{po_id}/cancel")
    assert r.status_code == 400
    session.expire_all()
    po = session.get(PurchaseOrder, po_id)
    assert po.status == "RECEIVED"  # 收货状态不被取消覆盖


# ─────────── G8：扣库存按 part_id 统一锁序 ───────────
def test_g8_stock_deduction_ordered_by_part_id(client, session):
    a = _mk_part(session, "G8-A", stock=10)  # 小 id
    b = _mk_part(session, "G8-B", stock=10)  # 大 id
    assert a.id < b.id
    # 购物车顺序故意反过来提交
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [
            {"code": "G8-B", "name": "x", "brand": "GENERAL", "quantity": 1, "price": "10"},
            {"code": "G8-A", "name": "x", "brand": "GENERAL", "quantity": 1, "price": "10"},
        ],
    })
    assert r.status_code == 200, r.text
    rows = session.exec(
        select(InventoryTransaction).where(InventoryTransaction.type == "OUT").order_by(InventoryTransaction.id)
    ).all()
    ids = [t.part_id for t in rows if t.part_id in (a.id, b.id)]
    assert ids == sorted(ids), f"锁序不是按 part_id 升序: {ids}"


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
