"""公司级内部编码分配。

编码必须是公司级、单调递增、删除不回收。这里用单行计数表而不是
`MAX(id) + 1`，并在 PostgreSQL 上锁行，避免并发建档拿到同一个号。
"""
from __future__ import annotations

from sqlmodel import Session, select

from app.models import InternalCodeCounter


def allocate_internal_code(session: Session) -> str:
    """取下一个内部编码，返回纯数字字符串（从 1 开始）。"""
    stmt = (
        select(InternalCodeCounter)
        .where(InternalCodeCounter.id == 1)
        .with_for_update()
    )
    counter = session.exec(stmt).first()
    if counter is None:
        # 迁移会 seed 这一行；这里兜底给未跑迁移的测试/开发库。
        counter = InternalCodeCounter(id=1, next_value=1)
        session.add(counter)
        session.flush()

    value = max(1, int(counter.next_value or 1))
    counter.next_value = value + 1
    session.add(counter)
    session.flush()
    return str(value)
