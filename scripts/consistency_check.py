#!/usr/bin/env python3
"""第二层：数据一致性核对。验证跨表恒等式。"""
import os, sys, json
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text

for _p in [os.path.expanduser("~/tos-erp/.env"), ".env"]:
    if os.path.exists(_p):
        for _line in open(_p):
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())
        break
ENG = create_engine(os.environ["TK_DATABASE_URL"])

results = []
def check(name, sql_left, sql_right, tol=0.011):
    with ENG.connect() as c:
        l = c.execute(text(sql_left)).scalar()
        r = c.execute(text(sql_right)).scalar()
    l = float(l or 0); r = float(r or 0)
    ok = abs(l - r) <= tol
    results.append((name, ok, l, r))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print(f"       左={l}  右={r}  差={round(l-r,4)}")

def detail(name, sql):
    with ENG.connect() as c:
        rows = c.execute(text(sql)).mappings().all()
    print(f"\n  --- {name} ({len(rows)} 行) ---")
    for row in rows:
        print(f"     {dict(row)}")

print("="*64); print("第二层：数据一致性核对"); print("="*64)

# 恒等式 1: 库存台账连续性 —— 每个商品最新 balance_after == stock
print("\n[1] 库存台账连续性")
with ENG.connect() as c:
    bad = c.execute(text("""
        SELECT p.id, p.oem, p.brand, p.stock,
               (SELECT balance_after FROM inventorytransaction t
                WHERE t.part_id = p.id ORDER BY t.timestamp DESC, t.id DESC LIMIT 1) AS last_balance
        FROM autopart p
        WHERE p.id IN (SELECT DISTINCT part_id FROM inventorytransaction WHERE part_id IS NOT NULL)
    """)).mappings().all()
mismatch = [r for r in bad if abs(float(r["stock"]) - float(r["last_balance"] or 0)) > 0.01]
if mismatch:
    print(f"  [FAIL] {len(mismatch)} 个商品 stock != last balance_after")
    for r in mismatch: print(f"        {dict(r)}")
    results.append(("库存台账连续性", False, len(mismatch), 0))
else:
    print(f"  [PASS] 全部 {len(bad)} 个商品的 stock == 最新流水 balance_after")
    results.append(("库存台账连续性", True, len(bad), len(bad)))

# 恒等式 2: 订单 total_usd == sum(order_items.subtotal_usd)
print("\n[2] 订单金额 = 明细之和")
check("SUM(order.total_usd) == SUM(order_items.subtotal_usd)",
      "SELECT COALESCE(SUM(total_usd),0) FROM orders WHERE status != 'CANCELLED'",
      "SELECT COALESCE(SUM(subtotal_usd),0) FROM order_items")

# 恒等式 3: client.debt == 未退款未付清订单的余额之和（每客户）
print("\n[3] 客户欠款 = 未付订单余额和（逐客户）")
with ENG.connect() as c:
    rows = c.execute(text("""
        SELECT c.id, c.name, c.debt,
               COALESCE((SELECT SUM(o.total_usd - o.paid_amount_usd)
                         FROM orders o
                         WHERE o.client_id = c.id
                           AND o.payment_status != 'PAID'
                           AND o.status NOT IN ('REFUNDED','CANCELLED')), 0) AS owed
        FROM client c WHERE c.debt > 0 OR c.debt < 0
    """)).mappings().all()
bad = [r for r in rows if abs(float(r["debt"]) - float(r["owed"])) > 0.01]
if bad:
    print(f"  [FAIL] {len(bad)} 个客户 debt != 未付余额和")
    for r in bad: print(f"        {dict(r)}")
    results.append(("client.debt == 未付余额和", False, len(bad), 0))
else:
    print(f"  [PASS] 全部 {len(rows)} 个有欠款客户的两套账一致")
    results.append(("client.debt == 未付余额和", True, len(rows), len(rows)))

# 恒等式 3b: 无负欠款
print("\n[3b] 无负欠款")
neg = ENG.connect().execute(text("SELECT COUNT(*) FROM client WHERE debt < -0.01")).scalar()
print(f"  [{'PASS' if neg==0 else 'FAIL'}] 负欠款客户数 = {neg}")
results.append(("无负欠款", neg==0, neg, 0))

