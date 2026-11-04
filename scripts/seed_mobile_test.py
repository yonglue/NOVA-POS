import os
import sys
from datetime import datetime, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, select
from app.database import engine
from app.models import Client, AutoPart, Order, OrderItem, ClientPaymentRecord

def seed_data():
    with Session(engine) as session:
        print("🚀 开始注入测试数据...")
        now = datetime.now()

        # ==============================
        # 1. 生成测试商品
        # ==============================
        parts_data = [
            {"oem": "TEST-PROD-001", "name": "Aceite Motor 5W-30 (Normal)", "stock": 100, "price": 25.0, "taller": 22.0, "mayor": 20.0, "min_stock": 10},
            {"oem": "TEST-PROD-002", "name": "Filtro de Aire (Bajo Stock)", "stock": 3, "price": 15.0, "taller": 12.0, "mayor": 10.0, "min_stock": 10},
            {"oem": "TEST-PROD-003", "name": "Bujía Iridium (Sin Precio Mayor)", "stock": 50, "price": 8.0, "taller": 0.0, "mayor": 0.0, "min_stock": 5},
        ]
        
        parts_map = {}
        for p in parts_data:
            part = session.exec(select(AutoPart).where(AutoPart.oem == p["oem"])).first()
            if not part:
                part = AutoPart(
                    oem=p["oem"], name=p["name"], brand="TEST-BRAND", category="Test",
                    stock=p["stock"], price=p["price"], taller_price=p["taller"], mayorista_price=p["mayor"],
                    min_stock=p["min_stock"], max_stock=200, cost_price=p["price"] * 0.6,
                    tax_rate=16.0, bin_location="TEST-A1"
                )
                session.add(part)
                session.commit()
                session.refresh(part)
            parts_map[p["oem"]] = part
        print("✅ 商品数据生成完毕")

        # ==============================
        # 2. 生成测试客户
        # ==============================
        clients_data = [
            {"name": "Cliente Rico (Pagado)", "phone": "+584121111111", "debt": 0.0},
            {"name": "Cliente Deudor (Parcial)", "phone": "+584122222222", "debt": 50.0},
            {"name": "Cliente Moroso (Sin Tel)", "phone": "", "debt": 120.0},
        ]

        clients_map = {}
        for c in clients_data:
            client = session.exec(select(Client).where(Client.name == c["name"])).first()
            if not client:
                client = Client(
                    name=c["name"], phone=c["phone"], debt=c["debt"], credit_limit=500.0, 
                    client_type="Taller", payment_terms=30, timestamp=now.isoformat()
                )
                session.add(client)
                session.commit()
                session.refresh(client)
            clients_map[c["name"]] = client
        print("✅ 客户数据生成完毕")

        # ==============================
        # 3. 生成测试订单
        # ==============================
        orders_data = [
            # (单号, 客户名, 状态, 已付金额, 距离今天的天数, 包含的商品及其数量)
            ("TEST-ORD-001", "Cliente Rico (Pagado)", "PAID", 58.0, 1, [("TEST-PROD-001", 2)]),
            ("TEST-ORD-002", "Cliente Deudor (Parcial)", "PARTIAL", 20.0, 2, [("TEST-PROD-002", 3), ("TEST-PROD-003", 1)]),
            ("TEST-ORD-003", "Cliente Moroso (Sin Tel)", "UNPAID", 0.0, 3, [("TEST-PROD-001", 4)]),
            ("TEST-ORD-004", "Cliente Moroso (Sin Tel)", "UNPAID", 0.0, 10, [("TEST-PROD-002", 5)]),
            ("TEST-ORD-005", "Cliente Deudor (Parcial)", "UNPAID", 0.0, 15, [("TEST-PROD-003", 10)]),
            ("TEST-ORD-006", "Cliente Rico (Pagado)", "PAID", 16.0, 20, [("TEST-PROD-003", 2)]),
        ]

        for ord_no, c_name, status, paid, days_ago, items in orders_data:
            existing = session.exec(select(Order).where(Order.order_no == ord_no)).first()
            if existing:
                continue
            
            client = clients_map[c_name]
            order_time = now - timedelta(days=days_ago)
            
            # 计算总金额
            total_base = 0.0
            order_items = []
            for p_oem, qty in items:
                part = parts_map[p_oem]
                subtotal = float(part.price) * qty
                total_base += subtotal
                order_items.append({"part": part, "qty": qty, "subtotal": subtotal})
            
            tax = total_base * 0.16
            total = total_base + tax
            
            order = Order(
                order_no=ord_no, client_name=client.name, client_id=client.id, operator="TestBot",
                base_amount_usd=total_base, tax_amount_usd=tax, igtf_amount_usd=0.0, total_usd=total,
                total_bs=total * 36.5, bcv_rate=36.5, payment_method="CREDITO" if status != "PAID" else "Cash_USD",
                status="COMPLETED", paid_amount_usd=paid,
                payment_status=status, created_at=order_time
            )
            session.add(order)
            session.commit()
            session.refresh(order)

            # 写入明细
            for item in order_items:
                part = item["part"]
                oi = OrderItem(
                    order_id=order.id, part_id=part.id, oem=part.oem, name=part.name,
                    quantity=item["qty"], price_usd=part.price, subtotal_usd=item["subtotal"],
                    cost_price_usd=part.cost_price, tax_rate=16.0,
                    base_subtotal_usd=item["subtotal"] / 1.16, tax_subtotal_usd=item["subtotal"] - (item["subtotal"]/1.16),
                    base_quantity=item["qty"]
                )
                session.add(oi)
            
            # 如果是 PARTIAL，造一条还款流水
            if status == "PARTIAL":
                pay_record = ClientPaymentRecord(
                    client_name=client.name, amount_usd=paid, payment_method="Cash_USD",
                    notes="Abono parcial", timestamp=order_time.strftime("%Y-%m-%d %H:%M")
                )
                session.add(pay_record)
            
            session.commit()

        print("✅ 6 笔状态各异的订单生成完毕！")
        print("📅 包含 1天前、3天前、10天前等不同日期的数据，可用于测试日期过滤。")
        print("🎉 所有测试数据注入成功！现在去手机上刷新看看。")

if __name__ == "__main__":
    seed_data()
