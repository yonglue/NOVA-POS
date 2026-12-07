"""库存台账回归：手工调库要写结余；历史 NULL 结余要能回填到与库存对齐。"""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import MetaData, Table, create_engine, text
ROOT = Path(__file__).resolve().parents[1]


def _alembic(url, *args):
    env = {**os.environ, "TK_DATABASE_URL": url, "TK_AUTO_CREATE_TABLES": "0"}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_manual_transaction_writes_part_id_and_balance(client, session):
    from app.models import Product

    part = Product(oem="LEDGER-1", name="台账件", brand="GENERAL", stock=10)
    session.add(part)
    session.commit()
    session.refresh(part)

    res = client.post(
        "/api/transactions",
        json={
            "type": "IN",
            "part_oem": "LEDGER-1",
            "part_name": "台账件",
            "quantity": 5,
            "unit_price": 2.0,
            "customer_or_supplier": "test",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["part_id"] == part.id, "手工调库必须写 part_id"
    assert body["balance_after"] == 15, "手工调库必须写结余"
    assert body["operator"] == "test_bot"


def test_manual_transaction_balance_after_uses_locked_stock(
    client, session, monkeypatch
):
    """锁行后必须重新读库：先加载的 ORM 对象不能拿旧库存覆盖并发变更。"""
    from sqlalchemy.sql.selectable import Select
    from sqlmodel import select, update
    from app.models import InventoryTransaction, Product

    part = Product(oem="LEDGER-RACE", name="竞态库存件", brand="GENERAL", stock=10)
    session.add(part)
    session.commit()
    session.refresh(part)

    original_exec = session.exec
    injected = False

    def interleave_stock_out(statement, *args, **kwargs):
        nonlocal injected
        if (
            not injected
            and isinstance(statement, Select)
            and getattr(statement, "_for_update_arg", None) is not None
        ):
            injected = True
            # 模拟另一个事务在拿到行锁前先扣了 2 件；锁内必须读到 8。
            original_exec(
                update(Product)
                .where(Product.id == part.id)
                .values(stock=Product.stock - 2)
                .execution_options(synchronize_session=False)
            )
        return original_exec(statement, *args, **kwargs)

    monkeypatch.setattr(session, "exec", interleave_stock_out)
    response = client.post(
        "/api/transactions",
        json={
            "type": "OUT",
            "part_oem": part.oem,
            "part_name": part.name,
            "quantity": 3,
            "unit_price": 1.0,
            "customer_or_supplier": "test",
        },
    )

    assert response.status_code == 200, response.text
    session.expire_all()
    updated_part = session.get(Product, part.id)
    transaction = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.part_id == part.id)
        .order_by(InventoryTransaction.id.desc())
    ).first()
    assert updated_part.stock == 5
    assert transaction.balance_after == 5


def test_part_update_preserves_concurrent_stock_movement(
    client, session, monkeypatch
):
    from sqlmodel import update
    from app.models import Product
    from app.routers import parts as parts_router

    part = Product(
        oem="PART-RACE",
        name="并发修改件",
        brand="GENERAL",
        category="General",
        stock=10,
        price=10.0,
        tax_rate=0.16,
    )
    session.add(part)
    session.commit()
    session.refresh(part)

    def interleave_stock_out(db_session, oem, brand, exclude_id=None):
        db_session.exec(
            update(Product)
            .where(Product.id == part.id)
            .values(stock=Product.stock - 1)
            .execution_options(synchronize_session=False)
        )

    monkeypatch.setattr(
        parts_router, "_ensure_unique_oem_brand", interleave_stock_out
    )
    response = client.put(
        f"/api/parts/{part.id}/json",
        json={
            "oem": part.oem,
            "name": part.name,
            "brand": part.brand,
            "category": part.category,
            "stock": 12,
            "price": "10.00",
            "tax_rate": "0.16",
        },
    )

    assert response.status_code == 200, response.text
    session.expire_all()
    assert session.get(Product, part.id).stock == 11


