# DATA TOOLS — 清空与注入数据库

最后核对：2026-12-04（对照 `scripts/db_data.py` / `scripts/seed_year_standard.py`）

## 一句话

统一入口是 `scripts/db_data.py`。**所有破坏性操作默认只预演，不加 `--yes` 不会改库。**

```bash
cd /Users/elias/tos-erp
.venv/bin/python -m scripts.db_data <command>
```

## 1. 先看状态

```bash
.venv/bin/python -m scripts.db_data status
```

输出分三组：

- **Datos de negocio**：当前 ORM 模型注册 44 张可清理业务表，订单、商品、库存、客户、供应商、FMCG、退款、工资、分摊、价格日志等。
- **Configuración / identidad**：5 张配置/身份表：
  `adminuser`、`staffuser`、`system_settings`、`categories`、`units`。
- **Datos fiscales protegidos**：5 张税控表：`fiscal_document`、`fiscal_document_line`、`fiscal_event`、`fiscal_terminal`、`fiscal_z_report`。状态会计数，但清理命令和演示数据注入始终保留。

当前 ORM 模型合计 54 张应用表：49 张清理候选表和 5 张税控表。当前 PostgreSQL 实例另有 `alembic_version`，物理表数为 55；迁移版本表不属于应用数据清理范围。清理按外键连通性保留税控记录及其关联行，因此候选表中也可能有部分行保留。

## 2. 命令总表

| 目的 | 命令 | 是否清空 | 保留 |
|---|---|---|---|
| 查看行数 | `python -m scripts.db_data status` | 否 | 全部 |
| 清业务数据 | `python -m scripts.db_data clear --scope business --yes` | 处理当前 44 张业务表；保留与税控数据外键连通的行 | 管理员、员工、系统设置、分类、单位、税控及关联行 |
| 出厂清理 | `python -m scripts.db_data clear --scope factory --yes` | 处理当前 49 张候选表；保留与税控数据外键连通的行 | 税控及关联行 |
| 出厂清理 + 文件 | `python -m scripts.db_data clear --scope factory --purge-files --yes` | 同上 + `backups/`、`uploads/` 文件 | 税控及关联行 |
| **彻底重置**（2026-12-05 新增） | `python -m scripts.db_data clear --scope hard --purge-files --yes` | **全部 54 张应用表**，含 5 张税控表；并写 `instance/setup_required` 标记 | 只保留 `alembic_version` |
| 注入标准数据 | `python -m scripts.db_data seed --profile standard --yes` | 清理未关联业务行后生成；若存在关联业务行则拒绝 | 配置/身份表、税控及关联行 |
| 注入海量数据 | `python -m scripts.db_data seed --profile huge --yes` | 清理未关联业务行后生成；若存在关联业务行则拒绝 | 配置/身份表、税控及关联行 |

### hard scope 的边界（2026-12-05）

- **会删税控表**：`fiscal_document`、`fiscal_document_line`、`fiscal_event`、`fiscal_terminal`、`fiscal_z_report` 全部清空。这是 SENIAT 法定凭证，**只允许在开发机或出货前演示机上用**，客户机一旦开过真票就禁止。
- **会写 `instance/setup_required`**：后端启动看到这个文件就不再按 `.env` 的 `TK_ADMIN_PASSWORD` 自动建管理员，浏览器因此能进首次 Setup。Setup 成功后 `POST /api/auth/setup` 会删掉它。
- **不动 `alembic_version`**：清完仍是 head，换库重建才需要重跑迁移。
- 命令：`python scripts/factory_reset.py --hard --yes [--keep-files]`，交互确认要求输入 `HARD RESET`（不是 `RESET`）。

记住两点：

1. `seed` 自己会先清业务表，**不需要先跑 `clear`**。
2. `clear` 和 `seed` 都可以先不带 `--yes` 跑一遍，看计划、看行数、确认范围。

## 3. 清空业务数据

适合：重做演示数据、清理测试单、保留账号和基础配置。

```bash
# 1) 预演：只打印当前模型注册的业务表和行数
.venv/bin/python -m scripts.db_data clear --scope business

# 2) 确认后执行
.venv/bin/python -m scripts.db_data clear --scope business --yes
```

执行后：

- 订单、商品、库存流水、采购、客户、供应商、FMCG、退款、分摊、价格日志中的未关联行会清理。
- 与税控记录通过外键连通的业务行会保留；预演会列出每张表保留的行数。
- 序列会调整到保留数据最大 ID 之后；没有保留行的表从初始值重新开始。
- `adminuser`、`staffuser`、`system_settings`、`categories`、`units` 原样保留，所以还能登录，分类和单位不用重建。

## 4. 出厂全清

适合：交付新机器、彻底重装、要把系统恢复到首次 Setup 状态。

