# Alembic 迁移链历史与异常记录

## ⚠️ 迁移链已重置（2026-11-04），旧链 2026-11 已删除

**当前状态（2026-11-07 更新）**：

- **当前 HEAD**: `b5d9e3f7a1c8`
- **当前 BASE**: `8d4738dec4d2`（新 baseline）
- **迁移文件数**: 9 个（见 `alembic/versions/`）
- **旧链 `alembic/versions.bak/`**: **已于 2026-11 删除**（23 个文件，含 `2a213f4f4a7e_stub.py`）

### 为什么删掉旧链

旧链（以 `082a363b8b44` 为 base，22 步）在 2026-11-04 被整体移到 `versions.bak/` 并重建为当前新链。此后：

- 所有库的 `alembic_version` 都已指向新链的某个版本（生产库已确认在 `b5d9e3f7a1c8`）；
- 保留旧链会让后人误以为它是活的迁移链，且 `2a213f4f4a7e_stub.py` 的"禁止删除"警告会误导（它属于已废弃的旧链，删除不影响当前链）；
- stub 的知识（原始迁移文件丢失这件事）已归档到 `README.md` 的"迁移与 Schema 漂移"小节。

### 若你手上的老库停在旧链

启动时 `app/db_migrate.assert_known_revision` 会识别"版本号不在当前链里"，给出可操作提示。按提示 `alembic stamp 8d4738dec4d2` 即可。**不要试图找回旧链的迁移文件**——那份工作已经在 2026-11-04 重建时做过了。

### 若你手上的老库停在 `2a213f4f4a7e` 之前（旧链里的 `6e5a743c6889` 及更早）

这说明该库的 schema 可能停留在旧链的早期状态。**不要盲目 stamp 越过**——stub 只让链条能走通，不代表它该做的 schema 变更已经做过。先对比实际表结构与 `app/models.py`，确认差异后再决定是 stamp 还是手动补齐。

---

## 当前新链（2026-11-07）

9 个迁移文件，按顺序：

1. `8d4738dec4d2` — baseline
2. `6d2af256b9e7` — add payment_splits and client_id
3. `dda732b170ca` — add part_id and balance_after to inventorytransaction
4. `24a553950624` — add foreign keys and unify datetime fields (PostgreSQL only)
5. `39ae7a74192d` — change expense created_at to datetime (PostgreSQL only)
6. `f1a2b3c4d5e6` — add token_version to adminuser and staffuser
7. `c9f3a1b7e2d4` — reconcile schema: restore dropped indexes and missing columns
8. `e2b8f1c3a9d7` — sqlite schema parity: datetime types and foreign keys
9. `b5d9e3f7a1c8` — backfill inventorytransaction.balance_after

**验证**：全新 SQLite / PG 双通、`alembic check` 干净、降级再升级往返、历史库 stamp 后升级、数据零丢失（重建 6 张表逐条比对）。

### 当前维护原则

1. **不可修改任何历史迁移文件的 `revision` / `down_revision`** —— 已 stamp 的 DB 会与链断开
2. **新增迁移一律在 head 之后追加**，用 `alembic revision -m "..."` 生成骨架，不要重排
3. **`alembic check` 必须保持 `No new upgrade operations detected.`** —— 若报差异，说明模型与 DB 漂移，需补迁移而不是手改 DB
4. **SQLite 上的类型/外键差异是设计差异**（见 `e2b8f1c3a9d7` 用 batch 重建处理）；CI 里用 PostgreSQL 跑 `alembic check`
5. **历史库升级路径**：`app/db_migrate.upgrade_to_head()` 会先 `stamp` 到 baseline 再增量升级

---

## 📜 以下为旧链历史记录（2026-10-29，已废弃，仅供追溯）

> **警告**：本节记录的是已被删除的旧迁移链（`alembic/versions.bak/`）。当前迁移链见上方。下方"禁止删除 `2a213f4f4a7e_stub.py`"等规则**仅适用于旧链时代**，2026-11 旧链整体删除后已不适用。

## 迁移链现状（截至 2026-10-29）

- HEAD: `cleanup_orphans_01`
- BASE: `082a363b8b44` (initial_migration)
- 总步数: 22（含 `cleanup_orphans_01`）

## ⚠️ 异常记录：`2a213f4f4a7e` 原始迁移文件丢失（不可删除）

