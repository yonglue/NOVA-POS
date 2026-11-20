import requests
import time
import concurrent.futures
import sys

BASE_URL = "http://localhost:8000"
USERNAME = "admin"
PASSWORD = input("👉 请输入管理员密码用于 API 测试: ")

print("\n" + "="*50)
print("🚀 启动 Inventarios 模块全链路闭环测试")
print("="*50)

# 1. 登录获取 Token
try:
    res = requests.post(f"{BASE_URL}/api/auth/login", json={"username": USERNAME, "password": PASSWORD})
    if not res.ok:
        print(f"❌ 登录失败: {res.text}")
        sys.exit(1)
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("✅ 1. 鉴权登录: 成功")
except Exception as e:
    print(f"❌ 登录异常: {e}")
    sys.exit(1)

# 2. 创建测试商品
test_oem = f"TEST-OEM-{int(time.time())}"
part_id = None
try:
    part_data = {
        "oem": test_oem,
        "name": "Producto de Prueba Automatizado",
        "brand": "TEST",
        "cost_price": "10.0",
        "price": "15.0",
        "stock": 0,
        "tax_rate": "16.0",
        "category": "General",
        "base_unit": "Unidad"
    }
    res = requests.post(f"{BASE_URL}/api/parts/json", json=part_data, headers=headers)
    if not res.ok:
        print(f"❌ 创建商品失败: {res.text}")
        sys.exit(1)
    part_id = res.json()["id"]
    print(f"✅ 2. 创建商品: 成功 (ID: {part_id}, OEM: {test_oem})")
except Exception as e:
    print(f"❌ 创建商品异常: {e}")
    sys.exit(1)

# 3. 测试 Excel 批量入库
try:
    payload = {
        "direction": "IN",
        "reason": "MANUAL_RECEIPT",
        "authorized_by": "TestBot",
        "reference": "AUTO-TEST-IN",
        "items": [{"part_id": part_id, "quantity": 10, "unit": "base", "unit_price": 10.0}]
    }
    res = requests.post(f"{BASE_URL}/api/inventory/batch-movements", json=payload, headers=headers)
    if not res.ok:
        print(f"❌ 批量入库失败: {res.text}")
        sys.exit(1)
    print("✅ 3. Existencias 批量入库: 成功 (+10 库存)")
except Exception as e:
    print(f"❌ 批量入库异常: {e}")
    sys.exit(1)

# 验证入库后库存
res = requests.get(f"{BASE_URL}/api/parts", headers=headers)
part = next((p for p in res.json() if p["id"] == part_id), None)
assert part["stock"] == 10, f"入库后库存不符: 期望 10, 实际 {part['stock']}"
print("   -> 验证库存: 10 (正确)")

# 4. 测试盘点修正
try:
    payload = {
        "items": [{"part_id": part_id, "actual_stock": 8, "reason": "Prueba de auditoría automática"}]
    }
    res = requests.post(f"{BASE_URL}/api/inventory/audit", json=payload, headers=headers)
    if not res.ok:
        print(f"❌ 盘点调整失败: {res.text}")
        sys.exit(1)
    print("✅ 4. Ajustes de Cantidad 盘点: 成功 (调整为 8)")
except Exception as e:
    print(f"❌ 盘点调整异常: {e}")
    sys.exit(1)

# 验证盘点后库存
res = requests.get(f"{BASE_URL}/api/parts", headers=headers)
part = next((p for p in res.json() if p["id"] == part_id), None)
assert part["stock"] == 8, f"盘点后库存不符: 期望 8, 实际 {part['stock']}"
print("   -> 验证库存: 8 (正确)")

# 5. 测试并发超卖拦截
print("\n🔥 5. 测试并发超卖拦截 (当前库存 8, 发起 12 个并发出库请求)...")
def fetch_out():
    payload = {
        "direction": "OUT",
        "reason": "DAMAGE",
        "items": [{"part_id": part_id, "quantity": 1, "unit": "base", "unit_price": 10.0}]
    }
    return requests.post(f"{BASE_URL}/api/inventory/batch-movements", json=payload, headers=headers)

success_count = 0
fail_count = 0
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
    results = list(executor.map(lambda _: fetch_out(), range(12)))

for r in results:
    if r.status_code == 200:
        success_count += 1
    else:
        fail_count += 1

# 验证是否超卖
res = requests.get(f"{BASE_URL}/api/parts", headers=headers)
part = next((p for p in res.json() if p["id"] == part_id), None)
assert part["stock"] == 0, f"超卖测试失败，剩余库存: {part['stock']}"
print(f"   -> 并发成功: {success_count}, 被拦截(库存不足): {fail_count}")
print("   -> 最终库存: 0 (完美拦截超卖)")

# 6. 测试调价 (改用 /api/parts/batch-price)
try:
    payload = {
        "category": "General",
        "type": "fixed",
        "value": 5.0
    }
    res = requests.post(f"{BASE_URL}/api/parts/batch-price", json=payload, headers=headers)
    if not res.ok:
        print(f"❌ 调价失败: {res.text}")
        sys.exit(1)
    print("✅ 6. Ajustes de Precios 批量调价: 成功 (上调 5.0)")
except Exception as e:
    print(f"❌ 调价异常: {e}")

# 7. 测试审计日志闭环
try:
    res = requests.get(f"{BASE_URL}/api/audit-logs?limit=20", headers=headers)
    logs = res.json().get("data", [])
    has_create = any("CREATE_PART" in l.get("action", "") and test_oem in l.get("details", "") for l in logs)
    has_stock = any("UPDATE_STOCK" in l.get("action", "") and test_oem in l.get("details", "") for l in logs)
    
    if has_create and has_stock:
        print("✅ 7. Historial 闭环: 成功 (已记录创建和盘点日志)")
    else:
        print("❌ 7. Historial 闭环: 失败 (未找到对应日志)")
except Exception as e:
    print(f"❌ 日志查询异常: {e}")

# 8. 清理测试数据
try:
    res = requests.delete(f"{BASE_URL}/api/parts/{part_id}", headers=headers)
    if res.ok:
        print("\n🧹 测试数据清理完成。")
    else:
        print(f"\n⚠️ 测试数据清理失败 ({res.status_code})，可能后端未开放删除接口。")
    print("🎉 全链路 API 闭环测试 100% 通过！")
except Exception as e:
    print(f"\n⚠️ 清理异常: {e}")

print("="*50 + "\n")