import os
import sys
import json
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, select
from app.database import engine
from app.models import Supplier, Expense, PurchaseOrder, QuotationRecord, Client, AutoPart

def seed_others():
    random.seed(2027)
    with Session(engine) as session:
        print("🚀 开始生成 开销、采购、报价单压测数据...")
        now = datetime.now()

        # 提取之前生成的客户和商品用于关联
        clients = session.exec(select(Client)).all()
        parts = session.exec(select(AutoPart)).all()
        
        if not clients or not parts:
            print("❌ 缺失客户或商品数据，请先运行 seed_5000_data.py")
            return

        # ==============================
        # 1. 生成 50 个供应商 (Supplier)
        # ==============================
        suppliers = []
        for i in range(1, 51):
            suppliers.append(Supplier(
                name=f"Proveedor Mayorista {i}",
                contact_person=f"Contacto {i}",
                phone=f"+58424{random.randint(1000000, 9999999)}",
                address=f"Zona Industrial, Galpón {i}",
                debt_usd=0.0,
                payment_terms=random.choice([15, 30, 60]),
                credit_limit=10000.0
            ))
        session.add_all(suppliers)
        session.commit()
        print("✅ 50 个供应商已生成")

        # ==============================
        # 2. 生成 200 条开销记录 (Gastos)
        # ==============================
        expenses = []
        categories = ["Alquiler", "Servicios", "Nómina", "Mantenimiento", "Publicidad", "Varios"]
        for _ in range(200):
            days_ago = random.randint(0, 365)
            exp_date = now - timedelta(days=days_ago)
            amount = round(random.uniform(10.0, 1500.0), 2)
            
            expenses.append(Expense(
                category=random.choice(categories),
                description=f"Pago de {random.choice(categories).lower()} correspondiente al mes",
                amount=amount,
                currency="USD",
                exchange_rate=36.5,
                payment_method=random.choice(["Cash_USD", "Transfer", "Pago_Movil"]),
                receipt_url="",
                created_by="Admin",
                expense_date=exp_date.strftime("%Y-%m-%d"),
                created_at=exp_date.strftime("%Y-%m-%d %H:%M:%S")
            ))
        session.add_all(expenses)
        session.commit()
        print("✅ 200 条开销记录已生成")

        # ==============================
        # 3. 生成 300 张采购单 (Compras)
        # ==============================
        pos = []
        for i in range(1, 301):
            supplier = random.choice(suppliers)
            days_ago = random.randint(0, 365)
            po_date = now - timedelta(days=days_ago)
            
            status = random.choice(["PENDING", "RECEIVED"])
            
            # 随机选购 1-3 个商品
            num_items = random.randint(1, 3)
            items_json = []
            total_amount = 0.0
            for _ in range(num_items):
                p = random.choice(parts)
                qty = random.randint(10, 100)
                cost = float(p.cost_price or 0)
                subtotal = cost * qty
                total_amount += subtotal
                items_json.append({
                    "oem": p.oem, "name": p.name, "quantity": qty, "unit_price": cost, "subtotal": subtotal
                })
            
            payment_status = "PAID" if status == "RECEIVED" and random.random() > 0.5 else "UNPAID"
            paid_amount = total_amount if payment_status == "PAID" else 0.0
            if status == "PENDING":
                payment_status = "UNPAID"
                paid_amount = 0.0

            po = PurchaseOrder(
                po_no=f"PO-2026-{i:04d}",
                supplier_id=supplier.id,
                status=status,
                total_amount_usd=total_amount,
                paid_amount_usd=paid_amount,
                payment_status=payment_status,
                due_date=po_date + timedelta(days=30),
                items_json=json.dumps(items_json),
                created_at=po_date,
                received_at=po_date + timedelta(days=2) if status == "RECEIVED" else None
            )
            pos.append(po)
            
            # 更新供应商欠款
            if payment_status == "UNPAID":
                supplier.debt_usd += total_amount
                session.add(supplier)

        session.add_all(pos)
        session.commit()
        print("✅ 300 张采购单已生成")

        # ==============================
        # 4. 生成 300 张报价单 (Presupuestos)
        # ==============================
        quotes = []
        for i in range(1, 301):
            client = random.choice(clients)
            days_ago = random.randint(0, 365)
            quote_date = now - timedelta(days=days_ago)
            
            num_items = random.randint(1, 3)
            items_json = []
            total_usd = 0.0
            for _ in range(num_items):
                p = random.choice(parts)
                qty = random.randint(1, 10)
                subtotal = float(p.price) * qty
                total_usd += subtotal
                items_json.append({
                    "oem": p.oem, "name": p.name, "quantity": qty, "price": float(p.price), "subtotal": subtotal
                })
                
            q = QuotationRecord(
                quotation_no=f"QT-2026-{i:04d}",
                client_id=client.id,
                client_name=client.name,
                total_usd=total_usd,
                total_bs=total_usd * 36.5,
                bcv_rate=36.5,
                lang=random.choice(["es", "en", "zh"]),
                items_json=json.dumps(items_json),
                timestamp=quote_date.strftime("%Y-%m-%d %H:%M:%S"),
                converted_order_id=None # 保持未转化
            )
            quotes.append(q)
        session.add_all(quotes)
        session.commit()
        print("✅ 300 张报价单已生成")

        print("🎉 全模块测试数据（开销/采购/报价）注入完毕！")

if __name__ == "__main__":
    seed_others()
