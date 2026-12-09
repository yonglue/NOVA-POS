"""P2 内部编码：迁移升级/降级。"""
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


def test_product_internal_code_migration(tmp_path):
    url = f"sqlite:///{tmp_path / 'internal-code.db'}"

    up = _alembic(url, "upgrade", "head")
    assert up.returncode == 0, up.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        columns = {
            col["name"] for col in inspect(conn).get_columns("products")
        }
        indexes = {
            idx["name"] for idx in inspect(conn).get_indexes("products")
        }
    engine.dispose()
    assert "internal_code" in columns
    assert "ix_products_internal_code" in indexes

    down = _alembic(url, "downgrade", "e4f5a6b7c8d9")
    assert down.returncode == 0, down.stderr[-3000:]
    engine = create_engine(url)
    with engine.connect() as conn:
        columns = {
            col["name"] for col in inspect(conn).get_columns("products")
        }
    engine.dispose()
    assert "internal_code" not in columns
