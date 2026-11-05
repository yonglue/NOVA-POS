import os
import sys
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, select
from app.database import engine
from app.models import Client, AutoPart, Order, OrderItem, InventoryTransaction

def seed_bulk():
    random.seed(42) # 保证每次生成的随机数据一致，方便测试
    with Session(engine) as session:
        print("🚀 开始生成海量压测数据...")
        now = datetime.now()

        # 1. 生成 200 个客户
        clients = []
        for i in range(1, 201):
            c = Client(
                client_code=f"TK{i:04d}",
                name=f"Taller / Cliente {i}",
                phone=f"+58414{random.randint(1000000, 9999999)}",
                debt=0.0,
                credit_limit=random.choice([500.0, 1000.0, 2000.0]),
                client_type=random.choice(["Regular", "Taller", "Mayorista"]),
                payment_terms=random.choice([15, 30, 45]),
                timestamp=now.isoformat()
            )
            clients.append(c)
        session.add_all(clients)
        session.commit()
        print("✅ 200 个客户已生成")

        # 2. 生成 200 个商品
        brands = ["BOSCH", "NGK", "MOBIL", "FRAM", "DELPHI", "VALEO"]
        parts = []
        for i in range(1, 201):
            base_price = round(random.uniform(5.0, 150.0), 2)
            p = AutoPart(
                oem=f"OEM-{i:04d}",
                name=f"Repuesto Automotriz Modelo {i}",
                brand=random.choice(brands),
                category=random.choice(["Motor", "Frenos", "Filtros", "Suspensión"]),
                stock=random.randint(0, 200),
                price=base_price,
                taller_price=round(base_price * 0.9, 2),
                mayorista_price=round(base_price * 0.8, 2),
                cost_price=round(base_price * 0.6, 2),
                min_stock=random.choice([5, 10, 20]),
                max_stock=300,
                tax_rate=16.0,
                barcode=f"759{random.randint(1000000000, 9999999999)}",
                bin_location=f"Pasillo {random.randint(1, 10)}"
            )
            parts.append(p)
        session.add_all(parts)
        session.commit()
        print("✅ 200 个商品已生成")

        # 3. 生成 300 笔订单
        orders = []
        order_items = []
        transactions = []
        
        for i in range(1, 301):
            c = random.choice(clients)
            p = random.choice(parts)
            days_ago = random.randint(0, 365)
            order_time = now - timedelta(days=days_ago)
            
            qty = random.randint(1, 5)
            subtotal = p.price * qty
            tax = subtotal * 0.16
            total = subtotal + tax
            
            status = random.choice(["PAID", "UNPAID", "PARTIAL"])
            if status == "PAID":
                paid = total
            elif status == "PARTIAL":
                paid = round(total * random.uniform(0.1, 0.9), 2)
            else:
                paid = 0.0
            
            o = Order(
                order_no=f"TK-2026-{i:04d}",
                client_name=c.name,
                client_id=c.id,
                operator="Admin",
                base_amount_usd=subtotal,
                tax_amount_usd=tax,
                igtf_amount_usd=0.0,
                total_usd=total,
                total_bs=total * 36.5,
                bcv_rate=36.5,
                payment_method="CREDITO" if status != "PAID" else "Cash_USD",
                status="COMPLETED",
                paid_amount_usd=paid,
                payment_status=status,
                created_at=order_time
            )
            orders.append(o)
            
            # 记录一个待保存的明细 (稍后通过 order_id 关联)
            oi = OrderItem(
                order_id=0, # 占位
                part_id=p.id,
                oem=p.oem,
                name=p.name,
                quantity=qty,
                price_usd=p.price,
                subtotal_usd=subtotal,
                cost_price_usd=p.cost_price,
                tax_rate=16.0,
                base_subtotal_usd=subtotal / 1.16,
                tax_subtotal_usd=tax,
                base_quantity=qty
            )
            order_items.append((oi, p, qty, subtotal, order_time))

            # 记录库存流水
            tx = InventoryTransaction(
                part_oem=p.oem,
                part_name=p.name,
                type="OUT",
                quantity=qty,
                unit_price=p.price,
                total_amount=subtotal,
                customer_or_supplier=c.name,
                timestamp=order_time.strftime("%Y-%m-%d %H:%M:%S")
            )
            transactions.append(tx)

        # 4. 批量保存订单并关联明细
        session.add_all(orders)
        session.add_all(transactions)
        session.commit() # 获取 order.id
        
        for idx, o in enumerate(orders):
            oi, p, qty, subtotal, order_time = order_items[idx]
            oi.order_id = o.id
            session.add(oi)
            
        session.commit()
        print("✅ 300 笔订单及对应明细已生成")

        # 5. 同步客户的欠款总额
        for c in clients:
            c_orders = [o for o in orders if o.client_id == c.id and o.payment_status != "PAID"]
            total_debt = sum(o.total_usd - o.paid_amount_usd for o in c_orders)
            c.debt = round(total_debt, 2)
            session.add(c)
        
        session.commit()
        print("✅ 客户欠款总额已同步")
        print("🎉 压测数据全部注入完成！")

if __name__ == "__main__":
    seed_bulk()
