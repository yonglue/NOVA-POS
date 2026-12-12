# 阶段报告：PostgreSQL 真实库 E2E

核对时间：2026-12-12

## 结论

**真实 PostgreSQL 上全量通过**：`1452 passed，3 skipped，0 failed`（3:01）。

## 做法

本机已有 PostgreSQL 18（Homebrew，127.0.0.1:5432），按 `tests/conftest.py` 既有约定：

```bash
createdb -h 127.0.0.1 -U elias tos_erp_test
TEST_DB_URL='postgresql+psycopg://elias@localhost:5432/tos_erp_test' \
  .venv/bin/python -m pytest -q
```

conftest 会先跑 Alembic 迁移到 head，再 TRUNCATE 全表，整轮共享一个引擎。

## 对比 SQLite

| 环境 | 结果 | 跳过 |
|---|---|---|
| SQLite（默认） | 1444 passed | 11 |
| PostgreSQL 18 | **1452 passed** | 3 |

收集总数相同（1455）；PostgreSQL 上多跑的 8 条是只有真实库才有意义的用例
（跨方言 SQL、并发/锁语义等），在 SQLite 下按设计跳过。

## 意义

- 验证了 ARCHITECTURE 里“SQL 必须跨方言”的约束确实成立；
- 工资/POS/回款/采购这些刚拆过的事务路径在真实行锁与 Numeric 语义下没有回归；
- 后续再拆 `fiscal.py` / `parts.py` 时多了一张真实库的回归网。

## 复现

无需改代码；只要本机有可写的 PostgreSQL 实例并设置 `TEST_DB_URL`。
CI 若要接入，加一个 postgres service + 这个环境变量即可。
