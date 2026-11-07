"""测试环境契约：确认这套用例真的跑在预期方言上。

CI 里最隐蔽的失败模式是「设了 TEST_DB_URL 却静默回退到 SQLite」——
测试全绿，但 PostgreSQL 的锁、类型、约束一条都没验到。
"""
import os


def test_suite_runs_on_expected_dialect(session):
    expected = "postgresql" if os.getenv("TEST_DB_URL") else "sqlite"
    actual = session.get_bind().dialect.name
    assert actual == expected, (
        "测试实际跑在 %s 上，与 TEST_DB_URL=%r 不一致" % (actual, os.getenv("TEST_DB_URL"))
    )