def test_backfill_balance_after_reconciles_with_stock(tmp_path):
    url = "sqlite:///%s" % (tmp_path / "backfill.db")

    res = _alembic(url, "upgrade", "e2b8f1c3a9d7")
    assert res.returncode == 0, res.stderr[-3000:]

    engine = create_engine(url)
    with engine.begin() as conn:
        result = conn.execute(
            text(
                "INSERT INTO autopart "
                "(oem, name, brand, category, stock, price, cost_price, "
                "bin_location, image_url, cross_references, tax_rate, "
                "min_stock, max_stock, taller_price, mayorista_price, barcode) "
                "VALUES ('BF-1', 'backfill', 'GENERAL', 'General', 7, 0, 0, "
                "'', '', '', 0.16, 0, 9999, 0, 0, NULL)"
            )
        )
        part_id = result.lastrowid
    legacy_transactions = Table(
        "inventorytransaction", MetaData(), autoload_with=engine
    )
    with engine.begin() as conn:
        for tx_type, qty in (("PURCHASE_RECEIVE", 10), ("OUT", 3)):
            conn.execute(
                legacy_transactions.insert().values(
                    part_id=part_id,
                    part_oem="BF-1",
                    part_name="backfill",
                    type=tx_type,
                    quantity=qty,
                    unit_price=1.0,
                    total_amount=float(qty),
                    customer_or_supplier="c",
                    timestamp=datetime.now(),
                )
            )
    engine.dispose()

    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stderr[-4000:]

    engine = create_engine(url)
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT type, balance_after FROM inventorytransaction ORDER BY id")
        ).fetchall()
        stock = conn.execute(text("SELECT stock FROM products WHERE oem='BF-1'")).scalar()
    engine.dispose()

    balances = [row[1] for row in rows]
    assert balances == [10, 7], "台账结余应逐行回填：%s" % balances
    assert balances[-1] == stock, "最后一条流水必须与当前库存一致"


def test_migration_backfills_inventory_kind(tmp_path):
    """新列必须把历史流水按同一套业务规则回填，并建好筛选索引。"""
    url = "sqlite:///%s" % (tmp_path / "kind.db")

    res = _alembic(url, "upgrade", "e9f0a1b2c3d4")
    assert res.returncode == 0, res.stderr[-3000:]

    engine = create_engine(url)
    with engine.begin() as conn:
        part_id = conn.execute(
            text(
                "INSERT INTO products "
                "(oem, name, brand, category, stock, price, cost_price, "
                "bin_location, image_url, cross_references, tax_rate, "
                "min_stock, max_stock, taller_price, mayorista_price, barcode) "
                "VALUES ('KIND-1', 'kind', 'GENERAL', 'General', 0, 0, 0, "
                "'', '', '', 0.16, 0, 9999, 0, 0, NULL)"
            )
        ).lastrowid

    cases = [
        ("REFUND", "cliente", None, None, "refund"),
        ("PURCHASE_RECEIVE", "Ingreso rápido móvil · Ana", None, None, "mobile_in"),
        ("PURCHASE_RECEIVE", "Proveedor", None, None, "purchase"),
        ("OUT", "cliente", None, "POS-1", "sale"),
        ("OUT", "Ajuste de inventario · conteo", None, None, "adjust"),
        ("IN", "Ajuste de inventario · conteo", None, None, "adjust"),
        ("IN", "Manual", None, None, "in"),
        ("OUT", "Manual", None, None, "out"),
    ]

    legacy = Table("inventorytransaction", MetaData(), autoload_with=engine)
    with engine.begin() as conn:
        for tx_type, counterparty, batch, reason, _ in cases:
            conn.execute(
                legacy.insert().values(
                    part_id=part_id,
                    part_oem="KIND-1",
                    part_name="kind",
                    type=tx_type,
                    quantity=1,
                    unit_price=1.0,
                    total_amount=1.0,
                    customer_or_supplier=counterparty,
                    batch_no=batch,
                    reason=reason,
                    timestamp=datetime.now(),
                )
            )
    engine.dispose()

    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stderr[-4000:]

    engine = create_engine(url)
    with engine.connect() as conn:
        kinds = [
            row[0]
            for row in conn.execute(
                text("SELECT kind FROM inventorytransaction ORDER BY id")
            ).fetchall()
        ]
        indexes = {
            row[1]
            for row in conn.execute(
                text("PRAGMA index_list('inventorytransaction')")
            ).fetchall()
        }
    engine.dispose()

    assert kinds == [case[4] for case in cases]
    assert "ix_inventorytransaction_kind_timestamp" in indexes
