"""库存台账回归：手工调库要写结余；历史 NULL 结余要能回填到与库存对齐。"""
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlmodel import Session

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


def test_backfill_balance_after_reconciles_with_stock(tmp_path):
    url = "sqlite:///%s" % (tmp_path / "backfill.db")

    res = _alembic(url, "upgrade", "e2b8f1c3a9d7")
    assert res.returncode == 0, res.stderr[-3000:]

    from app.models import AutoPart, InventoryTransaction

    engine = create_engine(url)
    with Session(engine) as session:
        part = AutoPart(oem="BF-1", name="backfill", brand="GENERAL", stock=7)
        session.add(part)
        session.commit()
        session.refresh(part)
        for tx_type, qty in (("PURCHASE_RECEIVE", 10), ("OUT", 3)):
            session.add(
                InventoryTransaction(
                    part_id=part.id,
                    part_oem="BF-1",
                    part_name="backfill",
                    type=tx_type,
                    quantity=qty,
                    unit_price=1.0,
                    total_amount=float(qty),
                    customer_or_supplier="c",
                )
            )
        session.commit()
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
