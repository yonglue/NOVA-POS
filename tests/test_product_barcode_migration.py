"""商品条码字段删除迁移：升级移除列，降级恢复可空列。"""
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


def test_product_barcode_column_dropped_and_restored_on_downgrade(tmp_path):
    url = f"sqlite:///{tmp_path / 'barcode.db'}"

    up = _alembic(url, "upgrade", "head")
    assert up.returncode == 0, up.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        columns = {col["name"] for col in inspect(conn).get_columns("products")}
    engine.dispose()
    assert "barcode" not in columns

    down = _alembic(url, "downgrade", "c7d8e9f0a1b2")
    assert down.returncode == 0, down.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        columns = {col["name"] for col in inspect(conn).get_columns("products")}
    engine.dispose()
    assert "barcode" in columns
