import os
import sys
import random
import time
import json
from datetime import datetime, timedelta
from sqlalchemy import insert, text, inspect
from sqlalchemy.sql.sqltypes import String, Integer, Float, Numeric, DateTime, Boolean

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import engine
from app.models import (
    Client, AutoPart, Supplier, Order, OrderItem, InventoryTransaction, 
    ClientPaymentRecord, QuotationRecord, Expense, PurchaseOrder
)
# 尝试导入 FMCG 的多单位模型
try:
    from app.plugins.fmcg.models import ProductUnit
    HAS_UNITS = True
except ImportError:
    HAS_UNITS = False

def auto_fill(model_class, data_list):
    """动态检查模型的所有非空字段，缺少的自动用默认值填上"""
    mapper = inspect(model_class)
    for data in data_list:
        for col in mapper.columns:
            if not col.nullable and col.key not in data and col.key != 'id':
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
    print(f"🚀 开始生成高阶压测数据，每个主表 {count} 条...")
    now = datetime.now()
    
    with engine.begin() as conn:
        print("🧹 正在清空旧数据...")
        tables = "order_items, orders, inventorytransaction, clientpaymentrecord, client, autopart, suppliers, quotationrecord, expenses, purchase_orders, fmcg_product_unit"
        try:
            conn.execute(text(f'TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE;'))
        except Exception as e:
            # 兼容某些表可能还没建的情况
            conn.execute(text('TRUNCATE TABLE order_items, orders, inventorytransaction, clientpaymentrecord, client, autopart, suppliers RESTART IDENTITY CASCADE;'))
    
    # 1. 商品与多单位
    print("📦 生成商品及多单位...")
    parts_data = []
    units_data = []
    for i in range(1, count + 1):
        base_price = round(random.uniform(5.0, 150.0), 2)
        part_id = i
        parts_data.append({
            "id": part_id,
            "oem": f"OEM-{i:05d}",
            "name": f"Repuesto Automotriz {i}",
            "brand": random.choice(["BOSCH", "NGK", "MOBIL", "FRAM", "DELPHI", "VALEO"]),
            "category": random.choice(["Filtros", "Bujías", "Aceites", "Frenos"]),
            "stock": random.randint(100, 2000),
            "price": base_price,
            "cost_price": round(base_price * 0.7, 2),
            "taller_price": round(base_price * 0.9, 2),
            "mayorista_price": round(base_price * 0.8, 2),
            "bin_location": f"Estante {random.choice(['A','B','C'])}-{random.randint(1,50)}",
            "barcode": f"200{i:010d}",
            "tax_rate": 0.16
        })
        # 给 30% 的商品加上多单位 (箱/个)
        if HAS_UNITS and random.random() < 0.3:
            units_data.append({"product_id": part_id, "code": "UN", "name": "Unidad", "is_base": True, "qty_per_base": 1, "created_at": now})
            units_data.append({"product_id": part_id, "code": "BOX", "name": "Caja x24", "is_base": False, "qty_per_base": 24, "created_at": now})

    with engine.begin() as conn:
        conn.execute(insert(AutoPart), auto_fill(AutoPart, parts_data))
        if HAS_UNITS and units_data:
            conn.execute(insert(ProductUnit), auto_fill(ProductUnit, units_data))
    
    # 2. 客户 (欠款初始化，后面根据订单动态累加)
    print("👥 生成客户...")
    clients_data = []
    for i in range(1, count + 1):
        clients_data.append({
            "id": i,
            "client_code": f"TK{i:05d}",
            "name": f"Cliente / Taller {i}",
            "phone": f"+58414{random.randint(1000000, 9999999)}",
            "debt": 0.0,
            "credit_limit": random.choice([500.0, 1000.0, 2000.0, 5000.0]),
            "client_type": random.choice(["Regular", "Taller", "Mayorista"]),
            "payment_terms": random.choice([15, 30, 45]),
            "timestamp": (now - timedelta(days=random.randint(1, 365))).strftime("%Y-%m-%d %H:%M")
        })

    # 3. 供应商
    print("🏭 生成供应商...")
    suppliers_data = []
    for i in range(1, count + 1):
        suppliers_data.append({
            "id": i,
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

    # 4. 订单 (包含状态、混合支付、欠款逻辑)
    print("🧾 生成订单 (带财务逻辑)...")
    orders_data = []
    client_debts = {c["id"]: 0.0 for c in clients_data} # 用于累加客户欠款
    
    for i in range(1, count + 1):
        client_idx = random.randint(1, len(clients_data))
        client_name = clients_data[client_idx - 1]["name"]
        order_time = now - timedelta(days=random.randint(0, 365), hours=random.randint(0, 23))
        
        total = 116.0
        # 决定订单的财务状态
        status_rand = random.random()
        if status_rand < 0.6:
            payment_status = "PAID"
            paid_amount = total
            status = "COMPLETED"
        elif status_rand < 0.8:
            payment_status = "UNPAID"
            paid_amount = 0.0
            status = "COMPLETED"
        elif status_rand < 0.95:
            payment_status = "PARTIAL"
            paid_amount = round(random.uniform(10.0, 100.0), 2)
            status = "COMPLETED"
        else:
            payment_status = "PAID"
            paid_amount = total
            status = "REFUNDED"  # 退款订单
            
        # 累加客户欠款
        if payment_status != "PAID" and status != "REFUNDED":
            client_debts[client_idx] += (total - paid_amount)
            
        # 生成混合支付 JSON
        payment_splits = None
        if random.random() < 0.4:
            payment_splits = json.dumps({
                "cashUsd": round(paid_amount * 0.5, 2),
                "cardPos": round(paid_amount * 0.5 * 36.5, 2),
                "pagoMovil": 0,
                "cashBs": 0
            })

        orders_data.append({
            "order_no": f"ORD-{i:06d}",
            "client_name": client_name,
            "client_id": client_idx,
            "operator": "admin",
            "base_amount_usd": 100.0,
            "tax_amount_usd": 16.0,
            "igtf_amount_usd": 0.0,
            "total_usd": total,
            "bcv_rate": 36.5,
            "total_bs": total * 36.5,
            "payment_method": "Pago_Mixto" if payment_splits else random.choice(["Cash_USD", "Pago_Movil", "Transfer"]),
            "payment_splits": payment_splits,
            "status": status,
            "paid_amount_usd": paid_amount,
            "payment_status": payment_status,
            "created_at": order_time
        })

    # 更新客户的最终欠款
    for c in clients_data:
        c["debt"] = round(client_debts[c["id"]], 2)

    with engine.begin() as conn:
        conn.execute(insert(Client), auto_fill(Client, clients_data))
        conn.execute(insert(Order), auto_fill(Order, orders_data))

    # 5. 订单明细
    print("🛒 生成订单明细...")
    items_data = []
    for i in range(1, count + 1):
        for _ in range(random.randint(1, 3)): # 每单 1-3 个商品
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
            "type": random.choice(["IN", "OUT", "PURCHASE_RECEIVE", "REFUND"]),
            "quantity": qty,
            "unit_price": unit_p,
            "total_amount": round(unit_p * qty, 2),
            "customer_or_supplier": random.choice(["Proveedor Test", "Cliente General"]),
            "timestamp": trans_time.strftime("%Y-%m-%d %H:%M")
        })
    with engine.begin() as conn:
        conn.execute(insert(InventoryTransaction), auto_fill(InventoryTransaction, trans_data))

    # 7. 收款记录
    print("💰 生成客户付款记录...")
    payments_data = []
    for i in range(1, int(count / 2) + 1):
        client_idx = random.randint(1, len(clients_data))
        pay_time = now - timedelta(days=random.randint(0, 365))
        payments_data.append({
            "client_id": client_idx,
            "client_name": clients_data[client_idx - 1]["name"],
            "amount_usd": round(random.uniform(10, 500), 2),
            "payment_method": random.choice(["Cash_USD", "Pago_Movil"]),
            "timestamp": pay_time.strftime("%Y-%m-%d %H:%M"),
            "reference_no": f"REF-{i:06d}"
        })
    with engine.begin() as conn:
        conn.execute(insert(ClientPaymentRecord), auto_fill(ClientPaymentRecord, payments_data))

    # 8. 报价单 (Quotations)
    print("📄 生成报价单记录...")
    quotes_data = []
    for i in range(1, int(count / 2) + 1):
        client_idx = random.randint(1, len(clients_data))
        quotes_data.append({
            "quotation_no": f"QT-{i:06d}",
            "client_id": client_idx,
            "client_name": clients_data[client_idx - 1]["name"],
            "total_usd": round(random.uniform(50, 1000), 2),
            "total_bs": round(random.uniform(50, 1000) * 36.5, 2),
            "bcv_rate": 36.5,
            "lang": "es",
            "items_json": json.dumps([{"oem": "OEM-00001", "name": "Item Test", "price": 10, "qty": 2}]),
            "timestamp": (now - timedelta(days=random.randint(0, 30))).strftime("%Y-%m-%d %H:%M")
        })
    with engine.begin() as conn:
        conn.execute(insert(QuotationRecord), auto_fill(QuotationRecord, quotes_data))

    # 9. 采购订单 (Purchase Orders)
    print("📦 生成采购订单...")
    pos_data = []
    for i in range(1, int(count / 2) + 1):
        sup_idx = random.randint(1, len(suppliers_data))
        pos_data.append({
            "po_no": f"PO-{i:06d}",
            "supplier_id": sup_idx,
            "status": "PENDING",
            "total_amount_usd": round(random.uniform(100, 5000), 2),
            "paid_amount_usd": 0.0,
            "payment_status": "UNPAID",
            "items_json": json.dumps([{"part_id": 1, "qty": 10, "cost": 5}]),
            "created_at": now - timedelta(days=random.randint(0, 60))
        })
    with engine.begin() as conn:
        conn.execute(insert(PurchaseOrder), auto_fill(PurchaseOrder, pos_data))

    # 10. 日常开支 (Expenses)
    print("💸 生成日常开支记录...")
    expenses_data = []
    for i in range(1, int(count / 4) + 1):
        expenses_data.append({
            "category": random.choice(["Alquiler", "Servicios", "Sueldos", "Logística"]),
            "description": f"Pago de {random.choice(['luz', 'agua', 'alquiler', 'flete'])}",
            "amount": round(random.uniform(10, 500), 2),
            "currency": random.choice(["USD", "BS"]),
            "exchange_rate": 36.5,
            "payment_method": random.choice(["Cash_USD", "Transfer"]),
            "created_by": "admin",
            "expense_date": (now - timedelta(days=random.randint(0, 90))).strftime("%Y-%m-%d")
        })
    with engine.begin() as conn:
        conn.execute(insert(Expense), auto_fill(Expense, expenses_data))

    end_time = time.time()
    print(f"\n🎉 全维度压测数据生成完毕！总耗时: {end_time - start_time:.2f} 秒")
    print("💡 数据亮点：包含真实欠款客户、混合支付订单、多单位商品、报价单及采购单。")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10000)
    args = parser.parse_args()
    
    confirm = input(f"🚨 确认会清空现有数据并生成 {args.count} 条（每表）数据。请输入 'YES': ")
    if confirm == "YES":
        seed_data(args.count)
