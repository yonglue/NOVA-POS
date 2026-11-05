import os
import sys
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, select
from app.database import engine
from app.models import Client, AutoPart, Order, OrderItem, InventoryTransaction, ClientPaymentRecord

def seed_huge_data():
    random.seed(2026) # 固定随机种子，保证每次生成一致
    with Session(engine) as session:
        print("🚀 开始生成 5000+ 条高仿真实数据...")
        now = datetime.now()

        # ==============================
        # 1. 生成 200 个客户
        # ==============================
        clients = []
        for i in range(1, 201):
            clients.append(Client(
                client_code=f"TK{i:04d}", name=f"Cliente Taller {i}",
                phone=f"+58414{random.randint(1000000, 9999999)}",
                debt=0.0, credit_limit=random.choice([500.0, 1000.0, 3000.0]),
                client_type=random.choice(["Regular", "Taller", "Mayorista"]),
                payment_terms=30, timestamp=now.isoformat()
            ))
        session.add_all(clients)
        session.commit()
        print("✅ 200 个客户已生成")

        # ==============================
        # 2. 生成 300 个商品
        # ==============================
        parts = []
        brands = ["BOSCH", "NGK", "MOBIL", "FRAM", "DELPHI", "VALEO", "SKF", "HELLA"]
        for i in range(1, 301):
            base_price = round(random.uniform(5.0, 250.0), 2)
            parts.append(AutoPart(
                oem=f"OEM-{i:04d}", name=f"Repuesto Automotriz {i}",
                brand=random.choice(brands), category=random.choice(["Motor", "Frenos", "Filtros", "Suspensión"]),
                stock=random.randint(0, 500), price=base_price,
                taller_price=round(base_price * 0.9, 2), mayorista_price=round(base_price * 0.8, 2),
                cost_price=round(base_price * 0.6, 2), min_stock=random.choice([5, 10, 20]),
                max_stock=1000, tax_rate=16.0, barcode=f"759{random.randint(1000000000, 9999999999)}",
                bin_location=f"A-{random.randint(1, 20)}"
            ))
        session.add_all(parts)
        session.commit()
        print("✅ 300 个商品已生成")

        # ==============================
        # 3. 生成 1500 笔订单 + 明细 + 流水
        # ==============================
        orders = []
        order_items_data = []
        transactions = []
        payments = []

        for i in range(1, 1501):
            c = random.choice(clients)
            days_ago = random.randint(0, 365)
            order_time = now - timedelta(days=days_ago)
            
            # 每笔订单随机 1-3 个商品
            num_items = random.randint(1, 3)
            order_total = 0.0
            
            # 暂存订单明细数据
            current_items = []
            for _ in range(num_items):
                p = random.choice(parts)
                qty = random.randint(1, 5)
                subtotal = p.price * qty
                order_total += subtotal
                current_items.append((p, qty, subtotal))

            tax = order_total * 0.16
            total_with_tax = order_total + tax
            
            # 随机状态
            status_roll = random.random()
            if status_roll < 0.6:
                status, paid = "PAID", total_with_tax
            elif status_roll < 0.85:
                status = "PARTIAL"
                paid = round(total_with_tax * random.uniform(0.1, 0.9), 2)
            else:
                status, paid = "UNPAID", 0.0

            o = Order(
                order_no=f"TK-2026-{i:04d}", client_name=c.name, client_id=c.id, operator="Admin",
                base_amount_usd=order_total, tax_amount_usd=tax, igtf_amount_usd=0.0, total_usd=total_with_tax,
                total_bs=total_with_tax * 36.5, bcv_rate=36.5, payment_method="CREDITO" if status != "PAID" else "Cash_USD",
                status="COMPLETED", paid_amount_usd=paid, payment_status=status, created_at=order_time
            )
            orders.append(o)
            
            # 组装明细和流水
            for p, qty, subtotal in current_items:
                order_items_data.append({
                    "order_ref": i, "part": p, "qty": qty, "subtotal": subtotal
                })
                transactions.append(InventoryTransaction(
                    part_oem=p.oem, part_name=p.name, type="OUT", quantity=qty,
                    unit_price=p.price, total_amount=subtotal, customer_or_supplier=c.name,
                    timestamp=order_time.strftime("%Y-%m-%d %H:%M:%S")
                ))

            # 如果有已付金额，记录还款流水
            if paid > 0:
                payments.append(ClientPaymentRecord(
                    client_name=c.name, amount_usd=paid, payment_method=random.choice(["Cash_USD", "Pago_Movil", "Zelle"]),
                    notes="Abono desde sistema", timestamp=order_time.strftime("%Y-%m-%d %H:%M")
                ))

        # 写入流水和订单主表
        session.add_all(transactions)
        session.add_all(orders)
        session.add_all(payments)
        session.commit() # 获取订单 ID
        print("✅ 1500 笔订单主表、约 3000 条明细及流水已准备")

        # 关联明细到订单
        order_items = []
        for item in order_items_data:
            # 找到对应的订单
            target_order = orders[item["order_ref"] - 1]
            p = item["part"]
            order_items.append(OrderItem(
                order_id=target_order.id, part_id=p.id, oem=p.oem, name=p.name,
                quantity=item["qty"], price_usd=p.price, subtotal_usd=item["subtotal"],
                cost_price_usd=p.cost_price, tax_rate=16.0,
                base_subtotal_usd=item["subtotal"] / 1.16, tax_subtotal_usd=item["subtotal"] - (item["subtotal"]/1.16),
                base_quantity=item["qty"]
            ))
        
        # 分批写入明细（防止内存溢出）
        for j in range(0, len(order_items), 500):
            session.add_all(order_items[j:j+500])
            session.commit()
        print("✅ 所有订单明细已关联完成")

        # ==============================
        # 4. 补充 500 条入库流水 (IN)
        # ==============================
        in_transactions = []
        for _ in range(500):
            p = random.choice(parts)
            qty = random.randint(10, 50)
            days_ago = random.randint(0, 365)
            in_transactions.append(InventoryTransaction(
                part_oem=p.oem, part_name=p.name, type="IN", quantity=qty,
                unit_price=p.cost_price, total_amount=p.cost_price * qty, customer_or_supplier="Proveedor General",
                timestamp=(now - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
            ))
        session.add_all(in_transactions)
        session.commit()
        print("✅ 500 条入库流水已生成")

        # ==============================
        # 5. 同步客户真实欠款
        # ==============================
        for c in clients:
            c_orders = [o for o in orders if o.client_id == c.id and o.payment_status != "PAID"]
            total_debt = sum(o.total_usd - o.paid_amount_usd for o in c_orders)
            c.debt = round(total_debt, 2)
            session.add(c)
        session.commit()
        print("✅ 客户总欠款已同步完成")

        print("🎉 压测数据全部注入完成！总计 5000+ 条关联数据！")

if __name__ == "__main__":
    seed_huge_data()
