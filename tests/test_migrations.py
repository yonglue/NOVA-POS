"""迁移链回归测试。

跑了三年的项目最容易在「新环境跑不起来」上翻车：
  * 迁移只在 PostgreSQL 上验证过，SQLite 直接 syntax error；
  * autogenerate 产物把上一个迁移刚建的索引又 drop 掉。
这两个用例把「从零升到 head」和「降级再升级」钉死。
"""
import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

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


def _metadata():
    from app import plugins
    from app.models import SQLModel

    plugins.install_models()
    return SQLModel.metadata


def _assert_schema_matches(url):
    engine = create_engine(url)
    insp = inspect(engine)
    md = _metadata()
    tables = set(insp.get_table_names())
    problems = []
    for table in sorted(set(md.tables) & tables):
        have_cols = {c["name"] for c in insp.get_columns(table)}
        want_cols = {c.name for c in md.tables[table].columns}
        problems += ["%s 缺列 %s" % (table, c) for c in sorted(want_cols - have_cols)]

        have_idx = {i["name"] for i in insp.get_indexes(table)}
        for idx in md.tables[table].indexes:
            if idx.name and idx.name not in have_idx:
                problems.append("%s 缺索引 %s" % (table, idx.name))
    engine.dispose()
    assert not problems, "迁移后的表结构与模型不一致：" + "; ".join(problems)


def test_fresh_sqlite_upgrade_matches_models(tmp_path):
    url = "sqlite:///%s" % (tmp_path / "fresh.db")
    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-4000:]
    _assert_schema_matches(url)


def test_downgrade_then_upgrade_roundtrip(tmp_path):
    url = "sqlite:///%s" % (tmp_path / "roundtrip.db")
    assert _alembic(url, "upgrade", "head").returncode == 0
    res = _alembic(url, "downgrade", "base")
    assert res.returncode == 0, res.stderr[-4000:]
    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stderr[-4000:]
    _assert_schema_matches(url)


def test_legacy_create_all_database_is_stamped_and_upgraded(tmp_path):
    db = tmp_path / "legacy.db"
    url = "sqlite:///%s" % db
    engine = create_engine(url)
    _metadata().create_all(engine)
    engine.dispose()

    env = {**os.environ, "TK_DATABASE_URL": url, "TK_AUTO_CREATE_TABLES": "0"}
    code = """from alembic.config import Config
from app.database import engine
from app.db_migrate import upgrade_to_head
upgrade_to_head(Config('alembic.ini'), engine)
"""
    res = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-4000:]
    _assert_schema_matches(url)


def test_alembic_check_has_no_drift(tmp_path):
    import os
    import pytest

    url = os.environ.get("TEST_DB_URL", "")
    if not url or "sqlite" in url.lower():
        pytest.skip("SQLite 重命名表不自动更新外键；需用 TEST_DB_URL 指向专用 PostgreSQL 测试库")
    """升到 head 之后，autogenerate 不应该再检测出任何差异。

    这条会同时兜住：漏建的列、漏建的索引、类型漂移、漏建的外键。
    必须用真实 PG 检查；SQLite 的 FK 重命名限制会产生假漂移。
    """
    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stderr[-4000:]

    res = _alembic(url, "check")
    assert res.returncode == 0, res.stdout[-4000:] + res.stderr[-4000:]
    assert "No new upgrade operations detected" in (res.stdout + res.stderr)


