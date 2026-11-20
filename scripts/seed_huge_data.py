import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
"""
TOS ERP 海量随机演示数据生成器
生成规模：约 3 万张订单 + 6 万条明细 + 6 万条库存流水
⚠️ 注意：该脚本会清空现有的业务数据！
"""
import sys
import os
import json
import random
import string
from datetime import datetime, timedelta, timezone
from sqlmodel import Session, text
from app.database import engine
from app.models import (
    Category, AutoPart, Supplier, Client, Expense,
    PurchaseOrder, Order, OrderItem, ClientPaymentRecord,
    InventoryTransaction
)

_VE_TZ = timezone(timedelta(hours=-4))
def now_ve():
    return datetime.now(_VE_TZ).replace(tzinfo=None)

def get_random_date(days_ago_max=365):
    delta = timedelta(
        days=random.randint(0, days_ago_max),
        hours=random.randint(0, 23),
        minutes=random.randint(0, 59)
    )
    return now_ve() - delta

def gen_random_string(length=8):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

def clean_database(session):
    print("🧹 正在清空现有业务数据...")
    # 根据外键依赖顺序清空
    session.exec(text("TRUNCATE TABLE inventorytransaction, order_items, orders, clientpaymentrecord, purchase_orders, expenses, client, suppliers, autopart, categories RESTART IDENTITY CASCADE;"))
    session.commit()

