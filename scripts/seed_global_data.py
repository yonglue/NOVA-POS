"""Carga ligera heredada: trunca tablas de negocio y genera ~50 registros por entidad.

LEGACY: para limpieza/inyección gobernada use scripts/db_data.py.
"""
import os
import sys
import random
import string
from datetime import datetime, timedelta, timezone

# 确保能导入 app
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmodel import Session, text, select
from app.database import engine
from app.models import (
    Category, Unit, Product, Supplier, Client, Expense,
    PurchaseOrder, Order, OrderItem, InventoryTransaction, ClientPaymentRecord
)

_VE_TZ = timezone(timedelta(hours=-4))
def now_ve(): return datetime.now(_VE_TZ).replace(tzinfo=None)
def get_random_date(days_ago_max=365):
    return now_ve() - timedelta(days=random.randint(0, days_ago_max), hours=random.randint(0,23), minutes=random.randint(0,59))
def gen_str(length=6): return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

def seed_data():
    print("🚀 开始生成轻量级全局测试数据 (每类 50 条)...")
    start_time = datetime.now()

    with Session(engine) as session:
        print("🧹 正在清空现有业务数据...")
        session.exec(text("""
            TRUNCATE TABLE inventorytransaction, order_items, orders, 
            clientpaymentrecord, purchase_orders, expenses, client, suppliers, products, 
            categories, units, fmcg_wallet_ledger, fmcg_wallet, 
            fmcg_product_price, fmcg_product_unit RESTART IDENTITY CASCADE;
        """))
        session.commit()

        # ==========================================
        # 1. 基础字典 (分类 / 单位 / 供应商 / 客户) - 各 50 条
        # ==========================================
        print("-> 生成基础分类、单位、客户...")
        categories = ["Electrónica", "Papelería", "Limpieza", "Alimentos", "Bebidas", "Ferretería", "Ropa", "Salud", "Juguetes", "Automotriz"]
        cat_objs = [Category(name=c) for c in categories]
        session.add_all(cat_objs)
        
        units = ["Unidad", "Caja", "Paquete", "Docena", "Litro"]
        unit_objs = [Unit(name=u) for u in units]
        session.add_all(unit_objs)
        session.commit()

        suppliers = [Supplier(name=f"Proveedor {gen_str()}", rif=f"J-{random.randint(10000000,99999999)}-{random.randint(0,9)}", debt_usd=0) for _ in range(50)]
        session.add_all(suppliers)
        
        clients = [Client(name=f"Cliente {gen_str()}", rif_or_cedula=f"V-{random.randint(10000000,99999999)}", phone=f"0414-{random.randint(1000000,9999999)}", debt=0, credit_limit=random.choice([500, 1000, 5000, 10000]), payment_terms=30) for _ in range(50)]
        session.add_all(clients)
        session.commit()

        # 刷新字典供后续外键引用
        db_cats = session.exec(select(Category)).all()
        db_suppliers = session.exec(select(Supplier)).all()
        db_clients = session.exec(select(Client)).all()

        # ==========================================
        # 2. 生成 50 个商品
        # ==========================================
        print("-> 生成 50 个商品...")
        products = []
        for _ in range(50):
            cost = round(random.uniform(1.0, 200.0), 2)
            price = round(cost * random.uniform(1.15, 1.8), 2)
            products.append(Product(
                oem=f"SKU-{gen_str(8)}",
                name=f"Producto {gen_str(4)} {gen_str(3)}",
                category=random.choice(db_cats).name,
                cost_price=cost, price=price, stock=random.randint(10, 5000),
                min_stock=random.randint(5, 20), tax_rate=random.choice([0.0, 0.08, 0.16])
            ))
        session.add_all(products)
        session.commit()
        
        db_products = session.exec(select(Product)).all()

        # ==========================================
        # 3. 生成 50 张销售订单 + 明细 + 流水
        # ==========================================
        print("-> 生成 50 张销售订单及明细...")
        orders_batch = []
        for _ in range(50):
            order_date = get_random_date()
            is_fiado = random.random() < 0.3
            client = random.choice(db_clients) if is_fiado else None
            
            order = Order(
                order_no=f"TK-{order_date.strftime('%Y%m%d')}-{gen_str(6)}",
                client_id=client.id if client else None,
                client_name=client.name if client else "Cliente General",
                operator="admin",
                base_amount_usd=0.0, tax_amount_usd=0.0, igtf_amount_usd=0.0,
                total_usd=0, total_bs=0, bcv_rate=36.5,
                payment_method="Fiado" if is_fiado else random.choice(["Cash_USD", "Cash_BS", "Pago_Movil", "Card_POS"]),
                payment_status="UNPAID" if is_fiado else "PAID",
                paid_amount_usd=0.0, status="COMPLETED", created_at=order_date
            )
            orders_batch.append(order)
        
        session.add_all(orders_batch)
        session.commit()

        db_orders = session.exec(select(Order).order_by(Order.id.desc()).limit(50)).all()

        items_batch = []
        txs_batch = []
        for order in db_orders:
            selected_products = random.sample(db_products, k=random.randint(1, 5))
            order_total = 0
            
            for p in selected_products:
                qty = random.randint(1, 3)
                subtotal = p.price * qty
                order_total += subtotal
                
                items_batch.append(OrderItem(
                    order_id=order.id, part_id=p.id, oem=p.oem, name=p.name,
                    quantity=qty, price_usd=p.price, subtotal_usd=subtotal,
                    cost_price_usd=p.cost_price, tax_rate=p.tax_rate,
                    base_subtotal_usd=subtotal / (1 + p.tax_rate), tax_subtotal_usd=subtotal - (subtotal / (1 + p.tax_rate))
                ))
                
                txs_batch.append(InventoryTransaction(
                    part_id=p.id, part_oem=p.oem, part_name=p.name,
                    customer_or_supplier=order.client_name,
                    type="OUT", quantity=qty, unit_price=p.price, total_amount=subtotal,
                    operator="admin", reason="POS", balance_after=p.stock, timestamp=order.created_at
                ))
            
            order.total_usd = round(order_total, 2)
            order.total_bs = round(order_total * 36.5, 2)
            order.tax_amount_usd = round(order.total_usd * 0.16 / 1.16, 2)
            order.base_amount_usd = round(order.total_usd - order.tax_amount_usd, 2)
            
            if order.payment_status == "PAID":
                order.paid_amount_usd = order.total_usd
            else:
                c = session.get(Client, order.client_id)
                if c:
                    c.debt = (c.debt or 0) + order.total_usd
                    session.add(c)
            session.add(order)

        session.add_all(items_batch)
        session.add_all(txs_batch)
        session.commit()

        # ==========================================
        # 4. 生成开销 (50 笔)
        # ==========================================
        print("-> 生成 50 笔日常开销...")
        expenses = [Expense(
            description=f"Gasto {gen_str()}", amount=round(random.uniform(10.0, 800.0), 2),
            currency="USD", exchange_rate=1.0, category=random.choice(["Alquiler", "Servicios", "Sueldos", "Varios"]),
            expense_date=get_random_date().date(), created_at=now_ve(), created_by="admin"
        ) for _ in range(50)]
        session.add_all(expenses)
        session.commit()

    end_time = datetime.now()
    print(f"✅ 轻量数据生成完毕！总耗时: {end_time - start_time}")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Carga ligera heredada; trunca tablas de negocio.")
    parser.add_argument("--yes", action="store_true", help="Omite la confirmación interactiva.")
    args = parser.parse_args()
    if not args.yes:
        print("⚠️  Este script trunca tablas de negocio antes de generar datos.")
        confirm = input("Escriba 'RESET' para continuar: ")
        if confirm != "RESET":
            print("❌ Cancelado.")
            raise SystemExit(0)
    seed_data()
