#!/usr/bin/env python3
"""全链路测试 - 步骤 5~11。沿用步骤 1-4 的数据。"""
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

def req(method, path, body=None, auth=True, raw=False):
    h = {"Content-Type": "application/json"}
    if auth and TOKEN: h["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(API + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            b = resp.read()
            if raw: return resp.status, b, dict(resp.headers)
            return resp.status, (json.loads(b.decode()) if b else None)
    except urllib.error.HTTPError as e:
        b = e.read()
        if raw: return e.code, b, dict(e.headers)
        try: return e.code, json.loads(b.decode()) if b else None
        except: return e.code, b

def db1(sql, **kw):
    with ENG.connect() as c:
        v = c.execute(text(sql), kw).scalar()
        return v

def dbrow(sql, **kw):
    with ENG.connect() as c:
        return c.execute(text(sql), kw).first()

results = []
def check(step, name, actual, expected, tol=0.011):
    if isinstance(actual,(int,float)) and isinstance(expected,(int,float)):
        ok = abs(float(actual)-float(expected)) <= tol
    else:
        ok = actual == expected
    results.append((step,name,ok,actual,expected))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}\n       实际={actual!r} 期望={expected!r}")

def section(n, t):
    print(f"\n{'='*64}\n步骤 {n}: {t}\n{'='*64}")

