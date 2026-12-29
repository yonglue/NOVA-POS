"""总部视角全司合并报表（多店多仓 P4）。

口径：
- 销售：Order.business_date 在区间内且 status != CANCELLED，按 Order.total_usd 汇总；
- 费用：Expense.expense_date 在区间内、未作废，非 USD 按 amount / exchange_rate 折 USD；
- 采购：PurchaseOrder.created_at 日期在区间内且 status != CANCELLED，按 received_amount_usd 汇总；
- 库存：inventory_balances 当前快照，按仓汇总数量与金额（qty * avg_cost）。
按门店 + 按账套 + 全司合并；总部账套独立单列，不摊入门店。
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Optional

from sqlmodel import Session, select

from app.services.aging import get_ar_aging
from app.models import (
    Expense,
    InventoryBalance,
    Ledger,
    Order,
    Product,
    PurchaseOrder,
    Store,
    Warehouse,
)

UNASSIGNED = "SIN_ASIGNAR"


def _r2(value) -> float:
    return round(float(value or 0), 2)


def consolidated_report(
    session: Session,
    *,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> dict:
    d_from = date_from or date.today().replace(day=1)
    d_to = date_to or date.today()
    from_s = d_from.isoformat()
    to_s = d_to.isoformat()

    stores = session.exec(select(Store).order_by(Store.code.asc())).all()
    ledgers = session.exec(select(Ledger).order_by(Ledger.code.asc())).all()
    warehouses = session.exec(select(Warehouse).order_by(Warehouse.code.asc())).all()
    store_by_id = {s.id: s for s in stores}
    ledger_by_id = {l.id: l for l in ledgers}
    store_by_warehouse = {s.default_warehouse_id: s for s in stores if s.default_warehouse_id}

    sales_by_store: dict = defaultdict(float)
    sales_by_ledger: dict = defaultdict(float)
    orders = session.exec(
        select(Order).where(
            Order.business_date >= from_s,
            Order.business_date <= to_s,
            Order.status != "CANCELLED",
        )
    ).all()
    for o in orders:
        sid = o.store_id if o.store_id in store_by_id else None
        lid = o.ledger_id or (store_by_id[sid].ledger_id if sid else None)
        sales_by_store[sid] += float(o.total_usd or 0)
        sales_by_ledger[lid] += float(o.total_usd or 0)

    expenses_by_store: dict = defaultdict(float)
    expenses_by_ledger: dict = defaultdict(float)
    expenses = session.exec(
        select(Expense).where(
            Expense.expense_date >= from_s,
            Expense.expense_date <= to_s,
            Expense.voided_at.is_(None),
        )
    ).all()
    for e in expenses:
        amount_usd = float(e.amount or 0)
        if str(e.currency or "USD").upper() != "USD":
            rate = float(e.exchange_rate or 0)
            amount_usd = amount_usd / rate if rate else 0.0
        lid = e.ledger_id
        sid = e.store_id if e.store_id in store_by_id else None
        expenses_by_store[sid] += amount_usd
        expenses_by_ledger[lid] += amount_usd

    purchases_by_store: dict = defaultdict(float)
    purchases_by_ledger: dict = defaultdict(float)
    pos = session.exec(
        select(PurchaseOrder).where(PurchaseOrder.status != "CANCELLED")
    ).all()
    for po in pos:
        created = po.created_at.date().isoformat() if isinstance(po.created_at, datetime) else str(po.created_at or "")[:10]
        if not (from_s <= created <= to_s):
            continue
        amt = float(po.received_amount_usd or 0)
        if amt <= 0 and str(po.status or "").upper() == "RECEIVED":
            amt = float(po.total_amount_usd or 0)
        lid = po.ledger_id
        sid = po.store_id if po.store_id in store_by_id else None
        purchases_by_store[sid] += amt
        purchases_by_ledger[lid] += amt

    def _bucket(store_sales, store_exp, store_pur):
        sales = sum(store_sales.values())
        exp = sum(store_exp.values())
        pur = sum(store_pur.values())
        return {
            "sales_usd": _r2(sales),
            "expenses_usd": _r2(exp),
            "purchases_usd": _r2(pur),
            "net_usd": _r2(sales - exp - pur),
        }

    by_store = []
    for s in stores:
        row = {
            "store_id": s.id,
            "code": s.code,
            "name": s.name,
            "ledger_id": s.ledger_id,
            **_bucket({s.id: sales_by_store.get(s.id, 0)}, {s.id: expenses_by_store.get(s.id, 0)}, {s.id: purchases_by_store.get(s.id, 0)}),
        }
        by_store.append(row)
    if sales_by_store.get(None) or expenses_by_store.get(None) or purchases_by_store.get(None):
        by_store.append(
            {
                "store_id": None,
                "code": UNASSIGNED,
                "name": "Sin tienda asignada",
                "ledger_id": None,
                **_bucket(
                    {None: sales_by_store.get(None, 0)},
                    {None: expenses_by_store.get(None, 0)},
                    {None: purchases_by_store.get(None, 0)},
                ),
            }
        )

    by_ledger = []
    for l in ledgers:
        by_ledger.append(
            {
                "ledger_id": l.id,
                "code": l.code,
                "name": l.name,
                "kind": l.kind,
                **_bucket(
                    {l.id: sales_by_ledger.get(l.id, 0)},
                    {l.id: expenses_by_ledger.get(l.id, 0)},
                    {l.id: purchases_by_ledger.get(l.id, 0)},
                ),
            }
        )

    balances = session.exec(select(InventoryBalance)).all()
    products = {p.id: p for p in session.exec(select(Product)).all()}
    wh_by_id = {w.id: w for w in warehouses}
    wh_stats = defaultdict(lambda: {"units": 0.0, "value": 0.0, "sku": 0})
    for b in balances:
        q = float(b.qty or 0)
        if q == 0:
            continue
        st = wh_stats[b.warehouse_id]
        st["units"] += q
        st["value"] += q * float(b.avg_cost or 0)
        st["sku"] += 1
    by_warehouse = []
    for w in warehouses:
        st = wh_stats.get(w.id, {"units": 0.0, "value": 0.0, "sku": 0})
        bound = store_by_warehouse.get(w.id)
        by_warehouse.append(
            {
                "warehouse_id": w.id,
                "code": w.code,
                "name": w.name,
                "kind": w.kind,
                "ledger_id": w.ledger_id,
                "store_id": bound.id if bound else None,
                "sku_count": st["sku"],
                "units": _r2(st["units"]),
                "stock_value_usd": _r2(st["value"]),
            }
        )

    hq_ledger_ids = {l.id for l in ledgers if str(l.kind or "").upper() == "HQ"}
    hq_totals = _bucket(
        {k: v for k, v in sales_by_ledger.items() if k in hq_ledger_ids},
        {k: v for k, v in expenses_by_ledger.items() if k in hq_ledger_ids},
        {k: v for k, v in purchases_by_ledger.items() if k in hq_ledger_ids},
    )
    totals = _bucket(sales_by_ledger, expenses_by_ledger, purchases_by_ledger)

    # 合并应收账龄：复用 as-of 应收服务，按订单归属门店/账套汇总，总部账套独立单列
    ar = get_ar_aging(session, d_to)
    aging_keys = ("current", "overdue_1_30", "overdue_31_60", "overdue_60_plus")
    ar_order_ids = [row["order_id"] for ent in ar.get("entities", []) for row in ent.get("orders", []) if row.get("order_id")]
    ar_orders = {}
    if ar_order_ids:
        for oid, sid, lid in session.exec(
            select(Order.id, Order.store_id, Order.ledger_id).where(Order.id.in_(ar_order_ids))
        ).all():
            ar_orders[oid] = (sid if sid in store_by_id else None, lid)
    ar_by_store = defaultdict(lambda: {k: 0.0 for k in aging_keys} | {"total_debt": 0.0})
    ar_by_ledger = defaultdict(lambda: {k: 0.0 for k in aging_keys} | {"total_debt": 0.0})
    for ent in ar.get("entities", []):
        for row in ent.get("orders", []):
            unpaid = float(row.get("unpaid") or 0.0)
            if unpaid <= 0:
                continue
            days = int(row.get("overdue_days") or 0)
            bucket = "current" if days <= 0 else "overdue_1_30" if days <= 30 else "overdue_31_60" if days <= 60 else "overdue_60_plus"
            sid_raw, lid_raw = ar_orders.get(row.get("order_id"), (None, None))
            sid = sid_raw if sid_raw in store_by_id else None
            lid = lid_raw or (store_by_id[sid].ledger_id if sid else None)
            for target in (ar_by_store[sid], ar_by_ledger[lid]):
                target[bucket] += unpaid
                target["total_debt"] += unpaid

    def _aging_row(bucket_map):
        row = {k: _r2(bucket_map[k]) for k in aging_keys}
        row["total_debt"] = _r2(bucket_map["total_debt"])
        row["total_overdue"] = _r2(row["overdue_1_30"] + row["overdue_31_60"] + row["overdue_60_plus"])
        return row

    ar_stores = []
    for s in stores:
        ar_stores.append({"store_id": s.id, "code": s.code, "name": s.name, **_aging_row(ar_by_store[s.id])})
    if ar_by_store.get(None, {}).get("total_debt"):
        ar_stores.append({"store_id": None, "code": UNASSIGNED, "name": "Sin tienda asignada", **_aging_row(ar_by_store[None])})
    ar_ledgers = []
    for l in ledgers:
        ar_ledgers.append({"ledger_id": l.id, "code": l.code, "name": l.name, "kind": l.kind, **_aging_row(ar_by_ledger[l.id])})
    if ar_by_ledger.get(None, {}).get("total_debt"):
        ar_ledgers.append({"ledger_id": None, "code": UNASSIGNED, "name": "Sin libro asignado", "kind": "", **_aging_row(ar_by_ledger[None])})
    ar_aging = {
        "as_of": ar.get("as_of"),
        "total_debt": ar.get("total_debt", 0.0),
        "current": ar.get("current", 0.0),
        "overdue_1_30": ar.get("overdue_1_30", 0.0),
        "overdue_31_60": ar.get("overdue_31_60", 0.0),
        "overdue_60_plus": ar.get("overdue_60_plus", 0.0),
        "total_overdue": ar.get("total_overdue", 0.0),
        "by_store": ar_stores,
        "by_ledger": ar_ledgers,
    }

    return {
        "period": {"date_from": from_s, "date_to": to_s},
        "totals": totals,
        "hq": hq_totals,
        "by_store": by_store,
        "by_ledger": by_ledger,
        "by_warehouse": by_warehouse,
        "ar_aging": ar_aging,
    }
