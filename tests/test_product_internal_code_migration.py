"""P2 内部编码：计数器迁移和旧商品回填。"""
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


def test_internal_code_counter_backfills_existing_products(tmp_path):
    url = f"sqlite:///{tmp_path / 'internal-code.db'}"

    # 先停在只有 internal_code 列、没有计数器的版本，插入一条老商品。
    up = _alembic(url, "upgrade", "a6b7c8d9e0f1")
    assert up.returncode == 0, up.stderr[-3000:]
    # 该版本列名仍为 oem，不能用当前 ORM 模型插入（模型已映射到 code）。
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO products (oem, name, brand, category, stock, price, cost_price, "
            "bin_location, image_url, cross_references, tax_rate, min_stock, max_stock, "
            "taller_price, mayorista_price) VALUES ('MIG-1', 'Producto existente', "
            "'GENERAL', 'General', 0, 10.0, 5.0, '', '', '', 0.16, 0, 9999, 0, 0)"
        )
    engine.dispose()

    up = _alembic(url, "upgrade", "head")
    assert up.returncode == 0, up.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        code = conn.exec_driver_sql(
            "SELECT internal_code FROM products WHERE code = 'MIG-1'"
        ).scalar_one()
        next_value = conn.exec_driver_sql(
            "SELECT next_value FROM internal_code_counter WHERE id = 1"
        ).scalar_one()
        tables = set(inspect(conn).get_table_names())
    engine.dispose()
    assert code == "1"
    assert next_value == 2
    assert "internal_code_counter" in tables

    # 降级先移除计数器，再移除 internal_code 列。
    down = _alembic(url, "downgrade", "a6b7c8d9e0f1")
    assert down.returncode == 0, down.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        tables = set(inspect(conn).get_table_names())
        columns = {col["name"] for col in inspect(conn).get_columns("products")}
    engine.dispose()
    assert "internal_code_counter" not in tables
    assert "internal_code" in columns

    down = _alembic(url, "downgrade", "e4f5a6b7c8d9")
    assert down.returncode == 0, down.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        columns = {col["name"] for col in inspect(conn).get_columns("products")}
    engine.dispose()
    assert "internal_code" not in columns
