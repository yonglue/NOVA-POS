"""4.12 用户拍板三事项的可证伪测试：#10 孤儿 PENDING 重置迁移、#17 税率严格 0–1、#18 流水权限恢复。"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from sqlmodel import Session, select

from app.models import Order, Product, StaffUser
from app.security import hash_password

ROOT = Path(__file__).resolve().parents[1]


def _alembic(url, *args):
    import os
    env = {**os.environ, "TK_DATABASE_URL": url, "TK_AUTO_CREATE_TABLES": "0"}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=240,
    )


# ─────────── #10：迁移把孤儿 INTERNAL_SALE+PENDING 重置为 NOT_REQUIRED ───────────
def test_migration_resets_orphan_pending_internal(tmp_path):
    url = "sqlite:///%s" % (tmp_path / "orphan.db")
    parent = "d9e0f1a2b3c4"  # 新迁移的父节点（当前主线 head）
    res = _alembic(url, "upgrade", parent)
    assert res.returncode == 0, res.stdout[-1500:] + res.stderr[-1500:]

    conn = sqlite3.connect(str(tmp_path / "orphan.db"))
    conn.execute(
        "INSERT INTO orders (order_no, client_name, operator, payment_method, "
        "total_usd, total_bs, bcv_rate, status, payment_status, paid_amount_usd, "
        "paid_at_sale_usd, change_usd, created_at, sale_mode, sales_channel, "
        "document_kind, billing_status, base_amount_usd, tax_amount_usd, "
        "igtf_amount_usd, gross_amount_usd, discount_amount_usd, "
        "client_discount_percent, has_manual_price) "
        "VALUES ('ORPHAN-1','c','qa','Fiado',10,1000,100,'COMPLETED','UNPAID',0,0,0,"
        "'2026-12-01 10:00:00','detal','detal','INTERNAL_SALE','PENDING',"
        "10,0,0,10,0,0,0),"
        "('FISCAL-1','c','qa','Cash_USD',10,1000,100,'COMPLETED','PAID',10,10,0,"
        "'2026-12-01 10:00:00','detal','fiscal','FISCAL_INVOICE','PENDING',"
        "10,0,0,10,0,0,0),"
        "('NORMAL-1','c','qa','Cash_USD',10,1000,100,'COMPLETED','PAID',10,10,0,"
        "'2026-12-01 10:00:00','detal','detal','INTERNAL_SALE','NOT_REQUIRED',"
        "10,0,0,10,0,0,0)"
    )
    conn.commit()
    conn.close()

    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stdout[-1500:] + res.stderr[-1500:]

    conn = sqlite3.connect(str(tmp_path / "orphan.db"))
    rows = dict(conn.execute(
        "SELECT order_no, billing_status FROM orders").fetchall())
    conn.close()
    assert rows["ORPHAN-1"] == "NOT_REQUIRED"   # 孤儿被重置
    assert rows["FISCAL-1"] == "PENDING"        # 税控待开票队列不动
    assert rows["NORMAL-1"] == "NOT_REQUIRED"   # 正常内部单不动


# ─────────── #17：税率严格 0–1（API 与结账双层）───────────
def test_strict_tax_rate_api_400(client, session):
    r = client.post("/api/parts/json", json={
        "code": "STRICT-TAX", "name": "x", "brand": "GENERAL", "category": "T",
        "stock": 5, "price": "10", "tax_rate": "16",
    })
    assert r.status_code == 400
    r = client.post("/api/parts/json", json={
        "code": "STRICT-TAX", "name": "x", "brand": "GENERAL", "category": "T",
        "stock": 5, "price": "10", "tax_rate": "0.16",
    })
    assert r.status_code == 200, r.text


def test_strict_tax_rate_checkout_rejects_dirty_row(client, session):
    p = Product(code="STRICT-LEGACY", name="x", brand="GENERAL", stock=10,
                price=10.0, cost_price=5.0, tax_rate=16.0)
    session.add(p)
    session.commit()
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"code": "STRICT-LEGACY", "name": "x", "brand": "GENERAL",
                   "quantity": 1, "price": "10"}],
    })
    assert r.status_code == 400


# ─────────── #18：流水接口恢复 transactions:history ───────────
def _staff(session, username, perms):
    staff = StaffUser(username=username, password_hash=hash_password("StaffPass123"),
                      role="staff", permissions_json=json.dumps(perms))
    session.add(staff)
    session.commit()
    session.refresh(staff)
    return staff


def _login(client, username):
    r = client.post("/api/auth/login", json={"username": username, "password": "StaffPass123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_ledger_read_requires_transactions_history(real_auth_client, session):
    _staff(session, "ledger_viewer", ["parts:view"])
    headers = _login(real_auth_client, "ledger_viewer")
    assert real_auth_client.get("/api/transactions", headers=headers).status_code == 403


def test_ledger_read_allowed_with_history(real_auth_client, session):
    _staff(session, "ledger_hist", ["transactions:history"])
    headers = _login(real_auth_client, "ledger_hist")
    assert real_auth_client.get("/api/transactions", headers=headers).status_code == 200
