import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, select
from app.database import engine
from app.models import Client, AutoPart, Order, OrderItem, ClientPaymentRecord

def seed_real_data():
    with Session(engine) as session:
        print("🚀 开始生成高仿真实测试数据...")
        now = datetime.now()

        # ==============================
        # 1. 生成商品 (AutoPart)
        # ==============================
        parts_data = [
            {"oem": "BOSCH-F01", "name": "Filtro de Aceite Bosch", "stock": 150, "price": 15.50, "taller": 12.00, "mayor": 10.00, "min_stock": 20, "barcode": "7591234567890"},
            {"oem": "NGK-BKR6", "name": "Bujía NGK Iridium", "stock": 5, "price": 8.50, "taller": 7.00, "mayor": 6.00, "min_stock": 15, "barcode": "7591234567891"}, # 故意设置低库存
            {"oem": "MOB-5W30", "name": "Aceite Mobil 5W-30 Sintético", "stock": 80, "price": 28.00, "taller": 25.00, "mayor": 22.00, "min_stock": 10, "barcode": "7591234567892"},
            {"oem": "FRN-BP21", "name": "Pastillas de Freno Brembo", "stock": 40, "price": 45.00, "taller": 40.00, "mayor": 35.00, "min_stock": 5, "barcode": "7591234567893"},
        ]
        
        parts_map = {}
        for p in parts_data:
            part = session.exec(select(AutoPart).where(AutoPart.oem == p["oem"])).first()
            if not part:
                part = AutoPart(
                    oem=p["oem"], name=p["name"], brand="Premium", category="Repuestos",
                    stock=p["stock"], price=p["price"], taller_price=p["taller"], mayorista_price=p["mayor"],
                    min_stock=p["min_stock"], max_stock=200, cost_price=p["price"]*0.6, tax_rate=16.0,
                    barcode=p["barcode"], bin_location="A1-01"
                )
                session.add(part)
                session.commit()
                session.refresh(part)
            parts_map[p["oem"]] = part
        print("✅ 商品数据已准备")

        # ==============================
        # 2. 生成客户 (Client)
        # ==============================
        clients_data = [
            {"code": "TK0001", "name": "Taller El Rápido", "phone": "+584141234567", "debt": 0.0, "type": "Taller"},
            {"code": "TK0002", "name": "Repuestos Don Pedro", "phone": "+584249876543", "debt": 145.0, "type": "Mayorista"},
            {"code": "TK0003", "name": "Juan Pérez (Particular)", "phone": "+584121112233", "debt": 45.0, "type": "Regular"},
            {"code": "TK0004", "name": "Auto Servicio Central", "phone": "+584165554433", "debt": 0.0, "type": "Taller"},
        ]

        clients_map = {}
        for c in clients_data:
            client = session.exec(select(Client).where(Client.client_code == c["code"])).first()
            if not client:
                client = Client(
                    client_code=c["code"], name=c["name"], phone=c["phone"], 
                    debt=c["debt"], credit_limit=1000.0, client_type=c["type"], 
                    payment_terms=30, timestamp=now.isoformat()
                )
                session.add(client)
                session.commit()
                session.refresh(client)
            clients_map[c["code"]] = client
        print("✅ 客户数据已准备")

        # ==============================
        # 3. 生成订单 (Order & OrderItem)
        # ==============================
        # 数据格式: (单号, 客户编号, 状态, 已付金额, 距今天数, [(商品OEM, 数量)])
        orders_data = [
            ("TK-2026-0001", "TK0001", "PAID", 58.00, 0, [("BOSCH-F01", 2), ("NGK-BKR6", 2)]), # 今天的全额单
            ("TK-2026-0002", "TK0002", "PARTIAL", 50.00, 1, [("MOB-5W30", 4)]), # 昨天的部分付款
            ("TK-2026-0003", "TK0003", "UNPAID", 0.00, 3, [("FRN-BP21", 1)]), # 3天前的全欠
            ("TK-2026-0004", "TK0002", "UNPAID", 0.00, 5, [("BOSCH-F01", 5)]), # 5天前的全欠
            ("TK-2026-0005", "TK0004", "PAID", 112.00, 10, [("MOB-5W30", 4)]), # 10天前的全额单
        ]

        for ord_no, c_code, status, paid, days_ago, items in orders_data:
            existing = session.exec(select(Order).where(Order.order_no == ord_no)).first()
            if existing:
                continue
            
            client = clients_map[c_code]
            order_time = now - timedelta(days=days_ago)
            
            # 计算金额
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
                order_no=ord_no, client_name=client.name, client_id=client.id, operator="Admin",
                base_amount_usd=total_base, tax_amount_usd=tax, igtf_amount_usd=0.0, total_usd=total,
                total_bs=total * 36.5, bcv_rate=36.5, payment_method="CREDITO" if status != "PAID" else "Cash_USD",
                status="COMPLETED", paid_amount_usd=paid, payment_status=status, created_at=order_time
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
            
            # 如果有部分付款，造流水记录
            if status == "PARTIAL":
                pay_record = ClientPaymentRecord(
                    client_name=client.name, amount_usd=paid, payment_method="Pago_Movil",
                    notes="Abono inicial", timestamp=order_time.strftime("%Y-%m-%d %H:%M")
                )
                session.add(pay_record)
            
            session.commit()

        print("✅ 订单及还款记录已生成")
        print("🎉 所有测试数据注入成功！")
        print("👉 订单号格式: TK-2026-XXXX")
        print("👉 客户编号格式: TK00XX")

if __name__ == "__main__":
    seed_real_data()
