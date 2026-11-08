#!/usr/bin/env python3
"""定向边界测试：现金退款现金流、部分还款后退款。"""
import os, sys, json, getpass, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine, text

for _p in [os.path.expanduser("~/tos-erp/.env"), ".env"]:
    if os.path.exists(_p):
        for _line in open(_p):
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k,_v = _line.split("=",1); os.environ.setdefault(_k.strip(),_v.strip())
        break
API="http://localhost:8001"; TOKEN=""; ENG=create_engine(os.environ["TK_DATABASE_URL"])

def req(m,p,b=None):
    h={"Content-Type":"application/json"}
    if TOKEN: h["Authorization"]=f"Bearer {TOKEN}"
    d=json.dumps(b).encode() if b is not None else None
    r=urllib.request.Request(API+p,data=d,headers=h,method=m)
    try:
        with urllib.request.urlopen(r,timeout=15) as resp:
            raw=resp.read().decode(); return resp.status,(json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw=e.read().decode()
        try: return e.code,(json.loads(raw) if raw else None)
        except: return e.code,raw

def db1(sql,**kw):
    with ENG.connect() as c: return c.execute(text(sql),kw).scalar()

def main():
    global TOKEN
    pw=getpass.getpass("admin 密码: ")
    st,r=req("POST","/api/auth/login",{"username":"admin","password":pw})
    TOKEN=r.get("access_token") or r.get("token") if isinstance(r, dict) else None
    if not TOKEN:
        sys.exit(f"登录失败或返回无 token（后端可能正在 reload，稍等几秒重跑）: {st} {r}")
    print(f"登录成功 (token {len(TOKEN)} 字符)")

    VE=timezone(timedelta(hours=-4)); today=datetime.now(VE).date().isoformat()

    print("\n" + "="*64); print("场景 A: 现金销售 → 现金退款，验证日结现金箱"); print("="*64)
    # 造商品
    st,p=req("POST","/api/parts/json",{"oem":"EDGE-CASH","name":"现金退款件","brand":"GENERAL",
        "category":"T","stock":0,"price":"10","cost_price":"5","tax_rate":"0"})
    pid=p.get("id")
    st,si=req("POST","/api/inventory/stock-in",{"items":[{"part_id":pid,"quantity":10}]})
    if st not in (200,201):
        sys.exit(f"stock-in 失败 {st} {si}")
    print(f"  stock-in 后库存={db1('SELECT stock FROM autopart WHERE id=:i',i=pid)}")
    # 现金销售 3 件 = 30
    st,o=req("POST","/api/pos/orders",{"client_name":"Walk-in","payment_method":"Cash_USD",
        "bcv_rate":900.0,"items":[{"oem":"EDGE-CASH","name":"现金退款件","brand":"GENERAL","quantity":3,"price":"10"}]})
    if st not in (200,201): sys.exit(f"销售失败 {st} {o}")
    oid=o.get("id") or o.get("order_id")
    print(f"  销售订单 {oid} 30 USD, 库存={db1('SELECT stock FROM autopart WHERE id=:i',i=pid)}")

    st,dc=req("GET",f"/api/reports/daily-close?date={today}")
    before_cash=dc["expected_cash_drawer"]["cashUsd"]; before_sales=dc["summary"]["total_sales_usd"]; before_ref=dc["summary"]["total_refund_usd"]
    print(f"  退款前: sales={before_sales} refund={before_ref} cashUsd={before_cash}")

    st,rr=req("POST",f"/api/pos/orders/{oid}/refund",{})
    if st not in (200,201): sys.exit(f"退款失败 {st} {rr}")

    st,dc=req("GET",f"/api/reports/daily-close?date={today}")
    after_cash=dc["expected_cash_drawer"]["cashUsd"]; after_sales=dc["summary"]["total_sales_usd"]; after_ref=dc["summary"]["total_refund_usd"]
    print(f"  退款后: sales={after_sales} refund={after_ref} cashUsd={after_cash}")
    print(f"  变化: sales -{round(before_sales-after_sales,2)} refund +{round(after_ref-before_ref,2)} cashUsd {round(after_cash-before_cash,2):+}")
    print(f"  期望: 现金箱应减少 30（真实现金退了出去）")
    print(f"  实际: cashUsd 变化 = {round(after_cash-before_cash,2):+}")
    print(f"  结论: {'✅ 现金箱正确回冲' if abs((after_cash-before_cash) - (-30)) < 0.01 else '❌ BUG: 现金退款未回冲现金箱'}")

    print("\n" + "="*64); print("场景 B: 挂账 → 部分还款 → 整单退款，验证负欠款防护"); print("="*64)
    # 建客户
    st,c=req("POST","/api/clients",{"name":"EDGE部分还款客户","credit_limit":1000,"debt":0,"payment_terms":30})
    cid=c.get("id")
    # 挂账 5 件 = 50
    st,o=req("POST","/api/pos/orders",{"client_name":"EDGE部分还款客户","client_id":cid,
        "payment_method":"Fiado","bcv_rate":900.0,
        "items":[{"oem":"EDGE-CASH","name":"现金退款件","brand":"GENERAL","quantity":5,"price":"10"}]})
    if st not in (200,201): sys.exit(f"挂账失败 {st} {o}")
    oid=o.get("id") or o.get("order_id")
    print(f"  挂账 {oid} = 50, debt={db1('SELECT debt FROM client WHERE id=:i',i=cid)}")
    # 还款 30
    st,rp=req("POST","/api/clients/repay",{"client_name":"EDGE部分还款客户","client_id":cid,
        "amount_paid":30,"currency":"USD","payment_method":"CASH_USD"})
    print(f"  还款 30: {st}, debt={db1('SELECT debt FROM client WHERE id=:i',i=cid)}")
    print(f"  订单: paid={db1('SELECT paid_amount_usd FROM orders WHERE id=:i',i=oid)}, "
          f"status={db1('SELECT payment_status FROM orders WHERE id=:i',i=oid)}")
    # 整单退款
    st,rr=req("POST",f"/api/pos/orders/{oid}/refund",{})
    print(f"  退款: {st} {rr if st>=400 else ''}")
    debt_after=float(db1('SELECT debt FROM client WHERE id=:i',i=cid))
    paid_after=float(db1('SELECT paid_amount_usd FROM orders WHERE id=:i',i=oid) or 0)
    print(f"  退款后: debt={debt_after}, 退款单 paid={paid_after}")
    print(f"  期望: unpaid=20 被冲减, debt 从 20 -> 0；订单 paid 保持 30 或清 0（语义待定）")
    print(f"  结论: {'✅ 无负欠款' if debt_after >= -0.01 else '❌ BUG: 负欠款 debt='+str(debt_after)}")

if __name__ == "__main__":
    main()
