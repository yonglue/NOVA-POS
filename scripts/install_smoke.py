"""装机冒烟脚本（真实 PostgreSQL + 真实鉴权链路）：
清库 → 导入商品 → 卖单 → 部分退款 → 编辑商品 → 核对库存与利润恒等式。

用法：
  scripts/install_smoke.py [DATABASE_URL]
默认目标库：postgresql+psycopg://elias@localhost:5432/tos_erp_install_smoke
只允许指向 tos_erp_install_smoke（防止误清生产库）。
"""
import json
import os
import sys

DB_URL = sys.argv[1] if len(sys.argv) > 1 else "postgresql+psycopg://elias@localhost:5432/tos_erp_install_smoke"
assert "tos_erp_install_smoke" in DB_URL, "冒烟脚本只允许跑在 tos_erp_install_smoke 专用库上"
os.environ["TK_DATABASE_URL"] = DB_URL
os.environ["TK_IGTF_RATE"] = "0.03"

import psycopg
from fastapi.testclient import TestClient
from sqlalchemy import text

# ── 1. 清库 + 迁移 ──
conn = psycopg.connect(DB_URL.replace("+psycopg", ""), autocommit=True)
conn.execute("DROP SCHEMA public CASCADE")
conn.execute("CREATE SCHEMA public")
conn.close()

from alembic import command
from alembic.config import Config
from types import SimpleNamespace

cfg = Config("alembic.ini")
cfg.cmd_opts = SimpleNamespace(x=[f"url={DB_URL}"])
command.upgrade(cfg, "head")
print("✅ 清库 + alembic upgrade head 完成")

from app.main import app
from app.database import engine
from app.models import AdminUser, Order, OrderItem, Product, InventoryTransaction, Client
from app.security import hash_password
from sqlmodel import Session, select

# ── 2. 建管理员（模拟 setup，TestClient 的 client.host 不是回环所以直接落库）──
with Session(engine) as s:
    s.add(AdminUser(username="smoke_admin", password_hash=hash_password("SmokePass123"), role="super_admin"))
    s.commit()
print("✅ 超级管理员 smoke_admin 已创建")

client = TestClient(app)

# ── 3. 真实登录 ──
r = client.post("/api/auth/login", json={"username": "smoke_admin", "password": "SmokePass123"})
assert r.status_code == 200, r.text
token = r.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}
print("✅ 登录成功，取得 JWT")

# ── 3.1 4.12 起必须开班才能结账（点钞开班）──
r = client.post("/api/pos/shifts/open", headers=headers,
                json={"opening_float_usd": "0", "opening_float_bs": "0"})
assert r.status_code == 200, r.text
print("✅ 开班成功（opening_counted）")

# ── 4. 导入商品（含库存列，update_stock=true）──
csv_data = (
    "Código,Nombre,Marca,Categoría,Stock,Precio Venta (USD),Precio Compra (USD),IVA (%)\n"
    "SMK-A,Filtro de aceite,GENERAL,Filtros,100,10.00,5.00,16\n"
    "SMK-B,Bujía,GENERAL,Encendido,50,20.00,8.00,16\n"
)
r = client.post("/api/import/parts?update_stock=true", headers=headers,
                files={"file": ("parts.csv", csv_data.encode("utf-8"), "text/csv")})
assert r.status_code == 200, r.text
print("✅ 商品导入:", r.json()["created_count"], "新建，", r.json()["stock_adjusted_count"], "库存调整")

with Session(engine) as s:
    part_a = s.exec(select(Product).where(Product.oem == "SMK-A")).one()
    part_b = s.exec(select(Product).where(Product.oem == "SMK-B")).one()
    assert part_a.stock == 100 and part_b.stock == 50
    a_id, b_id = part_a.id, part_b.id
    # 恒等式：库存 == 最新流水 balance_after
    for p in (part_a, part_b):
        last = s.exec(select(InventoryTransaction).where(
            InventoryTransaction.part_id == p.id).order_by(InventoryTransaction.id.desc())).first()
        assert last is not None and last.balance_after == p.stock
print("✅ 导入后库存与台账一致 (A=100, B=50)")

# ── 5. 卖单（现金，A×5 + B×2）──
r = client.post("/api/pos/orders", headers=headers, json={
    "client_name": "Cliente General",
    "payment_method": "Cash_USD",
    "payment_splits": {"cashUsd": 90.0, "cardPos": 0, "pagoMovil": 0, "cashBs": 0},
    "items": [
        {"oem": "SMK-A", "name": "Filtro de aceite", "brand": "GENERAL", "quantity": 5, "price": "10"},
        {"oem": "SMK-B", "name": "Bujía", "brand": "GENERAL", "quantity": 2, "price": "20"},
    ],
})
assert r.status_code == 200, r.text
order_resp = r.json()
oid = order_resp["order_id"]
print(f"✅ 卖单落库: {order_resp['order_no']} total={order_resp['total_usd']} "
      f"base={order_resp['base_amount_usd']} tax={order_resp['tax_amount_usd']}")

