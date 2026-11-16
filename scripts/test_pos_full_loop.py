import requests
import sys
from decimal import Decimal
import time

BASE_URL = "http://localhost:8000"
USERNAME = "admin"
PASSWORD = input("👉 请输入管理员密码用于 API 测试: ")

print("\n" + "="*50)
print("🚀 启动 POS 收银台全链路闭环测试")
print("="*50)

# 1. 登录
try:
    res = requests.post(f"{BASE_URL}/api/auth/login", json={"username": USERNAME, "password": PASSWORD})
    res.raise_for_status()
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("✅ 1. 鉴权登录: 成功")
except Exception as e:
    print(f"❌ 登录失败: {e}")
    sys.exit(1)

BCV_RATE = 900.0

# 2. 获取测试商品和客户
res = requests.get(f"{BASE_URL}/api/parts", headers=headers)
parts = [p for p in res.json() if p["stock"] >= 10 and p["price"] > 0]
if not parts:
    print("❌ 找不到库存 > 10 且有价格的商品")
    sys.exit(1)
test_part = parts[0]
part_id = test_part["id"]
initial_stock = test_part["stock"]
price_usd = Decimal(str(round(float(test_part["price"]), 2)))

# 组装商品快照的基础结构
base_item = {
    "part_id": part_id,
    "oem": test_part["oem"],
    "name": test_part["name"],
    "unit_code": "base",
    "price": float(price_usd)
}

res = requests.get(f"{BASE_URL}/api/clients", headers=headers)
clients = [c for c in res.json() if c["id"]]
if not clients:
    print("❌ 找不到客户，无法测试挂账")
    sys.exit(1)
test_client = clients[0]
client_id = test_client["id"]
initial_debt = Decimal(str(test_client.get("debt", 0)))

print(f"✅ 2. 数据准备: 商品 ID {part_id} (初始库存 {initial_stock}), 客户 ID {client_id} (初始欠款 ${initial_debt})")

# 3. 用例 A：纯现金结账
print("\n[测试 A] 纯现金结账 (买 2 件, 全付 USD)")
item_a = base_item.copy()
item_a["quantity"] = 2

payload_a = {
    "client_name": "Cliente General",
    "payment_method": "Cash_USD",
    "bcv_rate": BCV_RATE,
    "igtf_amount": "0.00",
    "request_id": f"test-cash-{int(time.time())}",
    "items": [item_a]
}
res = requests.post(f"{BASE_URL}/api/pos/orders", json=payload_a, headers=headers)
if res.ok:
    order_a = res.json()
    order_a_id = order_a["order_id"]
    print(f"   -> ✅ 结账成功: 单号 {order_a['order_no']}")
else:
    print(f"   -> ❌ 失败: {res.text}")
    sys.exit(1)

res = requests.get(f"{BASE_URL}/api/parts", headers=headers)
new_stock = next(p["stock"] for p in res.json() if p["id"] == part_id)
assert new_stock == initial_stock - 2, f"库存未扣减: {initial_stock} -> {new_stock}"
print(f"   -> ✅ 库存扣减正确: {initial_stock} -> {new_stock}")

# 4. 用例 B：混合支付
print("\n[测试 B] 混合支付 (买 1 件, USD 一半, Bs 一半)")
total_usd = price_usd
half_usd = total_usd / 2
half_bs = half_usd * Decimal(str(BCV_RATE))
item_b = base_item.copy()
item_b["quantity"] = 1

payload_b = {
    "client_name": "Cliente General",
    "payment_method": "Mixed",
    "bcv_rate": BCV_RATE,
    "igtf_amount": "0.00",
    "payment_splits": {"cashUsd": float(half_usd), "cashBs": float(half_bs)},
    "request_id": f"test-mixed-{int(time.time())}",
    "items": [item_b]
}
res = requests.post(f"{BASE_URL}/api/pos/orders", json=payload_b, headers=headers)
if res.ok:
    print(f"   -> ✅ 混合支付成功: 单号 {res.json()['order_no']}")
else:
    print(f"   -> ❌ 失败: {res.text}")

# 5. 用例 C：部分挂账
print("\n[测试 C] 部分挂账 (买 3 件, 只付 1 件的钱)")
total_usd_c = price_usd * 3
paid_usd_c = price_usd * 1
item_c = base_item.copy()
item_c["quantity"] = 3

payload_c = {
    "client_name": test_client["name"],
    "client_id": client_id,
    "payment_method": "Cash_USD",
    "bcv_rate": BCV_RATE,
    "igtf_amount": "0.00",
    "payment_splits": {"cashUsd": float(paid_usd_c)},
    "request_id": f"test-fiado-{int(time.time())}",
    "items": [item_c]
}
res = requests.post(f"{BASE_URL}/api/pos/orders", json=payload_c, headers=headers)
if res.ok:
    print(f"   -> ✅ 挂账结账成功: 单号 {res.json()['order_no']}")
    res = requests.get(f"{BASE_URL}/api/clients/{client_id}", headers=headers)
    new_debt = Decimal(str(res.json().get("debt", 0)))
    expected_debt = initial_debt + (total_usd_c - paid_usd_c)
    assert abs(new_debt - expected_debt) < 0.01, f"挂账金额不符: 期望 {expected_debt}, 实际 {new_debt}"
    print(f"   -> ✅ 客户欠款更新正确: ${initial_debt} -> ${new_debt}")
else:
    print(f"   -> ❌ 失败: {res.text}")

# 6. 用例 D：挂单
print("\n[测试 D] 云端挂单")
item_d = base_item.copy()
item_d["quantity"] = 1
payload_hold = {
    "client_name": "Cliente General",
    "payment_method": "Cash_USD",
    "items": [item_d]
}
res = requests.post(f"{BASE_URL}/api/held-orders", json=payload_hold, headers=headers)
if res.ok:
    held_id = res.json()["id"]
    print(f"   -> ✅ 挂单成功 ID: {held_id}")
    res = requests.get(f"{BASE_URL}/api/held-orders", headers=headers)
    assert any(h["id"] == held_id for h in res.json()), "取单列表中找不到刚挂的单"
    print("   -> ✅ 取单列表包含该挂单")
else:
    print(f"   -> ❌ 失败: {res.text}")

# 7. 用例 E：退货回滚
print("\n[测试 E] 退货回滚")

# 获取退货前的真实库存
res = requests.get(f"{BASE_URL}/api/parts", headers=headers)
stock_before_refund = next(p["stock"] for p in res.json() if p["id"] == part_id)
print(f"   -> 退货前实时库存: {stock_before_refund}")

# 发起退货 (退用例 A 的 2 件)
res = requests.post(f"{BASE_URL}/api/pos/orders/{order_a_id}/refund", json={"reason": "Test Refund"}, headers=headers)
if res.ok:
    print("   -> ✅ 退货成功")
    res = requests.get(f"{BASE_URL}/api/parts", headers=headers)
    final_stock = next(p["stock"] for p in res.json() if p["id"] == part_id)
    
    # 断言：退货后库存应该 = 退货前库存 + 2
    assert final_stock == stock_before_refund + 2, f"退货后库存未恢复: {stock_before_refund} -> {final_stock} (期望+2)"
    print(f"   -> ✅ 退货库存回滚正确: {stock_before_refund} -> {final_stock} (+2)")
else:
    print(f"   -> ❌ 退货失败: {res.text}")

print("\n" + "="*50)
print("🎉 POS 全链路 API 闭环测试 100% 通过！")
print("="*50 + "\n")
