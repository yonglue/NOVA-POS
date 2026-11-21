"""
TOS ERP 通用行业全量数据注入脚本 (全链路闭环版)
包含：分类、商品、供应商、客户、采购单+明细+库存流水、销售单+明细+库存流水、还款、开支

LEGACY: 只补齐缺失的演示记录，不负责清空；日常请优先使用 scripts/db_data.py。
"""
import sys
import os
import json
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, select
from app.database import engine
from app.models import (
    Category, Product as AutoPart, Supplier, Client, Expense,
    PurchaseOrder, Order, OrderItem, ClientPaymentRecord,
    InventoryTransaction, SupplierPaymentRecord
)

# 委内瑞拉时区 (UTC-4)
_VE_TZ = timezone(timedelta(hours=-4))
def now_ve():
    return datetime.now(_VE_TZ).replace(tzinfo=None)

def seed_data():
    print("🚀 开始注入通用行业全量数据 (全链路闭环版)...")
    
    with Session(engine) as session:
        # ==========================================
        # 1. 基础分类与商品
        # ==========================================
        categories = ["Electrónica", "Papelería", "Limpieza", "Alimentos"]
        for c_name in categories:
            if not session.exec(select(Category).where(Category.name == c_name)).first():
                session.add(Category(name=c_name))
        session.commit()

        parts_data = [
            # OEM, Name, Category, Cost, Price, Stock
            ("ELE-001", "Teclado Inalámbrico Logitech", "Electrónica", 15.00, 25.00, 50),
            ("ELE-002", "Mouse Óptico USB", "Electrónica", 5.00, 10.00, 120),
            ("ELE-003", "Monitor LED 24\"", "Electrónica", 80.00, 130.00, 15),
            ("PAP-001", "Resma Papel Bond A4", "Papelería", 3.00, 5.50, 200),
            ("PAP-002", "Bolígrafo Azul (Caja x50)", "Papelería", 4.00, 8.00, 80),
            ("LIM-001", "Detergente Líquido 3L", "Limpieza", 2.50, 4.50, 60),
            ("LIM-002", "Cloro 1L", "Limpieza", 1.00, 2.00, 100),
            ("ALI-001", "Café Molido 500g", "Alimentos", 4.00, 7.50, 40),
        ]

        parts_map = {}
        for oem, name, cat_name, cost, price, stock in parts_data:
            part = session.exec(select(AutoPart).where(AutoPart.oem == oem)).first()
            if not part:
                part = AutoPart(
                    oem=oem, name=name, category=cat_name,
                    cost_price=cost, price=price, stock=stock,
                    min_stock=10, tax_rate=0.16
                )
                session.add(part)
                session.commit()
                session.refresh(part)
                parts_map[oem] = part
            else:
                parts_map[oem] = part

        # ==========================================
        # 2. 供应商与采购入库
        # ==========================================
        suppliers_data = [
            ("Distribuidora Central, C.A.", "J-12345678-0", "0414-1234567"),
            ("Importadora del Este", "J-98765432-1", "0424-7654321")
        ]
        sup_map = {}
        for name, rif, phone in suppliers_data:
            sup = session.exec(select(Supplier).where(Supplier.name == name)).first()
            if not sup:
                sup = Supplier(name=name, rif=rif, phone=phone, debt_usd=0)
                session.add(sup)
                session.commit()
                session.refresh(sup)
            sup_map[name] = sup

        if not session.exec(select(PurchaseOrder)).first():
            # 构造采购单明细 JSON
            po_items = [
                {"oem": "ELE-001", "name": "Teclado Inalámbrico Logitech", "quantity": 20, "unit_price": 15.0},
                {"oem": "ELE-002", "name": "Mouse Óptico USB", "quantity": 50, "unit_price": 5.0}
            ]
            
            po = PurchaseOrder(
                po_no=f"PO-{datetime.now().strftime('%Y%m%d')}-001",
                supplier_id=sup_map["Distribuidora Central, C.A."].id,
                status="RECEIVED",
                total_amount_usd=550.00,  # 20*15 + 50*5
                items_json=json.dumps(po_items),
                created_at=now_ve(),
                received_at=now_ve()
            )
            session.add(po)
            
            # 更新库存与供应商欠款
            parts_map["ELE-001"].stock += 20
            parts_map["ELE-002"].stock += 50
            session.add(parts_map["ELE-001"])
            session.add(parts_map["ELE-002"])
            
            sup_map["Distribuidora Central, C.A."].debt_usd = float(sup_map["Distribuidora Central, C.A."].debt_usd or 0) + 550.00
            session.add(sup_map["Distribuidora Central, C.A."])
            session.commit()

        # ==========================================
        # 3. 客户
        # ==========================================
        clients_data = [
            ("Supermercado El Sol", "J-11111111-1", "0412-1112233"),
            ("José Rodríguez", "V-12345678", "0416-4445566"),
            ("Farmacia San José", "J-22222222-2", "0414-7778899"),
        ]
        client_map = {}
        for name, rif, phone in clients_data:
            client = session.exec(select(Client).where(Client.name == name)).first()
            if not client:
                client = Client(
                    name=name, rif_or_cedula=rif, phone=phone,
                    debt=0, credit_limit=1000.0, payment_terms=30
                )
                session.add(client)
                session.commit()
                session.refresh(client)
            client_map[name] = client

        # ==========================================
        # 4. 销售出单 (POS) + 明细表 + 库存流水
        # ==========================================
        if not session.exec(select(Order)).first():
            # 单1：现金单 (无挂账)
            o1 = Order(
                order_no=f"TK-{datetime.now().strftime('%m%d')}-0001",
                client_name="Cliente General", operator="admin",
                total_usd=35.00, total_bs=35.00*36.5, bcv_rate=36.5,
                payment_method="Cash_USD", payment_status="PAID",
                status="COMPLETED", created_at=now_ve()
            )
            session.add(o1)
            session.commit()
            session.refresh(o1)
            
            # 单1 明细
            item1_1 = OrderItem(
                order_id=o1.id, part_id=parts_map["ELE-002"].id, oem="ELE-002", name="Mouse Óptico USB",
                quantity=2, price_usd=10.0, subtotal_usd=20.0, cost_price_usd=5.0, tax_rate=0.16, base_subtotal_usd=20.0, tax_subtotal_usd=0.0
            )
            item1_2 = OrderItem(
                order_id=o1.id, part_id=parts_map["PAP-001"].id, oem="PAP-001", name="Resma Papel Bond A4",
                quantity=3, price_usd=5.0, subtotal_usd=15.0, cost_price_usd=3.0, tax_rate=0.16, base_subtotal_usd=15.0, tax_subtotal_usd=0.0
            )
            session.add(item1_1)
            session.add(item1_2)
            
            # 扣减单1库存 & 流水
            parts_map["ELE-002"].stock -= 2
            parts_map["PAP-001"].stock -= 3
            session.add(InventoryTransaction(part_id=parts_map["ELE-002"].id, part_oem="ELE-002", part_name="Mouse Óptico USB", type="OUT", quantity=2, unit_price=10.0, total_amount=20.0, operator="admin", reason="POS: 2", balance_after=parts_map["ELE-002"].stock, timestamp=now_ve()))
            session.add(InventoryTransaction(part_id=parts_map["PAP-001"].id, part_oem="PAP-001", part_name="Resma Papel Bond A4", type="OUT", quantity=3, unit_price=5.0, total_amount=15.0, operator="admin", reason="POS: 3", balance_after=parts_map["PAP-001"].stock, timestamp=now_ve()))
            
            # 单2：挂账单
            o2 = Order(
                order_no=f"TK-{datetime.now().strftime('%m%d')}-0002",
                client_id=client_map["Farmacia San José"].id,
                client_name="Farmacia San José", operator="admin",
                total_usd=130.00, total_bs=130.00*36.5, bcv_rate=36.5,
                payment_method="Fiado", payment_status="UNPAID",
                status="COMPLETED", created_at=now_ve(),
                due_date=now_ve() + timedelta(days=30)
            )
            session.add(o2)
            session.commit()
            session.refresh(o2)

            # 单2 明细
            item2_1 = OrderItem(
                order_id=o2.id, part_id=parts_map["ELE-003"].id, oem="ELE-003", name="Monitor LED 24\"",
                quantity=1, price_usd=130.0, subtotal_usd=130.0, cost_price_usd=80.0, tax_rate=0.16, base_subtotal_usd=130.0, tax_subtotal_usd=0.0
            )
            session.add(item2_1)
            
            # 扣减单2库存 & 流水
            parts_map["ELE-003"].stock -= 1
            session.add(InventoryTransaction(part_id=parts_map["ELE-003"].id, part_oem="ELE-003", part_name="Monitor LED 24\"", type="OUT", quantity=1, unit_price=130.0, total_amount=130.0, operator="admin", reason="POS: 1", balance_after=parts_map["ELE-003"].stock, timestamp=now_ve()))

            # 增加客户的欠款
            client_map["Farmacia San José"].debt = float(client_map["Farmacia San José"].debt or 0) + 130.00
            session.add(client_map["Farmacia San José"])
            session.commit()

        # ==========================================
        # 5. 客户还款
        # ==========================================
        if not session.exec(select(ClientPaymentRecord)).first():
            c_farm = client_map["Farmacia San José"]
            repay_amt = 30.00
            c_farm.debt = float(c_farm.debt) - repay_amt
            
            pr = ClientPaymentRecord(
                client_id=c_farm.id, client_name=c_farm.name,
                amount_usd=repay_amt, payment_method="Cash_USD",
                timestamp=now_ve()
            )
            session.add(pr)
            session.add(c_farm)
            session.commit()

        # ==========================================
        # 6. 日常开支
        # ==========================================
        if not session.exec(select(Expense)).first():
            expenses = [
                Expense(description="Alquiler local", amount=200.0, currency="USD", exchange_rate=1.0, category="Alquiler", expense_date=now_ve().date(), created_at=now_ve(), created_by="admin"),
                Expense(description="Pago de luz", amount=1500.0, currency="BS", exchange_rate=36.5, category="Servicios", expense_date=now_ve().date(), created_at=now_ve(), created_by="admin"),
            ]
            session.add_all(expenses)
            session.commit()

    print("✅ 全量数据注入完成！")
    print("   - 商品分类: 4 个")
    print("   - 通用商品: 8 个")
    print("   - 供应商: 2 个 (含 1 张已收货采购单)")
    print("   - 客户: 3 个")
    print("   - 销售单: 2 单 (含明细表与出库流水)")
    print("   - 还款记录: 1 笔")
    print("   - 开支记录: 2 笔")

if __name__ == "__main__":
    seed_data()