# 恒等式 4: supplier.debt_usd == 未付清 PO 的余额之和
print("\n[4] 供应商应付 = 未付清采购单余额和")
with ENG.connect() as c:
    rows = c.execute(text("""
        SELECT s.id, s.name, s.debt_usd,
               COALESCE((SELECT SUM(po.total_amount_usd - po.paid_amount_usd)
                         FROM purchase_orders po
                         WHERE po.supplier_id = s.id
                           AND po.payment_status != 'PAID'
                           AND po.status = 'received'), 0) AS owed
        FROM suppliers s WHERE s.debt_usd > 0
    """)).mappings().all()
bad = [r for r in rows if abs(float(r["debt_usd"]) - float(r["owed"])) > 0.01]
if bad:
    print(f"  [FAIL] {len(bad)} 个供应商 debt_usd != 未付 PO 余额和")
    for r in bad: print(f"        {dict(r)}")
    results.append(("supplier.debt == 未付PO余额和", False, len(bad), 0))
else:
    print(f"  [PASS] 全部 {len(rows)} 个有应付供应商的两套账一致")
    results.append(("supplier.debt == 未付PO余额和", True, len(rows), len(rows)))

# 恒等式 5: paid_amount_usd <= total_usd（订单不超付）
print("\n[5] 订单 paid <= total")
over = ENG.connect().execute(text(
    "SELECT COUNT(*) FROM orders WHERE paid_amount_usd > total_usd + 0.01")).scalar()
print(f"  [{'PASS' if over==0 else 'FAIL'}] 超付订单数 = {over}")
results.append(("订单不超付", over==0, over, 0))

# 恒等式 6: 退款单 paid_amount_usd 应为 0（语义待定，先看实际）
print("\n[6] 退款单状态（观察项，非断言）")
detail("退款单", """SELECT id, status, payment_status, total_usd, paid_amount_usd
                     FROM orders WHERE status='REFUNDED' ORDER BY id""")

# 恒等式 7: 退款单的库存回滚是否已写 REFUND 流水
print("\n[7] 退款单库存回滚流水")
with ENG.connect() as c:
    rows = c.execute(text("""
        SELECT o.id AS order_id, o.status,
               (SELECT COUNT(*) FROM inventorytransaction t
                WHERE t.type='REFUND' AND t.customer_or_supplier LIKE '%'||o.client_name||'%') AS refund_tx
        FROM orders o WHERE o.status='REFUNDED'
    """)).mappings().all()
for r in rows:
    print(f"     订单 {r['order_id']}: REFUND 流水数={r['refund_tx']}")

# 恒等式 8: 日结 summary == DB 聚合（重算一次）
print("\n[8] 日结 summary 重算（VE 今天）")
from datetime import timezone
VE = timezone(timedelta(hours=-4))
ve_today = datetime.now(VE).date().isoformat()
start_ve = datetime.strptime(ve_today, "%Y-%m-%d")
end_ve = start_ve + timedelta(days=1)
start_utc = start_ve + timedelta(hours=4)
end_utc = end_ve + timedelta(hours=4)
with ENG.connect() as c:
    sales = float(c.execute(text("SELECT COALESCE(SUM(total_usd),0) FROM orders WHERE created_at>=:a AND created_at<:b AND status!='CANCELLED'"), {"a":start_ve,"b":end_ve}).scalar())
    ref = float(c.execute(text("SELECT COALESCE(SUM(total_usd),0) FROM orders WHERE created_at>=:a AND created_at<:b AND status='REFUNDED'"), {"a":start_ve,"b":end_ve}).scalar())
    rep = float(c.execute(text("SELECT COALESCE(SUM(amount_usd),0) FROM clientpaymentrecord WHERE timestamp>=:a AND timestamp<:b"), {"a":start_utc,"b":end_utc}).scalar())
    exp = float(c.execute(text("SELECT COALESCE(SUM(CASE WHEN currency='USD' THEN amount ELSE amount/nullif(exchange_rate,0) END),0) FROM expenses WHERE created_at>=:a AND created_at<:b"), {"a":start_utc,"b":end_utc}).scalar())
net = sales - ref + rep - exp
print(f"     DB聚合: sales={sales} refund={ref} repaid={rep} expenses={exp} net={net}")

# 汇总
print("\n" + "="*64); print("汇总"); print("="*64)
total = len([r for r in results if isinstance(r[1], bool)])
passed = sum(1 for r in results if isinstance(r[1], bool) and r[1])
print(f"恒等式断言 {total}  PASS {passed}  FAIL {total-passed}")
if total != passed:
    print("\n失败项:")
    for name, ok, l, r in results:
        if isinstance(ok, bool) and not ok:
            print(f"  {name}: 左={l} 右={r}")
