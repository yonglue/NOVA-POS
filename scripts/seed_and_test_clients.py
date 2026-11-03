#!/usr/bin/env python3
"""
注入真实感的客户数据、订单及流水，并生成催款单 PDF 测试。
运行：python scripts/seed_and_test_clients.py
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta

# 确保能够正确导入 app 模块
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlmodel import Session, select, delete
from app.database import engine
from app.models import Client, Order, ClientPaymentRecord
from app.services.client_statement_pdf import generate_client_statement


def run_seed_test():
    current_year = datetime.now().year
    now = datetime.now()
    
    out_dir = Path.home() / "Desktop" / "TOS_真实催款单测试"
    out_dir.mkdir(exist_ok=True)

    with Session(engine) as session:
        print("🧹 正在清理旧的测试数据...")
        
        # 1. 强制清理所有测试订单和流水 (最暴力的清库方式，绝对不冲突)
        test_prefix = f"TK-{current_year}-%"
        session.exec(delete(Order).where(Order.order_no.like(test_prefix)))
        
        test_names = ["Distribuidora El Tigre C.A", "Taller Los Pinos", "Auto Repuestos Express S.A", "Ferretería Central"]
        for name in test_names:
            session.exec(delete(ClientPaymentRecord).where(ClientPaymentRecord.client_name == name))
            old_c = session.exec(select(Client).where(Client.name == name)).first()
            if old_c:
                session.delete(old_c)
        session.commit()
        print("✅ 清理完毕，开始注入新数据！")

        # 2. 定义 4 个真实感客户
        clients_data = [
            {
                "name": "Distribuidora El Tigre C.A",
                "store_name": "El Tigre Repuestos",
                "phone": "0414-1234567",
                "address": "Av. Bolivar, C.C. Paseo Las Ferias, Local 12, Valencia",
                "rif_or_cedula": "J-29873456-1",
                "code": "TK-0001",
                "orders": [
                    {"days_ago": 120, "total": 1500, "paid": 0, "status": "UNPAID", "terms": 30},
                    {"days_ago": 45, "total": 800, "paid": 300, "status": "PARTIAL", "terms": 30},
                ]
            },
            {
                "name": "Taller Los Pinos",
                "store_name": "Servicio Mecánico Los Pinos",
                "phone": "0424-8765432",
                "address": "Calle 15, Sector Centro, Barquisimeto",
                "rif_or_cedula": "V-14567890-2",
                "code": "TK-0002",
                "orders": [
                    {"days_ago": 10, "total": 400, "paid": 0, "status": "UNPAID", "terms": 15},
                    {"days_ago": 2, "total": 600, "paid": 0, "status": "UNPAID", "terms": 30},
                ]
            },
            {
                "name": "Auto Repuestos Express S.A",
                "store_name": "Express Parts",
                "phone": "0212-5551234",
                "address": "Zona Industrial I, Galpón 45, Caracas",
                "rif_or_cedula": "J-41234567-8",
                "code": "TK-0003",
                "orders": [
                    {"days_ago": 100 + i*10, "total": 300, "paid": 0, "status": "UNPAID", "terms": 15} for i in range(10)
                ]
            },
            {
                "name": "Ferretería Central",
                "store_name": "Central Ferretería",
                "phone": "0416-3334444",
                "address": "Calle Comercio, frente a la Plaza, Trujillo",
                "rif_or_cedula": "V-9876543-1",
                "code": "TK-0004",
                "orders": [
                    {"days_ago": 60, "total": 2000, "paid": 2000, "status": "PAID", "terms": 30},
                ]
            }
        ]

        # 3. 遍历生成客户、订单及数据
        for idx, cdata in enumerate(clients_data):
            client = Client(
                name=cdata["name"],
                store_name=cdata["store_name"],
                phone=cdata["phone"],
                address=cdata["address"],
                rif_or_cedula=cdata["rif_or_cedula"],
                client_code=cdata["code"],
                credit_limit=10000.0,
                payment_terms=30,
            )
            session.add(client)
            session.commit()
            session.refresh(client)

            total_debt = 0.0
            order_counter = 1

            for od in cdata["orders"]:
                created_at = now - timedelta(days=od["days_ago"])
                due_date = created_at + timedelta(days=od["terms"])
                total_debt += (od["total"] - od["paid"])

                order = Order(
                    order_no=f"TK-{current_year}-{idx*10 + order_counter:04d}",
                    client_name=client.name,
                    client_id=client.id,
                    operator="admin",
                    base_amount_usd=od["total"],
                    tax_amount_usd=0.0,
                    total_usd=od["total"],
                    total_bs=od["total"] * 900,
                    bcv_rate=900.0,
                    payment_method="Cash" if od["paid"] == od["total"] else "Fiado",
                    status="COMPLETED",
                    paid_amount_usd=od["paid"],
                    payment_status=od["status"],
                    due_date=due_date,
                    created_at=created_at,
                )
                session.add(order)
                order_counter += 1

            client.debt = total_debt
            session.add(client)
            session.commit()

            # 生成 PDF
            session.refresh(client)
            final_orders = session.exec(select(Order).where(Order.client_id == client.id).order_by(Order.created_at)).all()
            final_payments = session.exec(select(ClientPaymentRecord).where(ClientPaymentRecord.client_name == client.name)).all()
            
            pdf_bytes = generate_client_statement(client, final_orders, final_payments, lang="es")
            safe_name = cdata["code"]
            (out_dir / f"{safe_name}_Estado_Cuenta.pdf").write_bytes(pdf_bytes)
            print(f"✅ 已生成: {safe_name}_Estado_Cuenta.pdf (总欠款: ${total_debt:.2f})")

        print(f"\n🎉 真实感测试数据及 PDF 已全部生成！路径：{out_dir}")

if __name__ == "__main__":
    run_seed_test()