with Session(engine) as s:
    part_a = s.get(Product, a_id)
    part_b = s.get(Product, b_id)
    assert part_a.stock == 95 and part_b.stock == 48
    order = s.get(Order, oid)
    # 恒等式：total == base + tax + igtf
    assert abs(order.total_usd - (order.base_amount_usd + order.tax_amount_usd + order.igtf_amount_usd)) < 0.001
    oi_a = s.exec(select(OrderItem).where(OrderItem.order_id == oid, OrderItem.oem == "SMK-A")).one()
print("✅ 卖单后库存 (A=95, B=48)；订单总额恒等式成立")

# ── 6. 部分退款 A×1 ──
r = client.post(f"/api/pos/orders/{oid}/refund", headers=headers, json={
    "items": [{"order_item_id": oi_a.id, "quantity": 1}],
})
assert r.status_code == 200, r.text
refund_resp = r.json()
print(f"✅ 部分退款完成: {refund_resp['refund_amount_usd']} USD, order={refund_resp['order_status']}")

with Session(engine) as s:
    part_a = s.get(Product, a_id)
    assert part_a.stock == 96  # 95 + 1 回补
print("✅ 退款后库存回补 (A=96)")

# ── 7. 编辑商品 B（CAS：expected_stock 必须匹配，否则 409）──
r = client.put(f"/api/parts/{b_id}/json", headers=headers, json={
    "oem": "SMK-B", "name": "Bujía", "brand": "GENERAL", "category": "Encendido",
    "stock": 40, "expected_stock": 48, "price": "20", "tax_rate": "0.16",
})
assert r.status_code == 200, r.text
r = client.put(f"/api/parts/{b_id}/json", headers=headers, json={
    "oem": "SMK-B", "name": "Bujía", "brand": "GENERAL", "category": "Encendido",
    "stock": 40, "expected_stock": 48, "price": "20", "tax_rate": "0.16",
})
assert r.status_code == 409, "过期 expected_stock 必须 409"
with Session(engine) as s:
    part_b = s.get(Product, b_id)
    assert part_b.stock == 40
    # 编辑库存变化必须留流水
    edit_tx = s.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == b_id,
        InventoryTransaction.type == "OUT",
    ).order_by(InventoryTransaction.id.desc())).first()
    assert edit_tx is not None and edit_tx.quantity == 8
print("✅ 商品编辑：绝对值生效(B=40)、过期保存 409、流水已写")

# ── 8. 利润恒等式核对 ──
from datetime import date as _date
from app.services.receivables import business_today
from app.services.profit_summary import compute_profit_summary

with Session(engine) as s:
    summary = compute_profit_summary(s, business_today(), business_today())
    # A×5=50 base 43.10 tax 6.90（16%）；B×2=40 base 34.48 tax 5.52 → 合计 base 77.59
    # 退款 A×1：退回 base 8.62、tax 1.38 → 净 base 68.97 / tax 11.04
    assert abs(summary["revenue_net"] - 68.97) < 0.02, summary
    assert abs(summary["collected"] - (90.0 - 10.0)) < 0.01, summary  # 90 收 - 退 10
    assert abs(summary["cost"] - (25.0 + 16.0 - 5.0)) < 0.01, summary  # 5×5 + 2×8 - 1×5
    assert summary["cost_incomplete"] is False
    assert abs(summary["gross_profit"] - (68.97 - 36.0)) < 0.02, summary
    # 客户欠款 == 0（现金全收）
    debt = s.exec(select(Client.debt)).all()
    assert sum(float(d[0] or 0) for d in debt) == 0.0
    # 台账连续性：每个商品 stock == 最新 balance_after
    for pid in (a_id, b_id):
        p = s.get(Product, pid)
        last = s.exec(select(InventoryTransaction).where(
            InventoryTransaction.part_id == pid).order_by(InventoryTransaction.id.desc())).first()
        assert last.balance_after == p.stock, (pid, p.stock, last.balance_after)
print("✅ 利润恒等式通过:", json.dumps({
    "revenue_net": summary["revenue_net"], "collected": summary["collected"],
    "cost": summary["cost"], "gross_profit": summary["gross_profit"],
    "cost_incomplete": summary["cost_incomplete"],
}, ensure_ascii=False))

print("\n🎉 装机冒烟全部通过")
