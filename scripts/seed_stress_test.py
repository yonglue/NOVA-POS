import os
import sys
import random
import time
from datetime import datetime, timedelta
from sqlalchemy import insert, text, inspect
from sqlalchemy.sql.sqltypes import String, Integer, Float, Numeric, DateTime, Boolean

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import engine
from app.models import Client, AutoPart, Supplier, Order, OrderItem, InventoryTransaction, ClientPaymentRecord

def auto_fill(model_class, data_list):
    """动态检查模型的所有非空字段，缺少的自动用默认值填上，彻底杜绝 NotNullViolation"""
    mapper = inspect(model_class)
    for data in data_list:
        for col in mapper.columns:
            if not col.nullable and col.key not in data and col.key != 'id':
                # 根据字段类型自动给默认值
                if isinstance(col.type, String):
                    data[col.key] = "N/A"
                elif isinstance(col.type, (Integer,)):
                    data[col.key] = 0
                elif isinstance(col.type, (Float, Numeric)):
                    data[col.key] = 0.0
                elif isinstance(col.type, DateTime):
                    data[col.key] = datetime.now()
                elif isinstance(col.type, Boolean):
                    data[col.key] = False
    return data_list

def seed_data(count=10000):
    start_time = time.time()
    print(f"🚀 开始生成压测数据，每个主表 {count} 条...")
    now = datetime.now()
    
    with engine.begin() as conn:
        print("🧹 正在清空旧数据...")
        conn.execute(text('TRUNCATE TABLE order_items, orders, inventorytransaction, clientpaymentrecord, client, autopart, suppliers RESTART IDENTITY CASCADE;'))
    
    # 1. 商品
    print("📦 生成商品...")
    parts_data = []
    for i in range(1, count + 1):
        base_price = round(random.uniform(5.0, 150.0), 2)
        parts_data.append({
            "oem": f"OEM-{i:05d}",
            "name": f"Repuesto Automotriz {i}",
            "brand": random.choice(["BOSCH", "NGK", "MOBIL", "FRAM", "DELPHI", "VALEO"]),
            "category": random.choice(["Filtros", "Bujías", "Aceites", "Frenos"]),
            "stock": random.randint(10, 1000),
            "price": base_price,
            "cost_price": round(base_price * 0.7, 2),
            "taller_price": round(base_price * 0.9, 2),
            "mayorista_price": round(base_price * 0.8, 2),
            "bin_location": f"Estante {random.choice(['A','B','C'])}-{random.randint(1,50)}",
            "barcode": f"200{i:010d}",
            "tax_rate": 0.16
        })
    with engine.begin() as conn:
        conn.execute(insert(AutoPart), auto_fill(AutoPart, parts_data))
    
    # 2. 客户
    print("👥 生成客户...")
    clients_data = []
    for i in range(1, count + 1):
        clients_data.append({
            "client_code": f"TK{i:05d}",
            "name": f"Cliente / Taller {i}",
            "phone": f"+58414{random.randint(1000000, 9999999)}",
            "debt": 0.0,
            "credit_limit": random.choice([500.0, 1000.0, 2000.0]),
            "client_type": random.choice(["Regular", "Taller", "Mayorista"]),
            "payment_terms": random.choice([15, 30, 45]),
            "timestamp": (now - timedelta(days=random.randint(1, 365))).strftime("%Y-%m-%d %H:%M")
        })
    with engine.begin() as conn:
        conn.execute(insert(Client), auto_fill(Client, clients_data))

    # 3. 供应商
    print("🏭 生成供应商...")
    suppliers_data = []
    for i in range(1, count + 1):
        suppliers_data.append({
            "name": f"Proveedor {i}",
            "contact_person": f"Contacto {i}",
            "phone": f"+58412{random.randint(1000000, 9999999)}",
            "address": f"Zona Industrial {random.randint(1, 20)}",
            "debt_usd": round(random.uniform(0, 5000), 2),
            "payment_terms": 30,
            "credit_limit": 5000.0
        })
    with engine.begin() as conn:
        conn.execute(insert(Supplier), auto_fill(Supplier, suppliers_data))

    # 4. 订单
    print("🧾 生成订单...")
    orders_data = []
    for i in range(1, count + 1):
        client_idx = random.randint(0, len(clients_data) - 1)
        order_time = now - timedelta(days=random.randint(0, 365), hours=random.randint(0, 23))
        orders_data.append({
            "order_no": f"ORD-{i:06d}",
            "client_name": clients_data[client_idx]["name"],
            "client_id": client_idx + 1,
            "operator": "admin",
            "base_amount_usd": 100.0,
            "tax_amount_usd": 16.0,
            "igtf_amount_usd": 0.0,
            "total_usd": 116.0,
            "bcv_rate": 36.5,
            "total_bs": 4234.0,
            "payment_method": random.choice(["Cash_USD", "Pago_Movil", "Transfer"]),
            "status": "COMPLETED",
            "paid_amount_usd": 116.0,
            "payment_status": "PAID",
            "created_at": order_time
        })
    with engine.begin() as conn:
        conn.execute(insert(Order), auto_fill(Order, orders_data))

    # 5. 订单明细
    print("🛒 生成订单明细...")
    items_data = []
    for i in range(1, count + 1):
        for _ in range(2):
            part_idx = random.randint(0, len(parts_data) - 1)
            unit_price = parts_data[part_idx]["price"]
            qty = random.randint(1, 5)
            subtotal = round(unit_price * qty, 2)
            tax_amt = round(subtotal * 0.16, 2)
            
            items_data.append({
                "order_id": i,
                "part_id": part_idx + 1,
                "oem": parts_data[part_idx]["oem"],
                "name": f"Repuesto {part_idx + 1}",
                "quantity": qty,
                "price_usd": unit_price,
                "cost_price_usd": parts_data[part_idx]["cost_price"],
                "tax_rate": 0.16,
                "base_subtotal_usd": subtotal,
                "tax_subtotal_usd": tax_amt,
                "base_quantity": qty
            })
    with engine.begin() as conn:
        conn.execute(insert(OrderItem), auto_fill(OrderItem, items_data))

    # 6. 库存流水
    print("🔄 生成库存流水...")
    trans_data = []
    for i in range(1, count * 2 + 1):
        part_idx = random.randint(0, len(parts_data) - 1)
        trans_time = now - timedelta(days=random.randint(0, 365), hours=random.randint(0, 23))
        qty = random.randint(1, 10)
        unit_p = parts_data[part_idx]["price"]
        trans_data.append({
            "part_oem": parts_data[part_idx]["oem"],
            "part_name": parts_data[part_idx]["name"],
            "type": random.choice(["IN", "OUT"]),
            "quantity": qty,
            "unit_price": unit_p,
            "total_amount": round(unit_p * qty, 2),
            "customer_or_supplier": "Proveedor Test",  # 🌟 补齐了这个必填字段
            "timestamp": trans_time.strftime("%Y-%m-%d %H:%M")
        })
    with engine.begin() as conn:
        conn.execute(insert(InventoryTransaction), auto_fill(InventoryTransaction, trans_data))

    # 7. 收款记录
    print("💰 生成客户付款记录...")
    payments_data = []
    for i in range(1, int(count / 2) + 1):
        client_idx = random.randint(0, len(clients_data) - 1)
        pay_time = now - timedelta(days=random.randint(0, 365))
        payments_data.append({
            "client_name": clients_data[client_idx]["name"],
            "amount_usd": round(random.uniform(10, 500), 2),
            "payment_method": random.choice(["Cash_USD", "Pago_Movil"]),
            "timestamp": pay_time.strftime("%Y-%m-%d %H:%M"),
            "reference_no": f"REF-{i:06d}"
        })
    with engine.begin() as conn:
        conn.execute(insert(ClientPaymentRecord), auto_fill(ClientPaymentRecord, payments_data))

    end_time = time.time()
    print(f"\n🎉 压测数据生成完毕！总耗时: {end_time - start_time:.2f} 秒")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10000)
    args = parser.parse_args()
    
    confirm = input(f"🚨 确认会清空现有数据并生成 {args.count} 条数据。请输入 'YES': ")
    if confirm == "YES":
        seed_data(args.count)
