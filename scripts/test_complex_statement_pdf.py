#!/usr/bin/env python3
"""
生成多客户复杂场景催款单测试 PDF。
运行：python scripts/test_complex_statement_pdf.py
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

# 确保能够正确导入 app 模块
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, select
from app.database import engine
from app.models import Client, Order, ClientPaymentRecord
from app.services.client_statement_pdf import generate_client_statement


def run_test():
    current_year = datetime.now().year
    now = datetime.now()
    
    # 准备桌面输出目录
    out_dir = Path.home() / "Desktop" / "TOS_催款单测试"
    out_dir.mkdir(exist_ok=True)

    with Session(engine) as session:
        # 1. 清理旧的测试客户数据（防止重复运行导致数据堆积）
        old_clients = session.exec(select(Client).where(Client.name.like("TEST_CLIENT_%"))).all()
        for c in old_clients:
            old_orders = session.exec(select(Order).where(Order.client_id == c.id)).all()
            for o in old_orders:
                session.delete(o)
            old_pays = session.exec(select(ClientPaymentRecord).where(ClientPaymentRecord.client_name == c.name)).all()
            for p in old_pays:
                session.delete(p)
            session.delete(c)
        session.commit()

        # ================= 客户 1：重度逾期客户 =================
        # 4 笔订单，跨度大，多次部分付款
        c1 = Client(name="TEST_CLIENT_重度逾期", store_name="Distribuidora El Tigre", debt=1500.0, credit_limit=2000.0, payment_terms=30)
        session.add(c1)
        session.commit()
        session.refresh(c1)
        
        c1_orders = [
            # 12个月前，1000，付了500，欠500 (严重逾期)
            {"days_ago": 365, "total": 1000, "paid": 500, "status": "PARTIAL"},
            # 8个月前，1200，全付清 (不应出现在催款单)
            {"days_ago": 240, "total": 1200, "paid": 1200, "status": "PAID"},
            # 5个月前，800，没付，欠800 (严重逾期)
            {"days_ago": 150, "total": 800, "paid": 0, "status": "UNPAID"},
            # 2个月前，700，付了200，欠500 (中度逾期)
            {"days_ago": 60, "total": 700, "paid": 200, "status": "PARTIAL"},
        ]
        for i, od in enumerate(c1_orders):
            created_at = now - timedelta(days=od["days_ago"])
            due_date = created_at + timedelta(days=30)
            order = Order(
                order_no=f"TK-{current_year}-{i+1:04d}", client_name=c1.name, client_id=c1.id,
                operator="admin", base_amount_usd=od["total"], tax_amount_usd=0.0,
                total_usd=od["total"], total_bs=od["total"] * 900, bcv_rate=900.0,
                payment_method="Fiado" if od["paid"] < od["total"] else "Cash",
                status="COMPLETED", paid_amount_usd=od["paid"], payment_status=od["status"],
                due_date=due_date, created_at=created_at,
            )
            session.add(order)
            
        c1_pays = [
            {"days_ago": 350, "amount": 500, "method": "Efectivo"},
            {"days_ago": 220, "amount": 1200, "method": "Transferencia"},
            {"days_ago": 50, "amount": 200, "method": "Zelle"},
        ]
        for pd in c1_pays:
            session.add(ClientPaymentRecord(client_name=c1.name, amount_usd=pd["amount"], payment_method=pd["method"], timestamp=(now - timedelta(days=pd["days_ago"])).strftime("%Y-%m-%d %H:%M")))

        # ================= 客户 2：优质结清客户 =================
        # 2 笔订单，全付，不该生成催款单（或生成一份没有明细的表）
        c2 = Client(name="TEST_CLIENT_优质客户", store_name="Repuestos Rápidos", debt=0.0, credit_limit=5000.0, payment_terms=30)
        session.add(c2)
        session.commit()
        session.refresh(c2)
        
        c2_orders = [
            {"days_ago": 180, "total": 500, "paid": 500, "status": "PAID"},
            {"days_ago": 30, "total": 800, "paid": 800, "status": "PAID"},
        ]
        for i, od in enumerate(c2_orders):
            created_at = now - timedelta(days=od["days_ago"])
            due_date = created_at + timedelta(days=30)
            session.add(Order(
                order_no=f"TK-{current_year}-{i+10:04d}", client_name=c2.name, client_id=c2.id,
                operator="admin", base_amount_usd=od["total"], tax_amount_usd=0.0,
                total_usd=od["total"], total_bs=od["total"] * 900, bcv_rate=900.0,
                payment_method="Transferencia", status="COMPLETED",
                paid_amount_usd=od["paid"], payment_status=od["status"],
                due_date=due_date, created_at=created_at,
            ))

        # ================= 客户 3：临界逾期/刚出单客户 =================
        # 3 笔订单：1笔刚开单，1笔刚逾期，1笔付清
        c3 = Client(name="TEST_CLIENT_临界逾期", store_name="Auto Partes Centro", debt=900.0, credit_limit=3000.0, payment_terms=15)
        session.add(c3)
        session.commit()
        session.refresh(c3)
        
        c3_orders = [
            # 3个月前，400，付清
            {"days_ago": 90, "total": 400, "paid": 400, "status": "PAID"},
            # 20天前，300，没付，15天账期，逾期5天 (刚逾期，显示为红色 5d)
            {"days_ago": 20, "total": 300, "paid": 0, "status": "UNPAID"},
            # 2天前，600，没付，15天账期，未到期 (显示为灰色 0d)
            {"days_ago": 2, "total": 600, "paid": 0, "status": "UNPAID"},
        ]
        for i, od in enumerate(c3_orders):
            created_at = now - timedelta(days=od["days_ago"])
            due_date = created_at + timedelta(days=15) # 账期15天
            session.add(Order(
                order_no=f"TK-{current_year}-{i+20:04d}", client_name=c3.name, client_id=c3.id,
                operator="admin", base_amount_usd=od["total"], tax_amount_usd=0.0,
                total_usd=od["total"], total_bs=od["total"] * 900, bcv_rate=900.0,
                payment_method="Cash" if od["paid"] > 0 else "Fiado", status="COMPLETED",
                paid_amount_usd=od["paid"], payment_status=od["status"],
                due_date=due_date, created_at=created_at,
            ))

        # ================= 客户 4：多笔小数订单客户 =================
        # 测试页面内容一页装不下（分页）的情况
        c4 = Client(name="TEST_CLIENT_多单客户", store_name="Ferretería Multi", debt=2500.0, credit_limit=5000.0, payment_terms=30)
        session.add(c4)
        session.commit()
        session.refresh(c4)
        
        for i in range(12):
            days = 10 + i * 15
            created_at = now - timedelta(days=days)
            session.add(Order(
                order_no=f"TK-{current_year}-{i+30:04d}", client_name=c4.name, client_id=c4.id,
                operator="admin", base_amount_usd=250, tax_amount_usd=0.0,
                total_usd=250, total_bs=250 * 900, bcv_rate=900.0,
                payment_method="Fiado", status="COMPLETED",
                paid_amount_usd=0, payment_status="UNPAID",
                due_date=created_at + timedelta(days=30), created_at=created_at,
            ))
        
        session.commit()

        # ================= 开始生成 PDF =================
        print(f"\n📄 开始生成 PDF 到桌面文件夹：{out_dir}")
        
        test_clients = [c1, c2, c3, c4]
        for c in test_clients:
            # 重新查库获取最新数据
            session.refresh(c)
            final_orders = session.exec(select(Order).where(Order.client_id == c.id).order_by(Order.created_at)).all()
            final_payments = session.exec(select(ClientPaymentRecord).where(ClientPaymentRecord.client_name == c.name).order_by(ClientPaymentRecord.timestamp)).all()
            
            if final_orders:
                pdf_bytes = generate_client_statement(c, final_orders, final_payments, lang="es")
                safe_name = c.name.replace("TEST_CLIENT_", "")
                filename = f"{safe_name}_Estado_Cuenta.pdf"
                (out_dir / filename).write_bytes(pdf_bytes)
                print(f"✅ 已生成: {filename}")

        print("\n🎉 所有测试 PDF 生成完毕！请前往桌面查看。")

if __name__ == "__main__":
    run_test()
