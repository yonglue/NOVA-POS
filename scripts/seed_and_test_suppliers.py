#!/usr/bin/env python3
"""
注入真实的供应商及采购订单数据，测试账龄看板、排序及全新横版 PDF。
运行：python scripts/seed_and_test_suppliers.py
"""
import sys
from pathlib import Path
from datetime import datetime, timedelta
from sqlmodel import Session, select, delete

# 确保能够正确导入 app 模块
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import engine
from app.models import Supplier, PurchaseOrder, SupplierPaymentRecord
from app.services.supplier_statement_pdf import generate_supplier_statement


def run_seed_test():
    now = datetime.now()
    out_dir = Path.home() / "Desktop" / "TOS_供应商对账单测试"
    out_dir.mkdir(exist_ok=True)

    with Session(engine) as session:
        print("🧹 正在清理旧的供应商测试数据...")
        
        test_suppliers = [
            "Distribuidora Mayorista Caracas",
            "Importadora del Centro",
            "Repuestos Express Global",
            "Ferretería Industrial Valencia"
        ]
        
        for name in test_suppliers:
            old_sup = session.exec(select(Supplier).where(Supplier.name == name)).first()
            if old_sup:
                session.exec(delete(PurchaseOrder).where(PurchaseOrder.supplier_id == old_sup.id))
                session.exec(delete(SupplierPaymentRecord).where(SupplierPaymentRecord.supplier_id == old_sup.id))
                session.delete(old_sup)
        session.commit()
        print("✅ 清理完毕，开始注入新数据！\n")

        # ================= 供应商 1：严重逾期大户 (测试排序和账龄) =================
        sup1 = Supplier(name="Distribuidora Mayorista Caracas", contact_person="Carlos Perez", phone="0414-1112233", payment_terms=30, debt_usd=1500.0)
        session.add(sup1)
        session.commit(); session.refresh(sup1)
        
        # 3笔订单：严重逾期、部分付款、未到期
        orders1 = [
            PurchaseOrder(po_no="PO-2026-0001", supplier_id=sup1.id, status="received", total_amount_usd=800.0, paid_amount_usd=0.0, payment_status="UNPAID", due_date=now - timedelta(days=90), created_at=now - timedelta(days=120), items_json="[]", received_at=now - timedelta(days=119)),
            PurchaseOrder(po_no="PO-2026-0002", supplier_id=sup1.id, status="received", total_amount_usd=700.0, paid_amount_usd=300.0, payment_status="PARTIAL", due_date=now - timedelta(days=20), created_at=now - timedelta(days=50), items_json="[]", received_at=now - timedelta(days=49)),
            PurchaseOrder(po_no="PO-2026-0003", supplier_id=sup1.id, status="received", total_amount_usd=300.0, paid_amount_usd=0.0, payment_status="UNPAID", due_date=now + timedelta(days=20), created_at=now - timedelta(days=10), items_json="[]", received_at=now - timedelta(days=9)),
        ]
        session.add_all(orders1)

        # ================= 供应商 2：未到期大户 =================
        sup2 = Supplier(name="Importadora del Centro", contact_person="Maria Gomez", phone="0424-4445566", payment_terms=15, debt_usd=2000.0)
        session.add(sup2)
        session.commit(); session.refresh(sup2)
        orders2 = [
            PurchaseOrder(po_no="PO-2026-0010", supplier_id=sup2.id, status="received", total_amount_usd=2000.0, paid_amount_usd=0.0, payment_status="UNPAID", due_date=now + timedelta(days=10), created_at=now - timedelta(days=5), items_json="[]", received_at=now - timedelta(days=4)),
        ]
        session.add_all(orders2)

        # ================= 供应商 3：临界刚逾期 =================
        sup3 = Supplier(name="Repuestos Express Global", contact_person="John Smith", phone="0212-7778899", payment_terms=30, debt_usd=500.0)
        session.add(sup3)
        session.commit(); session.refresh(sup3)
        orders3 = [
            PurchaseOrder(po_no="PO-2026-0020", supplier_id=sup3.id, status="received", total_amount_usd=500.0, paid_amount_usd=0.0, payment_status="UNPAID", due_date=now - timedelta(days=5), created_at=now - timedelta(days=35), items_json="[]", received_at=now - timedelta(days=34)),
        ]
        session.add_all(orders3)

        # ================= 供应商 4：优质结清 (不欠钱) =================
        sup4 = Supplier(name="Ferretería Industrial Valencia", contact_person="Luis Martinez", phone="0416-9998877", payment_terms=30, debt_usd=0.0)
        session.add(sup4)
        session.commit(); session.refresh(sup4)
        orders4 = [
            PurchaseOrder(po_no="PO-2026-0030", supplier_id=sup4.id, status="received", total_amount_usd=1200.0, paid_amount_usd=1200.0, payment_status="PAID", due_date=now + timedelta(days=10), created_at=now - timedelta(days=20), items_json="[]", received_at=now - timedelta(days=19)),
        ]
        session.add_all(orders4)

        # ================= 供应商 5：多单大户 (测试PDF分页) =================
        sup5 = Supplier(name="Multirepuestos El Gigante", contact_person="Pedro Ramirez", phone="0412-0000000", payment_terms=30, debt_usd=4500.0)
        session.add(sup5)
        session.commit(); session.refresh(sup5)
        orders5 = []
        for i in range(15): # 15笔订单，绝对超过一页
            orders5.append(PurchaseOrder(
                po_no=f"PO-2026-M{i:03d}", supplier_id=sup5.id, status="received", 
                total_amount_usd=300.0, paid_amount_usd=0.0, payment_status="UNPAID", 
                due_date=now - timedelta(days=100 - i*5), created_at=now - timedelta(days=130 - i*5), 
                items_json="[]", received_at=now - timedelta(days=129 - i*5)
            ))
        session.add_all(orders5)

        session.commit()
        print("✅ 数据注入完毕！\n开始生成测试 PDF...")

        # ================= 循环生成 PDF =================
        test_sups = [sup1, sup2, sup3, sup4, sup5]
        for s in test_sups:
            session.refresh(s)
            po_list = session.exec(select(PurchaseOrder).where(PurchaseOrder.supplier_id == s.id).order_by(PurchaseOrder.created_at)).all()
            pay_list = session.exec(select(SupplierPaymentRecord).where(SupplierPaymentRecord.supplier_id == s.id)).all()
            
            pdf_bytes = generate_supplier_statement(s, po_list, pay_list, lang="es")
            safe_name = s.name.replace(" ", "_")
            filename = f"{safe_name}_Statement.pdf"
            (out_dir / filename).write_bytes(pdf_bytes)
            print(f"✅ 已生成: {filename}")

        print(f"\n🎉 所有供应商测试数据及 PDF 已生成！路径：{out_dir}")
        print("\n👉 请进行以下前端检查：")
        print("  1. 进入「Compras -> Proveedores」，点击「DEUDA」表头测试降序排序。")
        print("  2. 点击「Distribuidora Mayorista Caracas」，查看账龄三宫格是否正确显示 800(30+天) 和 400(1-30天)。")
        print("  3. 打开桌面的 PDF 文件夹，检查横版排版和红色金额横幅。")

if __name__ == "__main__":
    run_seed_test()