def main():
    global TOKEN
    pw = getpass.getpass("admin 密码: ")
    st, r = req("POST","/api/auth/login",{"username":"admin","password":pw},auth=False)
    if st != 200: sys.exit(f"登录失败 {st}: {r}")
    TOKEN = r.get("access_token") or r.get("token")
    print("登录成功")

    VE = timezone(timedelta(hours=-4))
    ve_today = datetime.now(VE).date().isoformat()

    cid     = db1("SELECT id FROM client WHERE name='客户B'")
    sup_id  = db1("SELECT id FROM suppliers WHERE name='供应商A'")
    part_id = db1("SELECT id FROM autopart WHERE oem='X-TEST' AND brand='TEST'")
    order_debt = db1("SELECT id FROM orders WHERE client_id=:i AND payment_status IN ('UNPAID','PARTIAL') ORDER BY id DESC LIMIT 1", i=cid)
    if not all([cid,sup_id,part_id,order_debt]):
        sys.exit(f"缺前置数据 cid={cid} sup={sup_id} part={part_id} order_debt={order_debt}；先跑步骤1-4")
    print(f"沿用: client={cid} supplier={sup_id} part={part_id} order_debt={order_debt}")
    print(f"VE 今天: {ve_today}")

    # 前置守卫：本脚本依赖"步骤 1-4 刚结束的干净状态"，不是幂等的。
    # 步骤 1-4 结束时的正确状态：客户B debt=50（步骤3挂账）、商品X stock=85、2 张订单；
    # 尚未产生：clientpaymentrecord / supplierpaymentrecord / expenses。
    problems = []
    _n = int(db1("SELECT count(*) FROM clientpaymentrecord") or 0)
    if _n != 0: problems.append(f"clientpaymentrecord {_n} 条（应为 0，步骤6已跑过）")
    _n = int(db1("SELECT count(*) FROM supplierpaymentrecord") or 0)
    if _n != 0: problems.append(f"supplierpaymentrecord {_n} 条（应为 0，步骤7已跑过）")
    _n = int(db1("SELECT count(*) FROM expenses") or 0)
    if _n != 0: problems.append(f"expenses {_n} 条（应为 0，步骤8已跑过）")
    _d = db1("SELECT debt FROM client WHERE name='客户B'")
    if _d is None: problems.append("客户B 不存在（步骤1-4 未跑）")
    elif abs(float(_d) - 50.0) > 0.01: problems.append(f"客户B debt={_d}（步骤1-4结束应为 50）")
    _s = db1("SELECT stock FROM autopart WHERE oem='X-TEST' AND brand='TEST'")
    if _s is None: problems.append("商品X 不存在（步骤1-4 未跑）")
    elif abs(float(_s) - 85.0) > 0.01: problems.append(f"商品X stock={_s}（步骤1-4结束应为 85）")
    if problems:
        sys.exit("拒绝运行：DB 不是步骤1-4 刚结束的状态。\n  " + "\n  ".join(problems) +
                 "\n请先 TRUNCATE 并重跑 chain_test.py（步骤1-4）。")

    # ===== 步骤 5: 退款 =====
    section(5, f"退款挂账单 order={order_debt} (50 USD)")
    check(5,"退款前 stock=85", float(db1("SELECT stock FROM autopart WHERE id=:i",i=part_id)), 85.0)
    check(5,"退款前 client.debt=50", float(db1("SELECT debt FROM client WHERE id=:i",i=cid)), 50.0)

    st, rr = req("POST", f"/api/pos/orders/{order_debt}/refund", {})
    print(f"  + refund -> {st} {rr if st>=400 else ''}")
    if st not in (200,201): sys.exit(f"退款失败: {rr}")

    check(5,"订单 status=REFUNDED", db1("SELECT status FROM orders WHERE id=:i",i=order_debt), "REFUNDED")
    check(5,"库存 85->90", float(db1("SELECT stock FROM autopart WHERE id=:i",i=part_id)), 90.0)
    check(5,"客户 debt 50->0", float(db1("SELECT debt FROM client WHERE id=:i",i=cid)), 0.0)
    lt = db1("SELECT type FROM inventorytransaction WHERE part_id=:i ORDER BY id DESC LIMIT 1", i=part_id)
    lb = float(db1("SELECT balance_after FROM inventorytransaction WHERE part_id=:i ORDER BY id DESC LIMIT 1", i=part_id))
    check(5,"流水 type=REFUND", lt, "REFUND")
    check(5,"流水 balance_after=90", lb, 90.0)

    st2,_ = req("POST", f"/api/pos/orders/{order_debt}/refund", {})
    check(5,"重复退款被拒 400", st2, 400)

    # ===== 步骤 6: 挂账 + 还款 =====
    section(6, "挂账 5 件 (90->85, debt 0->50) + 还款 30")
    st, o6 = req("POST","/api/pos/orders",{
        "client_name":"客户B","client_id":cid,"payment_method":"Fiado","bcv_rate":900.0,
        "items":[{"oem":"X-TEST","name":"测试商品X","brand":"TEST","quantity":5,"price":"10"}],
    })
    print(f"  + 挂账 -> {st} {o6 if st>=400 else ''}")
    if st not in (200,201): sys.exit(f"挂账失败: {o6}")
    o6_id = o6.get("id") or o6.get("order_id")
    check(6,"挂账后库存=85", float(db1("SELECT stock FROM autopart WHERE id=:i",i=part_id)), 85.0)
    check(6,"挂账后 client.debt=50", float(db1("SELECT debt FROM client WHERE id=:i",i=cid)), 50.0)

    st, rp = req("POST","/api/clients/repay",{
        "client_name":"客户B","client_id":cid,"amount_paid":30,
        "currency":"USD","payment_method":"CASH_USD",
    })
    print(f"  + repay -> {st} {rp if st>=400 else ''}")
    if st not in (200,201): sys.exit(f"还款失败: {rp}")

    check(6,"还款后 client.debt=20", float(db1("SELECT debt FROM client WHERE id=:i",i=cid)), 20.0)
    row = dbrow("SELECT payment_status, paid_amount_usd FROM orders WHERE id=:i", i=o6_id)
    check(6,"步骤6订单 payment_status=PARTIAL", row[0], "PARTIAL")
    check(6,"步骤6订单 paid=30", float(row[1]), 30.0)
    check(6,"ClientPaymentRecord 计数", int(db1("SELECT count(*) FROM clientpaymentrecord WHERE client_id=:i",i=cid)), 1)
    check(6,"还款金额=30", float(db1("SELECT amount_usd FROM clientpaymentrecord WHERE client_id=:i ORDER BY id DESC LIMIT 1",i=cid)), 30.0)

    # ===== 步骤 7: 供应商付款 =====
    section(7, "供应商 A 付款 200")
    check(7,"付款前 supplier.debt=500", float(db1("SELECT debt_usd FROM suppliers WHERE id=:i",i=sup_id)), 500.0)
    st, sp = req("POST", f"/api/suppliers/{sup_id}/pay",{
        "amount_paid":200,"currency":"USD","exchange_rate":900.0,"payment_method":"CASH_USD",
    })
    print(f"  + supplier pay -> {st} {sp if st>=400 else ''}")
    if st not in (200,201): sys.exit(f"供应商付款失败: {sp}")
    check(7,"supplier.debt 500->300", float(db1("SELECT debt_usd FROM suppliers WHERE id=:i",i=sup_id)), 300.0)
    check(7,"SupplierPaymentRecord 计数", int(db1("SELECT count(*) FROM supplierpaymentrecord")), 1)
    por = dbrow("SELECT payment_status, paid_amount_usd FROM purchase_orders WHERE supplier_id=:i ORDER BY id DESC LIMIT 1", i=sup_id)
    check(7,"PO payment_status=PARTIAL", por[0], "PARTIAL")
    check(7,"PO paid=200", float(por[1]), 200.0)

    # ===== 步骤 8: 开支 =====
    section(8, "开支 25 USD 现金")
    st, ex = req("POST","/api/expenses",{
        "category":"日常","description":"全链路测试开支","amount":25,
        "currency":"USD","exchange_rate":900.0,"payment_method":"CASH_USD",
        "expense_date": ve_today,
    })
    print(f"  + expense -> {st} {ex if st>=400 else ''}")
    if st not in (200,201): sys.exit(f"开支失败: {ex}")
    check(8,"Expense 计数", int(db1("SELECT count(*) FROM expenses")), 1)
    er = dbrow("SELECT amount, currency, expense_date FROM expenses")
    check(8,"amount=25", float(er[0]), 25.0)
    check(8,"currency=USD", er[1], "USD")
    check(8,"expense_date=VE 今天", str(er[2]), ve_today)

    # ===== 步骤 9: 日结 =====
    section(9, f"日结核对 date={ve_today}")
    st, dc = req("GET", f"/api/reports/daily-close?date={ve_today}")
    print(f"  + daily-close -> {st}")
    if st != 200: sys.exit(f"日结失败: {dc}")
    s = dc["summary"]
    print(f"  系统 summary: {json.dumps(s, ensure_ascii=False)}")
    print(f"  系统现金箱: {json.dumps(dc.get('expected_cash_drawer',{}), ensure_ascii=False)}")

    # DB 直接聚合作为期望（验证 API 聚合 == DB 事实）
    start_ve = datetime.strptime(ve_today,"%Y-%m-%d")
    end_ve   = start_ve + timedelta(days=1)
    start_utc= start_ve + timedelta(hours=4)
    end_utc  = end_ve   + timedelta(hours=4)
    exp_sales = float(db1("SELECT coalesce(sum(total_usd),0) FROM orders WHERE created_at>=:a AND created_at<:b AND status!='CANCELLED'", a=start_ve,b=end_ve))
    exp_ref   = float(db1("SELECT coalesce(sum(total_usd),0) FROM orders WHERE created_at>=:a AND created_at<:b AND status='REFUNDED'", a=start_ve,b=end_ve))
    exp_rep   = float(db1("SELECT coalesce(sum(amount_usd),0) FROM clientpaymentrecord WHERE timestamp>=:a AND timestamp<:b", a=start_utc,b=end_utc))
    exp_exp   = float(db1("SELECT coalesce(sum(CASE WHEN currency='USD' THEN amount ELSE amount/nullif(exchange_rate,0) END),0) FROM expenses WHERE created_at>=:a AND created_at<:b", a=start_utc,b=end_utc))
    exp_net   = exp_sales - exp_ref + exp_rep - exp_exp

    print(f"  DB 直接聚合: sales={exp_sales} refund={exp_ref} repaid={exp_rep} expenses={exp_exp} net={exp_net}")
    check(9,"total_sales == DB聚合", float(s["total_sales_usd"]), exp_sales)
    check(9,"total_refund == DB聚合", float(s["total_refund_usd"]), exp_ref)
    check(9,"total_repaid == DB聚合", float(s["total_repaid_usd"]), exp_rep)
    check(9,"total_expenses == DB聚合", float(s["total_expenses_usd"]), exp_exp)
    check(9,"net_cash_flow == 公式", float(s["net_cash_flow_usd"]), exp_net)

    print(f"\n  --- 口径分析（毛额法，2026-11-08 修复后）---")
    print(f"  计划书手工: sales=200 refund=50 repaid=30 exp=25 net=155")
    print(f"  代码实际:   sales={s['total_sales_usd']} refund={s['total_refund_usd']} repaid={s['total_repaid_usd']} exp={s['total_expenses_usd']} net={s['net_cash_flow_usd']}")
    print(f"  现金箱:     收现100(现金销售)+30(还款)-25(开支) = 105")
    print(f"  >> 毛额法：sales 含所有非 CANCELLED 订单（含 REFUNDED），refund 单独计负项。")
    print(f"     挂账/挂账退款走 other 渠道，不影响 cashUsd。")

    # ===== 步骤 10: 财务报表 =====
    section(10, "财务报表 analytics")
    st, fa = req("GET","/api/financial/analytics")
    print(f"  + analytics -> {st}")
    if st == 200:
        keys = ["total_revenue_usd","total_sales_usd","total_tax_usd","total_cost_usd",
                "gross_profit_usd","total_expenses_usd","net_profit_usd","profit_margin",
                "total_inventory_usd","total_debt_usd","order_count","bcv_rate"]
        print(f"  系统: {json.dumps({k:fa.get(k) for k in keys}, ensure_ascii=False)}")
        check(10,"total_expenses_usd=25", float(fa["total_expenses_usd"]), 25.0)
        # 其余字段打印供分析（_order_totals/_sales_cost 是否含 REFUNDED 未知）
        print("\n  --- 分析 ---")
        print(f"  total_revenue_usd={fa['total_revenue_usd']} (base，不含税)")
        print(f"  total_cost_usd={fa['total_cost_usd']} (售出成本，是否剔除退款单待确认)")
        print(f"  net_profit_usd={fa['net_profit_usd']} = revenue - cost - expenses")
        print(f"  手工参考: 收入应=150(现金100+挂账50,退款单剔除) 或 200(含退款单)")
        print(f"            成本应=75(净售15件×5) 或 100(含退款5件)")
    else:
        check(10,"analytics 200", st, 200)

    # ===== 步骤 11: 导出 =====
    section(11, "导出客户对账单 PDF")
    st, pdf, hdrs = req("GET", f"/api/clients/{cid}/statement", raw=True)
    ct = hdrs.get("Content-Type") or hdrs.get("content-type")
    print(f"  + statement -> {st}, content-type={ct}, size={len(pdf)} bytes")
    check(11,"HTTP 200", st, 200)
    check(11,"是 PDF", pdf[:4]==b"%PDF", True)
    check(11,"非空 (>1KB)", len(pdf)>1000, True)
    with open("/tmp/statement.pdf","wb") as f: f.write(pdf)
    print("  已存 /tmp/statement.pdf")

    # 尝试提取文本验证日期（项目自带 pymupdf/fitz）
    try:
        import fitz
        doc = fitz.open("/tmp/statement.pdf")
        txt = "".join(p.get_text() for p in doc)
        has_today = ve_today in txt
        print(f"  PDF 文本长度={len(txt)}, 含 VE 今天({ve_today})={has_today}")
        check(11,"PDF 含 VE 今天日期", has_today, True)
        # 打印日期附近的片段
        import re
        dates = re.findall(r"\d{4}-\d{2}-\d{2}", txt)[:5]
        print(f"  PDF 中出现的日期: {dates}")
    except Exception as e:
        print(f"  (PDF 文本提取失败，跳过日期断言: {e})")

    # ===== 汇总 =====
    print(f"\n{'='*64}\n汇总\n{'='*64}")
    total=len(results); passed=sum(1 for _,_,ok,_,_ in results if ok)
    print(f"总断言 {total}  PASS {passed}  FAIL {total-passed}")
    if total!=passed:
        print("\n失败项:")
        for s_,n,ok,a,e in results:
            if not ok: print(f"  步骤{s_} {n}: 实际={a!r} 期望={e!r}")
    json.dump([{"step":s_,"name":n,"ok":o,"actual":a,"expected":e} for s_,n,o,a,e in results],
              open("/tmp/chain_results_5_11.json","w"), indent=2, ensure_ascii=False, default=str)
    print("\n结果: /tmp/chain_results_5_11.json")

if __name__ == "__main__":
    main()
