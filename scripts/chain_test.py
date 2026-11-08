#!/usr/bin/env python3
"""全链路测试 - 步骤 1~4。所有校验走 DB，API 只触发动作+取 ID。"""
import os, sys, json, getpass, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine, text

for _p in [os.path.expanduser("~/tos-erp/.env"), ".env"]:
    if os.path.exists(_p):
        for _line in open(_p):
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())
        break

API = "http://localhost:8001"
TOKEN = ""
ENG = create_engine(os.environ["TK_DATABASE_URL"])

def req(method, path, body=None, auth=True):
    h = {"Content-Type": "application/json"}
    if auth and TOKEN:
        h["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(API + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:    return e.code, json.loads(raw) if raw else None
        except: return e.code, raw

def db1(sql, **kw):
    with ENG.connect() as c:
        return c.execute(text(sql), kw).scalar()

def dbrow(sql, **kw):
    with ENG.connect() as c:
        return c.execute(text(sql), kw).first()

def get_id(resp, what):
    if isinstance(resp, dict):
        for k in ("id", "po_id", "order_id", "client_id", "supplier_id", "part_id"):
            if k in resp: return resp[k]
        if isinstance(resp.get("data"), dict):
            for k in ("id", "po_id", "order_id", "client_id", "supplier_id", "part_id"):
                if k in resp["data"]: return resp["data"][k]
    sys.exit(f"无法从 {what} 返回体提取 id，实际返回: {resp}")

results = []
def check(step, name, actual, expected):
    ok = actual == expected
    results.append((step, name, ok, actual, expected))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print(f"       实际={actual!r} 期望={expected!r}")

def section(n, t):
    print(f"\n{'='*64}\n步骤 {n}: {t}\n{'='*64}")

def order_row(oid):
    return dbrow("SELECT total_usd, payment_status, paid_amount_usd FROM orders WHERE id=:i", i=oid)

def main():
    global TOKEN
    pw = getpass.getpass("admin 密码: ")
    st, r = req("POST", "/api/auth/login",
                {"username": "admin", "password": pw}, auth=False)
    if st != 200: sys.exit(f"登录失败 {st}: {r}")
    TOKEN = r.get("access_token") or r.get("token")
    print(f"登录成功 (token {len(TOKEN)} 字符)")

    VE = timezone(timedelta(hours=-4))
    ve_today  = datetime.now(VE).date()
    utc_today = datetime.now(timezone.utc).date()
    print(f"VE 今天: {ve_today}   UTC 今天: {utc_today}"
          + ("   << 窗口效应存在，时区验证有效 >>" if ve_today != utc_today else ""))

    # ===== 步骤 1 =====
    section(1, "采购收货 - 供应商A / 商品X / 采购100@5")
    st, sup = req("POST", "/api/suppliers", {"name": "供应商A"})
    print(f"  + supplier -> {st} {sup if st>=400 else ''}")
    if st not in (200, 201): sys.exit(f"供应商创建失败: {sup}")
    sup_id = get_id(sup, "supplier")

    st, part = req("POST", "/api/parts/json", {
        "oem": "X-TEST", "name": "测试商品X", "brand": "TEST", "category": "TEST",
        "stock": 0, "price": "10", "cost_price": "5", "tax_rate": "0",
    })
    print(f"  + part     -> {st} {part if st>=400 else ''}")
    if st not in (200, 201): sys.exit(f"商品创建失败: {part}")
    part_id = get_id(part, "part")
    check(1, "商品初始 stock", float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id)), 0.0)

    # 1c) 修复验证：brand 不一致的采购单收货必须被拒绝（原 bug 会静默新建商品）
    st_bad, bad = req("POST", "/api/purchase-orders", {
        "supplier_name": "供应商A",
        "items": [{"oem": "X-TEST", "brand": "GENERAL", "name": "测试商品X",
                   "quantity": 100, "unit_price": "5"}],
    })
    if st_bad not in (200, 201): sys.exit(f"冲突采购单创建失败: {st_bad} {bad}")
    bad_po = get_id(bad, "bad_po")
    n_parts_before = int(db1("SELECT count(*) FROM autopart WHERE oem='X-TEST'"))
    stock_before   = float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id))
    st, rec_bad = req("POST", f"/api/purchase-orders/{bad_po}/receive", {})
    print(f"  + receive(brand=GENERAL) -> {st}  {rec_bad if st>=400 else '!!! 应被拒绝 !!!'}")
    check(1, "brand 不一致收货被拒", st, 400)
    check(1, "brand 不一致不新建商品",
          int(db1("SELECT count(*) FROM autopart WHERE oem='X-TEST'")), n_parts_before)
    check(1, "brand 不一致原库存不变",
          float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id)), stock_before)

    # 1d) 正常收货：brand 匹配
    st, po = req("POST", "/api/purchase-orders", {
        "supplier_name": "供应商A",
        "items": [{"oem": "X-TEST", "brand": "TEST", "name": "测试商品X",
                   "quantity": 100, "unit_price": "5"}],
    })
    print(f"  + PO       -> {st} {po if st>=400 else ''}")
    if st not in (200, 201): sys.exit(f"采购单创建失败: {po}")
    po_id = get_id(po, "po")

    st, rec = req("POST", f"/api/purchase-orders/{po_id}/receive", {})
    print(f"  + receive  -> {st} {rec if st>=400 else ''}")
    if st not in (200, 201): sys.exit(f"收货失败: {rec}")

    check(1, "商品 stock", float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id)), 100.0)
    check(1, "供应商 debt_usd", float(db1("SELECT debt_usd FROM suppliers WHERE id=:i", i=sup_id)), 500.0)
    lt = db1("SELECT type FROM inventorytransaction WHERE part_id=:i ORDER BY timestamp DESC, id DESC LIMIT 1", i=part_id)
    lb = float(db1("SELECT balance_after FROM inventorytransaction WHERE part_id=:i ORDER BY timestamp DESC, id DESC LIMIT 1", i=part_id))
    check(1, "流水 last type", lt, "PURCHASE_RECEIVE")
    check(1, "流水 last balance_after", lb, 100.0)
    po_row = dbrow("SELECT status, payment_status FROM purchase_orders WHERE id=:i", i=po_id)
    print(f"  PO DB: {po_row}")
    check(1, "PO status", po_row[0], "received")
    check(1, "PO payment_status", po_row[1], "UNPAID")
    rec_at = db1("SELECT received_at FROM purchase_orders WHERE id=:i", i=po_id)
    check(1, "PO received_at 已写入", rec_at is not None, True)

    # ===== 步骤 2 =====
    section(2, "POS 现金卖 X×10 @10 = 100 USD")
    st, order1 = req("POST", "/api/pos/orders", {
        "client_name": "Walk-in",
        "payment_method": "Cash_USD",
        "bcv_rate": 900.0,
        "items": [{"oem": "X-TEST", "name": "测试商品X",
                   "brand": "TEST", "quantity": 10, "price": "10"}],
    })
    print(f"  + order -> {st} {order1 if st>=400 else ''}")
    if st not in (200, 201): sys.exit(f"POS 现金销售失败: {order1}")
    o1 = get_id(order1, "order1")
    o = order_row(o1)
    check(2, "订单 total_usd",       float(o[0]), 100.0)
    check(2, "订单 payment_status",  o[1],        "PAID")
    check(2, "订单 paid_amount_usd", float(o[2]), 100.0)
    check(2, "商品 stock", float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id)), 90.0)
    lt = db1("SELECT type FROM inventorytransaction WHERE part_id=:i ORDER BY timestamp DESC, id DESC LIMIT 1", i=part_id)
    lb = float(db1("SELECT balance_after FROM inventorytransaction WHERE part_id=:i ORDER BY timestamp DESC, id DESC LIMIT 1", i=part_id))
    check(2, "流水 last type", lt, "OUT")
    check(2, "流水 last balance_after", lb, 90.0)

    print("\n  --- 时区验证：按 VE 今天 vs UTC 今天查历史 ---")
    def count_orders(r):
        if isinstance(r, list): return len(r)
        if isinstance(r, dict): return len(r.get("items") or r.get("orders") or r.get("data") or [])
        return 0
    st_ve,  r_ve  = req("GET", f"/api/pos/orders?date={ve_today.isoformat()}")
    st_utc, r_utc = req("GET", f"/api/pos/orders?date={utc_today.isoformat()}")
    n_ve, n_utc   = count_orders(r_ve), count_orders(r_utc)
    print(f"  date={ve_today}  -> HTTP {st_ve}, {n_ve} 条")
    print(f"  date={utc_today} -> HTTP {st_utc}, {n_utc} 条")
    check(2, f"按 VE 今天 {ve_today} 能查到刚下的单", n_ve >= 1, True)
    if ve_today != utc_today:
        check(2, f"按 UTC 今天 {utc_today} 查不到（VE 口径正确）", n_utc, 0)

    # ===== 步骤 3 =====
    section(3, "POS 挂账卖 X×5 @10 = 50 USD 给客户B(额度1000)")
    st, cli = req("POST", "/api/clients", {
        "name": "客户B", "credit_limit": 55, "debt": 0, "payment_terms": 30,
    })
    print(f"  + client -> {st} {cli if st>=400 else ''}")
    if st not in (200, 201): sys.exit(f"客户创建失败: {cli}")
    cid = get_id(cli, "client")
    c = dbrow("SELECT debt, credit_limit FROM client WHERE id=:i", i=cid)
    check(3, "客户 credit_limit", float(c[1]), 55.0)
    check(3, "客户初始 debt",     float(c[0]), 0.0)

    st, order2 = req("POST", "/api/pos/orders", {
        "client_name": "客户B", "client_id": cid,
        "payment_method": "Fiado",
        "bcv_rate": 900.0,
        "items": [{"oem": "X-TEST", "name": "测试商品X",
                   "brand": "TEST", "quantity": 5, "price": "10"}],
    })
    print(f"  + order -> {st} {order2 if st>=400 else ''}")
    if st not in (200, 201): sys.exit(f"挂账销售失败: {order2}")
    o2 = get_id(order2, "order2")
    o = order_row(o2)
    check(3, "订单 total_usd",       float(o[0]), 50.0)
    check(3, "订单 payment_status",  o[1],        "UNPAID")
    check(3, "订单 paid_amount_usd", float(o[2]), 0.0)
    check(3, "商品 stock", float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id)), 85.0)
    check(3, "客户 debt",   float(db1("SELECT debt FROM client WHERE id=:i",     i=cid)),   50.0)
    check(3, "客户未付订单数", int(db1("SELECT count(*) FROM orders WHERE client_id=:i AND payment_status IN ('UNPAID','PARTIAL')", i=cid)), 1)

    # ===== 步骤 4 =====
    section(4, "超额度挂账 - 卖6件×10=60 > 额度55-已欠50=5")
    n_ord_b   = int(db1("SELECT count(*) FROM orders"))
    n_item_b  = int(db1("SELECT count(*) FROM order_items"))
    stock_b   = float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id))
    debt_b    = float(db1("SELECT debt FROM client WHERE id=:i",     i=cid))

    st, err = req("POST", "/api/pos/orders", {
        "client_name": "客户B", "client_id": cid,
        "payment_method": "Fiado",
        "bcv_rate": 900.0,
        "items": [{"oem": "X-TEST", "name": "测试商品X",
                   "brand": "TEST", "quantity": 6, "price": "10"}],
    })
    print(f"  + order -> {st}  {err if st>=400 else '!!! 应被拒绝却成功 !!!'}")
    check(4, "HTTP 状态码", st, 400)
    check(4, "订单数不变",   int(db1("SELECT count(*) FROM orders")),      n_ord_b)
    check(4, "订单项数不变", int(db1("SELECT count(*) FROM order_items")), n_item_b)
    check(4, "库存不变",     float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id)), stock_b)
    check(4, "客户欠款不变", float(db1("SELECT debt FROM client WHERE id=:i",     i=cid)),    debt_b)
    check(4, "库存再核对=85",   float(db1("SELECT stock FROM autopart WHERE id=:i", i=part_id)), 85.0)
    check(4, "客户欠款再核对=50", float(db1("SELECT debt FROM client WHERE id=:i", i=cid)),   50.0)

    # ===== 汇总 =====
    print(f"\n{'='*64}\n汇总\n{'='*64}")
    total  = len(results)
    passed = sum(1 for _,_,ok,_,_ in results if ok)
    print(f"总断言 {total}  PASS {passed}  FAIL {total-passed}")
    if total != passed:
        print("\n失败项:")
        for s, n, ok, a, e in results:
            if not ok:
                print(f"  步骤{s} {n}: 实际={a!r} 期望={e!r}")
    json.dump([{"step":s,"name":n,"ok":o,"actual":a,"expected":e}
               for s,n,o,a,e in results],
              open("/tmp/chain_results_1_4.json","w"),
              indent=2, ensure_ascii=False, default=str)
    print(f"\n结果: /tmp/chain_results_1_4.json")
    print(f"关键 ID: sup={sup_id} part={part_id} po={po_id} order_cash={o1} client={cid} order_debt={o2}")

if __name__ == "__main__":
    main()
