"""期初修正单迁移：升级创建表，降级删除表。"""
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

ROOT = Path(__file__).resolve().parents[1]


def _alembic(url: str, *args: str):
    env = {**os.environ, "TK_DATABASE_URL": url, "TK_AUTO_CREATE_TABLES": "0"}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_initial_stock_correction_migration(tmp_path):
    url = f"sqlite:///{tmp_path / 'initial-stock.db'}"

    up = _alembic(url, "upgrade", "head")
    assert up.returncode == 0, up.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        columns = {
            col["name"]
            for col in inspect(conn).get_columns("initial_stock_correction")
        }
    engine.dispose()
    assert {
        "part_id",
        "original_transaction_id",
        "original_quantity",
        "new_quantity",
        "delta",
        "new_stock_after",
        "batch_no",
        "reason",
        "operator",
    }.issubset(columns)

    down = _alembic(url, "downgrade", "a1b2c3d4e5f7")
    assert down.returncode == 0, down.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        tables = set(inspect(conn).get_table_names())
    engine.dispose()
    assert "initial_stock_correction" not in tables
