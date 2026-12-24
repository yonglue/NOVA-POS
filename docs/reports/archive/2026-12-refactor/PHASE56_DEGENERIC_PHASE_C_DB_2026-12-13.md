# 阶段报告：通用化 C 阶段（数据库列改名）

核对时间：2026-12-13

## 改动

**迁移** `alembic/versions/e1d2c3b4a596_product_code_rename.py`（revises `f9e8d7c6b5a4`）：

- `products.legacy_code` → `products.code`
- 索引 `ix_products_code` → `ix_products_code`
- 唯一索引 `uq_product_code_brand` → `uq_product_code_brand`
- SQLite 走 `batch_alter_table`（重建表保留数据）

**模型**：`Product.legacy_code` 现在映射物理列 `code`

```python
legacy_code: str = Field(sa_column=Column("code", String, index=True, nullable=False))
```

Python 属性名暂保留 `legacy_code`，原因：`model_dump()` 的 key、搜索词构建、错误参数都依赖它；
物理列、API、UI 已经是通用命名。属性层面的重命名留作可选后续（会波及 660 处测试与 337 处前端）。

## 升级/降级验证（真实 PostgreSQL）

在独立库上模拟真实升级：

1. `alembic upgrade f9e8d7c6b5a4`
2. 插入一条商品（`legacy_code='MIG-1'`）
3. `alembic upgrade head` → 数据仍在，列名变 `code`，索引全部改名
4. `alembic downgrade f9e8d7c6b5a4` → 列名回到 `legacy_code`，数据不丢

结果：升级/降级均成功，行数据完整。

## 兼容性

- API 仍同时输出 `legacy_code` 与 `code`（B 阶段），前端无需改动；
- 入参 `legacy_code`/`code` 双写仍有效；
- 旧库升级由迁移自动完成，无需手工 SQL。

## 测试修正

两个用例直接对迁移产物写裸 SQL：

- `test_inventory_ledger`：升级后查询列名 `legacy_code` → `code`
- `test_product_internal_code_migration`：在旧版本（列名仍为 legacy_code）插入商品时不能用当前 ORM，
  改为裸 SQL 指定旧列名

## 验证

- 全量后端（SQLite）：**1455 passed，11 skipped，0 failed**（2:59）
- PostgreSQL：**1463 passed，3 skipped**（2:30）
- 迁移升级/降级：真实 PG 上验证通过
