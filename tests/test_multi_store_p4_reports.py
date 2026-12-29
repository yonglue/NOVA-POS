"""多门店 P4：全司合并报表按门店/账套/仓库汇总，总部独立单列。"""

from datetime import date
from decimal import Decimal

from app.models import Expense, Ledger, Order, Store, Warehouse
from app.services.consolidated_reports import consolidated_report
from app.services.inventory_balance import create_initial_balance, ensure_default_context
from app.models import Product


def test_consolidated_report_groups_store_ledger_warehouse(session):
    default_store, default_wh, default_ledger = ensure_default_context(session)
    hq_ledger = session.exec(__import__("sqlmodel").select(Ledger).where(Ledger.code == "L-HQ")).first()
    store2_ledger = Ledger(code="L-S02", name="Cuenta Sucursal 2", kind="STORE", is_active=True)
    session.add(store2_ledger)
    session.flush()
    store2 = Store(code="S02", name="Sucursal 2", ledger_id=store2_ledger.id, is_active=True)
    session.add(store2)
    session.flush()
    wh2 = Warehouse(code="W-S02", name="Almacén S2", kind="STORE", ledger_id=store2_ledger.id, is_active=True)
    session.add(wh2)
    session.flush()
    store2.default_warehouse_id = wh2.id
    session.add(store2)

    p = Product(code="REP-1", name="Producto reporte", brand="GENERAL", stock=0, cost_price=0, price=1)
    session.add(p)
    session.commit()
    session.refresh(p)
    create_initial_balance(session, p, Decimal("5"), avg_cost=Decimal("4"), warehouse_id=default_wh.id)
    create_initial_balance(session, p, Decimal("3"), avg_cost=Decimal("6"), warehouse_id=wh2.id)

    today = date.today().isoformat()
    session.add_all([
        Order(order_no="REP-O1", client_name="C1", operator="u", total_usd=100, total_bs=3600, bcv_rate=36,
              payment_method="Cash_USD", business_date=today, status="COMPLETED",
              store_id=default_store.id, ledger_id=default_ledger.id, warehouse_id=default_wh.id),
        Order(order_no="REP-O2", client_name="C2", operator="u", total_usd=50, total_bs=1800, bcv_rate=36,
              payment_method="Cash_USD", business_date=today, status="COMPLETED",
              store_id=store2.id, ledger_id=store2_ledger.id, warehouse_id=wh2.id),
        Expense(category="Servicios", description="Luz matriz", amount=10, currency="USD",
                store_id=default_store.id, ledger_id=default_ledger.id, expense_date=today),
        Expense(category="Servicios", description="Luz HQ", amount=20, currency="USD",
                store_id=None, ledger_id=hq_ledger.id, expense_date=today),
        Expense(category="Servicios", description="Luz S2", amount=720, currency="BS", exchange_rate=36,
                store_id=store2.id, ledger_id=store2_ledger.id, expense_date=today),
    ])
    session.commit()

    report = consolidated_report(session, date_from=date.today(), date_to=date.today())
    stores = {row["code"]: row for row in report["by_store"]}
    assert stores["S01"]["sales_usd"] == 100
    assert stores["S01"]["expenses_usd"] == 10
    assert stores["S02"]["sales_usd"] == 50
    assert stores["S02"]["expenses_usd"] == 20
    assert report["hq"]["expenses_usd"] == 20

    ledgers = {row["code"]: row for row in report["by_ledger"]}
    assert ledgers["L-S02"]["net_usd"] == 30
    warehouses = {row["code"]: row for row in report["by_warehouse"]}
    assert warehouses["W-S01"]["units"] == 5
    assert warehouses["W-S01"]["stock_value_usd"] == 20
    assert warehouses["W-S02"]["stock_value_usd"] == 18