```bash
# 1) 预演：可清理的模型表 + 文件清理计划；税控表会保留
.venv/bin/python -m scripts.db_data clear --scope factory --purge-files

# 2) 确认后执行
.venv/bin/python -m scripts.db_data clear --scope factory --purge-files --yes
```

执行后：

- 当前候选模型表中未与税控数据连通的行会清理，包括未关联的管理员、员工、系统设置、分类、单位。
- 5 张税控表及其中的发票、Z 报告和审计记录始终保留；`alembic_version` 也不属于清理范围。
- 通过外键连接到税控记录的业务行也会保留；重置后数据库不保证为零数据。
- 若管理员账号未与税控记录关联，前端会回到首次 Setup。
- `--purge-files` 会删除 `backups/` 和 `uploads/` 下的文件；**这是不可逆操作**。
- 如果只想清数据库，不要加 `--purge-files`。

也可以用原来的交互入口：

```bash
.venv/bin/python -m scripts.factory_reset

# 跳过 RESET 输入
.venv/bin/python -m scripts.factory_reset --yes

# 只清数据库，保留 backups/ 和 uploads/
.venv/bin/python -m scripts.factory_reset --keep-files
```

## 5. 注入 `standard`

适合：全量演示、培训、验收、报表/导出压力验证。**这个 profile 很大，不是日常小样机规模。**只有没有税控关联业务行时才可执行 seed。

```bash
# 预演
.venv/bin/python -m scripts.db_data seed --profile standard

# 执行
.venv/bin/python -m scripts.db_data seed --profile standard --yes
```

当前 `standard` 规模：

| 项目 | 数量 |
|---|---:|
| 销售单 | 450,000 |
| 采购单 | 32,000 |
| SKU | 600（12 类 × 50） |
| 客户 | 60,000 |
| 供应商 | 25 |
| 操作员 | 5 |

## 6. 注入海量数据

适合：压力测试、大数据量演示、导出/报表性能验证。

```bash
# 预演
.venv/bin/python -m scripts.db_data seed --profile huge

# 执行
.venv/bin/python -m scripts.db_data seed --profile huge --yes
```

默认规模：

| 项目 | 数量 |
|---|---:|
| 销售单 | 30,000 |
| 采购单 | 22,000 |
| SKU | 1,200（12 类 × 100） |
| 客户 | 45,000 |
| 供应商 | 25 |
| 操作员 | 5 |

生成耗时会随订单、客户和采购数量增长，建议在没人用系统时跑。生成过程中不要中断进程；控制台会显示 `Operacion` 进度条、写入速率和 ETA。

直接使用统一入口：

```bash
.venv/bin/python -m scripts.db_data seed --profile huge
.venv/bin/python -m scripts.db_data seed --profile huge --yes
```

## 7. 自定义规模

`seed` 支持覆盖四个规模参数：

```bash
.venv/bin/python -m scripts.db_data seed \
  --profile huge \
  --orders 30000 \
  --purchase-orders 600 \
  --products-per-category 100 \
  --clients 200 \
  --yes
```

| 参数 | 含义 | 默认 standard / huge |
|---|---|---|
| `--orders` | 销售单数量 | 450,000 / 30,000 |
| `--purchase-orders` | 采购单数量 | 32,000 / 22,000 |
| `--products-per-category` | 每类 SKU 数，共 12 类 | 50 / 100 |
| `--clients` | 客户数量 | 60,000 / 45,000 |

补充规则：

- 采购单现在支持一天多张，所以 `--purchase-orders 600` 这种超过一年工作日数量的目标也能落满。
- 生成周期固定为“今天往前 365 天”，委内瑞拉时区 UTC-4。
- 随机种子固定，同样参数下结果可复现。
- `seed` 不删除 `backups/` 和 `uploads/`，只清业务表。
- 小规模 smoke / UI 验收建议显式覆盖：

```bash
.venv/bin/python -m scripts.db_data seed \
  --profile standard \
  --orders 120 \
  --purchase-orders 30 \
  --products-per-category 5 \
  --clients 60 \
  --yes
```

这会生成约 60 SKU、120 销售单、30 采购单，通常比默认 `standard` 快几个数量级。

### 7.1 低级脚本 `seed_year_standard.py`

`scripts/seed_year_standard.py` 仍然可用，但它不是统一入口：

- 无参数 + `--apply`：默认 4,500 销售 / 150 采购 / 50 SKU 每类 / 80 客户
- 不带 `--apply`：只打印计划，不改库
- 它会自己清理未与税控数据关联的业务行；如有需要保留的税控关联业务行，会在清理前拒绝执行
- 不要在 `python -m scripts.db_data seed` 之后再跑一次

日常优先用 `db_data.py`；只有需要直接调该脚本的默认小规模，或调试生成器时才直接跑它。

## 8. 推荐操作流程

### 场景 A：只重做演示数据，保留账号