def test_unknown_revision_fails_with_actionable_message(tmp_path):
    """库停在旧迁移链上时，必须给出可操作的提示，而不是 "Can't locate revision"。"""
    db = tmp_path / "stale.db"
    url = "sqlite:///%s" % db
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.exec_driver_sql("INSERT INTO alembic_version VALUES ('cab53f43d344')")
    engine.dispose()

    env = {**os.environ, "TK_DATABASE_URL": url, "TK_AUTO_CREATE_TABLES": "0"}
    code = (
        "from alembic.config import Config\n"
        "from app.database import engine\n"
        "from app.db_migrate import upgrade_to_head\n"
        "upgrade_to_head(Config('alembic.ini'), engine)\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    assert res.returncode != 0
    assert "cab53f43d344" in (res.stdout + res.stderr)
    assert "stamp" in (res.stdout + res.stderr)


def test_employee_migration_backfills_staff_and_payroll_profile(tmp_path):
    """已有登录账号与薪资档案升级后必须自动生成 Employee 并挂接。"""
    url = "sqlite:///%s" % (tmp_path / "employee_backfill.db")
    res = _alembic(url, "upgrade", "e2b3c4d5f6a7")
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-4000:]

    engine = create_engine(url)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO staffuser (id, username, password_hash, role, permissions_json, "
            "token_version, created_at, full_name) VALUES "
            "(1, 'ana', 'x', 'staff', '[]', 0, '2026-11-22 10:00', 'Ana Silva')"
        )
        conn.exec_driver_sql(
            "INSERT INTO payroll_profile (id, staff_id, salary_type, base_salary, currency, "
            "pay_frequency, is_active, created_at, updated_at) VALUES "
            "(1, 1, 'MONTHLY', 100, 'USD', 'MONTHLY', 1, '2026-11-22 10:00', '2026-11-22 10:00')"
        )
        conn.exec_driver_sql(
            "INSERT INTO payroll_period (id, period_start, period_end, status, created_at) "
            "VALUES (1, '2026-11-01', '2026-11-30', 'DRAFT', '2026-11-22 10:00')"
        )
        conn.exec_driver_sql(
            "INSERT INTO payroll_item (id, period_id, staff_id, staff_username, base_salary, bonus, "
            "deductions, net_salary, currency, bcv_rate, salary_profile_id) VALUES "
            "(1, 1, 1, 'ana', 100, 0, 0, 100, 'USD', 0, 1)"
        )
        conn.exec_driver_sql(
            "INSERT INTO payroll_payment (id, period_id, item_id, staff_id, staff_username, "
            "payment_method, paid_at, created_at) VALUES "
            "(1, 1, 1, 1, 'ana', 'Transfer', '2026-11-30 10:00', '2026-11-30 10:00')"
        )
    engine.dispose()

    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-4000:]

    engine = create_engine(url)
    with engine.connect() as conn:
        employee = conn.exec_driver_sql(
            "SELECT employee_code, full_name, user_id, status FROM employee"
        ).one()
        profile = conn.exec_driver_sql(
            "SELECT employee_id, staff_id FROM payroll_profile"
        ).one()
        item = conn.exec_driver_sql(
            "SELECT employee_id, employee_code, employee_name FROM payroll_item"
        ).one()
        payment = conn.exec_driver_sql(
            "SELECT employee_id FROM payroll_payment"
        ).one()
    engine.dispose()
    assert employee == ("EMP-0001", "Ana Silva", 1, "ACTIVE")
    assert profile == (1, 1)
    assert item == (1, "EMP-0001", "Ana Silva")
    assert payment == (1,)
    _assert_schema_matches(url)


def test_cashea_dedupe_migration_cleans_legacy_duplicates(tmp_path):
    """旧库重复 Cashea：升级时保留最早一条并加唯一索引阻止再次重复。"""
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    url = "sqlite:///%s" % (tmp_path / "cashea_dupes.db")
    res = _alembic(url, "upgrade", "f7e6d5c4b3a2")
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-4000:]

    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO payment_channels "
                "(name, currency, requires_reference, is_active, sort_order, "
                "created_at, updated_at) VALUES "
                "('cashea', 'Bs', 0, 0, 5, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP), "
                "('Cashea', 'Bs', 0, 0, 9, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP), "
                "('Zinli', 'Bs', 0, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            )
        )
    engine.dispose()

    res = _alembic(url, "upgrade", "head")
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-4000:]

    engine = create_engine(url)
    with engine.connect() as conn:
        cashea_rows = conn.execute(
            text(
                "SELECT id, name, builtin_key, requires_reference, is_active, sort_order "
                "FROM payment_channels WHERE lower(name) = 'cashea' ORDER BY id"
            )
        ).all()
        assert len(cashea_rows) == 1
        keep_id, name, builtin_key, requires_ref, active, sort_order = cashea_rows[0]
        assert name == "Cashea"
        assert builtin_key == "cashea"
        assert bool(requires_ref) is True
        assert bool(active) is True
        assert int(sort_order) == 0
        zinli = conn.execute(
            text("SELECT COUNT(*) FROM payment_channels WHERE name = 'Zinli'")
        ).scalar_one()
        assert zinli == 1

        with_integrity_error = False
        try:
            with conn.begin_nested():
                conn.execute(
                    text(
                        "INSERT INTO payment_channels "
                        "(name, builtin_key, currency, requires_reference, is_active, "
                        "sort_order, created_at, updated_at) VALUES "
                        "('Cashea', 'cashea', 'Bs', 1, 1, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                    )
                )
        except IntegrityError:
            with_integrity_error = True
        assert with_integrity_error is True
    engine.dispose()