def seed_huge_data():
    print("🚀 开始生成海量随机数据，请耐心等待...")
    start_time = datetime.now()

    with Session(engine) as session:
        clean_database(session)

        # ==========================================
        # 1. 分类与供应商
        # ==========================================
        print("-> 生成基础分类与供应商...")
        categories = ["Electrónica", "Papelería", "Limpieza", "Alimentos", "Ferretería", "Ropa"]
        for c in categories:
            session.add(Category(name=c))
        
        suppliers = []
        for i in range(20):
            s = Supplier(name=f"Proveedor {gen_random_string(4)}", rif=f"J-{random.randint(10000000,99999999)}-{random.randint(0,9)}", debt_usd=0)
            suppliers.append(s)
        session.add_all(suppliers)
        session.commit()

        # ==========================================
        # 2. 生成 5000 个商品
        # ==========================================
        print("-> 生成 5000 个商品...")
        parts = []
        for i in range(5000):
            cost = round(random.uniform(1.0, 100.0), 2)
            price = round(cost * random.uniform(1.2, 2.0), 2)
            stock = random.randint(10, 1000)
            parts.append(AutoPart(
                oem=f"OEM-{gen_random_string(6)}",
                name=f"Producto {gen_random_string(5)}",
                category=random.choice(categories),
                cost_price=cost, price=price, stock=stock,
                min_stock=random.randint(5, 20), tax_rate=0.16
            ))
        session.add_all(parts)
        session.commit()

        # ==========================================
        # 3. 生成 1000 个客户
        # ==========================================
        print("-> 生成 1000 个客户...")
        clients = []
        for i in range(1000):
            clients.append(Client(
                name=f"Cliente {gen_random_string(5)}",
                rif_or_cedula=f"V-{random.randint(10000000,99999999)}",
                phone=f"0414-{random.randint(1000000,9999999)}",
                debt=0, credit_limit=random.choice([500, 1000, 5000]),
                payment_terms=30
            ))
        session.add_all(clients)
        session.commit()

        # 刷新引用
        parts_db = session.query(AutoPart).all()
        clients_db = session.query(Client).all()

        # ==========================================
        # 4. 生成 30000 张订单（分批次）
        # ==========================================
        print("-> 生成 30000 张订单及明细、库存流水（最耗时阶段）...")
        batch_size = 1000
        total_orders = 30000

        for batch in range(total_orders // batch_size):
            orders = []
            order_items = []
            inv_txs = []

            for i in range(batch_size):
                order_date = get_random_date()
                is_fiado = random.random() < 0.3
                client = random.choice(clients_db) if is_fiado else None
                
                # 随机 1~4 个商品
                selected_parts = random.sample(parts_db, k=random.randint(1, 4))
                total_usd = sum(p.price for p in selected_parts)
                bcv_rate = round(random.uniform(30.0, 40.0), 2)
                
                order = Order(
                    order_no=f"TK-{order_date.strftime('%Y%m%d')}-{gen_random_string(6)}",
                    client_id=client.id if client else None,
                    client_name=client.name if client else "Cliente General",
                    operator="admin",
                    total_usd=total_usd, total_bs=total_usd * bcv_rate, bcv_rate=bcv_rate,
                    payment_method="Fiado" if is_fiado else random.choice(["Cash_USD", "Cash_BS", "Pago_Movil", "Card_POS"]),
                    payment_status="UNPAID" if is_fiado else "PAID",
                    status="COMPLETED",
                    created_at=order_date
                )
                orders.append(order)

            session.add_all(orders)
            session.commit() # 拿到订单 ID

            # 填充明细和流水
            for order in orders[-batch_size:]:
                # 这里为了简化，重新取刚才生成的所有订单，按订单生成明细
                # 其实上一段应该保存 selected_parts 的映射，但为了脚本简单，这里随机抽。
                pass 

        # 修正：由于拿订单 ID 问题，改为直接循环插入
        # (为了性能，前面的代码作废，我们重新生成订单)
        session.exec(text("TRUNCATE TABLE inventorytransaction, order_items, orders RESTART IDENTITY CASCADE;"))
        session.commit()
        
        print("   -> 优化生成策略...")
        for batch in range(0, total_orders, batch_size):
            orders_batch = []
            items_data = [] # (order_idx, part_id, oem, name, qty, price, cost, tax)
            txs_data = [] # (part_id, oem, name, qty, price, total)
            
            for i in range(min(batch_size, total_orders - batch)):
                order_date = get_random_date()
                is_fiado = random.random() < 0.3
                client = random.choice(clients_db) if is_fiado else None
                selected_parts = random.sample(parts_db, k=random.randint(1, 4))
                total_usd = sum(p.price for p in selected_parts)
                bcv_rate = round(random.uniform(30.0, 40.0), 2)
                
                order = Order(
                    order_no=f"TK-{order_date.strftime('%Y%m%d')}-{gen_random_string(6)}",
                    client_id=client.id if client else None,
                    client_name=client.name if client else "Cliente General",
                    operator="admin",
                    total_usd=total_usd, total_bs=total_usd * bcv_rate, bcv_rate=bcv_rate,
                    payment_method="Fiado" if is_fiado else random.choice(["Cash_USD", "Cash_BS", "Pago_Movil", "Card_POS"]),
                    payment_status="UNPAID" if is_fiado else "PAID",
                    status="COMPLETED",
                    created_at=order_date
                )
                orders_batch.append(order)
            
            session.add_all(orders_batch)
            session.commit() # 分配 ID
            
            # 取回刚生成的这批订单（倒序）
            db_orders = session.query(Order).order_by(Order.id.desc()).limit(len(orders_batch)).all()
            
            for order in db_orders:
                selected_parts = random.sample(parts_db, k=random.randint(1, 4))
                for p in selected_parts:
                    # 明细
                    order_items.append(OrderItem(
                        order_id=order.id, part_id=p.id, oem=p.oem, name=p.name,
                        quantity=1, price_usd=p.price, subtotal_usd=p.price,
                        cost_price_usd=p.cost_price, tax_rate=0.16,
                        base_subtotal_usd=p.price, tax_subtotal_usd=0.0
                    ))
                    # 流水
                    inv_txs.append(InventoryTransaction(
                        part_id=p.id, part_oem=p.oem, part_name=p.name,
                        customer_or_supplier=order.client_name or "Cliente General",
                        type="OUT", quantity=1, unit_price=p.price, total_amount=p.price,
                        operator="admin", reason="POS", balance_after=p.stock,
                        timestamp=order.created_at
                    ))
                    
            session.add_all(order_items)
            session.add_all(inv_txs)
            session.commit()
            
            if (batch + batch_size) % 5000 == 0:
                print(f"   ...已生成 {batch + batch_size} 张订单")

        # ==========================================
        # 5. 日常开支 (2000 笔)
        # ==========================================
        print("-> 生成 2000 笔日常开支...")
        expenses = []
        for _ in range(2000):
            expenses.append(Expense(
                description=f"Gasto {gen_random_string(5)}",
                amount=round(random.uniform(10.0, 500.0), 2),
                currency="USD", exchange_rate=1.0,
                category=random.choice(["Alquiler", "Servicios", "Sueldos", "Varios"]),
                expense_date=get_random_date().date(), created_at=now_ve(), created_by="admin"
            ))
        session.add_all(expenses)
        session.commit()

    end_time = datetime.now()
    print(f"✅ 海量数据生成完毕！耗时: {end_time - start_time}")

if __name__ == "__main__":
    seed_huge_data()