```bash
.venv/bin/python -m scripts.db_data status

# 小样机 / UI 验收
.venv/bin/python -m scripts.db_data seed --profile standard \
  --orders 120 --purchase-orders 30 --products-per-category 5 --clients 60
.venv/bin/python -m scripts.db_data seed --profile standard \
  --orders 120 --purchase-orders 30 --products-per-category 5 --clients 60 --yes

# 全量验收才用默认 standard
# .venv/bin/python -m scripts.db_data seed --profile standard --yes
```

不需要先 `clear`；但如果存在税控关联业务行，`seed` 会拒绝执行。清库预演不会删除这些关联行。

### 场景 B：先清空，再决定注入规模

```bash
.venv/bin/python -m scripts.db_data clear --scope business
.venv/bin/python -m scripts.db_data clear --scope business --yes

# 之后二选一
# 仅当预演确认没有税控关联业务行时，seed 才会执行
.venv/bin/python -m scripts.db_data seed --profile standard --yes
.venv/bin/python -m scripts.db_data seed --profile huge --yes
```

### 场景 C：交付前彻底重置

```bash
# 先确认没有要保留的备份/附件
.venv/bin/python -m scripts.db_data clear --scope factory --purge-files
.venv/bin/python -m scripts.db_data clear --scope factory --purge-files --yes
```

若管理员账号未与税控记录关联，刷新前端后会进入首次 Setup；若账号与税控数据有关联，则账号及相关数据会保留。

## 9. 旧脚本怎么处理

| 脚本 | 状态 | 建议 |
|---|---|---|
| `scripts/db_data.py` | 统一入口，已参数化 | **优先使用** |
| `scripts/factory_reset.py` | 已改为调用 `db_data.clear_data` | 可用；交互更友好 |

已移除：`scripts/seed_general_data.py`、`scripts/seed_global_data.py`、`scripts/seed_huge_data.py`。前两个是旧版演示入口，一个只补数据不清库、一个只清部分表；`seed_huge_data.py` 只是 `db_data seed --profile huge` 的别名。历史版本仍可从 git 恢复。

## 10. 安全红线

- `--yes` 是破坏性开关。先跑不带 `--yes` 的版本，确认表范围和行数。
- `clear --scope factory` 会清掉管理员和系统设置，只在“彻底重置/交付新机”时用。
- `--purge-files` 会删除备份和上传文件，执行前先确认没有要恢复的资料。
- 有真实用户在线时不要跑清空或海量注入；建议先停后端，避免长事务和锁等待。
- 当前生产库是 PostgreSQL；`clear` 对 SQLite 有兼容分支，但 `seed` 的完整流程只在 PostgreSQL 上验证。

## 11. 商品编码历史归一

历史库里可能同时存在 `abc` 和 `ABC` 这类大小写不同的商品编码。`scripts/normalize_product_codes.py` 只归一编码类字段，不改名称、地址、备注。

```bash
# 先看计划，不写库
.venv/bin/python -m scripts.normalize_product_codes

# 确认后执行；默认先备份，再单事务写入，并写 AuditLog
.venv/bin/python -m scripts.normalize_product_codes --apply
```

规则：

- 覆盖 `Product.oem/brand`、`InventoryTransaction.part_oem`、`OrderItem.oem`，以及采购/报价/挂单 JSON 快照里的 `oem`、`part_oem`、`brand`、`codigo`、`code`。
- 执行前先检测 `(oem, brand)` 归一后是否冲突；有冲突直接退出码 2，不写任何数据，需要先手工合并重复商品。
- PostgreSQL 默认调用现有备份流程；备份失败会中止。SQLite 会复制数据库文件。
- `--no-backup` 只建议在已经手工备份过的临时库/验证库上使用。

## 12. 常见问题

**Q：为什么 `seed` 前不用 `clear`？**  
A：没有税控关联业务行时，`seed` 会自行清理未关联业务行。若存在关联业务行，`seed` 会拒绝执行；先跑 `clear` 也不会删除这些记录。

**Q：清空业务数据后还能登录吗？**  
A：能。`business` 保留 `adminuser`、`staffuser`、`system_settings`、`categories`、`units`。

**Q：清空后登录不了、直接进 Setup？**  
A：说明跑的是 `factory`，且管理员没有被税控外键关系保留。这是出厂重置的预期行为。

**Q：采购单数量为什么和参数对不上？**  
A：旧版受“一天最多一张采购单”限制。现在已改为支持一天多张，目标数量会精确落满。

**Q：`--purge-files` 能单独用在 `business` 吗？**  
A：不能。脚本会直接报错；文件清理只允许跟 `factory` 一起用。

**Q：现在库里有数据，直接跑 `seed --yes` 会怎样？**  
A：未与税控记录外键连通的业务行会被清理；如果存在需要保留的关联业务行，`seed` 会失败关闭，不会开始生成。

**Q：只想清一张表怎么办？**  
A：不要用整库脚本。直接写一条针对该表的 SQL，或单独扩展脚本；整库入口不适合做单表操作。
