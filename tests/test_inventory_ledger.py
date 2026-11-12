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
    from app.models import AutoPart

    part = AutoPart(oem="LEDGER-1", name="台账件", brand="GENERAL", stock=10)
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
        stock = conn.execute(text("SELECT stock FROM autopart WHERE oem='BF-1'")).scalar()
    engine.dispose()

    balances = [row[1] for row in rows]
    assert balances == [10, 7], "台账结余应逐行回填：%s" % balances
    assert balances[-1] == stock, "最后一条流水必须与当前库存一致"
