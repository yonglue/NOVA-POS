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


def test_low_stock_by_warehouse_flags_low_and_out(session):
    from app.services.warehouse_alerts import low_stock_by_warehouse

    _store, wh1, _ledger = ensure_default_context(session)
    wh2 = Warehouse(code="W-ALERT", name="Almacén alerta", kind="STORE", is_active=True)
    session.add(wh2)
    session.commit()
    session.refresh(wh2)

    low = Product(code="LOW-1", name="Bajo mínimo", brand="GENERAL", stock=0, cost_price=0, price=1, min_stock=10)
    out = Product(code="OUT-1", name="Sin stock", brand="GENERAL", stock=0, cost_price=0, price=1, min_stock=0)
    ok = Product(code="OK-1", name="Suficiente", brand="GENERAL", stock=0, cost_price=0, price=1, min_stock=5)
    session.add_all([low, out, ok])
    session.commit()
    session.refresh(low); session.refresh(out); session.refresh(ok)
    create_initial_balance(session, low, Decimal("4"), warehouse_id=wh1.id)
    create_initial_balance(session, out, Decimal("0"), warehouse_id=wh2.id)
    create_initial_balance(session, ok, Decimal("50"), warehouse_id=wh1.id)

    result = low_stock_by_warehouse(session)
    rows = {(row["code"], row["warehouse_code"]): row for row in result["items"]}
    assert ("LOW-1", "W-S01") in rows and rows[("LOW-1", "W-S01")]["status"] == "LOW"
    assert rows[("LOW-1", "W-S01")]["threshold"] == 10
    assert rows[("LOW-1", "W-S01")]["shortage"] == 6
    assert ("OUT-1", "W-ALERT") in rows and rows[("OUT-1", "W-ALERT")]["status"] == "OUT"
    assert ("OK-1", "W-S01") not in rows
    assert result["summary"]["low_count"] == 1
    assert result["summary"]["out_count"] == 1

    filtered = low_stock_by_warehouse(session, warehouse_id=wh2.id)
    assert {row["code"] for row in filtered["items"]} == {"OUT-1"}


def test_consolidated_report_ar_aging_by_store(session):
    from datetime import datetime

    default_store, _default_wh, default_ledger = ensure_default_context(session)
    store2_ledger = Ledger(code="L-AR-S2", name="Cuenta AR S2", kind="STORE", is_active=True)
    session.add(store2_ledger)
    session.flush()
    store2 = Store(code="S-AR2", name="Sucursal AR", ledger_id=store2_ledger.id, is_active=True)
    session.add(store2)
    session.commit()
    session.refresh(store2)

    session.add_all([
        Order(order_no="AR-1", client_name="Cliente 1", operator="u", total_usd=100, total_bs=3600,
              bcv_rate=36, payment_method="CASH", status="COMPLETED", payment_status="UNPAID",
              paid_at_sale_usd=0, due_date=datetime(2026, 1, 1), created_at=datetime(2026, 1, 1),
              store_id=default_store.id, ledger_id=default_ledger.id),
        Order(order_no="AR-2", client_name="Cliente 2", operator="u", total_usd=40, total_bs=1440,
              bcv_rate=36, payment_method="CASH", status="COMPLETED", payment_status="UNPAID",
              paid_at_sale_usd=0, due_date=datetime(2026, 3, 1), created_at=datetime(2026, 1, 1),
              store_id=store2.id, ledger_id=store2_ledger.id),
    ])
    session.commit()

    report = consolidated_report(session, date_from=date(2026, 1, 1), date_to=date(2026, 3, 31))
    aging = report["ar_aging"]
    assert aging["total_debt"] == 140
    assert aging["overdue_60_plus"] == 100
    assert aging["overdue_1_30"] == 40
    stores = {row["code"]: row for row in aging["by_store"]}
    assert stores["S01"]["overdue_60_plus"] == 100
    assert stores["S-AR2"]["overdue_1_30"] == 40
    ledgers = {row["code"]: row for row in aging["by_ledger"]}
    assert ledgers["L-AR-S2"]["total_debt"] == 40
