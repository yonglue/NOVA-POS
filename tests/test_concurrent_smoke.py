"""验证并发 fixture 本身真并发（不依赖业务模型）。"""

from sqlalchemy import text
from sqlmodel import Session

from tests.concurrent_helpers import run_concurrently


def test_smoke_increment_serializable(concurrent_engine):
    """100 并发 +1 → counter 最终 100；SQLite 写锁串行化正确。"""
    with concurrent_engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS _smoke"))
        conn.execute(text("CREATE TABLE _smoke (id INTEGER PRIMARY KEY, c INTEGER NOT NULL)"))
        conn.execute(text("INSERT INTO _smoke VALUES (1, 0)"))

    try:
        def bump():
            with Session(concurrent_engine) as s:
                s.execute(text("UPDATE _smoke SET c = c + 1 WHERE id = 1"))
                s.commit()
            return ("OK", None)

        results = run_concurrently(bump, n=100)
        ok = sum(1 for r in results if r and r[0] == "OK")
        exc = [r for r in results if r and r[0] == "EXC"]

        with concurrent_engine.connect() as conn:
            final = conn.execute(text("SELECT c FROM _smoke WHERE id = 1")).scalar()

        assert ok == 100, f"仅 {ok}/100 成功；异常样本：{exc[:3]}"
        assert final == 100, f"counter={final}，期望 100"
    finally:
        with concurrent_engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS _smoke"))


def test_smoke_conditional_update_single_winner(concurrent_engine):
    """库存 1，10 并发扣 1 → 恰好 1 成功，库存落到 0。"""
    with concurrent_engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS _stock"))
        conn.execute(text("CREATE TABLE _stock (id INTEGER PRIMARY KEY, qty INTEGER NOT NULL)"))
        conn.execute(text("INSERT INTO _stock VALUES (1, 1)"))

    try:
        def try_decrement():
            with Session(concurrent_engine) as s:
                r = s.execute(text("UPDATE _stock SET qty = qty - 1 WHERE id = 1 AND qty >= 1"))
                s.commit()
                return ("OK" if r.rowcount == 1 else "REJECT", None)

        results = run_concurrently(try_decrement, n=10)
        ok = sum(1 for r in results if r and r[0] == "OK")
        reject = sum(1 for r in results if r and r[0] == "REJECT")
        exc = [r for r in results if r and r[0] == "EXC"]

        with concurrent_engine.connect() as conn:
            final = conn.execute(text("SELECT qty FROM _stock WHERE id = 1")).scalar()

        assert not exc, f"意外异常：{exc[:3]}"
        assert ok == 1, f"成功数={ok}，期望恰好 1"
        assert reject == 9, f"拒绝数={reject}，期望 9"
        assert final == 0, f"库存={final}，期望 0"
    finally:
        with concurrent_engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS _stock"))