- **原始文件名**：`2a213f4f4a7e_add_stock_alerts_and_adjustment_table.py`
- **当前状态**：文件丢失，仅剩编译产物 `__pycache__/2a213f4f4a7e_add_stock_alerts_and_adjustment_table.cpython-314.pyc`
- **现仓库中同名 revision**：`2a213f4f4a7e_stub.py`（占位壳，文件内注释已写明 "stub placeholder for missing revision 2a213f4f4a7e"）
- **🚫 禁止删除 `2a213f4f4a7e_stub.py`**：删除会使 `4f7b4846ede7` 的 `down_revision` 指向不存在的 revision，整条链断裂，`alembic upgrade head` 会失败
- **该原始迁移曾建立**：`inventory_adjustment` 表 + `autopart.stock_alert` 列
- **已处理**：`cleanup_orphans_01` 已清理 `inventory_adjustment` 表（当时 0 行、全代码无引用）

## 本次新增迁移：`cleanup_orphans_01`

清理历史遗留的模型/DB 漂移（`alembic check` 原报 4 处差异，现已归零）：

1. **删除孤儿表 `inventory_adjustment`** —— 原始迁移 `2a213f4f4a7e` 文件丢失导致建表动作"失忆"，此表从未被 drop，但 0 行、全代码无引用
2. **删除 `client.price_tier` 列** —— 迁移 `4f7b4846ede7` upgrade 加过该列，但模型已删、DB 未 drop
3. **`autopart.vip2_price` / `vip3_price` 收紧为 NOT NULL** —— 与模型声明 `float = Field(default=0.0)` 对齐

## 维护原则

1. **不可修改任何历史迁移文件的 `revision` / `down_revision`** —— 已 stamp 的 DB 会与链断开
2. **不可删除任何 `.py` 迁移文件** —— 即使它是 stub / 空迁移
3. 新增迁移一律用 `alembic revision -m "..."` 生成骨架，**在 head 之后追加**，不要重排
4. `alembic check` 必须保持 `No new upgrade operations detected.` —— 若报差异，说明模型与 DB 漂移，需补迁移而不是手改 DB
5. SQLite 不支持 `SELECT ... FOR UPDATE`，行锁方案需参考 README 的"数据一致性规则"

## 已完成（2026-10-29 迭代）

- ✅ `app/routers/parts.py` 的 `update_part` 接入 `wholesale_price / vip2_price / vip3_price`（Optional 语义向后兼容，见 commit `0767ab1`）
- ✅ `tests/conftest.py` 从 `sqlite:///:memory:` + `StaticPool` 改为 `tmp_path` 文件型测试库，消除并发隐患（见 commit `0e0edeb`）

## 未规划功能（非技术债）

以下功能**从未实现**，不属于技术债或 bug，是"字段预留但链路未启用"状态。
如要做，需跨前后端一次性完成，**切勿只补一半**。

### 多级定价 / 客户价格分级

**当前能力**：

- 后端：`AutoPart` 有 `wholesale_price` / `vip2_price` / `vip3_price` 三字段
- 后端：`create_part` / `update_part` 已接收这三个字段（2026-10-29 补齐）
- POS：**只用 `part.price`（零售价）**，不读多级价

**完全缺失**：

| 环节 | 状态 |
|---|---|
| 前端 `PartsView.vue` 表单输入多级价 | ❌ 无任何引用 |
| 客户等级（`Client.price_tier`）字段 | ❌ 模型已删除（迁移 `4f7b4846ede7` 遗留，`cleanup_orphans_01` 已清列） |
| 前端 `ClientsView.vue` 设客户等级 | ❌ 无 |
| POS 按客户等级选价 | ❌ 无 |

**做完整功能的清单**（约 2.5 小时）：

1. 后端：恢复 `Client.price_tier` 字段 + 迁移 + schema
2. 前端 `PartsView.vue`：加 3 个价格输入框
3. 前端 `ClientsView.vue`：加客户等级选择
4. 前端 POS：按 `client.price_tier` 从 `part.wholesale_price / vip2_price / vip3_price` 取价
5. 测试：恢复 `test_create_client_with_price_tier`（现为 skip）+ 新增 POS 选价测试

**⚠️ 不要只做第 2 项**（PartsView 表单）：会产生"能填但 POS 不读"的半成品，比现状更糟。

**当前状态是安全的**：多级价字段全是 `0.0`，POS 不读，无"客户选错价"风险。

## 已知未完成（TODO）

暂无。
